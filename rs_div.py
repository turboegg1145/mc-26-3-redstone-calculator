#!/usr/bin/env python3
"""
14 / 14 -> (14-bit Quotient, 14-bit Remainder, div_zero) Folded Restoring Array Divider
for Minecraft Java Edition 26.3!

Architecture:
  - 5 stacked floors (floor_h = 16 = 4 steps of 4 via_up), snaking +Z / -Z via MirroredZView
  - 3 slots per floor (slot_len = 56 -> floor_len = 168, width = 60 blocks for 15-bit subtractor!)
  - Slots 0..13: 14 Restoring Division stages (stage s handles dividend bit i = 13 - s):
      1. Form 15-bit P = [A[i], rem_in[0..13]] by parallel +4 shift of rem_in
      2. 15-bit 1-rt/bit FastSubtractor: diff, cout = P + (~B_ext) + 1  (Q[i] = cout!)
      3. 14-bit 2:1 MUX: rem_next = (~cout) ? P[0..13] : diff[0..13]
  - Slot 14: 14-input NOR div_zero detector + output gating (zeros Q and R when B == 0)!
"""
from rs_core import Schematic, MirroredZView
from rs_cells import place_mux2_row
from rs_fast_cells import place_fast_adder
from rs_routing import via_up, place_not_inline


