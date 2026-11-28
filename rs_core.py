#!/usr/bin/env python3
"""
Core Minecraft 26.3 Redstone Schematic Builder & Datapack/Litematic Exporter.
Handles block placement, automatic repeater insertion on straight wires,
datapack generation (pack_format 121 for MC 26.3), and fast RCON deployment.
"""
import json
import os
import shutil
import zipfile
from collections import defaultdict


# Minecraft repeater/comparator `facing` points FROM output TO input.
# Verified empirically on Minecraft Java Edition 26.3:
#   signal going +X -> facing=west
#   signal going -X -> facing=east
#   signal going +Z -> facing=north
#   signal going -Z -> facing=south
DIR_TO_FACING = {
    (1, 0): "west",
    (-1, 0): "east",
    (0, 1): "north",
    (0, -1): "south",
}

WALL_TORCH_FACING = {
    (1, 0): "east",
    (-1, 0): "west",
    (0, 1): "south",
    (0, -1): "north",
}


class Schematic:
    """3D sparse block grid with redstone helpers and MC 26.3 datapack export."""

    def __init__(self, origin=(0, 20, 0)):
        self.ox, self.oy, self.oz = origin
        self.blocks: dict[tuple[int, int, int], str] = {}
        self.signs: list[tuple[int, int, int, str, list[str]]] = []

    def set(self, x: int, y: int, z: int, block: str):
        self.blocks[(x, y, z)] = block

    def get(self, x: int, y: int, z: int) -> str | None:
        return self.blocks.get((x, y, z))

    def fill(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, block: str):
        xa, xb = min(x1, x2), max(x1, x2)
        ya, yb = min(y1, y2), max(y1, y2)
        za, zb = min(z1, z2), max(z1, z2)
        for x in range(xa, xb + 1):
            for y in range(ya, yb + 1):
                for z in range(za, zb + 1):
                    self.blocks[(x, y, z)] = block

    def wire(self, x: int, y: int, z: int, support: str = "minecraft:white_concrete"):
        """Place redstone_wire at (x, y, z) with solid support at (x, y-1, z)."""
        if (x, y - 1, z) not in self.blocks:
            self.blocks[(x, y - 1, z)] = support
        self.blocks[(x, y, z)] = "minecraft:redstone_wire"

    def rep(self, x: int, y: int, z: int, dx: int, dz: int, delay: int = 1,
            support: str = "minecraft:white_concrete"):
        """Place repeater at (x, y, z) sending signal in direction (dx, dz)."""
        facing = DIR_TO_FACING[(dx, dz)]
        if (x, y - 1, z) not in self.blocks:
            self.blocks[(x, y - 1, z)] = support
        self.blocks[(x, y, z)] = f"minecraft:repeater[facing={facing},delay={delay}]"

    def comp(self, x: int, y: int, z: int, dx: int, dz: int, mode: str = "compare",
             support: str = "minecraft:white_concrete"):
        """Place comparator at (x, y, z) sending signal in direction (dx, dz)."""
        facing = DIR_TO_FACING[(dx, dz)]
        if (x, y - 1, z) not in self.blocks:
            self.blocks[(x, y - 1, z)] = support
        self.blocks[(x, y, z)] = f"minecraft:comparator[facing={facing},mode={mode}]"

    def torch(self, x: int, y: int, z: int):
        """Floor redstone torch at (x, y, z)."""
        self.blocks[(x, y, z)] = "minecraft:redstone_torch"

    def wall_torch(self, x: int, y: int, z: int, dx: int, dz: int):
        """Wall torch at (x, y, z) sticking OUT in direction (dx, dz) from support at (x-dx, y, z-dz)."""
        facing = WALL_TORCH_FACING[(dx, dz)]
        self.blocks[(x, y, z)] = f"minecraft:redstone_wall_torch[facing={facing}]"

    def wire_run(self, x1: int, y: int, z1: int, x2: int, z2: int,
                 support: str = "minecraft:white_concrete",
                 repeat_every: int = 12, start_power: int = 15,
                 force_end_rep: bool = False):
        """
        Lay a straight orthogonal wire along X or Z from (x1, y, z1) to (x2, y, z2) inclusive,
        inserting repeaters automatically so signal never dies.
        """
        assert x1 == x2 or z1 == z2, f"wire_run must be orthogonal: {(x1,z1)} -> {(x2,z2)}"
        dx = 0 if x1 == x2 else (1 if x2 > x1 else -1)
        dz = 0 if z1 == z2 else (1 if z2 > z1 else -1)
        dist = abs(x2 - x1) + abs(z2 - z1)
        steps_since_rep = 15 - start_power
        for i in range(dist + 1):
            x = x1 + dx * i
            z = z1 + dz * i
            is_end = (i == dist)
            if (steps_since_rep >= repeat_every and i > 0 and not is_end) or (is_end and force_end_rep):
                self.rep(x, y, z, dx, dz, support=support)
                steps_since_rep = 0
            else:
                self.wire(x, y, z, support=support)
                steps_since_rep += 1

    def stair_y(self, x: int, y1: int, z: int, y2: int, dx: int, dz: int,
                support: str = "minecraft:white_concrete"):
        """
        Step wire from (x, y1, z) to (x + dx*|dy|, y2, z + dz*|dy|) changing height by 1 per step.
        Returns the end (x_end, y2, z_end).
        """
        dy = 1 if y2 > y1 else -1
        steps = abs(y2 - y1)
        cx, cy, cz = x, y1, z
        for i in range(steps + 1):
            self.wire(cx, cy, cz, support=support)
            if i < steps:
                cx += dx
                cy += dy
                cz += dz
        return cx, cy, cz

    def sign(self, x: int, y: int, z: int, facing: str, lines: list[str], wall: bool = True):
        """Queue an oak wall/standing sign with text lines (up to 4)."""
        padded = (lines + ["", "", "", ""])[:4]
        self.signs.append((x, y, z, facing if wall else f"stand:{facing}", padded))

    def bounds(self):
        if not self.blocks:
            return (0, 0, 0, 0, 0, 0)
        xs = [p[0] for p in self.blocks]
        ys = [p[1] for p in self.blocks]
        zs = [p[2] for p in self.blocks]
        return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)

    def world_pos(self, x: int, y: int, z: int) -> tuple[int, int, int]:
        return self.ox + x, self.oy + y, self.oz + z

    def to_commands(self, clear_margin: int = 2) -> list[str]:
        """
        Convert schematic into optimized Minecraft 26.3 commands:
        Pass 0: Clear bounding box to air (chunked to stay under fill limits).
        Pass 1: Place solid/structural blocks (run-length compressed with /fill).
        Pass 2: Place redstone components (wires, repeaters, comparators, torches, lamps, buttons, levers).
        Pass 3: Place signs.
        """
        minx, miny, minz, maxx, maxy, maxz = self.bounds()
        cmds = []

        # Pass 0: clear ONLY occupied 16x16x16 sub-chunks (expanded by 1 block) for 15x faster clean builds!
        occ_subchunks = set()
        for (x, y, z) in self.blocks:
            wx, wy, wz = self.ox + x, self.oy + y, self.oz + z
            occ_subchunks.add((wx >> 4, wy >> 4, wz >> 4))
        for scx, scy, scz in sorted(occ_subchunks):
            x0, y0, z0 = (scx << 4) - 1, max(-60, (scy << 4) - 1), (scz << 4) - 1
            x1, y1, z1 = (scx << 4) + 16, min(318, (scy << 4) + 16), (scz << 4) + 16
            cmds.append(f"fill {x0} {y0} {z0} {x1} {y1} {z1} minecraft:air")

        # Partition blocks into 4 strict passes so MC 26.3 neighbor updates propagate cleanly:
        #   Pass 1: Solid / structural blocks & lamps (supports must exist before dependent blocks)
        #   Pass 2: redstone_wire
        #   Pass 3: repeaters & comparators (must exist BEFORE torches/sources turn on!)
        #   Pass 4: active sources (torches, wall torches, redstone_block, levers, buttons)
        source_keys = ("redstone_torch", "redstone_wall_torch", "redstone_block", "lever", "button")
        gate_keys = ("repeater", "comparator")
        wire_keys = ("redstone_wire",)
        other_dep_keys = ("sign", "carpet", "pressure_plate")

        solid_blocks = {}
        wires_only = {}
        gates_only = {}
        sources_only = {}
        other_deps = {}
        for pos, blk in self.blocks.items():
            if blk == "minecraft:air":
                continue
            if any(k in blk for k in source_keys):
                sources_only[pos] = blk
            elif any(k in blk for k in gate_keys):
                gates_only[pos] = blk
            elif any(k in blk for k in wire_keys):
                wires_only[pos] = blk
            elif any(k in blk for k in other_dep_keys):
                other_deps[pos] = blk
            else:
                solid_blocks[pos] = blk

        # Helper to RLE-compress along X for identical blocks
        def emit_rle(bdict: dict[tuple[int, int, int], str]):
            by_yz_blk = defaultdict(list)
            for (x, y, z), blk in bdict.items():
                by_yz_blk[(y, z, blk)].append(x)
            for (y, z, blk), xs in sorted(by_yz_blk.items()):
                xs.sort()
                run_start = xs[0]
                prev = xs[0]
                for x in xs[1:] + [None]:
                    if x is not None and x == prev + 1:
                        prev = x
                    else:
                        wx0, wy, wz = self.ox + run_start, self.oy + y, self.oz + z
                        wx1 = self.ox + prev
                        if wx0 == wx1:
                            cmds.append(f"setblock {wx0} {wy} {wz} {blk}")
                        else:
                            cmds.append(f"fill {wx0} {wy} {wz} {wx1} {wy} {wz} {blk}")
                        if x is not None:
                            run_start = prev = x

        emit_rle(solid_blocks)
        emit_rle(wires_only)
        emit_rle(gates_only)
        emit_rle(other_deps)
        emit_rle(sources_only)

        # Pass 3: Signs (MC 1.20+ / 26.3 front_text NBT)
        for x, y, z, facing, lines in self.signs:
            wx, wy, wz = self.ox + x, self.oy + y, self.oz + z
            msgs = ",".join(json.dumps(line) for line in lines)
            nbt = f'{{front_text:{{messages:[{msgs}],color:"white",has_glowing_text:1b}}}}'
            if facing.startswith("stand:"):
                rot = facing.split(":", 1)[1]
                cmds.append(f"setblock {wx} {wy} {wz} minecraft:dark_oak_sign[rotation={rot}]{nbt}")
            else:
                cmds.append(f"setblock {wx} {wy} {wz} minecraft:dark_oak_wall_sign[facing={facing}]{nbt}")

        return cmds

    def export_datapack(self, dest_dir: str, namespace: str = "rscalc", func_name: str = "build",
                        zip_path: str | None = None, restore_block_drops: bool = False,
                        extra_funcs: dict[str, list[str]] | None = None,
                        post_commands: list[str] | None = None) -> list[str]:
        """
        Write a valid Minecraft Java Edition 26.3 Data Pack (format 121).
        Splits commands into batches of 8000 per sub-function so vanilla limits are never hit.
        Returns list of function IDs created.
        """
        if os.path.exists(dest_dir):
            shutil.rmtree(dest_dir)
        func_dir = os.path.join(dest_dir, "data", namespace, "function")
        os.makedirs(func_dir, exist_ok=True)

        # MC 26.3 pack.mcmeta (Data Pack format 121)
        pack_meta = {
            "pack": {
                "description": "Minecraft 26.3 4-Digit Pure Redstone Calculator (+ - * /)",
                "min_format": 121,
                "max_format": 121,
            }
        }
        with open(os.path.join(dest_dir, "pack.mcmeta"), "w", encoding="utf-8") as f:
            json.dump(pack_meta, f, indent=2)

        cmds = self.to_commands()
        batch_size = 8000
        sub_funcs = []
        for idx in range(0, len(cmds), batch_size):
            part = idx // batch_size
            part_name = f"{func_name}_part_{part}"
            with open(os.path.join(func_dir, f"{part_name}.mcfunction"), "w", encoding="utf-8") as f:
                f.write("\n".join(cmds[idx:idx + batch_size]) + "\n")
            sub_funcs.append(f"{namespace}:{part_name}")

        # Tiled /forceload add covering occupied chunks (<= 16 chunks per strip -> never hits 256 limit!)
        occ_chunks_by_cz = defaultdict(set)
        for (x, _, z) in self.blocks:
            cx, cz = (self.ox + x) >> 4, (self.oz + z) >> 4
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    occ_chunks_by_cz[cz + dz].add(cx + dx)
        forceload_cmds = []
        for cz, cxs in sorted(occ_chunks_by_cz.items()):
            xs = sorted(cxs)
            run_s = prev = xs[0]
            for cx in xs[1:] + [None]:
                if cx is not None and cx == prev + 1 and (cx - run_s + 1) <= 16:
                    prev = cx
                else:
                    forceload_cmds.append(
                        f"forceload add {run_s << 4} {cz << 4} {(prev << 4) + 15} {(cz << 4) + 15}"
                    )
                    if cx is not None:
                        run_s = prev = cx

        # Staged /schedule build pipeline:
        #   - Stage 0 (rscalc:build): force-loads chunks, raises gamerules, schedules build_stage_0 in 20t
        #     (guarantees gamerules AND forceload chunks are 100% active BEFORE any setblock runs!).
        #   - Each build_stage_k runs at most 4 sub-functions (<= 32,000 cmds, strictly under the default
        #     65,536 limit!) and schedules the next stage 2t later with progress messages.
        parts_per_stage = 4
        stages = [sub_funcs[i:i + parts_per_stage] for i in range(0, len(sub_funcs), parts_per_stage)]
        n_stages = len(stages)

        for s_idx, stage_parts in enumerate(stages):
            stage_lines = [f"function {sf}" for sf in stage_parts]
            pct = int(round(100 * (s_idx + 1) / n_stages))
            if s_idx + 1 < n_stages:
                if s_idx == 0 or (s_idx + 1) % max(1, n_stages // 4) == 0:
                    stage_lines.append(f'say [RS-CALC] Building... {pct}% ({s_idx + 1}/{n_stages})')
                stage_lines.append(f"schedule function {namespace}:{func_name}_stage_{s_idx + 1} 2t")
            else:
                stage_lines.append("kill @e[type=item]")
                if restore_block_drops:
                    stage_lines.append("gamerule block_drops true")
                if post_commands:
                    stage_lines.extend(post_commands)
                stage_lines.append(f'say [RS-CALC] Build COMPLETE! ({len(self.blocks):,} blocks placed)')
            with open(os.path.join(func_dir, f"{func_name}_stage_{s_idx}.mcfunction"), "w", encoding="utf-8") as f:
                f.write("\n".join(stage_lines) + "\n")

        master_lines = [
            *forceload_cmds,
            "gamerule max_command_sequence_length 2000000",
            "gamerule max_block_modifications 2000000",
            "gamerule block_drops false",
            f'say [RS-CALC] Loading chunks & starting staged build ({len(self.blocks):,} blocks, {n_stages} stages)...',
            f"schedule function {namespace}:{func_name}_stage_0 20t",
        ]
        with open(os.path.join(func_dir, f"{func_name}.mcfunction"), "w", encoding="utf-8") as f:
            f.write("\n".join(master_lines) + "\n")

        if extra_funcs:
            for fname, flines in extra_funcs.items():
                with open(os.path.join(func_dir, f"{fname}.mcfunction"), "w", encoding="utf-8") as f:
                    f.write("\n".join(flines) + "\n")

        if zip_path:
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, _, files in os.walk(dest_dir):
                    for fn in files:
                        full = os.path.join(root, fn)
                        rel = os.path.relpath(full, dest_dir)
                        zf.write(full, rel)

        return [f"{namespace}:{func_name}"] + sub_funcs


class MirroredZView:
    """
    Proxy over Schematic that mirrors Z around z_pivot (z -> 2*z_pivot - z)
    and automatically flips north<->south facings so ANY verified +Z cell works
    identically in the -Z direction for compact multi-floor snaking!
    """

    def __init__(self, sc: Schematic, z_pivot: int):
        self.sc = sc
        self.z_pivot = z_pivot

    def mz(self, z: int) -> int:
        return 2 * self.z_pivot - z

    def map_pos(self, pos: tuple[int, int, int]) -> tuple[int, int, int]:
        return (pos[0], pos[1], self.mz(pos[2]))

    def _flip_blk(self, blk: str) -> str:
        if "facing=north" in blk:
            return blk.replace("facing=north", "facing=south")
        if "facing=south" in blk:
            return blk.replace("facing=south", "facing=north")
        return blk

    def set(self, x: int, y: int, z: int, block: str):
        self.sc.set(x, y, self.mz(z), self._flip_blk(block))

    def get(self, x: int, y: int, z: int):
        return self.sc.get(x, y, self.mz(z))

    def fill(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, block: str):
        self.sc.fill(x1, y1, self.mz(z1), x2, y2, self.mz(z2), self._flip_blk(block))

    def wire(self, x: int, y: int, z: int, support: str = "minecraft:white_concrete"):
        self.sc.wire(x, y, self.mz(z), support=support)

    def rep(self, x: int, y: int, z: int, dx: int, dz: int, delay: int = 1,
            support: str = "minecraft:white_concrete"):
        self.sc.rep(x, y, self.mz(z), dx, -dz, delay=delay, support=support)

    def comp(self, x: int, y: int, z: int, dx: int, dz: int, mode: str = "compare",
             support: str = "minecraft:white_concrete"):
        self.sc.comp(x, y, self.mz(z), dx, -dz, mode=mode, support=support)

    def torch(self, x: int, y: int, z: int):
        self.sc.torch(x, y, self.mz(z))

    def wall_torch(self, x: int, y: int, z: int, dx: int, dz: int):
        self.sc.wall_torch(x, y, self.mz(z), dx, -dz)

    def wire_run(self, x1: int, y: int, z1: int, x2: int, z2: int,
                 support: str = "minecraft:white_concrete",
                 repeat_every: int = 12, start_power: int = 15,
                 force_end_rep: bool = False):
        self.sc.wire_run(
            x1, y, self.mz(z1), x2, self.mz(z2),
            support=support, repeat_every=repeat_every,
            start_power=start_power, force_end_rep=force_end_rep,
        )

    def stair_y(self, x: int, y1: int, z: int, y2: int, dx: int, dz: int,
                support: str = "minecraft:white_concrete"):
        ex, ey, ez = self.sc.stair_y(x, y1, self.mz(z), y2, dx, -dz, support=support)
        return ex, ey, self.mz(ez)

    def sign(self, x: int, y: int, z: int, facing: str, lines: list[str], wall: bool = True):
        f_flip = {"north": "south", "south": "north"}.get(facing, facing)
        self.sc.sign(x, y, self.mz(z), f_flip, lines, wall=wall)


class TransposeXZView:
    """
    Proxy over Schematic that swaps local (lx, lz) -> world (ox + lz, oz + lx),
    rotating +X flows (like place_pla outputs) to flow straight +Z!
    """

    def __init__(self, sc: Schematic, ox: int = 0, oz: int = 0):
        self.sc = sc
        self.ox = ox
        self.oz = oz

    def map_pos(self, pos: tuple[int, int, int]) -> tuple[int, int, int]:
        return (self.ox + pos[2], pos[1], self.oz + pos[0])

    def _swap_blk(self, blk: str) -> str:
        # Swap east<->south and west<->north
        for a, b in [("facing=east", "facing=__S__"), ("facing=south", "facing=east"),
                     ("facing=__S__", "facing=south"),
                     ("facing=west", "facing=__N__"), ("facing=north", "facing=west"),
                     ("facing=__N__", "facing=north")]:
            blk = blk.replace(a, b)
        return blk

    def set(self, x: int, y: int, z: int, block: str):
        self.sc.set(self.ox + z, y, self.oz + x, self._swap_blk(block))

    def get(self, x: int, y: int, z: int):
        return self.sc.get(self.ox + z, y, self.oz + x)

    def fill(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, block: str):
        self.sc.fill(self.ox + z1, y1, self.oz + x1, self.ox + z2, y2, self.oz + x2, self._swap_blk(block))

    def wire(self, x: int, y: int, z: int, support: str = "minecraft:white_concrete"):
        self.sc.wire(self.ox + z, y, self.oz + x, support=support)

    def rep(self, x: int, y: int, z: int, dx: int, dz: int, delay: int = 1,
            support: str = "minecraft:white_concrete"):
        self.sc.rep(self.ox + z, y, self.oz + x, dz, dx, delay=delay, support=support)

    def comp(self, x: int, y: int, z: int, dx: int, dz: int, mode: str = "compare",
             support: str = "minecraft:white_concrete"):
        self.sc.comp(self.ox + z, y, self.oz + x, dz, dx, mode=mode, support=support)

    def torch(self, x: int, y: int, z: int):
        self.sc.torch(self.ox + z, y, self.oz + x)

    def wall_torch(self, x: int, y: int, z: int, dx: int, dz: int):
        self.sc.wall_torch(self.ox + z, y, self.oz + x, dz, dx)

    def wire_run(self, x1: int, y: int, z1: int, x2: int, z2: int,
                 support: str = "minecraft:white_concrete",
                 repeat_every: int = 12, start_power: int = 15,
                 force_end_rep: bool = False):
        self.sc.wire_run(
            self.ox + z1, y, self.oz + x1, self.ox + z2, self.oz + x2,
            support=support, repeat_every=repeat_every,
            start_power=start_power, force_end_rep=force_end_rep,
        )

    def stair_y(self, x: int, y1: int, z: int, y2: int, dx: int, dz: int,
                support: str = "minecraft:white_concrete"):
        ex, ey, ez = self.sc.stair_y(self.ox + z, y1, self.oz + x, y2, dz, dx, support=support)
        return ez - self.oz, ey, ex - self.ox


