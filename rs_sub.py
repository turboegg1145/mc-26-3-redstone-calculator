#!/usr/bin/env python3
"""
14-Bit Sign-Magnitude Subtractor (A - B -> neg, |A - B|) for Minecraft 26.3!
Uses 1-rt/bit FastRippleAdders + verified 14-bit 2:1 MUX:
  1. D, cout = A + (~B) + 1   (cout == 1 iff A >= B)
  2. neg_D   = (~D) + 1       (while +D bypasses overhead on x = xi + 2)
  3. |A - B| = MUX2(D0=neg_D, D1=+D, Sel=cout)
  4. neg     = ~cout
"""
from rs_core import Schematic
from rs_cells import place_mux2_row
from rs_fast_cells import place_fast_adder
from rs_routing import place_not_inline


def place_sub14_sign_mag(sc: Schematic, x0: int, y0: int, z0: int) -> dict:
    """
    Place 14-bit Sign-Magnitude Subtractor at (x0, y0, z0).
    Inputs (4-block pitch, entering +Z):
      in_a[i] at (x0 + 4*i + 0, y0 + 4, z0 - 5)
      in_b[i] at (x0 + 4*i + 2, y0 + 4, z0 - 5)
    Outputs (4-block pitch, exiting +Z):
      out_mag[i] at (x0 + 4*i + 0, y0 - 2, z0 + 89)  (height y0 - 2)
      out_neg    at (x0 + 60, y0 + 1, z0 + 22)       (1 iff A < B)
    """
    # Stage 1: D, cout = A + (~B) + 1
    sub1 = place_fast_adder(
        sc, x0, y0, z0, width=14, cin_const=1, invert_b=True,
        blk="minecraft:yellow_concrete", carry_blk="minecraft:orange_concrete",
    )

    # Stage 2: neg_D = (~D) + 1 using FastRippleAdder at y0 - 3, z0 + 42
    #   sub1 outputs D[i] at (xi + 0, y0 + 1, z0 + 28)
    #   neg_add expects in_a at (xi + 0, y0 + 1, z0 + 41) (since (y0-3) + 4 = y0 + 1!)
    neg_add = place_fast_adder(
        sc, x0, y0 - 3, z0 + 42, width=14, cin_const=1, invert_b=False,
        blk="minecraft:orange_concrete", carry_blk="minecraft:yellow_concrete",
    )

    # Stage 3: 14-bit MUX2 at y0 - 3, z0 + 80
    #   neg_add outputs neg_D[i] at (xi + 0, y0 - 2, z0 + 70) -> feeds MUX2.in_d0 at (xi + 0, y0 - 2, z0 + 79)!
    #   +D bypasses overhead at y0 + 6 on x = xi + 2, drops down to (xi + 2, y0 - 2, z0 + 79) -> MUX2.in_d1!
    mux = place_mux2_row(
        sc, x0, y0 - 3, z0 + 80, width=14, pitch=4, blk="minecraft:yellow_concrete"
    )

    for i in range(14):
        xi = x0 + 4 * i
        # D[i] arrives at (xi + 0, y0 + 1, z0 + 28)
        sc.wire(xi + 0, y0 + 1, z0 + 28, support="minecraft:yellow_concrete")
        sc.wire(xi + 0, y0 + 1, z0 + 29, support="minecraft:yellow_concrete")
        # Branch A: invert D[i] -> ~D[i] into neg_add.in_a[i] at z0 + 41
        sc.wire(xi + 0, y0 + 1, z0 + 30, support="minecraft:yellow_concrete")
        sc.wire(xi + 0, y0 + 1, z0 + 31, support="minecraft:yellow_concrete")
        sc.wire(xi + 0, y0 + 1, z0 + 32, support="minecraft:yellow_concrete")
        sc.wire(xi + 0, y0 + 1, z0 + 33, support="minecraft:yellow_concrete")
        place_not_inline(sc, xi + 0, y0 + 1, z0 + 34, 0, 1, blk="minecraft:orange_concrete")  # ends at z0 + 38
        sc.wire_run(xi + 0, y0 + 1, z0 + 38, xi + 0, z0 + 41, support="minecraft:orange_concrete")

        # Branch B: tap +D[i] east at z0 + 29 -> climb on x = xi + 2 to y0 + 6 (z0+30..35), run straight over neg_add!
        #   Note: neg_add occupies y0 - 3 .. y0 + 2 (max y = y0 + 2!), so y0 + 6 is 4 full blocks clear!
        sc.wire(xi + 1, y0 + 1, z0 + 29, support="minecraft:yellow_concrete")
        sc.wire(xi + 2, y0 + 1, z0 + 29, support="minecraft:yellow_concrete")
        sc.rep(xi + 2, y0 + 1, z0 + 30, 0, 1, support="minecraft:yellow_concrete")
        sc.stair_y(xi + 2, y0 + 1, z0 + 31, y0 + 6, 0, 1, support="minecraft:yellow_concrete")  # ends at z0 + 36
        sc.wire_run(xi + 2, y0 + 6, z0 + 36, xi + 2, z0 + 70, support="minecraft:yellow_concrete", repeat_every=11, start_power=9, force_end_rep=True)
        # Drop from y0 + 6 down to y0 - 2 (8 blocks: z0+71..79!) -> enters MUX2.in_d1 at (xi+2, y0-2, z0+79)!
        sc.stair_y(xi + 2, y0 + 6, z0 + 71, y0 - 2, 0, 1, support="minecraft:yellow_concrete")  # ends at z0 + 79!

        # Connect neg_add.out_sum (xi + 0, y0 - 2, z0 + 70) -> MUX2.in_d0 (xi + 0, y0 - 2, z0 + 79)
        sc.wire_run(xi + 0, y0 - 2, z0 + 70, xi + 0, z0 + 79, support="minecraft:orange_concrete")

    # Route cout from sub1.out_cout (x0 + 56, y0 + 1, z0 + 14):
    #   1) Branch East -> inline NOT -> out_neg!
    #   2) Branch around WEST (or overhead back to x0 - 6, y0, z0 + 84) -> MUX2.in_sel!
    #      Wait: sub1.out_cout is at x0 + 56, z0 + 14 (EAST side), while mux.in_sel is at x0 - 6, z0 + 84 (WEST side)!
    #      Route cout cleanly overhead on y0 + 8 at z = z0 + 38 across from x0 + 57 to x0 - 6, then drop to (x0 - 6, y0, z0 + 84)!
    cx, cy, cz = sub1["out_cout"]  # (x0 + 56, y0 + 1, z0 + 14)
    sc.wire(cx, cy, cz, support="minecraft:orange_concrete")
    sc.wire(cx + 1, cy, cz, support="minecraft:orange_concrete")
    sc.wire(cx + 2, cy, cz, support="minecraft:orange_concrete")
    # Branch 1: out_neg = ~cout heading +Z at x = cx + 2 (1 full air gap from cx + 0!)
    sc.wire_run(cx + 2, cy, cz, cx + 2, cz + 3, support="minecraft:red_concrete")
    neg_port = place_not_inline(sc, cx + 2, cy, cz + 4, 0, 1, blk="minecraft:red_concrete")  # (x0+58, y0+1, z0+22)

    # Branch 2: route cout at y0 + 8 across from x0 + 56 to x0 - 6 (above everything!) -> mux.in_sel (x0 - 6, y0, z0 + 84)
    sc.wire(cx, cy, cz + 1, support="minecraft:orange_concrete")
    sc.rep(cx, cy, cz + 2, 0, 1, support="minecraft:orange_concrete")
    sc.stair_y(cx, cy, cz + 3, y0 + 8, 0, 1, support="minecraft:orange_concrete")  # ends at (x0+56, y0+8, z0+24)
    sc.wire_run(cx, y0 + 8, cz + 10, x0 - 6, cz + 10, support="minecraft:orange_concrete", repeat_every=11, start_power=7)
    # Run south along x = x0 - 6 at y0 + 8 to z0 + 75, then drop 8 blocks to (x0 - 6, y0, z0 + 84) == mux.in_sel!
    sx_m, sy_m, sz_m = mux["in_sel"]  # (x0 - 6, y0, z0 + 84)
    sc.wire_run(sx_m, y0 + 8, cz + 10, sx_m, sz_m - 9, support="minecraft:orange_concrete", repeat_every=11, start_power=2, force_end_rep=True)
    sc.stair_y(sx_m, y0 + 8, sz_m - 8, sy_m, 0, 1, support="minecraft:orange_concrete")  # ends at sz_m!

    return {
        "in_a": sub1["in_a"],
        "in_b": sub1["in_b"],
        "out_mag": mux["out"],
        "out_neg": neg_port,
        "bounds": (x0 - 6, y0 - 3, z0 - 5, x0 + 58, y0 + 8, z0 + 89),
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    sc = Schematic(origin=(0, 30, 0))
    sub = place_sub14_sign_mag(sc, 10, 0, 10)
    for p in sub["out_mag"]:
        sc.set(*p, "minecraft:redstone_lamp")
    sc.set(*sub["out_neg"], "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_sub"
    sc.export_datapack(dp_dir, namespace="test_sub", func_name="build")
    print(f"Sub14SignMag: {len(sc.blocks)} blocks, bounds={sc.bounds()}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_sub:build"))
        r.tick_sprint(120)

        for a, b in [(0, 0), (5678, 1234), (1234, 5678), (9999, 9999), (0, 9999), (9999, 0), (4096, 4097)]:
            for i in range(14):
                wx, wy, wz = sc.world_pos(*sub["in_a"][i])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((a >> i) & 1) else 'minecraft:air'}")
                wx, wy, wz = sc.world_pos(*sub["in_b"][i])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((b >> i) & 1) else 'minecraft:air'}")
            r.tick_sprint(140)
            mag = sum(r.read_lamp(*sc.world_pos(*sub["out_mag"][i])) << i for i in range(14))
            neg = r.read_lamp(*sc.world_pos(*sub["out_neg"]))
            got = -mag if neg else mag
            exp = a - b
            ok = "OK" if (got == exp and neg == (1 if a < b else 0)) else "FAIL"
            print(f"  {a} - {b} = {'-' if neg else '+'}{mag} (got {got}, exp {exp}) [{ok}]")
            assert ok == "OK"

        print("\nSUB14 SIGN-MAGNITUDE PASSED 100% IN REAL MINECRAFT 26.3!!")