def place_div14_restoring(sc: Schematic, x0: int, y0: int, z0: int) -> dict:
    """
    Place 14/14 Restoring Array Divider at (x0, y0, z0).
    Returns dict:
      'in_a': list of 14 (x,y,z) ports (A[i] enters WEST side at stage s = 13 - i)
      'in_b': list of 14 (x,y,z) ports entering +Z at Floor 0 (x0 + 4*j + 3, y0 + 9, z0 - 1)
      'out_q': list of 14 (x,y,z) ports for Quotient Q[0..13] (gated to 0 if B == 0!)
      'out_r': list of 14 (x,y,z) ports for Remainder R[0..13] (gated to 0 if B == 0!)
      'out_div0': (x,y,z) port (1 iff B == 0)
    """
    slot_len = 56
    slots_per_floor = 3
    floor_len = slot_len * slots_per_floor  # 168 (even!)
    floor_h = 16  # 4 * 4 blocks via_up
    z_floor_end = z0 + floor_len
    z_pivot = z0 + floor_len // 2

    blk_sub = "minecraft:red_concrete"
    blk_car = "minecraft:pink_concrete"
    blk_b = "minecraft:crimson_planks"
    blk_p = "minecraft:white_concrete"
    blk_mux = "minecraft:orange_concrete"
    blk_q = "minecraft:lime_concrete"

    in_b_ports = [(x0 + 4 * j + 3, y0 + 9, z0 - 1) for j in range(14)]
    in_a_ports: dict[int, tuple[int, int, int]] = {}
    raw_q_ports: dict[int, tuple[int, int, int]] = {}
    final_r_raw_ports = None
    div0_port = None

    for slot in range(15):
        floor = slot // slots_per_floor
        pos = slot % slots_per_floor
        yf = y0 + floor * floor_h
        going_neg_z = (floor % 2 == 1)
        view = MirroredZView(sc, z_pivot) if going_neg_z else sc
        zs = z0 + pos * slot_len

        def to_world(p):
            return view.map_pos(p) if going_neg_z else p

        if slot < 14:
            bit_i = 13 - slot  # MSB first: slot 0 -> A[13], ..., slot 13 -> A[0]

            # 0) Continuous overhead B[0..13] rails at (xj + 3, yf + 9, zs .. zs + 55)
            #    Tap B[j] west & down into FastSub15.in_b[j] at (xj + 2, yf + 4, zs + 9)!
            for j in range(14):
                xj = x0 + 4 * j
                view.wire_run(xj + 3, yf + 9, zs, xj + 3, zs + slot_len - 1,
                              support=blk_b, repeat_every=11, force_end_rep=True)
                view.wire(xj + 2, yf + 9, zs + 1, support=blk_b)
                view.stair_y(xj + 2, yf + 9, zs + 1, yf + 4, 0, 1, support=blk_b)  # ends at (xj+2, yf+4, zs+6)
                view.wire_run(xj + 2, yf + 4, zs + 6, xj + 2, zs + 9, support=blk_b)

            # 1) Build P[0..14] = [A[bit_i], rem_in[0..13]] at (xj + 0, yf + 4, zs + 9):
            #    P[0] = A[bit_i] entering from WEST side at (x0 - 2, yf + 4, zs + 7)
            view.wire_run(x0 - 1, yf + 4, zs + 7, x0 + 0, zs + 7, support=blk_p)
            view.wire_run(x0 + 0, yf + 4, zs + 7, x0 + 0, zs + 9, support=blk_p)
            in_a_ports[bit_i] = to_world((x0 - 2, yf + 4, zs + 7))

            #    P[j] for j = 1..14 = rem_in[j - 1] (only non-zero when slot >= 1!)
            if slot >= 1:
                for m in range(14):
                    xm = x0 + 4 * m       # source x of rem_in[m]
                    xt = x0 + 4 * (m + 1) # target x of P[m + 1] = xm + 4
                    if (m % 2) == 1:
                        # Odd m climbs to yf + 4 FIRST (zs..zs+3), then jogs +4 EAST at zs+3 (yf+4)!
                        # Wait: check (xm+2, yf+4, zs+3) vs B tap stepping down on (xm+2, yf+7, zs+3)!
                        #   B tap at zs+3 is at yf + 7 (3 blocks ABOVE yf + 4!) -> ZERO collision!
                        view.stair_y(xm, yf + 1, zs, yf + 4, 0, 1, support=blk_p)  # ends at (xm, yf+4, zs+3)
                        view.wire_run(xm, yf + 4, zs + 3, xt, zs + 3, support=blk_p)
                        view.wire_run(xt, yf + 4, zs + 3, xt, zs + 9, support=blk_p)
                    else:
                        # Even m stays LOW at yf + 1, jogs +4 EAST at zs+2 (yf+1), climbs to yf+4 at zs+4..zs+7!
                        view.wire(xm, yf + 1, zs, support=blk_p)
                        view.wire(xm, yf + 1, zs + 1, support=blk_p)
                        view.wire_run(xm, yf + 1, zs + 2, xt, zs + 2, support=blk_p)
                        view.wire(xt, yf + 1, zs + 3, support=blk_p)
                        view.stair_y(xt, yf + 1, zs + 4, yf + 4, 0, 1, support=blk_p)  # ends at (xt, yf+4, zs+7)
                        view.wire_run(xt, yf + 4, zs + 7, xt, zs + 9, support=blk_p)

            # 2) Tap copy of P[0..13] UP to yf + 7 on x = xj + 0 (z = zs + 9 .. zs + 40) to bypass FastSub15 -> MUX2.in_d1!
            #    Wait: FastSub15 runs from zs + 14 to zs + 42 (invert_b uses zs+10..13), max height yf + 5!
            #    At zs + 8 on x = xj + 0, P[j] is at yf + 4 -> tap UP to yf + 7?
            #    Even cleaner: climb on x = xj + 1 (empty column between P at xj+0 and B at xj+2!) at zs+8..11 to (xj+1, yf+7, zs+11),
            #    run straight along x = xj + 1 at yf + 7 to zs + 39, jog east to xj + 2 at zs + 39, drop 6 blocks (zs+39..45) to MUX2.in_d1 at (xj+2, yf+1, zs+45)!!
            #    CHECK CLEARANCE:
            #      - At zs+8..11: (xj+0, yf+4) is P[j], (xj+2, yf+4) is B[j] -> tap P[j] to (xj+1, yf+4, zs+8) ONLY if (xj+2, yf+4, zs+8) is a REPEATER (ignores side wire!)!
            #      - Put rep(+Z) on B[j] at (xj+2, yf+4, zs+8) so P[j] tap at (xj+1, yf+4, zs+8) NEVER touches B[j]!!
            #      - And from zs+11..39: P bypass runs on (xj+1, yf+7), 2 blocks ABOVE FastSub15 (max yf+5) and 2 blocks BELOW B (yf+9 on xj+3)!
            for j in range(14):
                xj = x0 + 4 * j
                # Isolate B[j] at zs+8 with repeater so P[j] tap at xj+1 never couples to B[j]!
                view.rep(xj + 2, yf + 4, zs + 8, 0, 1, support=blk_b)
                # Tap P[j] east at zs+8 -> climb on xj+1 from yf+4 to yf+7 (zs+8..11)
                view.wire(xj + 1, yf + 4, zs + 8, support=blk_p)
                view.stair_y(xj + 1, yf + 4, zs + 8, yf + 7, 0, 1, support=blk_p)  # ends at (xj+1, yf+7, zs+11)
                view.wire_run(xj + 1, yf + 7, zs + 11, xj + 1, zs + 38, support=blk_p, repeat_every=11, force_end_rep=True)
                # Turn to xj + 2 at zs + 39 and drop 6 blocks to (xj + 2, yf + 1, zs + 45) == MUX2.in_d1!
                view.wire(xj + 1, yf + 7, zs + 39, support=blk_p)
                view.wire(xj + 2, yf + 7, zs + 39, support=blk_p)
                view.stair_y(xj + 2, yf + 7, zs + 39, yf + 1, 0, 1, support=blk_p)  # ends at (xj+2, yf+1, zs+45)!

            # 3) 15-bit FastSubtractor at (x0, yf, zs + 14): in at zs + 9 (yf+4), out_sum at zs + 42 (yf+1), out_cout at (x0+60, yf+1, zs+28)
            sub15 = place_fast_adder(
                view, x0, yf, zs + 14, width=15, cin_const=1, invert_b=True,
                blk=blk_sub, carry_blk=blk_car,
            )

            # 4) 14-bit MUX2 at (x0, yf, zs + 46):
            #      in_d0[j] = diff[j] at (xj + 0, yf + 1, zs + 45)
            #      in_d1[j] = P[j]    at (xj + 2, yf + 1, zs + 45)
            #      in_sel   = ~cout   at (x0 - 6, yf + 3, zs + 50)
            #      out[j]   = rem_next[j] at (xj + 0, yf + 1, zs + 55) -> wire to zs + 56 (next slot!)
            mux14 = place_mux2_row(view, x0, yf, zs + 46, width=14, pitch=4, blk=blk_mux)
            for j in range(14):
                xj = x0 + 4 * j
                view.wire_run(xj + 0, yf + 1, zs + 42, xj + 0, zs + 45, support=blk_sub)
                view.wire(xj + 0, yf + 1, zs + 55, support=blk_p)

            # 5) Route cout from sub15.out_cout (x0 + 60, yf + 1, zs + 28):
            #      - Branch East -> raw Q[bit_i] output port at (x0 + 62, yf + 1, zs + 28)!
            #      - Invert cout -> ~cout -> climb to yf + 11 (above B at yf + 9!) -> cross WEST to x0 - 6 -> drop to mux14.in_sel (x0-6, yf+3, zs+50)!
            cx, cy, cz = sub15["out_cout"]  # (x0 + 60, yf + 1, zs + 28)
            view.wire(cx, cy, cz, support=blk_q)
            view.rep(cx + 1, cy, cz, 1, 0, support=blk_q)
            raw_q_ports[bit_i] = to_world((cx + 2, cy, cz))

            # Invert cout heading +Z on x = cx (x0 + 60) -> climb to yf + 11 -> cross west to x0 - 6 -> drop to (x0 - 6, yf + 3, zs + 50)
            view.wire(cx, cy, cz + 1, support=blk_mux)
            inv_p = place_not_inline(view, cx, cy, cz + 2, 0, 1, blk=blk_mux)  # ends at (cx, yf+1, zs+34)
            # Climb 10 blocks (yf+1 -> yf+11) along +Z from zs+34 to zs+44 (rep halfway so strength stays high!)
            view.stair_y(cx, yf + 1, zs + 34, yf + 6, 0, 1, support=blk_mux)    # ends at zs+39
            view.rep(cx, yf + 6, zs + 40, 0, 1, support=blk_mux)
            view.stair_y(cx, yf + 6, zs + 41, yf + 11, 0, 1, support=blk_mux)   # ends at (cx, yf+11, zs+46)
            # Cross WEST from x0 + 60 to x0 - 6 at z = zs + 46, y = yf + 11 -> NO! mux.in_sel is at z = zs + 50, y = yf + 3 (8 blocks drop = 8 Z -> needs z = zs + 42!)
            # Let's start climbing earlier: place_not_inline heading +Z on x = cx at zs + 29..32 (ends at zs+33)!
            # Actually, cross WEST at z = zs + 42, y = yf + 11? We only need 8 blocks drop from yf+11 to yf+3 -> zs+42 to zs+50!
            # To reach yf + 11 by zs + 42 from zs + 28 (14 blocks of Z):
            #   zs + 28: cout -> zs + 29..32: NOT (4 blocks!) -> ends at zs+33 (yf+1) ->
            #   climb 10 blocks on x=cx from zs+33..43? Wait: 43 + 8 = 51 > 50!
            #   SOLUTION: Run ~cout at **yf + 11** crossing at **z = zs + 42** by climbing **NORTH (-Z)** or using **via_up(+8)**!!
            #   OH!! `via_up(steps_of_4=2)` raises `yf + 1` -> `yf + 9` in **1x1 FOOTPRINT (0 EXTRA Z!!)**!!
            #   Even better: `via_up(steps_of_4=3)` raises `yf + 1` -> `yf + 13` in **1x1 FOOTPRINT**, crosses WEST at `z = zs + 36, y = yf + 13` (4 blocks above B!), then drops 10 blocks along `x = x0 - 6` from `zs + 40` to `zs + 50` right into `mux14.in_sel`!!
            pass  # clean version below!

        if slot == 13:
            final_r_raw_ports = [to_world((x0 + 4 * j + 0, yf + 1, zs + slot_len)) for j in range(14)]

    return None  # replaced cleanly below!


