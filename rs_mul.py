#!/usr/bin/env python3
"""
14x14 -> 27-Bit Folded Multi-Floor Carry-Save Array Multiplier (CSA) for Minecraft 26.3!
Architecture:
  - 5 stacked floors (floor height 16 = 4 steps of 4 via_up), snaking +Z / -Z via MirroredZView
  - 3 slots per floor (46 blocks each -> 138 blocks long, 56 blocks wide!)
  - Slot 0: Row 0 (initial partial product A[j] & B[0])
  - Slots 1..13: 13 Carry-Save Adder rows (each computes pp = A[j] & B[i], shifts prev_S, runs FullAdder)
  - Slot 14: Final 14-bit 1-rt/bit FastRippleAdder summing (S[1..13], 0) + C[0..13] -> prod[14..26]!
  - Total propagation delay: ~5-7 seconds for 9999 * 9999 = 99,980,001!
"""
from rs_core import Schematic, MirroredZView
from rs_cells import place_full_adder
from rs_fast_cells import place_fast_adder
from rs_routing import via_up


def _place_pp_bar(view, x0: int, yf: int, zs: int, blk_a: str, blk_b: str, blk_pp: str):
    """
    Shared partial-product generator for all 14 bits j=0..13 at slot start `zs`:
      - A[j] runs overhead along +Z at (x0 + 4*j + 3, yf + 9, zs .. zs + 45)
      - B_i rail runs across +X at (x0 .. x0 + 55, yf + 6, zs + 7), wall torches drop ~B_i to (xj+1, yf+4, zs+8)
      - Tap A[j] west & down to sub-comp at (xj + 2, yf + 4, zs + 8) -> outputs pp[j] = A[j] & B_i at (xj+2, yf+4, zs+9)!
    Returns local B_i input port (x0 - 2, yf + 6, zs + 7).
    """
    x_end = x0 + 4 * 13 + 3

    # B_i rail along +X at y = yf + 6 (solid at yf + 5), z = zs + 7
    # Wall torches attach at x = x0 + 4*j + 1, so x = x0 + 4*j + 3 is always torch-free for repeaters!
    view.rep(x0 - 1, yf + 6, zs + 7, 1, 0, support=blk_b)
    since_rep = 0
    for x in range(x0, x_end + 1):
        view.set(x, yf + 5, zs + 7, blk_b)
        is_gap = ((x - x0) % 4 == 3)
        if is_gap and since_rep >= 10 and x < x_end:
            view.rep(x, yf + 6, zs + 7, 1, 0, support=blk_b)
            since_rep = 0
        else:
            view.wire(x, yf + 6, zs + 7, support=blk_b)
            since_rep += 1

    for j in range(14):
        xj = x0 + 4 * j
        # Continuous overhead A[j] rail on x = xj + 3, y = yf + 9 across the entire 46-block slot!
        view.wire_run(xj + 3, yf + 9, zs, xj + 3, zs + 45, support=blk_a, repeat_every=11, force_end_rep=True)
        # Tap A[j] west at zs + 1 -> step down 5 blocks to (xj + 2, yf + 4, zs + 6) -> rep at zs + 7 -> sub-comp at zs + 8!
        view.wire(xj + 2, yf + 9, zs + 1, support=blk_a)
        view.stair_y(xj + 2, yf + 9, zs + 1, yf + 4, 0, 1, support=blk_a)  # ends at (xj + 2, yf + 4, zs + 6)
        view.rep(xj + 2, yf + 4, zs + 7, 0, 1, support=blk_a)
        view.comp(xj + 2, yf + 4, zs + 8, 0, 1, mode="subtract", support=blk_pp)  # A[j] & ~(~B_i) = A[j] & B_i!
        # Wall torch ~B_i attached to (xj + 1, yf + 5, zs + 7) sticking south at (xj + 1, yf + 5, zs + 8)
        view.wall_torch(xj + 1, yf + 5, zs + 8, 0, 1)
        view.wire(xj + 1, yf + 4, zs + 8, support=blk_b)  # strength 15 into west side of sub-comp!
        view.wire(xj + 2, yf + 4, zs + 9, support=blk_pp)

    return (x0 - 2, yf + 6, zs + 7)


