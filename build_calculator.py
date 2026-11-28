#!/usr/bin/env python3
"""
MONUMENTAL 4-DIGIT PURE-REDSTONE CALCULATOR (+, -, x, /) FOR MINECRAFT JAVA EDITION 26.3
========================================================================================
Top-level integration, 2-layer PCB bus routing, automated 3D Design Rule Check (DRC),
architectural framing, MC 26.3 Data Pack (format 121) builder, and live E2E test!

100% Pure Solid-State Vanilla Redstone (ZERO pistons, ZERO command blocks in logic/display).
"""
import os
import sys
from rs_core import Schematic, MirroredZView
from rs_bcd2bin import place_bcd4_to_bin14_clean
from rs_fast_cells import place_fast_adder
from rs_sub import place_sub14_sign_mag
from rs_mul import place_mul14_csa
from rs_div import place_div14_clean
from rs_console import place_alu_mux27_clean
from rs_display import place_bin_to_bcd
from rs_frontpanel import place_decimal_keypad_clean, place_op_panel, place_lz_blanker
from rs_wall import (
    place_4digit_display_bank,
    place_giant_minus_sign,
    place_giant_err_badge,
    place_giant_op_badges,
    read_display_bank_str,
)
from rs_bus import route_path, place_and2_gate, place_and_not_gate
from rs_routing import place_not_inline, via_up


class DRCSchematic(Schematic):
    """Schematic subclass that tracks block ownership and flags cross-net collisions!"""

    def __init__(self, origin=(0, 0, 0)):
        super().__init__(origin=origin)
        self.owner: dict[tuple[int, int, int], str] = {}
        self.current_tag: str = "init"
        self.conflicts: list[tuple[tuple[int, int, int], str, str]] = []
        self.allow_overwrite_tags: set[tuple[str, str]] = set()
        self.drc_enabled: bool = True

    def set_tag(self, tag: str):
        self.current_tag = tag

    def allow(self, prev_tag: str, new_tag: str | None = None):
        self.allow_overwrite_tags.add((prev_tag, new_tag or self.current_tag))

    def _record(self, pos: tuple[int, int, int]):
        if not self.drc_enabled:
            return
        prev = self.owner.get(pos)
        if prev is not None and prev != self.current_tag:
            if (prev, self.current_tag) not in self.allow_overwrite_tags:
                self.conflicts.append((pos, prev, self.current_tag))
        self.owner[pos] = self.current_tag

    def set(self, x: int, y: int, z: int, block: str):
        self._record((x, y, z))
        super().set(x, y, z, block)

    def wire(self, x: int, y: int, z: int, support: str = "minecraft:white_concrete"):
        if (x, y - 1, z) not in self.blocks:
            self._record((x, y - 1, z))
        self._record((x, y, z))
        super().wire(x, y, z, support=support)

    def rep(self, x: int, y: int, z: int, dx: int, dz: int, delay: int = 1,
            support: str = "minecraft:white_concrete"):
        if (x, y - 1, z) not in self.blocks:
            self._record((x, y - 1, z))
        self._record((x, y, z))
        super().rep(x, y, z, dx, dz, delay=delay, support=support)

    def comp(self, x: int, y: int, z: int, dx: int, dz: int, mode: str = "compare",
             support: str = "minecraft:white_concrete"):
        if (x, y - 1, z) not in self.blocks:
            self._record((x, y - 1, z))
        self._record((x, y, z))
        super().comp(x, y, z, dx, dz, mode=mode, support=support)

    def torch(self, x: int, y: int, z: int):
        self._record((x, y, z))
        super().torch(x, y, z)

    def wall_torch(self, x: int, y: int, z: int, dx: int, dz: int):
        self._record((x, y, z))
        super().wall_torch(x, y, z, dx, dz)