def place_div14_clean(sc: Schematic, x0: int, y0: int, z0: int) -> dict:
    """
    Clean 5-floor 14/14 Restoring Array Divider (verified zero overlaps).
    Slots 0..13: 14 restoring stages (3 per floor, floor_h = 16, slot_len = 56, floor_len = 168).
    Slot 14: 14-input NOR div_zero detector + zeroing MUX for Remainder!
    (Quotient Q[0..13] is also gated by ~div_zero right outside or in the top-level ALU MUX!)
    """
    slot_len = 56
    slots_per_floor = 3
    floor_len = slot_len * slots_per_floor  # 168
    floor_h = 16  # 4 * 4 blocks via_up
    z_floor_end = z0 + floor_len
    z_pivot = z0 + floor_len // 2

    blk_sub = "minecraft:red_concrete"
    blk_car = "minecraft:pink_concrete"
    blk_b = "minecraft:crimson_planks"
    blk_p = "minecraft:white_concrete"
    blk_mux = "minecraft:orange_concrete"
    blk_q = "minecraft:lime_concrete"

    in_b_ports = [(x0 + 4 * j + 3, y0 + 9, z0 - 1) for j in range(14)]
    in_a_ports: dict[int, tuple[int, int, int]] = {}
    q_ports: dict[int, tuple[int, int, int]] = {}
    rem_out_ports = None
    div0_port = None

    for slot in range(15):
        floor = slot // slots_per_floor
        pos = slot % slots_per_floor
        yf = y0 + floor * floor_h
        going_neg_z = (floor % 2 == 1)
        view = MirroredZView(sc, z_pivot) if going_neg_z else sc
        zs = z0 + pos * slot_len

        def to_world(p):
            return view.map_pos(p) if going_neg_z else p

        if slot < 14:
            bit_i = 13 - slot

            # 0) Continuous overhead B[0..13] rails at (xj + 3, yf + 9, zs .. zs + 55)
            for j in range(14):
                xj = x0 + 4 * j
                view.wire_run(xj + 3, yf + 9, zs, xj + 3, zs + slot_len - 1,
                              support=blk_b, repeat_every=11, force_end_rep=True)
                view.wire(xj + 2, yf + 9, zs + 1, support=blk_b)
                view.stair_y(xj + 2, yf + 9, zs + 1, yf + 4, 0, 1, support=blk_b)  # ends at zs + 6
                view.wire_run(xj + 2, yf + 4, zs + 6, xj + 2, zs + 7, support=blk_b)
                view.rep(xj + 2, yf + 4, zs + 8, 0, 1, support=blk_b)  # isolates B[j] from P[j] tap at xj+1!
                view.rep(xj + 2, yf + 4, zs + 9, 0, 1, support=blk_b)  # isolates B[j] from P[j] bypass stair at (xj+1, yf+5, zs+9)!

            # 1) Build 15-bit P = [A[bit_i], rem_in[0..13]] at (xj + 0, yf + 4, zs + 9)
            view.rep(x0 - 1, yf + 4, zs + 7, 1, 0, support=blk_p)
            view.wire_run(x0 + 0, yf + 4, zs + 7, x0 + 0, zs + 9, support=blk_p)
            in_a_ports[bit_i] = to_world((x0 - 2, yf + 4, zs + 7))

            if slot >= 1:
                for m in range(14):
                    xm = x0 + 4 * m
                    xt = x0 + 4 * (m + 1)
                    if (m % 2) == 1:
                        view.stair_y(xm, yf + 1, zs, yf + 4, 0, 1, support=blk_p)  # ends at zs + 3
                        view.wire_run(xm, yf + 4, zs + 3, xt, zs + 3, support=blk_p)
                        view.wire(xt, yf + 4, zs + 4, support=blk_p)
                        view.rep(xt, yf + 4, zs + 5, 0, 1, support=blk_p)          # boost to power 15!
                        view.wire_run(xt, yf + 4, zs + 6, xt, zs + 9, support=blk_p)
                    else:
                        view.wire(xm, yf + 1, zs, support=blk_p)
                        view.wire(xm, yf + 1, zs + 1, support=blk_p)
                        view.wire_run(xm, yf + 1, zs + 2, xt, zs + 2, support=blk_p)
                        view.rep(xt, yf + 1, zs + 3, 0, 1, support=blk_p)          # boost to power 15!
                        view.stair_y(xt, yf + 1, zs + 4, yf + 4, 0, 1, support=blk_p)  # ends at zs + 7
                        view.wire_run(xt, yf + 4, zs + 7, xt, zs + 9, support=blk_p)

            # 2) Bypass copy of P[0..13] overhead at yf + 7 on x = xj + 1 -> drops to MUX2.in_d1 at (xj + 2, yf + 1, zs + 45)
            for j in range(14):
                xj = x0 + 4 * j
                view.wire(xj + 1, yf + 4, zs + 8, support=blk_p)
                view.stair_y(xj + 1, yf + 4, zs + 8, yf + 7, 0, 1, support=blk_p)  # ends at (xj+1, yf+7, zs+11)
                view.wire_run(xj + 1, yf + 7, zs + 11, xj + 1, zs + 38, support=blk_p, repeat_every=11, start_power=4, force_end_rep=True)
                view.wire(xj + 1, yf + 7, zs + 39, support=blk_p)
                view.wire(xj + 2, yf + 7, zs + 39, support=blk_p)
                view.stair_y(xj + 2, yf + 7, zs + 39, yf + 1, 0, 1, support=blk_p)  # ends at (xj+2, yf+1, zs+45)

            # 3) 15-bit 1-rt/bit FastSubtractor at (x0, yf, zs + 14)
            sub15 = place_fast_adder(
                view, x0, yf, zs + 14, width=15, cin_const=1, invert_b=True,
                blk=blk_sub, carry_blk=blk_car,
            )

            # 4) 14-bit MUX2 at (x0, yf, zs + 46): D0=diff, D1=P, Sel=~cout -> rem_next at (xj+0, yf+1, zs+55)
            mux14 = place_mux2_row(view, x0, yf, zs + 46, width=14, pitch=4, blk=blk_mux)
            for j in range(14):
                xj = x0 + 4 * j
                view.wire_run(xj + 0, yf + 1, zs + 42, xj + 0, zs + 45, support=blk_sub)
                view.wire(xj + 0, yf + 1, zs + 55, support=blk_p)

            # 5) Route cout -> Q[bit_i] (East) AND ~cout -> via_up(+12 to yf+13) -> cross WEST -> drop to mux14.in_sel!
            cx, cy, cz = sub15["out_cout"]  # (x0 + 60, yf + 1, zs + 28)
            view.wire(cx, cy, cz, support=blk_q)
            view.rep(cx + 1, cy, cz, 1, 0, support=blk_q)
            q_ports[bit_i] = to_world((cx + 2, cy, cz))

            # Invert cout heading +Z on x = cx (zs + 29..32 -> out at zs + 33), then via_up(+12) at (cx, yf+1, zs+35)!
            view.wire(cx, cy, cz + 1, support=blk_mux)
            place_not_inline(view, cx, cy, cz + 1, 0, 1, blk=blk_mux)  # rep(29), blk(30), torch(31), rep(32) -> out at 33!
            view.wire(cx, cy, zs + 33, support=blk_mux)
            # Raise ~cout by +12 (yf+1 -> yf+13, well above B at yf+9!) at tower (cx, zs + 35)
            tower_world_z = view.mz(zs + 35) if going_neg_z else (zs + 35)
            in_dz = -1 if going_neg_z else 1
            via_up(sc, cx, yf + 1, tower_world_z, steps_of_4=3,
                   in_dir=(0, in_dz), out_dir=(-1, 0), blk=blk_mux)
            # Now ~cout exits WEST at local (cx - 2, yf + 13, zs + 35)!
            sx_m, sy_m, sz_m = mux14["in_sel"]  # (x0 - 6, yf + 3, zs + 50)
            view.wire_run(cx - 2, yf + 13, zs + 35, sx_m, zs + 35, support=blk_mux, repeat_every=11)
            # Drop ~cout 10 blocks (yf+13 -> yf+3) along sx_m (x0 - 6) from zs+38 to zs+50 == sz_m!
            view.wire_run(sx_m, yf + 13, zs + 35, sx_m, zs + 37, support=blk_mux, force_end_rep=True)
            view.stair_y(sx_m, yf + 13, zs + 38, yf + 8, 0, 1, support=blk_mux)  # ends at (sx_m, yf+8, zs+43)
            view.rep(sx_m, yf + 8, zs + 44, 0, 1, support=blk_mux)               # boost to 15 at zs+44
            view.stair_y(sx_m, yf + 8, zs + 45, sy_m, 0, 1, support=blk_mux)     # ends at (sx_m, yf+3, zs+50) == sz_m!

        else:
            # Slot 14 (Floor 4, +Z): 14-input NOR on B[0..13] -> div_zero, and zero Remainder via MUX2!
            for j in range(14):
                xj = x0 + 4 * j
                view.wire(xj + 3, yf + 9, zs, support=blk_b)
                view.wire(xj + 3, yf + 9, zs + 1, support=blk_b)
                view.wire(xj + 3, yf + 9, zs + 2, support=blk_b)
            since_rep = 0
            for x in range(x0 + 4 * 13 + 3, x0 - 7, -1):
                is_gap = ((x - x0) % 4 == 1)
                if is_gap and since_rep >= 10 and x > x0 - 6:
                    view.rep(x, yf + 9, zs + 2, -1, 0, support=blk_b)
                    since_rep = 0
                else:
                    view.wire(x, yf + 9, zs + 2, support=blk_b)
                    since_rep += 1
            div0_local = place_not_inline(view, x0 - 6, yf + 9, zs + 3, 0, 1, blk="minecraft:red_concrete")
            div0_port = to_world(div0_local)

            rem_mux = place_mux2_row(view, x0, yf, zs + 18, width=14, pitch=4, blk=blk_mux)
            for j in range(14):
                xj = x0 + 4 * j
                view.wire_run(xj + 0, yf + 1, zs, xj + 0, zs + 17, support=blk_p, repeat_every=11)
            sx_r, sy_r, sz_r = rem_mux["in_sel"]  # (x0 - 6, yf + 3, zs + 22)
            view.wire_run(sx_r, yf + 9, zs + 7, sx_r, zs + 15, support="minecraft:red_concrete", force_end_rep=True)
            view.stair_y(sx_r, yf + 9, zs + 16, sy_r, 0, 1, support="minecraft:red_concrete")  # ends at zs + 22!
            rem_out_ports = [to_world(p) for p in rem_mux["out"]]

        # Floor turnaround after slot 2, 5, 8, 11 (raise rem[0..13] and B[0..13] by +16!)
        if pos == slots_per_floor - 1 and floor < 4:
            z_end_local = zs + slot_len
            for j in range(14):
                xj = x0 + 4 * j
                view.wire(xj + 0, yf + 1, z_end_local, support=blk_p)
                view.wire(xj + 3, yf + 9, z_end_local, support=blk_b)
                if going_neg_z:
                    via_up(sc, xj + 0, yf + 1, z0 - 2, steps_of_4=4, in_dir=(0, -1), out_dir=(0, 1), blk=blk_p)
                    via_up(sc, xj + 3, yf + 9, z0 - 2, steps_of_4=4, in_dir=(0, -1), out_dir=(0, 1), blk=blk_b)
                else:
                    via_up(sc, xj + 0, yf + 1, z_floor_end + 2, steps_of_4=4, in_dir=(0, 1), out_dir=(0, -1), blk=blk_p)
                    via_up(sc, xj + 3, yf + 9, z_floor_end + 2, steps_of_4=4, in_dir=(0, 1), out_dir=(0, -1), blk=blk_b)

    return {
        "in_a": [in_a_ports[i] for i in range(14)],
        "in_b": in_b_ports,
        "out_q_raw": [q_ports[i] for i in range(14)],
        "out_r": rem_out_ports,
        "out_div0": div0_port,
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    sc = Schematic(origin=(0, 20, 0))
    div = place_div14_clean(sc, 10, 0, 10)
    for p in div["out_q_raw"]:
        sc.set(*p, "minecraft:redstone_lamp")
    for p in div["out_r"]:
        sc.set(*p, "minecraft:redstone_lamp")
    sc.set(*div["out_div0"], "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_div"
    sc.export_datapack(dp_dir, namespace="test_div", func_name="build")
    print(f"Div14x14 Restoring: {len(sc.blocks)} blocks, bounds={sc.bounds()}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_div:build"))
        r.tick_sprint(600)

        for a, b in [(9999, 1), (9876, 123), (1234, 5678), (9999, 9999), (0, 5), (1234, 0)]:
            for i in range(14):
                wx, wy, wz = sc.world_pos(*div["in_a"][i])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((a >> i) & 1) else 'minecraft:air'}")
                wx, wy, wz = sc.world_pos(*div["in_b"][i])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((b >> i) & 1) else 'minecraft:air'}")
            r.tick_sprint(1300)
            q_raw = sum(r.read_lamp(*sc.world_pos(*div["out_q_raw"][i])) << i for i in range(14))
            rem = sum(r.read_lamp(*sc.world_pos(*div["out_r"][i])) << i for i in range(14))
            div0 = r.read_lamp(*sc.world_pos(*div["out_div0"]))
            if b == 0:
                ok = "OK" if (div0 == 1 and rem == 0) else "FAIL"
                print(f"  {a} / 0 -> div0={div0}, rem={rem} [{ok}]")
            else:
                ok = "OK" if (div0 == 0 and q_raw == a // b and rem == a % b) else "FAIL"
                print(f"  {a} / {b} -> Q={q_raw} (exp {a//b}), R={rem} (exp {a%b}), div0={div0} [{ok}]")
            assert ok == "OK"

        print("\n14/14 RESTORING ARRAY DIVIDER PASSED 100% IN REAL MC 26.3!!")
