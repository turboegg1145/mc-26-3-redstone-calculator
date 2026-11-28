#!/usr/bin/env python3
"""
MINECRAFT JAVA EDITION 26.3 — ULTRA-LARGE 4-DIGIT PURE-REDSTONE CALCULATOR v3.0 ([=] TRIGGER EDITION)
=====================================================================================================
100% Pure Solid-State Vanilla Redstone (ZERO pistons, ZERO command blocks in logic/display).

Major v3.0 Performance Upgrades over v1.0 / v2.0:
  1. Dedicated [=] CALC Compute Trigger + 36-Bit Input Lock Barrier (lock_eq_a, lock_eq_b, lock_eq_op):
       - Entering all 8 digits (A3..A0, B3..B0) & operator (+ - x /) updates echo displays LIVE at 20 TPS
         (~1-3 ms/tick) while keeping the ENTIRE 697k-block compute backend frozen at 0 updates!
       - Pressing [=] (emerald button) fires ONE single clean atomic wave instead of 8-9 overlapping
         combinational glitch storms (~2.5-3x faster real-world MUL/DIV)!
       - Pressing [AC] resets all keypads + Op panel AND automatically commits 0000 + 0000 -> 0.
  2. ALU Operand Isolation (4x 1-tick Repeater-Lock Banks):
       - Mul14 (84k) + BinToBCD_27 (58k) stay 100% frozen when op != mul.
       - Div14 (102k) + BinToBCD_14 (28k) stay 100% frozen when op != div.
  3. Fast 15-Bit Bypass (BinToBCD_15 + 32-bit 2:1 Display MUX) + Direct Overground Mul14 -> BinToBCD_27 Bridge.
  4. Full Interior Ambient Light Suppression (Sea Lantern 3D Grid at light level 15).
  5. Built-in 9-Point Full-Chip Electrical DRC (0 collisions, 0 floating dust, 0 crosstalk, 0 dead routes).
"""
import os
import sys
import time
from rs_core import Schematic, MirroredZView
from rs_bcd2bin import place_bcd4_to_bin14_clean
from rs_fast_cells import place_fast_adder
from rs_sub import place_sub14_sign_mag
from rs_mul import place_mul14_csa
from rs_div import place_div14_clean
from rs_console import place_alu_mux27_clean
from rs_display import place_bin_to_bcd
from rs_frontpanel import place_decimal_keypad_clean, place_lz_blanker
from rs_wall import (
    place_4digit_display_bank,
    place_giant_minus_sign,
    place_giant_err_badge,
    place_giant_op_badges,
    read_display_bank_str,
)
from rs_bus import route_path, place_and2_gate, place_and_not_gate
from rs_routing import place_not_inline, via_up
from rs_v2_cells import place_lock_bank, place_mux2_bank, place_op_panel_v2, place_ambient_light_grid


class DRCSchematic(Schematic):
    """Schematic with automated 3D cross-net collision + bus repeater-overwrite detection."""

    def __init__(self, origin=(0, 125, 0)):
        super().__init__(origin=origin)
        self.owner: dict[tuple[int, int, int], str] = {}
        self.cur_tag: str = "init"
        self.allowed: set[tuple[str, str]] = set()
        self.conflicts: list[tuple[tuple[int, int, int], str, str]] = []
        self.rep_overwrites: list[tuple[tuple[int, int, int], str, str]] = []
        self.drc_enabled: bool = True

    def set_tag(self, tag: str):
        self.cur_tag = tag

    def allow(self, other_tag: str):
        self.allowed.add((self.cur_tag, other_tag))
        self.allowed.add((other_tag, self.cur_tag))

    def _record(self, pos: tuple[int, int, int], new_blk: str = ""):
        if not self.drc_enabled:
            return
        prev = self.owner.get(pos)
        old_blk = self.blocks.get(pos)
        if prev is not None and prev != self.cur_tag:
            if (self.cur_tag, prev) not in self.allowed:
                self.conflicts.append((pos, prev, self.cur_tag))
        if (
            old_blk
            and "repeater" in old_blk
            and "repeater" not in new_blk
            and (prev or "").startswith("bus:")
        ):
            self.rep_overwrites.append((pos, prev, self.cur_tag))
        self.owner[pos] = self.cur_tag

    def set(self, x: int, y: int, z: int, block: str):
        self._record((x, y, z), block)
        super().set(x, y, z, block)

    def wire(self, x: int, y: int, z: int, support: str = "minecraft:white_concrete"):
        if (x, y - 1, z) not in self.blocks:
            self._record((x, y - 1, z), support)
        self._record((x, y, z), "minecraft:redstone_wire")
        super().wire(x, y, z, support=support)

    def rep(self, x: int, y: int, z: int, dx: int, dz: int, delay: int = 1,
            support: str = "minecraft:white_concrete"):
        if (x, y - 1, z) not in self.blocks:
            self._record((x, y - 1, z), support)
        self._record((x, y, z), "minecraft:repeater")
        super().rep(x, y, z, dx, dz, delay=delay, support=support)

    def comp(self, x: int, y: int, z: int, dx: int, dz: int, mode: str = "compare",
             support: str = "minecraft:white_concrete"):
        if (x, y - 1, z) not in self.blocks:
            self._record((x, y - 1, z), support)
        self._record((x, y, z), "minecraft:comparator")
        super().comp(x, y, z, dx, dz, mode=mode, support=support)

    def torch(self, x: int, y: int, z: int):
        self._record((x, y, z), "minecraft:redstone_torch")
        super().torch(x, y, z)

    def wall_torch(self, x: int, y: int, z: int, dx: int, dz: int):
        self._record((x, y, z), "minecraft:redstone_wall_torch")
        super().wall_torch(x, y, z, dx, dz)