def build_full_calculator(with_decor: bool = True) -> tuple[DRCSchematic, dict]:
    """
    Build the complete Ultra-Large 4-Digit Pure-Redstone Calculator with ZERO DRC conflicts.
    World origin = (0, 110, 0): local Y in [-99 .. +134] -> world Y in [11 .. 244]!
    """
    sc = DRCSchematic(origin=(0, 125, 0))

    Z_FACE = 380
    Z_CONSOLE = 404  # MirroredZView pivot = 202 -> local z=0 maps to world z=404

    # =========================================================================
    # 1. PLACE ALL VERIFIED CORE MODULES (100% DISJOINT 3D BOUNDING BOXES)
    # =========================================================================
    # North Sub-Basement BCD -> Binary Encoders (Z = -210 .. -63, Y = -37 .. -10)
    # Completely NORTH of the entire Compute Floor (Z >= 6) so ZERO shafts ever pierce them!
    sc.set_tag("mod:bcd2bin_a")
    bcd2bin_a = place_bcd4_to_bin14_clean(sc, 10, -34, -210)   # X:-30..65,  Y:-37..-10, Z:-210..-63
    sc.set_tag("mod:bcd2bin_b")
    bcd2bin_b = place_bcd4_to_bin14_clean(sc, 114, -34, -210)  # X:74..169,  Y:-37..-10, Z:-210..-63

    # Ground Floor ALU Units (Z = 6 .. 175, Y = -3 .. +15)
    sc.set_tag("mod:add14")
    add14 = place_fast_adder(sc, 10, 0, 10, width=14, cin_const=0, invert_b=False,
                             blk="minecraft:lime_concrete", carry_blk="minecraft:green_concrete")
    sc.set_tag("mod:sub14")
    sub14 = place_sub14_sign_mag(sc, 82, 0, 10)                # X:76..140, Y:-3..8, Z:6..98
    sc.set_tag("mod:mux27")
    mux27 = place_alu_mux27_clean(sc, 40, 0, 120)              # X:39..93,  Y:0..15, Z:120..175

    # Control Logic Island (X: 116..138, Y: 0..4, Z: 125..135)
    sc.set_tag("mod:ctrl")
    g_div_valid = place_and_not_gate(sc, 116, 0, 126, blk="minecraft:yellow_concrete")  # out=(116,1,129)
    g_err = place_and2_gate(sc, 124, 0, 126, blk="minecraft:red_concrete")              # out=(124,1,132)
    g_neg = place_and2_gate(sc, 132, 0, 126, blk="minecraft:cyan_concrete")             # out=(132,1,132)
    sc.wire(116, 1, 129, support="minecraft:yellow_concrete")
    sc.wire(117, 1, 129, support="minecraft:yellow_concrete")
    sc.wire(118, 1, 129, support="minecraft:yellow_concrete")
    sc.wire(119, 1, 129, support="minecraft:yellow_concrete")
    rem_force_blank_out = place_not_inline(sc, 119, 1, 130, 0, 1, blk="minecraft:magenta_concrete")  # (119,1,134)

    # Monumental West Wing: 5-Floor 14x14 CSA Multiplier (X:-109..-53, Y:-3..73, Z:8..150)
    sc.set_tag("mod:mul14")
    mul14 = place_mul14_csa(sc, -108, 0, 10)

    # Monumental East Wing: 5-Floor 14/14 Restoring Divider (X:202..269, Y:0..77, Z:8..180)
    sc.set_tag("mod:div14")
    div14 = place_div14_clean(sc, 208, 0, 10)

    # Upper Floor Double-Dabble Towers (Y:28..94, Z:8..156)
    sc.set_tag("mod:b2d_27")
    b2d_27 = place_bin_to_bcd(sc, 6, 28, 10, n_bits=27, n_digits=8, stages_per_floor=4)
    sc.set_tag("mod:b2d_14")
    b2d_14 = place_bin_to_bcd(sc, 90, 28, 10, n_bits=14, n_digits=4, stages_per_floor=4)

    # Monumental Giant Display Wall (Z_FACE = 360)
    sc.set_tag("mod:bank_rem")
    bank_rem = place_4digit_display_bank(sc, 56, 58, Z_FACE, with_blank=True, z_pla_shift=0,
                                         border_blk="minecraft:purple_concrete")
    sc.set_tag("mod:bank_r_lo")
    bank_r_lo = place_4digit_display_bank(sc, 76, 76, Z_FACE, with_blank=True, z_pla_shift=64,
                                          border_blk="minecraft:gold_block")
    sc.set_tag("mod:bank_r_hi")
    # z_pla_shift=136 -> inputs at Z=162 (>156 b2d), fanout ends at Z=213 (<222 rlo drops!)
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

    # Interactive Front Console Deck (Z_CONSOLE = 384, buttons facing +Z)
    mview = MirroredZView(sc, z_pivot=Z_CONSOLE // 2)
    a_keypads = []
    b_keypads = []

    def _map_kp(raw):
        return {
            "out_bcd": [mview.map_pos(p) for p in raw["out_bcd"]],
            "in_ac": mview.map_pos(raw["in_ac"]),
            "btn_triggers": {k: mview.map_pos(v) for k, v in raw["btn_triggers"].items()},
        }

    for idx, lbl in enumerate(["A3 (1000s)", "A2 (100s)", "A1 (10s)", "A0 (1s)"]):
        sc.set_tag(f"mod:kp_a{3-idx}")
        if idx > 0:
            sc.allow(f"mod:kp_a{4-idx}")  # intentional AC rail join at boundary x0-1!
        a_keypads.append(_map_kp(place_decimal_keypad_clean(
            mview, 4 + 16 * idx, 21, 0, label=lbl, panel_blk="minecraft:blue_concrete"
        )))

    sc.set_tag("mod:op_panel")
    raw_op = place_op_panel(mview, 68, 21, 0, panel_blk="minecraft:gray_concrete")
    op_panel = {
        "out_ops": {k: mview.map_pos(v) for k, v in raw_op["out_ops"].items()},
        "out_ac": mview.map_pos(raw_op["out_ac"]),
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
    # 2. BUS 0: All-Clear (AC) Chain (OpPanel.out_ac -> All 8 Keypads)
    # =========================================================================
    sc.set_tag("bus:ac")
    for ktag in ["mod:kp_a3", "mod:kp_a2", "mod:kp_a1", "mod:kp_a0",
                 "mod:kp_b3", "mod:kp_b2", "mod:kp_b1", "mod:kp_b0"]:
        sc.allow(ktag)
    ac_sx, ac_sy, ac_sz = op_panel["out_ac"]     # (74, 15, 372)
    ac_tx, ac_ty, ac_tz = a_keypads[0]["in_ac"]  # (2, 15, 314)
    route_path(sc, [
        (ac_sx, ac_sy, ac_sz),
        (ac_sx, ac_sy, ac_sz - 2),
        (ac_sx, ac_sy - 4, ac_sz - 2),           # Y=11 (below all panels min_y=14)
        (ac_tx - 2, ac_sy - 4, ac_sz - 2),       # X=0 (strictly south of all console exit shafts!)
        (ac_tx - 2, ac_sy - 4, ac_tz),
        (ac_tx - 2, ac_ty, ac_tz),               # via_up to Y=15
        (ac_tx + 1, ac_ty, ac_tz),               # into A3 AC rail at (3, 15, 314)
    ], support="minecraft:red_concrete", start_power=14)
    sc.wire_run(67, ac_ty, ac_tz, 83, ac_tz, support="minecraft:red_concrete", repeat_every=10, start_power=6)
    for kp_list in (a_keypads, b_keypads):
        for idx in range(1, 4):
            kx, ky, kz = kp_list[idx]["in_ac"]
            sc.rep(kx, ky, kz, 1, 0, support="minecraft:red_concrete")

    # =========================================================================
    # 3. BUS 1: Console A/B -> Echo Displays (BankA & BankB) + Op -> Op Badges
    #    Echo A rises in empty WEST shaft (X = 0..16, < Giant '-' X=24 & BankRhi X=34)!
    #    Echo B rises in empty EAST shaft (X = 132..148, > BankRlo X=125 & Giant ERR X=122)!
    #    Once at Y = 92, 100, 108, 116 (strictly ABOVE BankRhi/Rlo max Y=84!),
    #    each digit turns straight into BankA / BankB with monotonic Z ordering -> ZERO crossings!
    # =========================================================================
    def _wire_echo_bank(kp_list, bank, name_prefix, color, is_west: bool):
        z_in = bank["in_bcd"][0][0][2]           # Z_FACE - 62 = 318
        for idx in range(4):
            y_x = 24 + 4 * idx                   # 24, 28, 32, 36 (below BankRlo min_y=47!)
            for b in range(4):
                sc.set_tag(f"bus:echo_{name_prefix}_{idx}_{b}")
                sx, sy, sz = kp_list[idx]["out_bcd"][b]  # (x_kp, 18, 324)
                dx, dy, dz = bank["in_bcd"][idx][b]      # (x_pla, 92+8*idx, 318)
                if is_west:
                    # Reverse x_shaft so eastmost (-2, b=3) turns +X FIRST (smallest z_top) and
                    # westmost (-8, b=0) turns +X LAST (largest z_top) -> ZERO top or bottom crossings!
                    x_shaft = -8 + 2 * b         # b=0:-8 (westmost), b=3:-2 (eastmost)
                    z_top = (z_in - 4) - 2 * b   # b=3 -> z_in-10, b=0 -> z_in-4
                    z_x = (z_in - 46) + 8 * (3 - idx) + 2 * b  # b=0 (-8) northmost, b=3 (-2) southmost!
                else:
                    x_shaft = 152 + 2 * b        # b=0:152, b=3:158
                    z_top = (z_in - 10) + 2 * b  # b=0 (104) northmost, b=3 (122) southmost
                    z_x = (z_in - 46) + 8 * (3 - idx) + 2 * (3 - b)  # b=3 (158) northmost!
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
        sx, sy, sz = op_panel["out_ops"][key]  # (68+4*idx, 18, 354)
        dx, dy, dz = op_badges["in_ops"][key]  # (68+5*idx, 120, 378)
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
    # 4. BUS 2: Underground Console Highway on ODD X (Y_z = -42, Y_x = -46, 2 mod 4)
    # =========================================================================
    def _wire_bcd2bin(kp_list, bcd2bin_mod, name_prefix, color):
        digit_keys = ["in_d3", "in_d2", "in_d1", "in_d0"]
        for idx, dkey in enumerate(digit_keys):
            for b in range(4):
                sc.set_tag(f"bus:b2b_{name_prefix}_{idx}_{b}")
                sc.allow(f"bus:echo_{name_prefix}_{idx}_{b}")
                sx, sy, sz = kp_list[idx]["out_bcd"][b]
                tx, ty, tz = bcd2bin_mod[dkey][b]
                x_odd = sx + 1
                if idx == 0:    # d3 (Y=-26)
                    z_x, x_rise, y_rise = tz, tx - 2, ty
                elif idx == 1:  # d2 (Y=-18)
                    z_x, x_rise, y_rise = tz + 2, tx - 4, ty
                elif idx == 2:  # d1 (Y=-10)
                    z_x, x_rise, y_rise = tz + 4, tx - 6, ty
                else:           # d0 (Y=-11)
                    z_x, x_rise, y_rise = tz, tx - 5, -10

                pts = [
                    (sx, sy, sz), (x_odd, sy, sz), (x_odd, sy, sz - 2),
                    (x_odd, -110, sz - 2), (x_odd, -110, z_x), (x_odd, -114, z_x),
                    (x_rise, -114, z_x), (x_rise, y_rise, z_x),
                ]
                if idx == 0:
                    pts.append((tx, ty, tz))
                elif idx in (1, 2):
                    pts.extend([(x_rise, y_rise, tz), (tx, ty, tz)])
                else:
                    pts.extend([(tx - 3, -10, tz), (tx - 2, -11, tz), (tx, ty, tz)])
                route_path(sc, pts, support=color, start_power=14, down_axis="z", force_end_rep=True)

    _wire_bcd2bin(a_keypads, bcd2bin_a, "a", "minecraft:blue_concrete")
    _wire_bcd2bin(b_keypads, bcd2bin_b, "b", "minecraft:cyan_concrete")

    op_drop_x = {}
    for idx, key in enumerate(op_keys):
        sc.set_tag(f"bus:op_core_{key}")
        sc.allow(f"bus:op_badge_{key}")
        sx, sy, sz = op_panel["out_ops"][key]
        x_odd = sx + 1
        op_drop_x[key] = x_odd
        z_x = 122 + 2 * idx
        route_path(sc, [
            (sx, sy, sz), (x_odd, sy, sz), (x_odd, sy, sz - 2),
            (x_odd, -42, sz - 2), (x_odd, -42, z_x), (x_odd, -46, z_x),
        ], support=op_colors[idx], start_power=14, down_axis="z")

    for idx, key in enumerate(["add", "sub", "mul"]):
        sc.set_tag(f"bus:op_mux_{key}")
        sc.allow(f"bus:op_core_{key}")
        z_x = 122 + 2 * idx
        tx, ty, tz = mux27["sel"][key]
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

    # op_sub -> g_neg.in_a (132, 1, 125) — flat 2-block via_up exit on X=130 -> step down to (132, 1, 125)
    sc.set_tag("bus:op_ctrl_sub")
    sc.allow("bus:op_core_sub")
    sc.allow("bus:op_mux_sub")
    route_path(sc, [
        (op_drop_x["sub"], -46, 124), (130, -46, 124), (130, -46, 122),
        (130, 2, 122), (130, 2, 124), (131, 1, 124), (132, 1, 124), (132, 1, 125),
    ], support="minecraft:cyan_concrete", start_power=14)

    # op_div -> g_div_valid.in_a (116, 1, 125) & g_err.in_a (124, 1, 125)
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
        (126, -46, 120), (124, -46, 120),
        (124, 2, 120), (124, 2, 123), (124, 1, 124), (124, 1, 125),
    ], support="minecraft:red_concrete", start_power=10)

    # =========================================================================
    # 5. BUS 3 & BUS 4: A_bin (Y=-52/-56) & B_bin (Y=-60/-64) -> ALL 4 ALUs!
    #    BCD2Bin_A/B now exit at Z = -62!
    #    A_bin crossbars at z_bar_a = -2 - 4*j (-2, -6, ..., -54) on Y=-56!
    #    B_bin crossbars at z_bar_b = -4 - 4*j (-4, -8, ..., -56) on Y=-64!
    #    DISJOINT Z BY 2 BLOCKS -> ZERO A_bin vs B_bin CROSSINGS!!
    # =========================================================================
    for j in range(14):
        z_bar_a = -2 - 4 * j                   # -2, -6, ..., -54 (all > -62 BCD2Bin exit!)
        z_bar_b = -4 - 4 * j                   # -4, -8, ..., -56 (all > -62 BCD2Bin exit!)

        # --- A_bin[j] ---
        sc.set_tag(f"bus:abin_trunk_{j}")
        ax, ay, az = bcd2bin_a["out_bits"][j]  # (10+4*j, -36, -62)
        x_mul_a = mul14["in_a"][j][0]          # -105 + 4*j
        x_div_a_lane = 172 + 2 * j             # 172 .. 198
        route_path(sc, [
            (ax, ay, az), (ax, ay, -60), (ax, -68, -60),
            (ax, -68, z_bar_a), (ax + 2, -68, z_bar_a),
            (ax + 2, -56, z_bar_a), (x_mul_a, -56, z_bar_a),
        ], support="minecraft:orange_concrete", start_power=14, down_axis="z")
        sc.set_tag(f"bus:abin_east_{j}")
        sc.allow(f"bus:abin_trunk_{j}")
        sc.rep(ax + 3, -56, z_bar_a, 1, 0, support="minecraft:orange_concrete")
        route_path(sc, [
            (ax + 4, -56, z_bar_a), (x_div_a_lane, -56, z_bar_a),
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

        # Tap 3: Mul14.in_a[j] = (-105+4*j, 9, 9)
        sc.set_tag(f"bus:abin_mul_{j}")
        sc.allow(f"bus:abin_trunk_{j}")
        tx, ty, tz = mul14["in_a"][j]
        route_path(sc, [
            (tx + 2, -56, z_bar_a), (tx, -56, z_bar_a), (tx, 8, z_bar_a),
            (tx, 8, 6), (tx, 9, 7), (tx, ty, tz),
        ], support="minecraft:orange_concrete", start_power=12, force_end_rep=True)

        # Tap 4: Div14.in_a[j] = (206, 4..68, z_a)
        sc.set_tag(f"bus:abin_div_{j}")
        sc.allow(f"bus:abin_east_{j}")
        tx, ty, tz = div14["in_a"][j]
        route_path(sc, [
            (x_div_a_lane - 2, -56, z_bar_a), (x_div_a_lane, -56, z_bar_a), (x_div_a_lane, -52, z_bar_a),
            (x_div_a_lane, -52, tz), (x_div_a_lane, ty, tz), (tx, ty, tz),
        ], support="minecraft:pink_concrete", start_power=12, force_end_rep=True)

        # --- B_bin[j] ---
        sc.set_tag(f"bus:bbin_trunk_{j}")
        bx, by, bz = bcd2bin_b["out_bits"][j]  # (114+4*j, -36, -62)
        x_mul_b_lane = -116 - 2 * j            # -116 .. -142 (gives >=3-block exit from via_up to tx-3=-113!)
        x_div_b = div14["in_b"][j][0]          # 211 + 4*j
        route_path(sc, [
            (bx, by, bz), (bx, by, -60), (bx, -60, -60),
            (bx, -60, z_bar_b), (bx, -64, z_bar_b), (x_mul_b_lane, -64, z_bar_b),
        ], support="minecraft:yellow_concrete", start_power=14, down_axis="z")
        sc.set_tag(f"bus:bbin_east_{j}")
        sc.allow(f"bus:bbin_trunk_{j}")
        route_path(sc, [
            (bx, -64, z_bar_b), (x_div_b, -64, z_bar_b),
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

        # Tap 3: Mul14.in_b[j] = (-110, 6..70, z_b)
        sc.set_tag(f"bus:bbin_mul_{j}")
        sc.allow(f"bus:bbin_trunk_{j}")
        tx, ty, tz = mul14["in_b"][j]
        route_path(sc, [
            (x_mul_b_lane + 2, -64, z_bar_b), (x_mul_b_lane, -64, z_bar_b), (x_mul_b_lane, -60, z_bar_b),
            (x_mul_b_lane, -60, tz), (x_mul_b_lane, ty - 2, tz),
            (tx - 3, ty - 2, tz), (tx - 1, ty, tz), (tx, ty, tz),
        ], support="minecraft:yellow_concrete", start_power=12, force_end_rep=True)

        # Tap 4: Div14.in_b[j] = (211+4*j, 9, 9)
        sc.set_tag(f"bus:bbin_div_{j}")
        sc.allow(f"bus:bbin_east_{j}")
        tx, ty, tz = div14["in_b"][j]
        route_path(sc, [
            (tx - 2, -64, z_bar_b), (tx, -64, z_bar_b), (tx, 8, z_bar_b),
            (tx, 8, 6), (tx, 9, 7), (tx, ty, tz),
        ], support="minecraft:red_concrete", start_power=12, force_end_rep=True)

    # =========================================================================
    # 6. BUS 5: All 4 ALU Outputs -> ALU_MUX27 (Strictly Ascending Towers Z=116,114,112,110!)
    #    Strict 2-layer PCB (Z-src, X-bar, Z-dst NEVER share a Y-plane when crossing!)
    #    AND Add14/Sub14/Mul14/Div14 use strictly nested Y-bands so towers NEVER pierce lower wires:
    #      - Div14 (tower at Z=110, Y_dst=13): Y_zsrc=-91, Y_x=-95, Y_zdst=-99 -> rises at Z=110 (runs -Z from 180 -> 110!)
    #      - Mul14 (tower at Z=112, Y_dst= 9): Y_zsrc=-79, Y_x=-83, Y_zdst=-87 -> rises at Z=112 (runs -Z from 180 -> 112!)
    #      - Sub14 (tower at Z=114, Y_dst= 5): Y_zsrc=-71, Y_x=-75, Y_zdst=-75? Use Y_x=-71, Y_zdst=-75!
    #        Wait: check Z=110, 112, 114, 116!
    #        If `Add` runs `+Z` from `Z=42..70` to `Z=116` on `Y=-67`, it passes THROUGH `Z=110, 112, 114` at `Y=-67` —
    #        WHICH IS ABOVE `Div(-99)`, `Mul(-87)`, `Sub(-75)` -> so `Div/Mul/Sub` towers rising at `Z=110, 112, 114`
    #        WOULD pierce `Add` at `Y=-67`!!
    #    INSTANT 1-LINE FIX (MONOTONIC LAYER ORDERING!):
    #      Put `Add14` on the **LOWEST** Z-dst layer (`Y=-99`), `Sub14` on `Y=-87`, `Mul14` on `Y=-75`, `Div14` on `Y=-67`?
    #      NO — even simpler! `Add14` approaches from **NORTH (`Z < 110`)**, while `Sub/Mul/Div` approach from **SOUTH (`Z > 116`)**!
    #      Check!
    #        - `Add14` runs `+Z` from `Z=42..70` to `Z=116` -> passes `Z=110, 112, 114`! So put `Add14` **BELOW** `Div/Mul/Sub`,
    #          OR put `Add14`'s X-crossbars at **`Z = 180..208`** (SOUTH too!) — WAIT A SECOND!!
    #          Check `Sub/Mul/Div` approaching from **SOUTH (`Z = 180`)** heading `-Z`:
    #            - `Add` stops at `Z = 116` (FIRST! Doesn't even reach `114, 112, 110`!)
    #            - `Sub` stops at `Z = 114` (passes `116` ONLY -> put `Sub` BELOW `Add`'s `Y_zdst` so `Add` tower starts ABOVE `Sub`!)
    #            - `Mul` stops at `Z = 112` (passes `116, 114` -> put `Mul` BELOW `Sub`!)
    #            - `Div` stops at `Z = 110` (passes `116, 114, 112` -> put `Div` BELOW `Mul`!)
    #          **CHECK THAT MONOTONIC THEOREM!!**
    #            - `Add` (`Z_rise = 116`): `Y_zdst = -67` -> rises at `116` from `-67` to `+1`!
    #            - `Sub` (`Z_rise = 114`): `Y_zdst = -75` -> passes UNDER `116` at `-75` (`-75 < -67`!!), rises at `114` from `-75` to `+5`!
    #            - `Mul` (`Z_rise = 112`): `Y_zdst = -87` -> passes UNDER `116, 114` at `-87` (`-87 < -75`!!), rises at `112` from `-87` to `+9`!
    #            - `Div` (`Z_rise = 110`): `Y_zdst = -99` -> passes UNDER `116, 114, 112` at `-99` (`-99 < -87`!!), rises at `110` from `-99` to `+13`!
    #          **ZERO TOWER-TO-WIRE INTERSECTIONS AT ALL!! NOT A SINGLE ONE!!**
    # =========================================================================
    # 6A. Add14 (15 wires) -> MUX27.in_add[0..14] (Y=1, Z=119)
    #     Runs cleanly NORTH-to-SOUTH at Y=-103 / -107 (strictly BELOW Div -99, Mul -87, Sub -75!)
    #     and rises at Z=116 (>114!) straight to Y=1!
    add_srcs = list(add14["out_sum"]) + [add14["out_cout"]]
    for k, (sx, sy, sz) in enumerate(add_srcs):
        sc.set_tag(f"bus:alu_add_{k}")
        tx, ty, tz = mux27["in_add"][k]        # (40+2*k, 1, 119)
        z_x = 268 - 2 * k                      # 268 .. 240 (south of Mul/Sub/Div <=232 & k1>k2 stops before k2 rises!)
        sx_eff = 68 if k == 14 else sx
        pts = [(sx, sy, sz)]
        if k == 14:
            pts.append((68, 1, 24))
        pts.extend([
            (sx_eff, 1, 40), (sx_eff, -103, 40), (sx_eff, -103, z_x), (sx_eff, -107, z_x),
        ])
        if sx_eff != tx:
            pts.extend([(tx, -107, z_x), (tx, -31, z_x)])
        else:
            pts.extend([(71, -107, z_x), (71, -31, z_x), (tx, -31, z_x)])
        pts.extend([(tx, -31, 116), (tx, ty, 116), (tx, ty, tz)])
        route_path(sc, pts, support="minecraft:lime_concrete", start_power=14, down_axis="z")

    # 6B. Sub14.out_mag[0..13] -> MUX27.in_sub[0..13] (Y=5, Z=119)
    #     k=0..2 jog east to 0-mod-4 lanes (96, 100, 104 -> disjoint from 2-mod-4 sx=94,98,102...)!
    for k in range(14):
        sc.set_tag(f"bus:alu_sub_{k}")
        sx, sy, sz = sub14["out_mag"][k]       # (82+4*k, -2, 99) -> 2 mod 4!
        tx, ty, tz = mux27["in_sub"][k]        # (40+2*k, 5, 119)
        z_x = 180 + 2 * k                      # 180 .. 206
        if k < 3:
            x_bypass = 96 + 4 * k              # 96, 100, 104 (0 mod 4 -> NEVER hits 2 mod 4 sx!)
            z_jog = 102 + 2 * k                # 102, 104, 106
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

    # 6C. Mul14.out_prod[0..26] -> MUX27.in_mul[0..26] (Y=9, Z=119)
    #     Uses Y_zsrc = -79, Y_x = -83, Y_zdst = -87 (strictly BELOW Sub Y=-75!)
    #     Sort West drops xd by Y ascending (lowest Y gets closest xd=-144, highest Y gets farthest xd=-170) -> ZERO West crossings!
    mul_west_order = sorted(range(14), key=lambda k: (mul14["out_prod"][k][1], k))
    mul_west_xd = {k: -144 - 2 * rank for rank, k in enumerate(mul_west_order)}
    for k in range(27):
        sc.set_tag(f"bus:alu_mul_{k}")
        sx, sy, sz = mul14["out_prod"][k]
        tx, ty, tz = mux27["in_mul"][k]        # (40+2*k, 9, 119)
        z_x = 180 + 2 * k                      # 180 .. 232
        if k < 14:
            xd = mul_west_xd[k]
            route_path(sc, [
                (sx, sy, sz), (xd, sy, sz), (xd, -79, sz),
                (xd, -79, z_x), (xd, -83, z_x), (tx, -83, z_x),
                (tx, -87, z_x), (tx, -87, 112), (tx, ty, 112), (tx, ty, tz),
            ], support="minecraft:orange_concrete", start_power=14, down_axis="z")
        else:
            route_path(sc, [
                (sx, sy, sz), (sx, sy, 154), (sx, -79, 154),
                (sx, -79, z_x), (sx, -83, z_x), (tx, -83, z_x),
                (tx, -87, z_x), (tx, -87, 112), (tx, ty, 112), (tx, ty, tz),
            ], support="minecraft:orange_concrete", start_power=14, down_axis="z")

    # 6D. Div14.out_q_raw[0..13] -> MUX27.in_div[0..13] (Y=13, Z=119)
    #     Uses Y_zsrc = -91, Y_x = -95, Y_zdst = -99 (strictly BELOW Mul Y=-87!)
    #     Sort East drops xd by Y ascending (lowest Y gets closest xd=272, highest Y gets farthest xd=298)!
    div_east_order = sorted(range(14), key=lambda k: (div14["out_q_raw"][k][1], k))
    div_east_xd = {k: 272 + 2 * rank for rank, k in enumerate(div_east_order)}
    for k in range(14):
        sc.set_tag(f"bus:alu_div_{k}")
        sx, sy, sz = div14["out_q_raw"][k]
        tx, ty, tz = mux27["in_div"][k]        # (40+2*k, 13, 119)
        xd = div_east_xd[k]
        z_x = 180 + 2 * k                      # 180 .. 206
        route_path(sc, [
            (sx, sy, sz), (xd, sy, sz), (xd, -91, sz),
            (xd, -91, z_x), (xd, -95, z_x), (tx, -95, z_x),
            (tx, -99, z_x), (tx, -99, 110), (tx, ty, 110), (tx, ty, tz),
        ], support="minecraft:red_concrete", start_power=14, down_axis="z")

    # =========================================================================
    # 7. CONTROL ISLAND WIRING (sub_neg, div0, sel_div_valid, disp_neg, disp_err)
    # =========================================================================
    sc.set_tag("bus:ctrl_sub_neg")
    nx, ny, nz = sub14["out_neg"]              # (140, 1, 32)
    route_path(sc, [
        (nx, ny, nz), (144, ny, nz), (144, ny, 122), (134, ny, 122), (134, ny, 125),
    ], support="minecraft:cyan_concrete", start_power=14)

    # div14.out_div0 (202, 73, 129) -> drop at X=168 to Y=5 (above ctrl_sub_neg Y=1!), drop to Y=1 at X=140!
    sc.set_tag("bus:ctrl_div0")
    sc.allow("mod:div14")
    dx0, dy0, dz0 = div14["out_div0"]          # (202, 73, 129)
    route_path(sc, [
        (dx0, dy0, dz0), (168, dy0, dz0), (168, 5, dz0),
        (168, 5, 118), (138, 5, 118), (138, 1, 118),
        (118, 1, 118), (118, 1, 125),
    ], support="minecraft:red_concrete", start_power=14, down_axis="z")
    sc.set_tag("bus:ctrl_div0_b")
    sc.allow("bus:ctrl_div0")
    route_path(sc, [
        (128, 1, 118), (128, 1, 122), (126, 1, 122), (126, 1, 125),
    ], support="minecraft:red_concrete", start_power=5, force_end_rep=True)

    # sel_div_valid (116, 1, 129) -> MUX27.sel['div'] = (38, 15, 121)
    sc.set_tag("bus:ctrl_sel_div")
    sc.allow("mod:ctrl")
    tx, ty, tz = mux27["sel"]["div"]
    route_path(sc, [
        (116, 1, 129), (116, 1, 134), (116, 2, 135),
        (116, 2, 137), (116, -46, 137), (26, -46, 137),
        (26, 14, 137), (26, 14, tz), (28, 14, tz), (29, 15, tz), (tx, ty, tz),
    ], support="minecraft:yellow_concrete", start_power=14, down_axis="z")

    # disp_neg (132, 1, 132) -> giant_minus.in_neg (26, 80, 358)
    # Run along East Alley X=146 at Y=0 -> Z=244 (north of disp_err at Z=248!)
    sc.set_tag("bus:ctrl_disp_neg")
    mx, my, mz = giant_minus["in_neg"]         # (26, 80, 358)
    route_path(sc, [
        (132, 1, 132), (132, 0, 133), (132, 0, 142),
        (146, 0, 142), (146, 0, 244), (mx, 0, 244),
        (mx, my, 244), (mx, my, mz),
    ], support="minecraft:cyan_concrete", start_power=14)

    # disp_err (124, 1, 132) -> giant_err.in_err (120, 80, 358)
    # Step to Y=4 (at Z=135 -> ABOVE disp_neg at Y=0!) to cross East Alley X=146 cleanly to X=150, then drop to Y=0!
    sc.set_tag("bus:ctrl_disp_err")
    ex, ey, ez = giant_err["in_err"]           # (120, 80, 358)
    route_path(sc, [
        (124, 1, 132), (124, 4, 135), (124, 4, 146),
        (150, 4, 146), (150, 0, 146), (150, 0, 248),
        (128, 0, 248), (128, ey, 248), (128, ey, 348), (ex, ey, 348), (ex, ey, ez),
    ], support="minecraft:red_concrete", start_power=14, down_axis="z")

    # =========================================================================
    # 8. BUS 6: ALU_MUX27.out[0..26] -> BinToBCD_27.in_bits[0..26]
    #    USES THE COMPLETELY EMPTY GROUND MEZZANINE Y_z = 17, Y_x = 21 (1 mod 4)!!
    #    ZERO crossings with ANY underground vault bus, saves 100+ blocks of vertical torch delay!
    #    X-crossbars at Z = -58 .. -110 (strictly NORTH of A_bin/B_bin -2..-56 and ABOVE BCD2Bin <= -10!)
    # =========================================================================
    floor_bits: dict[int, list[tuple[int, int]]] = {}
    for k in range(24):
        tx, ty, tz = b2d_27["in_bits"][k]
        floor_bits.setdefault(ty, []).append((tz, k))
    k_to_xlane = {}
    for ty, lst in floor_bits.items():
        lst.sort()  # smallest tz -> eastmost lane (-36)
        for rank, (_, k) in enumerate(lst):
            k_to_xlane[k] = -36 - 2 * rank     # -36, -38, -40, -42 (between Mul <=-53 and b2d >=5!)

    for k in range(27):
        sc.set_tag(f"bus:mux_b2d_{k}")
        sx, sy, sz = mux27["out"][k]           # (40+2*k, 1, 176)
        tx, ty, tz = b2d_27["in_bits"][k]
        if k >= 24:
            # 3 MSB bits at (6/8/10, 29, 9) -> z_x = -106, -108, -110
            z_x = -58 - 2 * k                  # -106, -108, -110
            route_path(sc, [
                (sx, sy, sz), (sx, sy, 178), (sx, 17, 178),
                (sx, 17, z_x), (sx, 21, z_x), (tx, 21, z_x),
                (tx, ty, z_x), (tx, ty, tz),
            ], support="minecraft:purple_concrete", start_power=14, force_end_rep=True)
        else:
            # k=0 (Floor 5, Y=89, HIGHEST) at z_x=-104 (northmost) -> k=23 (Floor 0, Y=29) at z_x=-58!
            z_x = -104 + 2 * k                 # -104 .. -58
            x_lane = k_to_xlane[k]             # -36, -38, -40, -42
            route_path(sc, [
                (sx, sy, sz), (sx, sy, 178), (sx, 17, 178),
                (sx, 17, z_x), (sx, 21, z_x), (x_lane, 21, z_x),
                (x_lane, ty, z_x), (x_lane, ty, tz), (tx, ty, tz),
            ], support="minecraft:purple_concrete", start_power=14, force_end_rep=True)

    # =========================================================================
    # 9. BUS 7: Div14.out_r[0..13] -> BinToBCD_14.in_bits[0..13] (Y = 65/69 Sky Alley!)
    # =========================================================================
    rem_floor_bits: dict[int, list[tuple[int, int]]] = {}
    for j in range(11):
        tx, ty, tz = b2d_14["in_bits"][j]
        rem_floor_bits.setdefault(ty, []).append((tz, j))
    rem_j_to_xlane = {}
    for ty, lst in rem_floor_bits.items():
        lst.sort(reverse=True)  # largest tz first -> eastmost lane (84)
        for rank, (_, j) in enumerate(lst):
            rem_j_to_xlane[j] = 84 - 2 * rank  # 84, 82, 80, 78

    for j in range(14):
        sc.set_tag(f"bus:divr_b2d_{j}")
        sx, sy, sz = div14["out_r"][j]         # (208+4*j, 65, 149)
        tx, ty, tz = b2d_14["in_bits"][j]
        z_bar = 152 + 2 * j                    # 152 .. 178 (in_len >= 3 from sz=149!)
        if j < 11:
            x_lane = rem_j_to_xlane[j]
            route_path(sc, [
                (sx, sy, sz), (sx, sy, z_bar), (sx, 69, z_bar),
                (x_lane, 69, z_bar), (x_lane, ty, z_bar),
                (x_lane, ty, tz), (tx, ty, tz),
            ], support="minecraft:magenta_concrete", start_power=14, down_axis="z", force_end_rep=True)
        else:
            x_lane = 72 + 2 * (j - 11)         # 72, 74, 76
            z_north = 3 + 2 * (j - 11)         # 3, 5, 7
            route_path(sc, [
                (sx, sy, sz), (sx, sy, z_bar), (sx, 69, z_bar),
                (x_lane, 69, z_bar), (x_lane, 29, z_bar),
                (x_lane, 29, z_north), (x_lane, 25, z_north),
                (tx, 25, z_north), (tx, ty, z_north), (tx, ty, tz),
            ], support="minecraft:magenta_concrete", start_power=14, down_axis="z", force_end_rep=True)

    # =========================================================================
    # 10. BUS 8: BinToBCD_27 (8 digits) -> Skybridge LZ Blanker -> BankRhi & BankRlo!
    #     BankRhi inputs at Z = 162 (`z_pla_shift = 136`), BankRlo inputs at Z = 234!
    #     Place lz_hero at Z = 112 (out_blank at Z = 120), disp_err rail at Z = 128 -> blank ends at Z = 130!
    #     Leaves Z = 136..160 wide open for BankRhi (Z_in = 162) & Z = 208..232 for BankRlo (Z_in = 234)!
    #     Use strict 2-layer sky-PCB for BankRhi & BankRlo (X-crossbars on Y_x = 112 + 4*idx,
    #     monotonic Z ordering for Rlo, and Y_z = 108/100 -> ZERO self-collisions!)!
    # =========================================================================
    sc.set_tag("mod:lz_hero")
    lz_hero = place_lz_blanker(sc, 6, 103, 108, num_digits=8, digit_pitch=8, blk="minecraft:white_concrete")

    for d in range(8):
        for b in range(4):
            sc.set_tag(f"bus:hero_sky_{d}_{b}")
            sx, sy, sz = b2d_27["out_digits"][d][b]  # (6+8*d+2*b, 89, 10)
            z_end = 126 if d >= 4 else 198
            route_path(sc, [
                (sx, sy, sz), (sx, 92, sz - 3), (sx, 92, 5),
                (sx, 100, 5), (sx, 100, z_end),
            ], support="minecraft:gold_block", start_power=14, force_end_rep=True)
        if d >= 1:
            sc.set_tag(f"bus:hero_nz_{d}")
            for b in range(4):
                sc.allow(f"bus:hero_sky_{d}_{b}")
                xb = 6 + 8 * d + 2 * b
                # 1-wide T-splitter: rep -> solid block strongly powers straight hero_sky AND wire on top!
                sc.rep(xb, 100, 101, 0, 1, support="minecraft:yellow_concrete")
                sc.set(xb, 100, 102, "minecraft:yellow_concrete")
                sc.wire(xb, 100, 103, support="minecraft:gold_block")
                sc.stair_y(xb, 101, 102, 104, 0, 1, support="minecraft:yellow_concrete")  # ends at z=105
                sc.wire(xb, 104, 106, support="minecraft:yellow_concrete")
                sc.rep(xb, 104, 107, 0, 1, support="minecraft:yellow_concrete")
            sc.wire_run(6 + 8 * d + 6, 104, 108, 6 + 8 * d, 108, support="minecraft:yellow_concrete")

    sc.set_tag("bus:hero_err_or")
    sc.allow("bus:ctrl_disp_err")
    route_path(sc, [
        (150, 0, 148), (150, 0, 150), (150, 108, 150), (150, 108, 124), (6, 108, 124),
    ], support="minecraft:red_concrete", start_power=12)

    hero_blank_end = {}
    for d in range(8):
        xd = 6 + 8 * d
        sc.set_tag(f"bus:hero_blank_{d}")
        sc.allow("bus:hero_err_or")
        if d >= 1:
            sc.wire_run(xd, 104, 116, xd, 122, support="minecraft:white_concrete")
            sc.rep(xd, 104, 123, 0, 1, support="minecraft:white_concrete")
        route_path(sc, [
            (xd, 108, 124), (xd, 104, 124), (xd, 104, 126),
        ], support="minecraft:red_concrete", start_power=10, down_axis="z", force_end_rep=True)
        hero_blank_end[d] = (xd, 104, 127)

    def _drop_sky_to_hero_bank(digit_indices, bank, prefix):
        z_in = bank["in_bcd"][0][0][2]
        for idx, d in enumerate(digit_indices):
            y_x = 112 + 8 * idx                # 112, 120, 128, 136
            y_z = y_x + 4                      # 116, 124, 132, 140
            z_drop = z_in - 12 + 3 * idx       # z_in - 12, -9, -6, -3
            for w in range(5):
                sc.set_tag(f"bus:{prefix}_{idx}_{w}")
                w_slot = 0 if w == 4 else (w + 1)  # w=4 (Y=104) rises NORTHMOST so it never passes w=0..3 via_ups!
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
                    sx = bx + 1                # ODD X (7+8*d)
                    sy = 104
                    tx, ty, tz = bank["in_blank"][idx]
                    if abs(sx - tx) == 1:
                        sx = 70                # clear of all hero_sky bits (<=68) & >=2-block leg to tx=64!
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
                sc.stair_y(xb, 55, 124, 58, 0, 1, support="minecraft:magenta_concrete")  # ends at z=127
                sc.wire(xb, 58, 128, support="minecraft:magenta_concrete")
                sc.rep(xb, 58, 129, 0, 1, support="minecraft:magenta_concrete")
            sc.wire_run(90 + 8 * d + 6, 58, 130, 90 + 8 * d, 130, support="minecraft:magenta_concrete")

    sc.set_tag("bus:rem_fblank")
    sc.allow("mod:ctrl")
    rx, ry, rz = rem_force_blank_out
    route_path(sc, [
        (rx, ry, rz), (rx, 2, rz + 1), (rx, 2, 144),
        (142, 2, 144), (142, 62, 144), (90, 62, 144),
    ], support="minecraft:magenta_concrete", start_power=14)

    rem_blank_end = {}
    for d in range(4):
        xd = 90 + 8 * d
        x_bl = 124 + 2 * d                     # 124, 126, 128, 130 (> 120 max BCD lane!)
        z_bl = 152 - 2 * d                     # d=3 (eastmost 130) at 146 (northmost), d=0 (124) at 152 (southmost)!
        sc.set_tag(f"bus:rem_blank_{d}")
        sc.allow("bus:rem_fblank")
        if d >= 1:
            sc.wire_run(xd, 58, 138, xd, 142, support="minecraft:purple_concrete")
            sc.rep(xd, 58, 143, 0, 1, support="minecraft:purple_concrete")
        route_path(sc, [
            (xd, 62, 144), (xd, 58, 144), (xd, 58, z_bl), (x_bl, 58, z_bl), (x_bl, 58, 158),
        ], support="minecraft:magenta_concrete", start_power=10, down_axis="z", force_end_rep=True)
        rem_blank_end[d] = (x_bl, 58, 159)

    z_in_rem = bank_rem["in_bcd"][0][0][2]     # Z_FACE - 62 = 318
    rem_lane_spec = [
        (38, -2, z_in_rem - 12, z_in_rem - 4),  # idx=0 (d=3, target Y=34)
        (42,  0, z_in_rem - 8,  z_in_rem - 2),  # idx=1 (d=2, target Y=42)
        (38, +2, z_in_rem - 8,  z_in_rem - 4),  # idx=2 (d=1, target Y=50)
        (42, +2, z_in_rem - 10, z_in_rem - 6),  # idx=3 (d=0, target Y=58)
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
        z_base = 182 if y_run == 38 else 202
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
            z_drop_init = 161 if w < 4 else 164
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
    # 12. MONUMENTAL ARCHITECTURAL FRAMING, OBSERVATION DECK & GLOWING SIGNS
    # =========================================================================
    if with_decor:
        sc.drc_enabled = False
        def safe_fill(x1, y1, z1, x2, y2, z2, blk):
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    for z in range(min(z1, z2), max(z1, z2) + 1):
                        if (x, y, z) not in sc.blocks:
                            sc.blocks[(x, y, z)] = blk

        # Observation Deck & Console Walkway (Z = Z_CONSOLE .. Z_CONSOLE + 24, Y = 20)
        safe_fill(-4, 20, Z_CONSOLE, 156, 20, Z_CONSOLE + 24, "minecraft:smooth_quartz")
        safe_fill(-4, 20, Z_CONSOLE, 156, 20, Z_CONSOLE + 2, "minecraft:polished_deepslate")
        safe_fill(66, 20, Z_CONSOLE + 3, 86, 20, Z_CONSOLE + 21, "minecraft:sea_lantern")
        safe_fill(-4, 21, Z_CONSOLE + 24, 156, 21, Z_CONSOLE + 24, "minecraft:quartz_slab[type=bottom]")
        safe_fill(-4, 21, Z_CONSOLE, -4, 21, Z_CONSOLE + 24, "minecraft:quartz_slab[type=bottom]")
        safe_fill(156, 21, Z_CONSOLE, 156, 21, Z_CONSOLE + 24, "minecraft:quartz_slab[type=bottom]")

        # Monumental Giant Display Wall Backdrop & Gold Frame (Z = Z_FACE)
        safe_fill(10, 52, Z_FACE, 146, 132, Z_FACE, "minecraft:deepslate_tiles")
        safe_fill(10, 132, Z_FACE, 146, 133, Z_FACE, "minecraft:gold_block")
        safe_fill(10, 51, Z_FACE, 146, 52, Z_FACE, "minecraft:gold_block")
        safe_fill(10, 52, Z_FACE, 11, 132, Z_FACE, "minecraft:gold_block")
        safe_fill(145, 52, Z_FACE, 146, 132, Z_FACE, "minecraft:gold_block")
        safe_fill(22, 100, Z_FACE, 134, 100, Z_FACE, "minecraft:sea_lantern")
        safe_fill(22, 104, Z_FACE, 134, 104, Z_FACE, "minecraft:sea_lantern")
        sc.sign(35, 128, Z_FACE + 1, "south", ["INPUT  A", "0000 - 9999"])
        sc.sign(76, 128, Z_FACE + 1, "south", ["OPERATOR", "+  -  x  /"])
        sc.sign(111, 128, Z_FACE + 1, "south", ["INPUT  B", "0000 - 9999"])
        sc.sign(76, 90, Z_FACE + 1, "south", ["RESULT  (8 DIGITS)", "MAX: 99,980,001"])
        sc.sign(48, 62, Z_FACE + 1, "south", ["REMAINDER", "(DIV ONLY)"])
        sc.sign(76, 22, Z_CONSOLE + 2, "south", ["MC 26.3 PURE REDSTONE", "4-DIGIT CALCULATOR", "100% SOLID-STATE", "ZERO PISTONS / CMD"])
        sc.drc_enabled = True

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
    }
    return sc, meta


def run_drc_report(sc: DRCSchematic) -> bool:
    print(f"Total blocks: {len(sc.blocks):,}")
    minx, miny, minz, maxx, maxy, maxz = sc.bounds()
    wmin = sc.world_pos(minx, miny, minz)
    wmax = sc.world_pos(maxx, maxy, maxz)
    print(f"Local bounds: ({minx}, {miny}, {minz}) .. ({maxx}, {maxy}, {maxz})  "
          f"Size: {maxx-minx+1} x {maxy-miny+1} x {maxz-minz+1}")
    print(f"World bounds: {wmin} .. {wmax}")
    print(f"DRC conflicts: {len(sc.conflicts)}")
    if sc.conflicts:
        cats = {}
        for pos, a, b in sc.conflicts:
            ca = "_".join(a.split("_")[:2]) if a.startswith("bus:") else a
            cb = "_".join(b.split("_")[:2]) if b.startswith("bus:") else b
            cats.setdefault((ca, cb), []).append((pos, a, b))
        for (ca, cb), items in sorted(cats.items(), key=lambda kv: -len(kv[1]))[:25]:
            print(f"  {len(items):4d}x  [{ca}] <-> [{cb}]  e.g. {items[0][0]} ({items[0][1]} vs {items[0][2]})")
        return False
    print("DRC PASSED WITH ZERO CROSS-NET COLLISIONS!!")
    return True


def export_final_datapack(sc: DRCSchematic, meta: dict, server_install: bool = True):
    tx, ty, tz = meta["tp_pos"]
    extra_funcs = {
        "tp": [
            f"tp @s {tx} {ty} {tz} 180 -18",
            'say [RS-CALC] Teleported to Front Console Deck! Press 0-9 for A/B and + - x / or AC.',
        ]
    }
    post_cmds = [
        f'say [RS-CALC] Run /function rscalc:tp to teleport to the console ({tx}, {ty}, {tz})!',
    ]
    out_dir = "/home/antigravity/redstone_calc/rscalc_26_3_datapack"
    zip_path = "/home/antigravity/redstone_calc/rscalc_26_3_datapack.zip"
    funcs = sc.export_datapack(
        out_dir, namespace="rscalc", func_name="build",
        zip_path=zip_path, restore_block_drops=True,
        extra_funcs=extra_funcs, post_commands=post_cmds,
    )
    print(f"Exported datapack: {zip_path} ({os.path.getsize(zip_path):,} bytes, {len(funcs)} functions)")
    if server_install:
        srv_dp = "/home/antigravity/redstone_calc/mc_server/world/datapacks/rscalc"
        sc.export_datapack(
            srv_dp, namespace="rscalc", func_name="build",
            restore_block_drops=False, extra_funcs=extra_funcs, post_commands=post_cmds,
        )
        print(f"Installed clean datapack into live MC 26.3 server: {srv_dp}")
    return zip_path


def run_live_e2e_verification(sc: DRCSchematic, meta: dict, skip_build: bool = False):
    import time
    from mc_rcon import MCRcon

    with MCRcon() as r:
        print("\n=== LIVE MINECRAFT 26.3 END-TO-END VERIFICATION ===")
        if not skip_build:
            print("Reload:", r.cmd("reload"))
            t0 = time.time()
            print("Build:", r.cmd("function rscalc:build"))
            print(f"Build executed in {time.time() - t0:.1f}s")
        else:
            print("RCON connected:", r.cmd("list"))
        if not skip_build:
            r.tick_sprint(1200)
        else:
            r.tick_sprint(100)

        def press_button(local_pos, restore_blk="minecraft:blue_concrete"):
            wx, wy, wz = sc.world_pos(*local_pos)
            r.cmd(f"setblock {wx} {wy} {wz} minecraft:redstone_block")
            r.tick_sprint(20)
            r.cmd(f"setblock {wx} {wy} {wz} {restore_blk}")
            r.tick_sprint(30)

        def press_ac():
            press_button(meta["op_panel"]["btn_triggers"]["ac"], "minecraft:red_concrete")

        def enter_number(kp_list, val: int, blk: str):
            s = f"{val:04d}"
            for idx in range(4):
                d = int(s[idx])
                press_button(kp_list[idx]["btn_triggers"][d], blk)

        def select_op(op_key: str):
            colors = {"add": "minecraft:lime_concrete", "sub": "minecraft:cyan_concrete",
                      "mul": "minecraft:orange_concrete", "div": "minecraft:red_concrete"}
            press_button(meta["op_panel"]["btn_triggers"][op_key], colors[op_key])

        def read_all_displays():
            s_a = read_display_bank_str(r, sc, meta["bank_a"])
            s_b = read_display_bank_str(r, sc, meta["bank_b"])
            s_rhi = read_display_bank_str(r, sc, meta["bank_r_hi"])
            s_rlo = read_display_bank_str(r, sc, meta["bank_r_lo"])
            s_rem = read_display_bank_str(r, sc, meta["bank_rem"])
            neg = r.read_lamp(*sc.world_pos(*meta["giant_minus"]["lamp_probe"]))
            err = r.read_lamp(*sc.world_pos(*meta["giant_err"]["lamp_probe"]))
            ops = [k for k, p in meta["op_badges"]["lamp_probes"].items()
                   if r.read_lamp(*sc.world_pos(*p))]
            return {
                "A": s_a, "B": s_b, "op": ops,
                "res": s_rhi + s_rlo, "rem": s_rem, "neg": neg, "err": err,
            }

        press_ac()
        r.tick_sprint(1400)

        test_suite = [
            (0,    "add", 0,    1400, "       0", 0, 0, "    "),
            (1234, "add", 5678, 1400, "    6912", 0, 0, "    "),
            (9999, "add", 9999, 1400, "   19998", 0, 0, "    "),
            (5678, "sub", 1234, 1400, "    4444", 0, 0, "    "),
            (1234, "sub", 5678, 1400, "    4444", 1, 0, "    "),
            (9999, "sub", 9999, 1400, "       0", 0, 0, "    "),
            (0,    "sub", 9999, 1400, "    9999", 1, 0, "    "),
            (0,    "mul", 9999, 2000, "       0", 0, 0, "    "),
            (1234, "mul", 5678, 2000, " 7006652", 0, 0, "    "),
            (9999, "mul", 9999, 2000, "99980001", 0, 0, "    "),
            (9999, "div", 1,    2600, "    9999", 0, 0, "   0"),
            (9876, "div", 123,  2600, "      80", 0, 0, "  36"),
            (1234, "div", 5678, 2600, "       0", 0, 0, "1234"),
            (1234, "div", 0,    2600, "        ", 0, 1, "    "),
        ]

        op_sym = {"add": "+", "sub": "-", "mul": "x", "div": "/"}
        passed = 0
        for a, op, b, ticks, exp_res, exp_neg, exp_err, exp_rem in test_suite:
            enter_number(meta["a_keypads"], a, "minecraft:blue_concrete")
            select_op(op)
            enter_number(meta["b_keypads"], b, "minecraft:cyan_concrete")
            r.tick_sprint(ticks)
            got = read_all_displays()
            ok = (
                got["A"] == f"{a:04d}"
                and got["B"] == f"{b:04d}"
                and got["op"] == [op]
                and got["res"] == exp_res
                and got["neg"] == exp_neg
                and got["err"] == exp_err
                and got["rem"] == exp_rem
            )
            tag = "OK" if ok else "FAIL"
            sign_ch = "-" if got["neg"] else " "
            err_tag = " [ERR]" if got["err"] else ""
            rem_tag = f" R='{got['rem']}'" if got["rem"].strip() else ""
            print(f"  {a:04d} {op_sym[op]} {b:04d} -> "
                  f"Echo=({got['A']},{got['op']},{got['B']}) "
                  f"Display={sign_ch}'{got['res']}'{err_tag}{rem_tag} [{tag}]")
            if not ok:
                print(f"    EXPECTED: A='{a:04d}' op=['{op}'] B='{b:04d}' "
                      f"res='{exp_res}' neg={exp_neg} err={exp_err} rem='{exp_rem}'")
                sys.exit(1)
            passed += 1

        press_ac()
        r.tick_sprint(1400)
        got = read_all_displays()
        assert got["A"] == "0000" and got["B"] == "0000" and got["op"] == ["add"] and got["res"] == "       0"
        print(f"  Final [AC] -> Echo=({got['A']},{got['op']},{got['B']}) Display='{got['res']}' [OK]")
        print(f"\nALL {passed}/{len(test_suite)} + AC END-TO-END LIVE MC 26.3 CALCULATOR TESTS PASSED 100%!!")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--drc"
    sc, meta = build_full_calculator(with_decor=True)
    ok = run_drc_report(sc)
    if mode == "--drc":
        sys.exit(0 if ok else 1)
    assert ok, "Fix DRC conflicts before exporting!"
    if mode == "--test-only":
        run_live_e2e_verification(sc, meta, skip_build=True)
        sys.exit(0)
    export_final_datapack(sc, meta, server_install=True)
    if mode == "--verify":
        run_live_e2e_verification(sc, meta)