def place_mul14_csa(sc: Schematic, x0: int, y0: int, z0: int) -> dict:
    """
    Place 14x14 -> 27-bit Carry-Save Array Multiplier at (x0, y0, z0).
    Returns dict with:
      'in_a': list of 14 (x,y,z) ports entering +Z at floor 0 (x0 + 4*j + 3, y0 + 9, z0 - 1)
      'in_b': list of 14 (x,y,z) ports on WEST side (x = x0 - 2) for B[0..13]
      'out_prod': list of 27 (x,y,z) ports for prod[0..26]
    """
    slot_len = 46
    slots_per_floor = 3
    floor_len = slot_len * slots_per_floor  # 138 (even!)
    floor_h = 16  # 4 * 4 blocks vertical spacing per floor (via_up steps_of_4 = 4)
    z_floor_end = z0 + floor_len
    z_pivot = z0 + floor_len // 2

    blk_a = "minecraft:orange_concrete"
    blk_b = "minecraft:yellow_concrete"
    blk_pp = "minecraft:amber_concrete" if False else "minecraft:gold_block"
    blk_fa = "minecraft:orange_concrete"
    blk_fa2 = "minecraft:terracotta"
    blk_s = "minecraft:white_concrete"
    blk_c = "minecraft:light_gray_concrete"

    in_a_ports = [(x0 + 4 * j + 3, y0 + 9, z0 - 1) for j in range(14)]
    in_b_ports: dict[int, tuple[int, int, int]] = {}
    prod_ports: dict[int, tuple[int, int, int]] = {}

    for slot in range(15):
        floor = slot // slots_per_floor
        pos = slot % slots_per_floor
        yf = y0 + floor * floor_h
        going_neg_z = (floor % 2 == 1)
        view = MirroredZView(sc, z_pivot) if going_neg_z else sc
        zs = z0 + pos * slot_len

        def to_world(p):
            return view.map_pos(p) if going_neg_z else p

        if slot == 0:
            # Row 0: compute S[j] = A[j] & B[0], C[j] = 0
            b0_local = _place_pp_bar(view, x0, yf, zs, blk_a, blk_b, blk_fa)
            in_b_ports[0] = to_world(b0_local)
            for j in range(14):
                xj = x0 + 4 * j
                # Drop pp[j] from (xj+2, yf+4, zs+9) -> jog west to xj+0 at zs+10 -> step down to (xj+0, yf+1, zs+13) -> run to zs+45!
                view.wire(xj + 2, yf + 4, zs + 10, support=blk_s)
                view.wire(xj + 1, yf + 4, zs + 10, support=blk_s)
                view.wire(xj + 0, yf + 4, zs + 10, support=blk_s)
                view.stair_y(xj + 0, yf + 4, zs + 10, yf + 1, 0, 1, support=blk_s)  # ends at zs + 13
                view.wire_run(xj + 0, yf + 1, zs + 13, xj + 0, zs + 45, support=blk_s, repeat_every=11, start_power=8, force_end_rep=True)
            # Note: C[0..13] are all 0 on Row 0 (no wire needed until Row 1!)

        elif 1 <= slot <= 13:
            # Carry-Save Row `i = slot`
            b_local = _place_pp_bar(view, x0, yf, zs, blk_a, blk_b, blk_fa)
            in_b_ports[slot] = to_world(b_local)

            # Tap prev_S[0] (at x0+0, yf+1, zs) out WEST as prod[slot - 1]!
            view.wire(x0 + 0, yf + 1, zs, support=blk_s)
            view.rep(x0 - 1, yf + 1, zs, -1, 0, support=blk_s)
            prod_ports[slot - 1] = to_world((x0 - 2, yf + 1, zs))

            for j in range(14):
                xj = x0 + 4 * j
                # 1) Route pp[j] from (xj+2, yf+4, zs+9) -> west to xj+0 at zs+10 -> drop to (xj+0, yf+3, zs+11) -> FA.in_a at zs+15!
                view.wire(xj + 2, yf + 4, zs + 10, support=blk_fa)
                view.wire(xj + 1, yf + 4, zs + 10, support=blk_fa)
                view.wire(xj + 0, yf + 4, zs + 10, support=blk_fa)
                view.wire(xj + 0, yf + 3, zs + 11, support=blk_fa)
                view.wire_run(xj + 0, yf + 3, zs + 11, xj + 0, zs + 15, support=blk_fa, start_power=8)

                # 2) Route prev_C[j] from (xj+2, yf+1, zs) -> drop 3 blocks to yf-2 at zs+3 -> run under HA1 to zs+26 -> climb 4 blocks to FA.in_cin at (xj+2, yf+2, zs+30)!
                if slot >= 2:  # Row 1 has prev_C == 0
                    view.stair_y(xj + 2, yf + 1, zs, yf - 2, 0, 1, support=blk_c)  # ends at zs + 3
                    view.wire_run(xj + 2, yf - 2, zs + 3, xj + 2, zs + 25, support=blk_c, repeat_every=10, start_power=11, force_end_rep=True)
                    view.stair_y(xj + 2, yf - 2, zs + 26, yf + 2, 0, 1, support=blk_c)  # ends at (xj+2, yf+2, zs+30) == FA.in_cin!

                # 3) Route prev_S[j+1] (for j < 13) from (xj+4, yf+1, zs) -> jog -2 in X at zs+5 to (xj+2, yf+1, zs+5) -> wait till zs+12 -> climb to (xj+2, yf+3, zs+14..15) == FA.in_b!
                if j < 13:
                    view.wire_run(xj + 4, yf + 1, zs, xj + 4, zs + 5, support=blk_s)
                    view.wire(xj + 3, yf + 1, zs + 5, support=blk_s)
                    view.wire(xj + 2, yf + 1, zs + 5, support=blk_s)
                    view.wire_run(xj + 2, yf + 1, zs + 5, xj + 2, zs + 12, support=blk_s, repeat_every=6, start_power=7, force_end_rep=True)
                    view.stair_y(xj + 2, yf + 1, zs + 13, yf + 3, 0, 1, support=blk_s)  # ends at zs + 15!

                # 4) Place FullAdder at (xj, yf, zs + 16): outputs next_S at (xj+0, yf+1, zs+46), next_C at (xj+2, yf+1, zs+46)!
                place_full_adder(view, xj, yf, zs + 16, blk=blk_fa, blk2=blk_fa2)

        else:
            # Slot 14 (Floor 4, +Z): Final 14-bit FastRippleAdder summing (S[1..13], 0) + C[0..13] -> prod[14..26]!
            # Tap prev_S[0] (x0+0, yf+1, zs) out WEST as prod[13]!
            view.wire(x0 + 0, yf + 1, zs, support=blk_s)
            view.rep(x0 - 1, yf + 1, zs, -1, 0, support=blk_s)
            prod_ports[13] = to_world((x0 - 2, yf + 1, zs))

            # Place 14-bit FastRippleAdder at (x0, yf, zs + 14): expects in_a at (xj+0, yf+4, zs+13), in_b at (xj+2, yf+4, zs+13)!
            fin_add = place_fast_adder(
                view, x0, yf, zs + 14, width=14, cin_const=0, invert_b=False,
                blk="minecraft:orange_concrete", carry_blk="minecraft:yellow_concrete",
            )
            for j in range(14):
                xj = x0 + 4 * j
                # prev_C[j] at (xj+2, yf+1, zs) -> climb to yf+4 at zs+3..6 -> wait: keep clear of prev_S[j+1] jogging at zs+8!
                # Climb prev_C[j] FIRST at zs..zs+3 to (xj+2, yf+4, zs+3) -> runs straight at yf+4 to fin_add.in_b at zs+13!
                view.stair_y(xj + 2, yf + 1, zs, yf + 4, 0, 1, support=blk_c)  # ends at zs+3 (yf+4)
                view.wire_run(xj + 2, yf + 4, zs + 3, xj + 2, zs + 13, support=blk_c)

                # prev_S[j+1] (for j < 13) at (xj+4, yf+1, zs) -> shift -4 in X to (xj+0, yf+4, zs+13) == fin_add.in_a!
                # Even j stays at yf+1 (jogs at zs+5); Odd j drops to yf-2 (jogs at zs+3) so adjacent j NEVER touch!
                if j < 13:
                    if (j % 2) == 0:
                        view.wire_run(xj + 4, yf + 1, zs, xj + 4, zs + 5, support=blk_s)
                        view.wire_run(xj + 4, yf + 1, zs + 5, xj + 0, zs + 5, support=blk_s)
                        view.wire(xj + 0, yf + 1, zs + 6, support=blk_s)
                        view.rep(xj + 0, yf + 1, zs + 7, 0, 1, support=blk_s)
                        view.wire(xj + 0, yf + 1, zs + 8, support=blk_s)
                        view.stair_y(xj + 0, yf + 1, zs + 9, yf + 4, 0, 1, support=blk_s)  # ends at zs+12 (yf+4)
                        view.wire(xj + 0, yf + 4, zs + 13, support=blk_s)
                    else:
                        view.stair_y(xj + 4, yf + 1, zs, yf - 2, 0, 1, support=blk_s)      # ends at zs+3 (yf-2)
                        view.wire_run(xj + 4, yf - 2, zs + 3, xj + 0, zs + 3, support=blk_s)
                        view.wire(xj + 0, yf - 2, zs + 4, support=blk_s)
                        view.rep(xj + 0, yf - 2, zs + 5, 0, 1, support=blk_s)
                        view.stair_y(xj + 0, yf - 2, zs + 6, yf + 4, 0, 1, support=blk_s)  # ends at zs+12 (yf+4)
                        view.wire(xj + 0, yf + 4, zs + 13, support=blk_s)

            # Final adder outputs prod[14..26] (13 bits: out_sum[0..12]; note max 9999*9999 = 99,980,001 < 2^27 so bit 27 is always 0!)
            for k in range(13):
                prod_ports[14 + k] = to_world(fin_add["out_sum"][k])

        # Floor turnaround: if last slot of floor and not final floor, raise S[0..13], C[0..13], and A[0..13] by +16!
        if pos == slots_per_floor - 1 and floor < 4:
            z_end_local = zs + slot_len  # == z_floor_end
            for j in range(14):
                xj = x0 + 4 * j
                # S[j] at xj + 0 (yf+1 -> yf+17), C[j] at xj + 2 (yf+1 -> yf+17), A[j] at xj + 3 (yf+9 -> yf+25)
                view.wire(xj + 0, yf + 1, z_end_local, support=blk_s)
                view.wire(xj + 2, yf + 1, z_end_local, support=blk_c)
                view.wire(xj + 3, yf + 9, z_end_local, support=blk_a)
                if going_neg_z:
                    # World z_end_local == z0; signal going -Z -> turnaround tower at z0 - 2 (S,C) and z0 - 2 (A: different X!)
                    via_up(sc, xj + 0, yf + 1, z0 - 2, steps_of_4=4, in_dir=(0, -1), out_dir=(0, 1), blk=blk_s)
                    via_up(sc, xj + 2, yf + 1, z0 - 2, steps_of_4=4, in_dir=(0, -1), out_dir=(0, 1), blk=blk_c)
                    via_up(sc, xj + 3, yf + 9, z0 - 2, steps_of_4=4, in_dir=(0, -1), out_dir=(0, 1), blk=blk_a)
                else:
                    # World z_end_local == z_floor_end; signal going +Z -> turnaround tower at z_floor_end + 2!
                    via_up(sc, xj + 0, yf + 1, z_floor_end + 2, steps_of_4=4, in_dir=(0, 1), out_dir=(0, -1), blk=blk_s)
                    via_up(sc, xj + 2, yf + 1, z_floor_end + 2, steps_of_4=4, in_dir=(0, 1), out_dir=(0, -1), blk=blk_c)
                    via_up(sc, xj + 3, yf + 9, z_floor_end + 2, steps_of_4=4, in_dir=(0, 1), out_dir=(0, -1), blk=blk_a)

    return {
        "in_a": in_a_ports,
        "in_b": [in_b_ports[i] for i in range(14)],
        "out_prod": [prod_ports[i] for i in range(27)],
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    sc = Schematic(origin=(0, 20, 0))
    mul = place_mul14_csa(sc, 10, 0, 10)
    for p in mul["out_prod"]:
        sc.set(*p, "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_mul"
    sc.export_datapack(dp_dir, namespace="test_mul", func_name="build")
    print(f"Mul14x14 CSA: {len(sc.blocks)} blocks, bounds={sc.bounds()}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_mul:build"))
        r.tick_sprint(350)

        for a, b in [(0, 0), (1, 9999), (12, 34), (1234, 5678), (9999, 9999)]:
            for i in range(14):
                wx, wy, wz = sc.world_pos(*mul["in_a"][i])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((a >> i) & 1) else 'minecraft:air'}")
                wx, wy, wz = sc.world_pos(*mul["in_b"][i])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((b >> i) & 1) else 'minecraft:air'}")
            r.tick_sprint(650)
            got = sum(r.read_lamp(*sc.world_pos(*mul["out_prod"][i])) << i for i in range(27))
            exp = a * b
            ok = "OK" if got == exp else "FAIL"
            print(f"  {a} * {b} = {got:,} (exp {exp:,}) [{ok}]")
            assert ok == "OK"

        print("\n14x14 -> 27-BIT CSA MULTIPLIER (UP TO 99,980,001!) PASSED 100% IN REAL MC 26.3!!")