def build_full_calculator_v3(with_decor: bool = True, with_light_grid: bool = True) -> tuple[DRCSchematic, dict]:
    """Build the complete v3.0 [=] Compute-Trigger 4-Digit Pure-Redstone Calculator."""
    sc = DRCSchematic(origin=(0, 125, 0))

    Z_FACE = 380
    Z_CONSOLE = 404

    # =========================================================================
    # 1. PLACE ALL VERIFIED CORE MODULES + v2.0 PERFORMANCE UNITS
    # =========================================================================
    sc.set_tag("mod:bcd2bin_a")
    bcd2bin_a = place_bcd4_to_bin14_clean(sc, 10, -34, -210)
    sc.set_tag("mod:bcd2bin_b")
    bcd2bin_b = place_bcd4_to_bin14_clean(sc, 114, -34, -210)

    sc.set_tag("mod:add14")
    add14 = place_fast_adder(
        sc, 10, 0, 10, width=14, cin_const=0, invert_b=False,
        blk="minecraft:lime_concrete", carry_blk="minecraft:green_concrete",
    )
    sc.set_tag("mod:sub14")
    sub14 = place_sub14_sign_mag(sc, 82, 0, 10)
    sc.set_tag("mod:mux15")
    # Reuse verified 4:1 MUX block for Add/Sub/Div 15-bit channels (bits 0..14); Mul bypasses MUX15!
    mux15 = place_alu_mux27_clean(sc, 40, 0, 120)

    # Control Logic Island (X: 116..138, Y: 0..4, Z: 125..135)
    sc.set_tag("mod:ctrl")
    g_div_valid = place_and_not_gate(sc, 116, 0, 126, blk="minecraft:yellow_concrete")
    g_err = place_and2_gate(sc, 124, 0, 126, blk="minecraft:red_concrete")
    g_neg = place_and2_gate(sc, 132, 0, 126, blk="minecraft:cyan_concrete")
    sc.wire(116, 1, 129, support="minecraft:yellow_concrete")
    sc.wire(117, 1, 129, support="minecraft:yellow_concrete")
    sc.wire(118, 1, 129, support="minecraft:yellow_concrete")
    sc.wire(119, 1, 129, support="minecraft:yellow_concrete")
    rem_force_blank_out = place_not_inline(sc, 119, 1, 130, 0, 1, blk="minecraft:magenta_concrete")

    # West Wing: 5-Floor 14x14 CSA Multiplier + Operand Isolation Lock Banks!
    sc.set_tag("mod:mul14")
    mul14 = place_mul14_csa(sc, -108, 0, 10)
    sc.set_tag("mod:lock_mul_a")
    lock_mul_a = place_lock_bank(sc, -105, 8, 2, width=14, pitch=4, blk="minecraft:orange_concrete")
    sc.set_tag("mod:lock_mul_b")
    lock_mul_b = place_lock_bank(sc, -168, -61, 0, width=14, pitch=4, blk="minecraft:yellow_concrete")

    # East Wing: 5-Floor 14/14 Restoring Divider + Operand Isolation Lock Banks!
    sc.set_tag("mod:div14")
    div14 = place_div14_clean(sc, 208, 0, 10)
    sc.set_tag("mod:lock_div_a")
    lock_div_a = place_lock_bank(sc, 148, -53, 2, width=14, pitch=4, blk="minecraft:pink_concrete")
    sc.set_tag("mod:lock_div_b")
    lock_div_b = place_lock_bank(sc, 211, 8, 2, width=14, pitch=4, blk="minecraft:red_concrete")

    # Upper Floor Double-Dabble Towers:
    #   - b2d_27 (X:4..70, Y:28..94): Dedicated to Mul14 (locked & silent whenever op != mul!)
    #   - b2d_14 (X:88..122, Y:28..60): Dedicated to Div14 remainder (silent whenever op != div!)
    #   - b2d_15 (X:134..174, Y:28..58): FAST 15-bit bypass for Add/Sub/Div (~2x faster than b2d_27!)
    sc.set_tag("mod:b2d_27")
    b2d_27 = place_bin_to_bcd(sc, 6, 28, 10, n_bits=27, n_digits=8, stages_per_floor=4)
    sc.set_tag("mod:b2d_14")
    b2d_14 = place_bin_to_bcd(sc, 90, 28, 10, n_bits=14, n_digits=4, stages_per_floor=4)
    sc.set_tag("mod:b2d_15")
    b2d_15 = place_bin_to_bcd(sc, 136, 28, 10, n_bits=15, n_digits=5, stages_per_floor=4)

    # Skybridge 32-bit 2:1 BCD Display MUX (selects op_mul ? b2d_27 : b2d_15 right before lz_hero!)
    sc.set_tag("mod:disp_mux")
    disp_mux = place_mux2_bank(sc, 6, 99, 84, width=32, pitch=2,
                               blk_a="minecraft:lime_concrete", blk_b="minecraft:orange_concrete")

    # Monumental Giant Display Wall (Z_FACE = 380)
    sc.set_tag("mod:bank_rem")
    bank_rem = place_4digit_display_bank(sc, 56, 58, Z_FACE, with_blank=True, z_pla_shift=0,
                                         border_blk="minecraft:purple_concrete")
    sc.set_tag("mod:bank_r_lo")
    bank_r_lo = place_4digit_display_bank(sc, 76, 76, Z_FACE, with_blank=True, z_pla_shift=64,
                                          border_blk="minecraft:gold_block")
    sc.set_tag("mod:bank_r_hi")
    bank_r_hi = place_4digit_display_bank(sc, 36, 76, Z_FACE, with_blank=True, z_pla_shift=136,
                                          border_blk="minecraft:gold_block")
    sc.set_tag("mod:giant_minus")
    giant_minus = place_giant_minus_sign(sc, 24, 76, Z_FACE)
    sc.set_tag("mod:giant_err")
    giant_err = place_giant_err_badge(sc, 118, 76, Z_FACE)
    sc.set_tag("mod:bank_a")
    bank_a = place_4digit_display_bank(sc, 18, 116, Z_FACE, with_blank=False, z_pla_shift=0,
                                       border_blk="minecraft:blue_concrete")
    sc.set_tag("mod:op_badges")
    op_badges = place_giant_op_badges(sc, 66, 116, Z_FACE)
    sc.set_tag("mod:bank_b")
    bank_b = place_4digit_display_bank(sc, 94, 116, Z_FACE, with_blank=False, z_pla_shift=0,
                                       border_blk="minecraft:cyan_concrete")

    # Interactive Front Console Deck (Z_CONSOLE = 404, identical ergonomic interface!)
    mview = MirroredZView(sc, z_pivot=Z_CONSOLE // 2)
    a_keypads, b_keypads = [], []

    def _map_kp(raw):
        return {
            "out_bcd": [mview.map_pos(p) for p in raw["out_bcd"]],
            "in_ac": mview.map_pos(raw["in_ac"]),
            "btn_triggers": {k: mview.map_pos(v) for k, v in raw["btn_triggers"].items()},
        }

    for idx, lbl in enumerate(["A3 (1000s)", "A2 (100s)", "A1 (10s)", "A0 (1s)"]):
        sc.set_tag(f"mod:kp_a{3-idx}")
        if idx > 0:
            sc.allow(f"mod:kp_a{4-idx}")
        a_keypads.append(_map_kp(place_decimal_keypad_clean(
            mview, 4 + 16 * idx, 21, 0, label=lbl, panel_blk="minecraft:blue_concrete"
        )))

    sc.set_tag("mod:op_panel")
    raw_op = place_op_panel_v2(mview, 68, 21, 0, panel_blk="minecraft:gray_concrete")
    op_panel = {
        "out_ops": {k: mview.map_pos(v) for k, v in raw_op["out_ops"].items()},
        "out_ac": mview.map_pos(raw_op["out_ac"]),
        "out_calc": mview.map_pos(raw_op["out_calc"]),
        "btn_triggers": {k: mview.map_pos(v) for k, v in raw_op["btn_triggers"].items()},
    }

    for idx, lbl in enumerate(["B3 (1000s)", "B2 (100s)", "B1 (10s)", "B0 (1s)"]):
        sc.set_tag(f"mod:kp_b{3-idx}")
        if idx > 0:
            sc.allow(f"mod:kp_b{4-idx}")
        b_keypads.append(_map_kp(place_decimal_keypad_clean(
            mview, 84 + 16 * idx, 21, 0, label=lbl, panel_blk="minecraft:cyan_concrete"
        )))

    # =========================================================================
    # 1B. v3.0 [=] COMPUTE TRIGGER: 36-Bit Input Lock Barrier (Z = 301 -> 299)
    #     Placed AFTER echo displays (Y>=8) and BEFORE BCD2Bin / ALU backend!
    # =========================================================================
    mview_eq = MirroredZView(sc, z_pivot=300)
    def _map_lock(raw):
        return {
            "in_bits": [mview_eq.map_pos(p) for p in raw["in_bits"]],
            "out_bits": [mview_eq.map_pos(p) for p in raw["out_bits"]],
            "in_unlock": mview_eq.map_pos(raw["in_unlock"]),
        }

    sc.set_tag("mod:lock_eq_a")
    lock_eq_a = _map_lock(place_lock_bank(
        mview_eq, 5, -99, 299, width=16, pitch=4,
        blk="minecraft:blue_concrete", lock_blk="minecraft:emerald_block",
    ))
    sc.set_tag("mod:lock_eq_b")
    lock_eq_b = _map_lock(place_lock_bank(
        mview_eq, 85, -99, 299, width=16, pitch=4,
        blk="minecraft:cyan_concrete", lock_blk="minecraft:emerald_block",
    ))
    sc.set_tag("mod:lock_eq_op")
    lock_eq_op = _map_lock(place_lock_bank(
        mview_eq, 69, -43, 299, width=4, pitch=4,
        blk="minecraft:gray_concrete", lock_blk="minecraft:emerald_block",
    ))

    # =========================================================================
    # 2. BUS 0: All-Clear (AC) Chain + [=] CALC Unlock Distribution
    # =========================================================================
    sc.set_tag("bus:ac")
    sc.allow("mod:op_panel")
    for ktag in ["mod:kp_a3", "mod:kp_a2", "mod:kp_a1", "mod:kp_a0",
                 "mod:kp_b3", "mod:kp_b2", "mod:kp_b1", "mod:kp_b0"]:
        sc.allow(ktag)
    ac_sx, ac_sy, ac_sz = op_panel["out_ac"]
    ac_tx, ac_ty, ac_tz = a_keypads[0]["in_ac"]
    route_path(sc, [
        (ac_sx, ac_sy, ac_sz),
        (ac_sx, ac_sy, ac_sz - 2),
        (ac_sx, ac_sy - 4, ac_sz - 2),
        (ac_tx - 2, ac_sy - 4, ac_sz - 2),
        (ac_tx - 2, ac_sy - 4, ac_tz),
        (ac_tx - 2, ac_ty, ac_tz),
        (ac_tx + 1, ac_ty, ac_tz),
    ], support="minecraft:red_concrete", start_power=14)
    sc.wire_run(67, ac_ty, ac_tz, 83, ac_tz, support="minecraft:red_concrete", repeat_every=10, start_power=6)
    for kp_list in (a_keypads, b_keypads):
        for idx in range(1, 4):
            kx, ky, kz = kp_list[idx]["in_ac"]
            sc.rep(kx, ky, kz, 1, 0, support="minecraft:red_concrete")

    # [=] CALC (and 40-rt delayed AC auto-commit) -> lock_eq_op, lock_eq_b, lock_eq_a
    # Stay on Y=15 (3 blocks below op_panel Y>=18!) and drop at Z=372 (south of op_panel latches!)
    sc.set_tag("bus:eq_unlock")
    sc.allow("mod:op_panel")
    cx, cy, cz = op_panel["out_calc"]          # (79, 15, 378)
    route_path(sc, [
        (cx, cy, cz), (cx, cy, 372), (cx, -37, 372),
        (cx, -37, 309), (cx, -36, 308), (cx, -36, 307),
    ], support="minecraft:emerald_block", start_power=14, down_axis="z")

    sc.set_tag("bus:eq_unlock_op")
    sc.allow("bus:eq_unlock")
    sc.allow("mod:lock_eq_op")
    opux, opuy, opuz = lock_eq_op["in_unlock"]  # (67, -40, 301) -> approach from WEST (65) heading +X!
    route_path(sc, [
        (cx, -36, 307), (opux - 2, -36, 307), (opux - 2, opuy, 307),
        (opux - 2, opuy, opuz), (opux, opuy, opuz),
    ], support="minecraft:emerald_block", start_power=12, start_rep=True, down_axis="z", force_end_rep=True)

    sc.set_tag("bus:eq_unlock_b")
    sc.allow("bus:eq_unlock")
    sc.allow("bus:eq_unlock_op")
    sc.allow("mod:lock_eq_b")
    bux, buy, buz = lock_eq_b["in_unlock"]      # (83, -96, 301) -> approach from WEST (81) heading +X!
    route_path(sc, [
        (cx, -36, 307), (bux, -36, 307), (bux, -92, 307),
        (bux, -92, 305), (bux - 2, -92, 305), (bux - 2, buy, 305),
        (bux - 2, buy, buz), (bux, buy, buz),
    ], support="minecraft:emerald_block", start_power=12, start_rep=True, down_axis="z", force_end_rep=True)

    sc.set_tag("bus:eq_unlock_a")
    sc.allow("bus:eq_unlock_b")
    sc.allow("mod:lock_eq_a")
    aux, auy, auz = lock_eq_a["in_unlock"]      # (3, -96, 301) -> approach from WEST (1) heading +X!
    route_path(sc, [
        (bux, -92, 307), (aux - 2, -92, 307), (aux - 2, -92, 305),
        (aux - 2, auy, 305), (aux - 2, auy, auz), (aux, auy, auz),
    ], support="minecraft:emerald_block", start_power=12, start_rep=True, down_axis="z", force_end_rep=True)

    # =========================================================================
    # 3. BUS 1: Console A/B -> Echo Displays + Op -> Op Badges (LIVE 20 TPS!)
    # =========================================================================
    def _wire_echo_bank(kp_list, bank, name_prefix, color, is_west: bool):
        z_in = bank["in_bcd"][0][0][2]
        for idx in range(4):
            y_x = 24 + 4 * idx
            for b in range(4):
                sc.set_tag(f"bus:echo_{name_prefix}_{idx}_{b}")
                sx, sy, sz = kp_list[idx]["out_bcd"][b]
                dx, dy, dz = bank["in_bcd"][idx][b]
                if is_west:
                    x_shaft = -8 + 2 * b
                    z_top = (z_in - 4) - 2 * b
                    z_x = (z_in - 46) + 8 * (3 - idx) + 2 * b
                else:
                    x_shaft = 152 + 2 * b
                    z_top = (z_in - 10) + 2 * b
                    z_x = (z_in - 46) + 8 * (3 - idx) + 2 * (3 - b)
                pts = [
                    (sx, sy, sz), (sx, 20, sz - 2), (sx, 20, z_x),
                    (sx, y_x, z_x), (x_shaft, y_x, z_x), (x_shaft, dy, z_x),
                    (x_shaft, dy, z_top), (dx, dy, z_top), (dx, dy, dz),
                ]
                route_path(sc, pts, support=color, start_power=14)

    _wire_echo_bank(a_keypads, bank_a, "a", "minecraft:light_blue_concrete", is_west=True)
    _wire_echo_bank(b_keypads, bank_b, "b", "minecraft:cyan_concrete", is_west=False)

    op_keys = ["add", "sub", "mul", "div"]
    op_colors = ["minecraft:lime_concrete", "minecraft:cyan_concrete",
                 "minecraft:orange_concrete", "minecraft:red_concrete"]
    for idx, key in enumerate(op_keys):
        sc.set_tag(f"bus:op_badge_{key}")
        sx, sy, sz = op_panel["out_ops"][key]
        dx, dy, dz = op_badges["in_ops"][key]
        x_shaft = 160 + 2 * idx
        z_low = (sz - 8) - 2 * idx
        z_top = (dz - 16) + 4 * idx
        pts = [
            (sx, sy, sz), (sx, 20, sz - 2), (sx, 20, z_low),
            (sx, 8, z_low), (x_shaft, 8, z_low), (x_shaft, 128, z_low),
            (x_shaft, 128, z_top), (dx, 128, z_top), (dx, 120, z_top), (dx, 120, dz),
        ]
        route_path(sc, pts, support=op_colors[idx], start_power=14, down_axis="z")

    # =========================================================================
    # 4. BUS 2: Underground Console Highway SPLIT ACROSS [=] Lock Barrier!
    # =========================================================================
    def _wire_bcd2bin(kp_list, bcd2bin_mod, lock_eq, lock_tag, name_prefix, color):
        digit_keys = ["in_d3", "in_d2", "in_d1", "in_d0"]
        for idx, dkey in enumerate(digit_keys):
            for b in range(4):
                bit_k = 4 * idx + b
                sx, sy, sz = kp_list[idx]["out_bcd"][b]
                tx, ty, tz = bcd2bin_mod[dkey][b]
                lix, liy, liz = lock_eq["in_bits"][bit_k]
                lox, loy, loz = lock_eq["out_bits"][bit_k]
                x_odd = sx + 1
                assert x_odd == lix and x_odd == lox, f"Lock alignment mismatch {x_odd} vs {lix}"
                if idx == 0:
                    z_x, x_rise, y_rise = tz, tx - 2, ty
                elif idx == 1:
                    z_x, x_rise, y_rise = tz + 2, tx - 4, ty
                elif idx == 2:
                    z_x, x_rise, y_rise = tz + 4, tx - 6, ty
                else:
                    z_x, x_rise, y_rise = tz, tx - 5, -10

                # Pre-lock: keypad -> drop to Y=-98 -> lock_eq.in_bits (Z=301)
                sc.set_tag(f"bus:b2b_pre_{name_prefix}_{idx}_{b}")
                sc.allow(f"bus:echo_{name_prefix}_{idx}_{b}")
                sc.allow(lock_tag)
                route_path(sc, [
                    (sx, sy, sz), (x_odd, sy, sz), (x_odd, sy, sz - 2),
                    (x_odd, -98, sz - 2), (lix, liy, liz),
                ], support=color, start_power=14, down_axis="z")

                # Post-lock: lock_eq.out_bits (Z=299) -> BCD2Bin!
                sc.set_tag(f"bus:b2b_{name_prefix}_{idx}_{b}")
                sc.allow(lock_tag)
                pts = [
                    (lox, loy, loz), (x_odd, -98, z_x), (x_odd, -102, z_x),
                    (x_rise, -102, z_x), (x_rise, y_rise, z_x),
                ]
                if idx == 0:
                    pts.append((tx, ty, tz))
                elif idx in (1, 2):
                    pts.extend([(x_rise, y_rise, tz), (tx, ty, tz)])
                else:
                    pts.extend([(tx - 3, -10, tz), (tx - 2, -11, tz), (tx, ty, tz)])
                route_path(sc, pts, support=color, start_power=14, down_axis="z", force_end_rep=True)

    _wire_bcd2bin(a_keypads, bcd2bin_a, lock_eq_a, "mod:lock_eq_a", "a", "minecraft:blue_concrete")
    _wire_bcd2bin(b_keypads, bcd2bin_b, lock_eq_b, "mod:lock_eq_b", "b", "minecraft:cyan_concrete")

    # Operator core drops SPLIT ACROSS lock_eq_op (Z=301 -> 299)
    op_drop_x = {}
    for idx, key in enumerate(op_keys):
        sx, sy, sz = op_panel["out_ops"][key]
        x_odd = sx + 1
        op_drop_x[key] = x_odd
        lix, liy, liz = lock_eq_op["in_bits"][idx]
        lox, loy, loz = lock_eq_op["out_bits"][idx]
        assert x_odd == lix and x_odd == lox
        z_x = 122 + 2 * idx

        sc.set_tag(f"bus:op_core_pre_{key}")
        sc.allow(f"bus:op_badge_{key}")
        sc.allow("mod:lock_eq_op")
        route_path(sc, [
            (sx, sy, sz), (x_odd, sy, sz), (x_odd, sy, sz - 2),
            (x_odd, -42, sz - 2), (lix, liy, liz),
        ], support=op_colors[idx], start_power=14, down_axis="z")

        sc.set_tag(f"bus:op_core_{key}")
        sc.allow("mod:lock_eq_op")
        route_path(sc, [
            (lox, loy, loz), (x_odd, -42, z_x), (x_odd, -46, z_x),
        ], support=op_colors[idx], start_power=14, down_axis="z")

    # op_add & op_sub -> mux15.sel['add'/'sub']
    for idx, key in enumerate(["add", "sub"]):
        sc.set_tag(f"bus:op_mux_{key}")
        sc.allow(f"bus:op_core_{key}")
        z_x = 122 + 2 * idx
        tx, ty, tz = mux15["sel"][key]
        x_rise = 32 - 2 * idx
        if abs(tz - z_x) == 1:
            pts = [
                (op_drop_x[key], -46, z_x), (x_rise, -46, z_x), (x_rise, ty - 1, z_x),
                (x_rise + 2, ty - 1, z_x), (x_rise + 2, ty - 1, tz), (x_rise + 3, ty, tz), (tx, ty, tz),
            ]
        else:
            pts = [
                (op_drop_x[key], -46, z_x), (x_rise, -46, z_x), (x_rise, ty - 1, z_x),
                (x_rise, ty - 1, tz), (x_rise + 2, ty - 1, tz), (x_rise + 3, ty, tz), (tx, ty, tz),
            ]
        route_path(sc, pts, support=op_colors[idx], start_power=14)

    # op_mul -> (1) disp_mux.in_sel (0, 102, 89), (2) lock_mul_a.in_unlock (-107, 11, 2), (3) lock_mul_b.in_unlock (-170, -58, 0)!
    # Run op_mul WEST along Y=-46, Z=126 to X=-12 (clear of ALU towers at X=40..92 and echo_a at X=-8..-2!)
    sc.set_tag("bus:op_mul_trunk")
    sc.allow("bus:op_core_mul")
    route_path(sc, [
        (op_drop_x["mul"], -46, 126), (-12, -46, 126),
    ], support="minecraft:orange_concrete", start_power=14)

    # Branch 1: (-12, -46, 126) -> disp_mux.in_sel (0, 102, 89)
    # Rise at (-12, -46 -> 102, 126) -> wait: check Mul->B2D_27 canyon (X=-42..-26)! X=-12 is EAST of -26 and WEST of 0!
    sc.set_tag("bus:op_mul_disp")
    sc.allow("bus:op_mul_trunk")
    sc.allow("mod:disp_mux")
    smx, smy, smz = disp_mux["in_sel"]         # (0, 102, 89)
    route_path(sc, [
        (-12, -46, 126), (-12, -46, 124), (-12, 102, 124),
        (-12, 102, smz), (smx, smy, smz),
    ], support="minecraft:orange_concrete", start_power=12, force_end_rep=True)

    # Branch 2: (-12, -46, 126) -> lock_mul_b.in_unlock (-170, -58, 0) & lock_mul_a.in_unlock (-107, 11, 2)
    sc.set_tag("bus:op_mul_lock")
    sc.allow("bus:op_mul_trunk")
    sc.allow("bus:op_mul_disp")
    sc.allow("mod:lock_mul_b")
    lmx, lmy, lmz = lock_mul_b["in_unlock"]    # (-170, -58, 0)
    route_path(sc, [
        (-12, -46, 126), (-172, -46, 126), (-172, -42, 126), (-172, -42, 0),
        (-172, -58, 0), (lmx, lmy, lmz),
    ], support="minecraft:orange_concrete", start_power=12, start_rep=True, down_axis="z", force_end_rep=True)

    # Tap into lock_mul_a.in_unlock (-107, 11, 2): branch at (-172, -42, 4) -> (-174, -42, 4) -> (-174, -42, 2) -> rise to Y=10!
    sc.set_tag("bus:op_mul_lock_a")
    sc.allow("bus:op_mul_lock")
    sc.allow("mod:lock_mul_a")
    lax, lay, laz = lock_mul_a["in_unlock"]    # (-107, 11, 2)
    route_path(sc, [
        (-172, -42, 4), (-174, -42, 4), (-174, -42, 2),
        (-174, 10, 2), (-110, 10, 2), (-109, 11, 2), (lax, lay, laz),
    ], support="minecraft:orange_concrete", start_power=12, start_rep=True, force_end_rep=True)

    # op_sub -> g_neg.in_a (132, 1, 125)
    sc.set_tag("bus:op_ctrl_sub")
    sc.allow("bus:op_core_sub")
    sc.allow("bus:op_mux_sub")
    route_path(sc, [
        (op_drop_x["sub"], -46, 124), (130, -46, 124), (130, -46, 122),
        (130, 2, 122), (130, 2, 124), (131, 1, 124), (132, 1, 124), (132, 1, 125),
    ], support="minecraft:cyan_concrete", start_power=14)

    # op_div -> g_div_valid.in_a (116, 1, 125) & g_err.in_a (124, 1, 125) & lock_div_a & lock_div_b!
    sc.set_tag("bus:op_ctrl_div")
    sc.allow("bus:op_core_div")
    route_path(sc, [
        (op_drop_x["div"], -46, 128), (138, -46, 128), (138, -42, 128),
        (138, -42, 120), (138, -46, 120), (116, -46, 120),
        (116, 2, 120), (116, 2, 123), (116, 1, 124), (116, 1, 125),
    ], support="minecraft:red_concrete", start_power=14, down_axis="z")
    sc.set_tag("bus:op_ctrl_div2")
    sc.allow("bus:op_ctrl_div")
    route_path(sc, [
        (128, -46, 120), (128, -46, 122), (122, -46, 122),
        (122, 2, 122), (124, 2, 122), (124, 2, 123), (124, 1, 124), (124, 1, 125),
    ], support="minecraft:red_concrete", start_power=10, start_rep=True)

    # op_div -> lock_div_a.in_unlock (146, -50, 2) & lock_div_b.in_unlock (209, 11, 2)!
    # Tap on Y=-42 at (138, -42, 126) (cleanly AFTER op_ctrl_div's via_up at (138,-42,128)!)
    sc.set_tag("bus:op_div_lock")
    sc.allow("bus:op_ctrl_div")
    sc.allow("mod:lock_div_a")
    dax, day, daz = lock_div_a["in_unlock"]    # (146, -50, 2)
    route_path(sc, [
        (138, -42, 126), (144, -42, 126), (144, -42, 2),
        (144, -50, 2), (dax, day, daz),
    ], support="minecraft:red_concrete", start_power=12, start_rep=True, down_axis="z", force_end_rep=True)

    sc.set_tag("bus:op_div_lock_b")
    sc.allow("bus:op_div_lock")
    sc.allow("mod:lock_div_b")
    dbx, dby, dbz = lock_div_b["in_unlock"]    # (209, 11, 2)
    route_path(sc, [
        (144, -42, 8), (142, -42, 8), (142, 10, 8),
        (142, 10, 2), (206, 10, 2), (207, 11, 2), (dbx, dby, dbz),
    ], support="minecraft:red_concrete", start_power=12, force_end_rep=True)

    # =========================================================================
    # 5. BUS 3 & BUS 4: A_bin & B_bin -> Add14, Sub14, AND Lock-Gated Mul14/Div14!
    # =========================================================================
    for j in range(14):
        z_bar_a = -2 - 4 * j                   # -2, -6, ..., -54
        z_bar_b = -4 - 4 * j                   # -4, -8, ..., -56

        # --- A_bin[j] ---
        sc.set_tag(f"bus:abin_trunk_{j}")
        ax, ay, az = bcd2bin_a["out_bits"][j]  # (10+4*j, -36, -62)
        x_mul_a = lock_mul_a["in_bits"][j][0]  # -105 + 4*j
        x_div_a_lock = lock_div_a["in_bits"][j][0]  # 148 + 4*j
        route_path(sc, [
            (ax, ay, az), (ax, ay, -60), (ax, -68, -60),
            (ax, -68, z_bar_a), (ax + 2, -68, z_bar_a),
            (ax + 2, -56, z_bar_a), (x_mul_a + 2, -56, z_bar_a),
        ], support="minecraft:orange_concrete", start_power=14, down_axis="z")
        sc.set_tag(f"bus:abin_east_{j}")
        sc.allow(f"bus:abin_trunk_{j}")
        sc.rep(ax + 3, -56, z_bar_a, 1, 0, support="minecraft:orange_concrete")
        route_path(sc, [
            (ax + 4, -56, z_bar_a), (x_div_a_lock - 2, -56, z_bar_a),
        ], support="minecraft:orange_concrete", start_power=15)

        # Tap 1: Add14.in_a[j] = (10+4*j, 4, 9)
        sc.set_tag(f"bus:abin_add_{j}")
        sc.allow(f"bus:abin_trunk_{j}")
        sc.allow(f"bus:abin_east_{j}")
        tx, ty, tz = add14["in_a"][j]
        via_up(sc, tx, -56, z_bar_a, steps_of_4=(ty + 56) // 4,
               in_dir=(-1, 0), out_dir=(0, 1), blk="minecraft:lime_concrete")
        route_path(sc, [
            (tx, ty, z_bar_a + 2), (tx, ty, tz),
        ], support="minecraft:lime_concrete", start_power=15, force_end_rep=True)

        # Tap 2: Sub14.in_a[j] = (82+4*j, 4, 5)
        sc.set_tag(f"bus:abin_sub_{j}")
        sc.allow(f"bus:abin_east_{j}")
        tx, ty, tz = sub14["in_a"][j]
        route_path(sc, [
            (tx - 2, -56, z_bar_a), (tx, -56, z_bar_a), (tx, ty, z_bar_a), (tx, ty, tz),
        ], support="minecraft:cyan_concrete", start_power=12, force_end_rep=True)

        # Tap 3: A_bin[j] -> lock_mul_a -> Mul14.in_a[j]!
        sc.set_tag(f"bus:abin_mul_in_{j}")
        sc.allow(f"bus:abin_trunk_{j}")
        sc.allow("mod:lock_mul_a")
        lx, ly, lz = lock_mul_a["in_bits"][j]  # (-105+4*j, 9, 2)
        route_path(sc, [
            (lx + 2, -56, z_bar_a), (lx, -56, z_bar_a), (lx, 8, z_bar_a),
            (lx, 8, 0), (lx, 9, 1), (lx, ly, lz),
        ], support="minecraft:orange_concrete", start_power=12)
        sc.set_tag(f"bus:abin_mul_out_{j}")
        sc.allow("mod:lock_mul_a")
        ox, oy, oz = lock_mul_a["out_bits"][j]  # (-105+4*j, 9, 4)
        mx, my, mz = mul14["in_a"][j]           # (-105+4*j, 9, 9)
        route_path(sc, [
            (ox, oy, oz), (mx, my, mz),
        ], support="minecraft:orange_concrete", start_power=14, force_end_rep=True)

        # Tap 4: A_bin[j] -> lock_div_a (148+4*j, -52, 2..4) -> x_div_a_lane (178+2*j, > b2d_15<=174!) -> Div14.in_a[j]!
        sc.set_tag(f"bus:abin_div_in_{j}")
        sc.allow(f"bus:abin_east_{j}")
        sc.allow("mod:lock_div_a")
        dlx, dly, dlz = lock_div_a["in_bits"][j]  # (148+4*j, -52, 2)
        route_path(sc, [
            (dlx - 2, -56, z_bar_a), (dlx, -56, z_bar_a), (dlx, dly, z_bar_a), (dlx, dly, dlz),
        ], support="minecraft:pink_concrete", start_power=12)
        sc.set_tag(f"bus:abin_div_out_{j}")
        sc.allow("mod:lock_div_a")
        ox, oy, oz = lock_div_a["out_bits"][j]    # (148+4*j, -52, 4)
        tx, ty, tz = div14["in_a"][j]             # (206, 4..68, z_a)
        x_div_a_lane = 178 + 2 * j                # 178 .. 204 (strictly EAST of b2d_15 <= 174!)
        z_fan = 6 + 2 * j                         # 6 .. 32
        route_path(sc, [
            (ox, oy, oz), (ox, oy, z_fan), (ox, -48, z_fan),
            (x_div_a_lane, -48, z_fan), (x_div_a_lane, -44, z_fan),
            (x_div_a_lane, -44, tz), (x_div_a_lane, ty, tz), (tx, ty, tz),
        ], support="minecraft:pink_concrete", start_power=14, force_end_rep=True)

        # --- B_bin[j] ---
        sc.set_tag(f"bus:bbin_trunk_{j}")
        bx, by, bz = bcd2bin_b["out_bits"][j]     # (114+4*j, -36, -62)
        mul_b_slot = 13 - j                       # j=0 (Y=6, lowest!) eastmost (-116) -> j=13 (Y=70) westmost (-168)!
        x_mul_b_lock = lock_mul_b["in_bits"][mul_b_slot][0]
        x_div_b = lock_div_b["in_bits"][j][0]       # 211 + 4*j
        route_path(sc, [
            (bx, by, bz), (bx, by, -60), (bx, -60, -60),
            (bx, -60, z_bar_b), (bx, -64, z_bar_b), (x_mul_b_lock + 2, -64, z_bar_b),
        ], support="minecraft:yellow_concrete", start_power=14, down_axis="z")
        sc.set_tag(f"bus:bbin_east_{j}")
        sc.allow(f"bus:bbin_trunk_{j}")
        route_path(sc, [
            (bx, -64, z_bar_b), (x_div_b - 2, -64, z_bar_b),
        ], support="minecraft:yellow_concrete", start_power=14)

        # Tap 1: Add14.in_b[j] = (12+4*j, 4, 9)
        sc.set_tag(f"bus:bbin_add_{j}")
        sc.allow(f"bus:bbin_trunk_{j}")
        tx, ty, tz = add14["in_b"][j]
        route_path(sc, [
            (tx + 2, -64, z_bar_b), (tx, -64, z_bar_b), (tx, ty, z_bar_b), (tx, ty, tz),
        ], support="minecraft:lime_concrete", start_power=12, force_end_rep=True)

        # Tap 2: Sub14.in_b[j] = (84+4*j, 4, 5)
        sc.set_tag(f"bus:bbin_sub_{j}")
        sc.allow(f"bus:bbin_trunk_{j}")
        tx, ty, tz = sub14["in_b"][j]
        route_path(sc, [
            (tx + 2, -64, z_bar_b), (tx, -64, z_bar_b), (tx, ty, z_bar_b), (tx, ty, tz),
        ], support="minecraft:cyan_concrete", start_power=12, force_end_rep=True)

        # Tap 3: B_bin[j] -> lock_mul_b[13-j] -> Mul14.in_b[j]!
        sc.set_tag(f"bus:bbin_mul_in_{j}")
        sc.allow(f"bus:bbin_trunk_{j}")
        sc.allow("mod:lock_mul_b")
        lx, ly, lz = lock_mul_b["in_bits"][mul_b_slot]
        route_path(sc, [
            (lx + 2, -64, z_bar_b), (lx, -64, z_bar_b), (lx, ly, z_bar_b), (lx, ly, lz),
        ], support="minecraft:yellow_concrete", start_power=12)
        sc.set_tag(f"bus:bbin_mul_out_{j}")
        sc.allow("mod:lock_mul_b")
        ox, oy, oz = lock_mul_b["out_bits"][mul_b_slot]
        tx, ty, tz = mul14["in_b"][j]             # (-110, 6..70, z_b)
        route_path(sc, [
            (ox, oy, oz), (ox, oy, tz), (ox, ty - 2, tz),
            (tx - 3, ty - 2, tz), (tx - 1, ty, tz), (tx, ty, tz),
        ], support="minecraft:yellow_concrete", start_power=14, force_end_rep=True)

        # Tap 4: B_bin[j] -> lock_div_b (211+4*j, 9, 2..4) -> Div14.in_b[j]!
        sc.set_tag(f"bus:bbin_div_in_{j}")
        sc.allow(f"bus:bbin_east_{j}")
        sc.allow("mod:lock_div_b")
        lx, ly, lz = lock_div_b["in_bits"][j]     # (211+4*j, 9, 2)
        route_path(sc, [
            (lx - 2, -64, z_bar_b), (lx, -64, z_bar_b), (lx, 8, z_bar_b),
            (lx, 8, 0), (lx, 9, 1), (lx, ly, lz),
        ], support="minecraft:red_concrete", start_power=12)
        sc.set_tag(f"bus:bbin_div_out_{j}")
        sc.allow("mod:lock_div_b")
        ox, oy, oz = lock_div_b["out_bits"][j]    # (211+4*j, 9, 4)
        tx, ty, tz = div14["in_b"][j]             # (211+4*j, 9, 9)
        route_path(sc, [
            (ox, oy, oz), (tx, ty, tz),
        ], support="minecraft:red_concrete", start_power=14, force_end_rep=True)

    # =========================================================================
    # 6. BUS 5: Add14, Sub14, Div14_Q -> MUX15 (15-bit! Mul14 bypasses MUX15!)
    #    Shallower vault (no Mul14 underground!):
    #      - Sub14: Y_zsrc=-67, Y_x=-71, Y_zdst=-75 (rises at Z=114)
    #      - Div14: Y_zsrc=-79, Y_x=-83, Y_zdst=-87 (rises at Z=110)
    #      - Add14: Y_zsrc=-91, Y_x=-95, Y_zdst=-31 (rises at Z=116)
    # =========================================================================
    add_srcs = list(add14["out_sum"]) + [add14["out_cout"]]
    for k, (sx, sy, sz) in enumerate(add_srcs):
        sc.set_tag(f"bus:alu_add_{k}")
        tx, ty, tz = mux15["in_add"][k]
        z_x = 268 - 2 * k
        sx_eff = 68 if k == 14 else sx
        pts = [(sx, sy, sz)]
        if k == 14:
            pts.append((68, 1, 24))
        pts.extend([
            (sx_eff, 1, 40), (sx_eff, -91, 40), (sx_eff, -91, z_x), (sx_eff, -95, z_x),
        ])
        if sx_eff != tx:
            pts.extend([(tx, -95, z_x), (tx, -31, z_x)])
        else:
            pts.extend([(71, -95, z_x), (71, -31, z_x), (tx, -31, z_x)])
        pts.extend([(tx, -31, 116), (tx, ty, 116), (tx, ty, tz)])
        route_path(sc, pts, support="minecraft:lime_concrete", start_power=14, down_axis="z")

    for k in range(14):
        sc.set_tag(f"bus:alu_sub_{k}")
        sx, sy, sz = sub14["out_mag"][k]
        tx, ty, tz = mux15["in_sub"][k]
        z_x = 180 + 2 * k
        if k < 3:
            x_bypass = 96 + 4 * k
            z_jog = 102 + 2 * k
            pts = [
                (sx, sy, sz), (sx, -3, sz + 1), (sx, -3, z_jog),
                (sx, -63, z_jog), (x_bypass, -63, z_jog), (x_bypass, -67, z_jog),
                (x_bypass, -67, z_x), (x_bypass, -71, z_x), (tx, -71, z_x),
                (tx, -75, z_x), (tx, -75, 114), (tx, ty, 114), (tx, ty, tz),
            ]
        else:
            pts = [
                (sx, sy, sz), (sx, -3, sz + 1), (sx, -3, 108),
                (sx, -67, 108), (sx, -67, z_x), (sx, -71, z_x),
                (tx, -71, z_x), (tx, -75, z_x), (tx, -75, 114),
                (tx, ty, 114), (tx, ty, tz),
            ]
        route_path(sc, pts, support="minecraft:cyan_concrete", start_power=14, down_axis="z")

    div_east_order = sorted(range(14), key=lambda k: (div14["out_q_raw"][k][1], k))
    div_east_xd = {k: 272 + 2 * rank for rank, k in enumerate(div_east_order)}
    for k in range(14):
        sc.set_tag(f"bus:alu_div_{k}")
        sx, sy, sz = div14["out_q_raw"][k]
        tx, ty, tz = mux15["in_div"][k]
        xd = div_east_xd[k]
        z_x = 180 + 2 * k
        route_path(sc, [
            (sx, sy, sz), (xd, sy, sz), (xd, -79, sz),
            (xd, -79, z_x), (xd, -83, z_x), (tx, -83, z_x),
            (tx, -87, z_x), (tx, -87, 110), (tx, ty, 110), (tx, ty, tz),
        ], support="minecraft:red_concrete", start_power=14, down_axis="z")

    # =========================================================================
    # 7. CONTROL ISLAND WIRING (shifted east to clear b2d_15 X=134..174!)
    # =========================================================================
    sc.set_tag("bus:ctrl_sub_neg")
    nx, ny, nz = sub14["out_neg"]
    route_path(sc, [
        (nx, ny, nz), (144, ny, nz), (144, ny, 122), (134, ny, 122), (134, ny, 125),
    ], support="minecraft:cyan_concrete", start_power=14)

    # div14.out_div0 (202, 73, 129) -> drop at X=186 (strictly EAST of b2d_15 <= 174!) -> Y=5 -> Y=1 at X=138!
    sc.set_tag("bus:ctrl_div0")
    sc.allow("mod:div14")
    dx0, dy0, dz0 = div14["out_div0"]
    route_path(sc, [
        (dx0, dy0, dz0), (186, dy0, dz0), (186, 5, dz0),
        (186, 5, 118), (138, 5, 118), (138, 1, 118),
        (118, 1, 118), (118, 1, 125),
    ], support="minecraft:red_concrete", start_power=14, down_axis="z")
    sc.set_tag("bus:ctrl_div0_b")
    sc.allow("bus:ctrl_div0")
    route_path(sc, [
        (128, 1, 118), (128, 1, 122), (126, 1, 122), (126, 1, 125),
    ], support="minecraft:red_concrete", start_power=5, force_end_rep=True)

    # sel_div_valid (116, 1, 129) -> MUX15.sel['div']
    sc.set_tag("bus:ctrl_sel_div")
    sc.allow("mod:ctrl")
    tx, ty, tz = mux15["sel"]["div"]
    route_path(sc, [
        (116, 1, 129), (116, 1, 134), (116, 2, 135),
        (116, 2, 137), (116, -46, 137), (26, -46, 137),
        (26, 14, 137), (26, 14, tz), (28, 14, tz), (29, 15, tz), (tx, ty, tz),
    ], support="minecraft:yellow_concrete", start_power=14, down_axis="z")

    # disp_neg (132, 1, 132) -> giant_minus.in_neg (26, 80, 378)
    sc.set_tag("bus:ctrl_disp_neg")
    mx, my, mz = giant_minus["in_neg"]
    route_path(sc, [
        (132, 1, 132), (132, 0, 133), (132, 0, 142),
        (146, 0, 142), (146, 0, 244), (mx, 0, 244),
        (mx, my, 244), (mx, my, mz),
    ], support="minecraft:cyan_concrete", start_power=14)

    # disp_err (124, 1, 132) -> giant_err.in_err (120, 80, 378)
    # Turn East at Z=140 (clears rem_fblank at Z=144!) and rise at Z=268 (south of rem_out Z<=260!)
    sc.set_tag("bus:ctrl_disp_err")
    ex, ey, ez = giant_err["in_err"]
    route_path(sc, [
        (124, 1, 132), (124, 4, 135), (124, 4, 140),
        (182, 4, 140), (182, 0, 140), (182, 0, 268),
        (128, 0, 268), (128, ey, 268), (128, ey, 348), (ex, ey, 348), (ex, ey, ez),
    ], support="minecraft:red_concrete", start_power=14, down_axis="z")

    # =========================================================================
    # 8A. DIRECT OVERGROUND BRIDGE: Mul14.out_prod[0..26] -> BinToBCD_27.in_bits[0..26]!
    #     Zero drop to underground vault! Zero MUX27 round-trip!
    #     West outputs (k=0..13) rise to Y=77 along X=-176..-202 -> turn EAST on Y=81 at Z=156..182!
    #     South outputs (k=14..26) run SOUTH on Y=65 to Z=184..208 -> rise to Y=81 -> turn EAST!
    #     Drop/rise at x_lane=-36..-42 directly onto B2D_27 floor Y (29..89) with monotonic Z ordering!
    # =========================================================================
    floor_bits_27: dict[int, list[tuple[int, int]]] = {}
    for k in range(24):
        tx, ty, tz = b2d_27["in_bits"][k]
        floor_bits_27.setdefault(ty, []).append((tz, k))
    k_to_xlane_27 = {}
    for ty, lst in floor_bits_27.items():
        lst.sort(reverse=True)  # LARGEST tz (southmost!) gets eastmost lane (-36) since we approach from SOUTH!
        for rank, (_, k) in enumerate(lst):
            k_to_xlane_27[k] = -36 - 2 * rank  # -36, -38, -40, -42

    mul_west_order = sorted(range(14), key=lambda k: (-mul14["out_prod"][k][1], k))
    mul_west_xd = {k: -176 - 2 * rank for rank, k in enumerate(mul_west_order)}  # highest Y closest (-176)!

    for k in range(27):
        sc.set_tag(f"bus:mul_b2d_{k}")
        sx, sy, sz = mul14["out_prod"][k]
        tx, ty, tz = b2d_27["in_bits"][k]
        z_x = 156 + 2 * k                      # 156 .. 208
        if k < 14:
            xd = mul_west_xd[k]
            prefix_pts = [
                (sx, sy, sz), (xd, sy, sz), (xd, 77, sz),
                (xd, 77, z_x), (xd, 81, z_x),
            ]
        else:
            prefix_pts = [
                (sx, sy, sz), (sx, sy, z_x), (sx, 81, z_x),
            ]
        if k < 24:
            x_lane = k_to_xlane_27[k]
            pts = prefix_pts + [
                (x_lane, 81, z_x), (x_lane, ty, z_x), (x_lane, ty, tz), (tx, ty, tz),
            ]
        else:
            # Drop straight from Y=81 to Y=25 (4 blocks BELOW Y=29 floor-0 entries!) before running NORTH!
            x_msb = -26 - 2 * (k - 24)
            z_n = -1 - 2 * (k - 24)
            pts = prefix_pts + [
                (x_msb, 81, z_x), (x_msb, 25, z_x), (x_msb, 25, z_n),
                (tx, 25, z_n), (tx, ty, z_n), (tx, ty, tz),
            ]
        route_path(sc, pts, support="minecraft:orange_concrete", start_power=14, down_axis="z", force_end_rep=True)

    # =========================================================================
    # 8B. FAST 15-BIT BYPASS BUS: MUX15.out[0..14] -> BinToBCD_15.in_bits[0..14]!
    #     Rises UP from Y=21 to Y=29/41/53 -> LOWEST floor (Y=29, k=8..11) MUST BE NORTHMOST (z_x=180..186),
    #     HIGHEST floor (Y=53, k=0..3) MUST BE SOUTHMOST (z_x=196..202) so higher floors pass OVER lower shafts!
    # =========================================================================
    floor_bits_15: dict[int, list[tuple[int, int]]] = {}
    for k in range(12):
        tx, ty, tz = b2d_15["in_bits"][k]
        floor_bits_15.setdefault(ty, []).append((tz, k))
    k_to_xlane_15 = {}
    for ty, lst in floor_bits_15.items():
        lst.sort(reverse=True)
        for rank, (_, k) in enumerate(lst):
            k_to_xlane_15[k] = 132 - 2 * rank

    for k in range(15):
        sc.set_tag(f"bus:mux_b2d15_{k}")
        sx, sy, sz = mux15["out"][k]
        tx, ty, tz = b2d_15["in_bits"][k]
        if k < 12:
            z_x = 180 + 2 * (11 - k)           # k=11 (Y=29) at 180 (northmost) .. k=0 (Y=53) at 202 (southmost)!
            x_lane = k_to_xlane_15[k]
            route_path(sc, [
                (sx, sy, sz), (sx, sy, 178), (sx, 17, 178),
                (sx, 17, z_x), (sx, 21, z_x), (x_lane, 21, z_x),
                (x_lane, ty, z_x), (x_lane, ty, tz), (tx, ty, tz),
            ], support="minecraft:lime_concrete", start_power=14, force_end_rep=True)
        else:
            # 3 MSB bits (k=12,13,14 -> tx=136,138,140, ty=29, tz=9)
            # Westmost x_msb=118 turns east at northmost z_n=3; eastmost x_msb=122 turns east at southmost z_n=7!
            z_x = 180 + 2 * k                  # 204, 206, 208
            x_msb = 118 + 2 * (k - 12)         # 118, 120, 122
            z_n = 3 + 2 * (k - 12)             # 3, 5, 7 (monotonic!)
            route_path(sc, [
                (sx, sy, sz), (sx, sy, 178), (sx, 17, 178),
                (sx, 17, z_x), (sx, 21, z_x), (x_msb, 21, z_x),
                (x_msb, 25, z_x), (x_msb, 25, z_n), (tx, 25, z_n),
                (tx, ty, z_n), (tx, ty, tz),
            ], support="minecraft:lime_concrete", start_power=14, force_end_rep=True)

    # =========================================================================
    # 9. BUS 7: Div14.out_r[0..13] -> BinToBCD_14.in_bits[0..13] (Y = 65/69 Sky Alley!)
    # =========================================================================
    rem_floor_bits: dict[int, list[tuple[int, int]]] = {}
    for j in range(11):
        tx, ty, tz = b2d_14["in_bits"][j]
        rem_floor_bits.setdefault(ty, []).append((tz, j))
    rem_j_to_xlane = {}
    for ty, lst in rem_floor_bits.items():
        lst.sort(reverse=True)
        for rank, (_, j) in enumerate(lst):
            rem_j_to_xlane[j] = 84 - 2 * rank

    for j in range(14):
        sc.set_tag(f"bus:divr_b2d_{j}")
        sx, sy, sz = div14["out_r"][j]
        tx, ty, tz = b2d_14["in_bits"][j]
        z_bar = 152 + 2 * j
        if j < 11:
            x_lane = rem_j_to_xlane[j]
            route_path(sc, [
                (sx, sy, sz), (sx, sy, z_bar), (sx, 69, z_bar),
                (x_lane, 69, z_bar), (x_lane, ty, z_bar),
                (x_lane, ty, tz), (tx, ty, tz),
            ], support="minecraft:magenta_concrete", start_power=14, down_axis="z", force_end_rep=True)
        else:
            x_lane = 72 + 2 * (j - 11)
            z_north = 3 + 2 * (j - 11)
            route_path(sc, [
                (sx, sy, sz), (sx, sy, z_bar), (sx, 69, z_bar),
                (x_lane, 69, z_bar), (x_lane, 29, z_bar),
                (x_lane, 29, z_north), (x_lane, 25, z_north),
                (tx, 25, z_north), (tx, ty, z_north), (tx, ty, tz),
            ], support="minecraft:magenta_concrete", start_power=14, down_axis="z", force_end_rep=True)

    # =========================================================================
    # 10. BUS 8: B2D_27 & B2D_15 -> disp_mux (32-bit 2:1) -> LZ Blanker -> BankRhi & BankRlo!
    # =========================================================================
    # 10A. B2D_27.out_digits[0..7] -> disp_mux.in_b[0..31] (STRAIGHT LINE on X = 6+8*d+2*b, Y = 100!)
    for d in range(8):
        for b in range(4):
            sc.set_tag(f"bus:b2d27_mux_{d}_{b}")
            sc.allow("mod:disp_mux")
            sx, sy, sz = b2d_27["out_digits"][d][b]  # (6+8*d+2*b, 89, 10)
            tx, ty, tz = disp_mux["in_b"][4 * d + b]  # (6+8*d+2*b, 100, 84)
            route_path(sc, [
                (sx, sy, sz), (sx, 92, sz - 3), (sx, 92, 5),
                (sx, 100, 5), (tx, ty, tz),
            ], support="minecraft:orange_concrete", start_power=14, force_end_rep=True)

    # 10B. B2D_15.out_digits[0..4] (20 bits) -> disp_mux.in_a[0..19] (Y = 105 / 109 Sky Highway, Z = 40..78!)
    #      Run SOUTH on Y=53 (16 blocks UNDER divr_b2d at Y=69!) to Z=182 (SOUTH of divr_b2d Z<=178!), then rise!
    for d in range(5):
        for b in range(4):
            k = 4 * d + b
            sc.set_tag(f"bus:b2d15_mux_{d}_{b}")
            sc.allow("mod:disp_mux")
            sx, sy, sz = b2d_15["out_digits"][d][b]  # (136+8*d+2*b, 53, 154)
            tx, ty, tz = disp_mux["in_a"][k]          # (6+8*d+2*b, 105, 84)
            z_x = 40 + 2 * k                          # 40 .. 78 (strictly NORTH of disp_mux Z=84!)
            route_path(sc, [
                (sx, sy, sz), (sx, sy, 182), (sx, 105, 182),
                (sx, 105, z_x), (sx, 109, z_x), (tx, 109, z_x),
                (tx, 105, z_x), (tx, ty, tz),
            ], support="minecraft:lime_concrete", start_power=14, down_axis="z", force_end_rep=True)

    # 10C. disp_mux.out[0..31] (Y=100, Z=97) -> hero_sky -> hero_nz -> lz_hero -> BankRhi & BankRlo!
    sc.set_tag("mod:lz_hero")
    lz_hero = place_lz_blanker(sc, 6, 103, 108, num_digits=8, digit_pitch=8, blk="minecraft:white_concrete")

    for d in range(8):
        for b in range(4):
            sc.set_tag(f"bus:hero_sky_{d}_{b}")
            sc.allow("mod:disp_mux")
            sx, sy, sz = disp_mux["out"][4 * d + b]   # (6+8*d+2*b, 100, 97)
            z_end = 126 if d >= 4 else 198
            route_path(sc, [
                (sx, sy, sz), (sx, 100, z_end),
            ], support="minecraft:gold_block", start_power=15, force_end_rep=True)
        if d >= 1:
            sc.set_tag(f"bus:hero_nz_{d}")
            for b in range(4):
                sc.allow(f"bus:hero_sky_{d}_{b}")
                xb = 6 + 8 * d + 2 * b
                sc.rep(xb, 100, 101, 0, 1, support="minecraft:yellow_concrete")
                sc.set(xb, 100, 102, "minecraft:yellow_concrete")
                sc.wire(xb, 100, 103, support="minecraft:gold_block")
                sc.stair_y(xb, 101, 102, 104, 0, 1, support="minecraft:yellow_concrete")
                sc.wire(xb, 104, 106, support="minecraft:yellow_concrete")
                sc.rep(xb, 104, 107, 0, 1, support="minecraft:yellow_concrete")
            sc.wire_run(6 + 8 * d + 6, 104, 108, 6 + 8 * d, 108, support="minecraft:yellow_concrete")

    # hero_err_or rises at X=182, Z=150 -> runs WEST on Z=121 (odd Z shifts repeaters to odd X, never hitting even xd=6+8*d!)
    sc.set_tag("bus:hero_err_or")
    sc.allow("bus:ctrl_disp_err")
    route_path(sc, [
        (182, 0, 148), (182, 0, 150), (182, 108, 150), (182, 108, 121), (6, 108, 121),
    ], support="minecraft:red_concrete", start_power=14)

    hero_blank_end = {}
    for d in range(8):
        xd = 6 + 8 * d
        sc.set_tag(f"bus:hero_blank_{d}")
        sc.allow("bus:hero_err_or")
        if d >= 1:
            sc.wire_run(xd, 104, 116, xd, 122, support="minecraft:white_concrete")
            sc.rep(xd, 104, 123, 0, 1, support="minecraft:white_concrete")
        route_path(sc, [
            (xd, 108, 121), (xd, 108, 124), (xd, 104, 124), (xd, 104, 126),
        ], support="minecraft:red_concrete", start_power=10, start_rep=True, down_axis="z", force_end_rep=True)
        hero_blank_end[d] = (xd, 104, 127)

    def _drop_sky_to_hero_bank(digit_indices, bank, prefix):
        z_in = bank["in_bcd"][0][0][2]
        for idx, d in enumerate(digit_indices):
            y_x = 112 + 8 * idx
            y_z = y_x + 4
            z_drop = z_in - 12 + 3 * idx
            for w in range(5):
                sc.set_tag(f"bus:{prefix}_{idx}_{w}")
                w_slot = 0 if w == 4 else (w + 1)
                z_x = (z_in - 52) + 2 * (5 * (3 - idx) + w_slot)
                if w < 4:
                    sc.allow(f"bus:hero_sky_{d}_{w}")
                    sx = 6 + 8 * d + 2 * w
                    sy = 100
                    sz_start = 127 if d >= 4 else 199
                    tx, ty, tz = bank["in_bcd"][idx][w]
                    pts = [(sx, sy, sz_start)]
                else:
                    sc.allow(f"bus:hero_blank_{d}")
                    bx, by, bz = hero_blank_end[d]
                    sx = bx + 1
                    sy = 104
                    tx, ty, tz = bank["in_blank"][idx]
                    if abs(sx - tx) == 1:
                        sx = 70
                    pts = [(bx, by, bz), (sx, by, bz)]
                if sx == tx:
                    pts.extend([
                        (sx, sy, z_x), (sx, y_z, z_x),
                        (tx, y_z, z_drop), (tx, ty, z_drop), (tx, ty, tz),
                    ])
                else:
                    pts.extend([
                        (sx, sy, z_x), (sx, y_x, z_x), (tx, y_x, z_x),
                        (tx, y_z, z_x), (tx, y_z, z_drop), (tx, ty, z_drop), (tx, ty, tz),
                    ])
                route_path(sc, pts,
                           support="minecraft:gold_block" if w < 4 else "minecraft:white_concrete",
                           start_power=15, down_axis="z")

    _drop_sky_to_hero_bank([7, 6, 5, 4], bank_r_hi, "rhi")
    _drop_sky_to_hero_bank([3, 2, 1, 0], bank_r_lo, "rlo")

    # =========================================================================
    # 11. BUS 9: BinToBCD_14 (4 digits) -> LZ Blanker -> BankRem (Y = 38/42 Corridor!)
    # =========================================================================
    sc.set_tag("mod:lz_rem")
    lz_rem = place_lz_blanker(sc, 90, 57, 130, num_digits=4, digit_pitch=8, blk="minecraft:purple_concrete")

    for d in range(4):
        for b in range(4):
            sc.set_tag(f"bus:rem_in_{d}_{b}")
            sx, sy, sz = b2d_14["out_digits"][d][b]
            route_path(sc, [
                (sx, sy, sz), (sx, 54, sz + 1), (sx, 54, 158),
            ], support="minecraft:purple_concrete", start_power=14, force_end_rep=True)
        if d >= 1:
            sc.set_tag(f"bus:rem_nz_{d}")
            for b in range(4):
                sc.allow(f"bus:rem_in_{d}_{b}")
                xb = 90 + 8 * d + 2 * b
                sc.rep(xb, 54, 123, 0, 1, support="minecraft:magenta_concrete")
                sc.set(xb, 54, 124, "minecraft:magenta_concrete")
                sc.wire(xb, 54, 125, support="minecraft:purple_concrete")
                sc.stair_y(xb, 55, 124, 58, 0, 1, support="minecraft:magenta_concrete")
                sc.wire(xb, 58, 128, support="minecraft:magenta_concrete")
                sc.rep(xb, 58, 129, 0, 1, support="minecraft:magenta_concrete")
            sc.wire_run(90 + 8 * d + 6, 58, 130, 90 + 8 * d, 130, support="minecraft:magenta_concrete")

    # rem_fblank rises at X=124, Z=144 (between b2d_14<=122 and mux_b2d15 x_lane=126..132!)
    sc.set_tag("bus:rem_fblank")
    sc.allow("mod:ctrl")
    rx, ry, rz = rem_force_blank_out
    route_path(sc, [
        (rx, ry, rz), (rx, 2, rz + 1), (rx, 2, 144),
        (124, 2, 144), (124, 62, 144), (90, 62, 144),
    ], support="minecraft:magenta_concrete", start_power=14)

    rem_blank_end = {}
    for d in range(4):
        xd = 90 + 8 * d
        x_bl = 124 + 2 * d
        z_bl = 152 - 2 * d
        sc.set_tag(f"bus:rem_blank_{d}")
        sc.allow("bus:rem_fblank")
        if d >= 1:
            sc.wire_run(xd, 58, 138, xd, 142, support="minecraft:purple_concrete")
            sc.rep(xd, 58, 143, 0, 1, support="minecraft:purple_concrete")
        # Stay on Y=58 (5 blocks ABOVE mux_b2d15 max Y=53!) until Z=210 (8 blocks SOUTH of mux_b2d15 Z<=202!)
        route_path(sc, [
            (xd, 62, 144), (xd, 58, 144), (xd, 58, z_bl), (x_bl, 58, z_bl), (x_bl, 58, 210),
        ], support="minecraft:magenta_concrete", start_power=10, down_axis="z", force_end_rep=True)
        rem_blank_end[d] = (x_bl, 58, 211)

    z_in_rem = bank_rem["in_bcd"][0][0][2]
    rem_lane_spec = [
        (38, -2, z_in_rem - 12, z_in_rem - 4),
        (42,  0, z_in_rem - 8,  z_in_rem - 2),
        (38, +2, z_in_rem - 8,  z_in_rem - 4),
        (42, +2, z_in_rem - 10, z_in_rem - 6),
    ]
    rem_wires_by_y: dict[int, list] = {38: [], 42: []}
    for idx, d in enumerate([3, 2, 1, 0]):
        y_run, dx_off, z_vert, z_jog = rem_lane_spec[idx]
        for w in range(5):
            tx = bank_rem["in_bcd"][idx][w][0] if w < 4 else bank_rem["in_blank"][idx][0]
            x_run = tx + dx_off
            rem_wires_by_y[y_run].append((x_run, idx, d, w))
    for y_run in (38, 42):
        rem_wires_by_y[y_run].sort()

    for y_run, wire_list in rem_wires_by_y.items():
        z_base = 222 if y_run == 38 else 242
        for rank, (x_run, idx, d, w) in enumerate(wire_list):
            _, dx_off, z_vert, z_jog = rem_lane_spec[idx]
            sc.set_tag(f"bus:rem_out_{idx}_{w}")
            z_x = z_base + 2 * rank
            if w < 4:
                sc.allow(f"bus:rem_in_{d}_{w}")
                sx, sy, sz = 90 + 8 * d + 2 * w, 54, 159
                tx, ty, tz = bank_rem["in_bcd"][idx][w]
            else:
                sc.allow(f"bus:rem_blank_{d}")
                sx, sy, sz = rem_blank_end[d]
                tx, ty, tz = bank_rem["in_blank"][idx]
            y_drop = 30 if w < 4 else 26
            z_drop_init = 161 if w < 4 else 213
            pts = [
                (sx, sy, sz), (sx, sy, z_drop_init), (sx, y_drop, z_drop_init),
                (sx, y_drop, z_x), (sx, y_run, z_x), (x_run, y_run, z_x),
            ]
            if idx == 1:
                pts.append((tx, ty, tz))
            else:
                pts.extend([
                    (x_run, y_run, z_vert), (x_run, ty, z_vert),
                    (x_run, ty, z_jog), (tx, ty, z_jog), (tx, ty, tz),
                ])
            route_path(sc, pts,
                       support="minecraft:purple_concrete" if w < 4 else "minecraft:magenta_concrete",
                       start_power=15, down_axis="z")

    # =========================================================================
    # 12. MONUMENTAL ARCHITECTURAL FRAMING + FULL INTERIOR LIGHT SUPPRESSION!
    # =========================================================================
    if with_decor:
        sc.drc_enabled = False
        sc.set_tag("decor")
        def safe_fill(x1, y1, z1, x2, y2, z2, blk):
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    for z in range(min(z1, z2), max(z1, z2) + 1):
                        if (x, y, z) not in sc.blocks:
                            sc.blocks[(x, y, z)] = blk

        safe_fill(-4, 20, Z_CONSOLE + 1, 156, 20, Z_CONSOLE + 24, "minecraft:polished_deepslate")
        safe_fill(-4, 21, Z_CONSOLE + 24, 156, 21, Z_CONSOLE + 24, "minecraft:quartz_slab[type=bottom]")
        safe_fill(-4, 21, Z_CONSOLE + 1, -4, 21, Z_CONSOLE + 24, "minecraft:quartz_slab[type=bottom]")
        safe_fill(156, 21, Z_CONSOLE + 1, 156, 21, Z_CONSOLE + 24, "minecraft:quartz_slab[type=bottom]")
        for xl in range(0, 157, 12):
            sc.blocks[(xl, 20, Z_CONSOLE + 4)] = "minecraft:sea_lantern"
            sc.blocks[(xl, 20, Z_CONSOLE + 16)] = "minecraft:sea_lantern"

        safe_fill(12, 52, Z_FACE, 144, 132, Z_FACE, "minecraft:black_concrete")
        safe_fill(10, 50, Z_FACE, 146, 51, Z_FACE, "minecraft:gold_block")
        safe_fill(10, 133, Z_FACE, 146, 134, Z_FACE, "minecraft:gold_block")
        safe_fill(10, 52, Z_FACE, 11, 132, Z_FACE, "minecraft:gold_block")
        safe_fill(145, 52, Z_FACE, 146, 132, Z_FACE, "minecraft:gold_block")
        safe_fill(22, 100, Z_FACE, 134, 100, Z_FACE, "minecraft:sea_lantern")
        safe_fill(22, 104, Z_FACE, 134, 104, Z_FACE, "minecraft:sea_lantern")
        sc.sign(35, 128, Z_FACE + 1, "south", ["INPUT  A", "0000 - 9999"])
        sc.sign(76, 128, Z_FACE + 1, "south", ["OPERATOR", "+  -  x  /"])
        sc.sign(111, 128, Z_FACE + 1, "south", ["INPUT  B", "0000 - 9999"])
        sc.sign(76, 90, Z_FACE + 1, "south", ["RESULT  (8 DIGITS)", "MAX: 99,980,001"])
        sc.sign(48, 62, Z_FACE + 1, "south", ["REMAINDER", "(DIV ONLY)"])
        sc.sign(76, 22, Z_CONSOLE + 2, "south", ["MC 26.3 REDSTONE v3.0", "ENTER A, OP, B -> [=]", "20 TPS INPUT + GATED", "ZERO PISTONS / CMD"])
        sc.drc_enabled = True

    lanterns = 0
    if with_light_grid:
        # Place ambient sea lanterns (light level 15) inside ALU & Double-Dabble interiors
        # strictly in 3x3x3 empty air cells -> ZERO blocklight lag when redstone torches toggle!
        lanterns += place_ambient_light_grid(sc, -120, -40, -210, 275, 105, 180, step=10, blk="minecraft:sea_lantern")
        lanterns += place_ambient_light_grid(sc, 10, 30, 180, 145, 125, 375, step=12, blk="minecraft:sea_lantern")

    meta = {
        "a_keypads": a_keypads,
        "b_keypads": b_keypads,
        "op_panel": op_panel,
        "bank_a": bank_a,
        "bank_b": bank_b,
        "bank_r_hi": bank_r_hi,
        "bank_r_lo": bank_r_lo,
        "bank_rem": bank_rem,
        "op_badges": op_badges,
        "giant_minus": giant_minus,
        "giant_err": giant_err,
        "tp_pos": sc.world_pos(76, 21, Z_CONSOLE + 12),
        "ambient_lanterns": lanterns,
    }
    return sc, meta


def run_full_9point_drc(sc: DRCSchematic) -> bool:
    """Comprehensive 9-point full-chip electrical DRC!"""
    print(f"Total blocks: {len(sc.blocks):,}")
    minx, miny, minz, maxx, maxy, maxz = sc.bounds()
    print(f"Local bounds: ({minx}, {miny}, {minz}) .. ({maxx}, {maxy}, {maxz})  "
          f"Size: {maxx-minx+1} x {maxy-miny+1} x {maxz-minz+1}")
    print(f"World bounds: {sc.world_pos(minx, miny, minz)} .. {sc.world_pos(maxx, maxy, maxz)}")

    non_solid_kw = ("air", "wire", "repeater", "comparator", "torch", "button", "sign", "slab", "stairs", "glass", "carpet")
    def is_solid(blk):
        return blk is not None and not any(k in blk for k in non_solid_kw)

    # 1. Cross-net block collisions
    c1 = len(sc.conflicts)
    # 2. Cross-net bus horizontal wire adjacencies
    wire_adj = []
    for (x, y, z), blk in sc.blocks.items():
        if "redstone_wire" in blk:
            t1 = sc.owner.get((x, y, z), "")
            if not t1.startswith("bus:"):
                continue
            for dx, dz in ((1, 0), (0, 1)):
                nb = sc.blocks.get((x + dx, y, z + dz), "")
                if "redstone_wire" in nb:
                    t2 = sc.owner.get((x + dx, y, z + dz), "")
                    if t2 != t1 and (t1, t2) not in sc.allowed:
                        wire_adj.append(((x, y, z), t1, t2))
    # 3. Floating wires / repeaters / comparators / standing torches
    floating = [
        (pos, blk, sc.blocks.get((pos[0], pos[1] - 1, pos[2])), sc.owner.get(pos))
        for pos, blk in sc.blocks.items()
        if ("redstone_wire" in blk or "repeater" in blk or "comparator" in blk or blk == "minecraft:redstone_torch")
        and not is_solid(sc.blocks.get((pos[0], pos[1] - 1, pos[2])))
    ]
    # 4. Unattached wall torches
    dir_back = {"north": (0, 1), "south": (0, -1), "east": (-1, 0), "west": (1, 0)}
    bad_wt = [
        (pos, blk, sc.owner.get(pos))
        for pos, blk in sc.blocks.items()
        if "redstone_wall_torch" in blk
        and any(f"facing={d}" in blk and not is_solid(sc.blocks.get((pos[0] + dx, pos[1], pos[2] + dz)))
                for d, (dx, dz) in dir_back.items())
    ]
    # 5. Bus torch-to-other-net wire/repeater horizontal crosstalk
    torch_xtalk = []
    for (x, y, z), blk in sc.blocks.items():
        if "redstone_torch" in blk or "redstone_wall_torch" in blk:
            t1 = sc.owner.get((x, y, z), "")
            if not t1.startswith("bus:"):
                continue
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = sc.blocks.get((x + dx, y, z + dz), "")
                if ("redstone_wire" in nb or "repeater" in nb) and sc.owner.get((x + dx, y, z + dz), "") != t1:
                    torch_xtalk.append(((x, y, z), t1, (x + dx, y, z + dz), sc.owner.get((x + dx, y, z + dz), "")))
    # 6. via_down internal inverted wire adjacency (dy = -1..1)
    inv_adj = []
    for (x, y, z), blk in sc.blocks.items():
        if "redstone_wire" in blk and "redstone_wall_torch" in sc.blocks.get((x, y + 1, z), ""):
            t1 = sc.owner.get((x, y, z), "")
            if not t1.startswith("bus:"):
                continue
            if not any("redstone_wall_torch" in sc.blocks.get((x + dx, y - 1, z + dz), "")
                       for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (-1, 0, 1):
                    nb = sc.blocks.get((x + dx, y + dy, z + dz), "")
                    if ("redstone_wire" in nb or "repeater" in nb) and sc.owner.get((x + dx, y + dy, z + dz), "") != t1:
                        inv_adj.append(((x, y, z), t1, (x + dx, y + dy, z + dz), sc.owner.get((x + dx, y + dy, z + dz), "")))
    # 7. via_up internal solid-block tap
    viaup_tap = []
    for (x, y, z), blk in sc.blocks.items():
        if is_solid(blk) and sc.blocks.get((x, y - 1, z)) == "minecraft:redstone_torch" and sc.blocks.get((x, y + 1, z)) == "minecraft:redstone_torch":
            t1 = sc.owner.get((x, y, z), "")
            if not t1.startswith("bus:"):
                continue
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = sc.blocks.get((x + dx, y, z + dz), "")
                if "redstone_wire" in nb or "repeater" in nb:
                    viaup_tap.append(((x, y, z), t1, (x + dx, y, z + dz), sc.owner.get((x + dx, y, z + dz), "")))
    # 8. Overwritten bus repeaters
    rep_ow = sc.rep_overwrites

    print(f"9-POINT DRC SUMMARY:")
    print(f"  [1] Cross-net collisions       : {c1}")
    print(f"  [2] Wire-to-wire adjacencies   : {len(wire_adj)}")
    print(f"  [3] Floating wire/rep/torch    : {len(floating)}")
    print(f"  [4] Unattached wall torches    : {len(bad_wt)}")
    print(f"  [5] Bus torch crosstalk        : {len(torch_xtalk)}")
    print(f"  [6] via_down inv-wire adj      : {len(inv_adj)}")
    print(f"  [7] via_up solid-block taps    : {len(viaup_tap)}")
    print(f"  [8] Overwritten bus repeaters  : {len(rep_ow)}")

    if c1:
        cats = {}
        for pos, a, b in sc.conflicts:
            ca = "_".join(a.split("_")[:2]) if a.startswith("bus:") else a
            cb = "_".join(b.split("_")[:2]) if b.startswith("bus:") else b
            cats.setdefault((ca, cb), []).append((pos, a, b))
        for (ca, cb), items in sorted(cats.items(), key=lambda kv: -len(kv[1]))[:20]:
            print(f"    COLL {len(items):4d}x [{ca}] <-> [{cb}] e.g. {items[0][0]} ({items[0][1]} vs {items[0][2]})")
    for name, lst in [
        ("WIRE_ADJ", wire_adj), ("FLOAT", floating), ("BAD_WT", bad_wt),
        ("T_XTALK", torch_xtalk), ("INV_ADJ", inv_adj), ("VIAUP_TAP", viaup_tap), ("REP_OW", rep_ow),
    ]:
        if lst:
            print(f"    {name} samples:", lst[:8])

    ok = (c1 == 0 and not wire_adj and not floating and not bad_wt and not torch_xtalk and not inv_adj and not viaup_tap and not rep_ow)
    if ok:
        print("ALL 9-POINT FULL-CHIP ELECTRICAL DRC CHECKS PASSED WITH ZERO ERRORS!!")
    return ok


def export_v3_datapack(sc: DRCSchematic, meta: dict, server_install: bool = True):
    tx, ty, tz = meta["tp_pos"]
    extra_funcs = {
        "tp": [
            f"tp @s {tx} {ty} {tz} 180 -18",
            'say [RS-CALC v3.0] Teleported to Front Console Deck! Enter A, Op, B (20 TPS live echo), then press emerald [=] CALC!',
        ]
    }
    post_cmds = [
        f"say [RS-CALC v3.0] Run /function rscalc:tp to teleport to the console ({tx}, {ty}, {tz})!",
    ]
    out_dir = "/home/antigravity/redstone_calc/rscalc_v3_26_3_datapack"
    zip_path = "/home/antigravity/redstone_calc/rscalc_v3_26_3_datapack.zip"
    funcs = sc.export_datapack(
        out_dir, namespace="rscalc", func_name="build",
        zip_path=zip_path, restore_block_drops=True,
        extra_funcs=extra_funcs, post_commands=post_cmds,
    )
    print(f"Exported v3.0 datapack: {zip_path} ({os.path.getsize(zip_path):,} bytes, {len(funcs)} functions)")
    if server_install:
        srv_dp = "/home/antigravity/redstone_calc/mc_server/world/datapacks/rscalc"
        sc.export_datapack(
            srv_dp, namespace="rscalc", func_name="build",
            restore_block_drops=False, extra_funcs=extra_funcs, post_commands=post_cmds,
        )
        print(f"Installed v3.0 datapack into live MC 26.3 server: {srv_dp}")
    return zip_path


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--drc"
    # Wrap route_path to also catch tight via_ups & dead routes (check #9!)
    import rs_bus
    _orig_rp = rs_bus.route_path
    short_vias, dead_routes = [], []

    def _checked_rp(sc_obj, pts, **kw):
        clean = [pts[0]]
        for p in pts[1:]:
            if p != clean[-1]:
                clean.append(p)
        for i in range(len(clean) - 1):
            a, b = clean[i], clean[i + 1]
            if a[0] == b[0] and a[2] == b[2] and b[1] > a[1]:
                in_len = abs(clean[i - 1][0] - a[0]) + abs(clean[i - 1][2] - a[2])
                out_len = abs(clean[i + 2][0] - b[0]) + abs(clean[i + 2][2] - b[2])
                if in_len < 2 or out_len < 2 or clean[i - 1][1] != a[1] or clean[i + 2][1] != b[1]:
                    short_vias.append((getattr(sc_obj, "cur_tag", ""), a, b, in_len, out_len))
        pw = _orig_rp(sc_obj, pts, **kw)
        if pw <= 0:
            dead_routes.append((getattr(sc_obj, "cur_tag", ""), pw, pts[-2], pts[-1]))
        return pw

    route_path = _checked_rp
    sc, meta = build_full_calculator_v3(with_decor=True, with_light_grid=True)
    print(f"Ambient light-suppression lanterns placed: {meta['ambient_lanterns']:,}")
    ok = run_full_9point_drc(sc)
    print(f"  [9] Tight via_ups / Dead routes: {len(short_vias)} / {len(dead_routes)}")
    if short_vias:
        print("    SHORT_VIAS:", short_vias[:10])
    if dead_routes:
        print("    DEAD_ROUTES:", dead_routes[:10])
    ok = ok and not short_vias and not dead_routes
    if mode == "--drc":
        sys.exit(0 if ok else 1)
    assert ok, "Fix 9-point DRC before exporting!"
    export_v3_datapack(sc, meta, server_install=True)
