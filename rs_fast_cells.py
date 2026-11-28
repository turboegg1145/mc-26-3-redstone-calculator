#!/usr/bin/env python3
"""
High-speed 1-rt/bit Manchester Carry Adder (place_fast_adder) and
Compact 8-wide 4-bit Double-Dabble Add-3 cell (place_add3),
plus live MC 26.3 verification suite for both!
"""
from rs_core import Schematic
from rs_cells import place_half_adder
from rs_routing import place_not_inline


def place_fast_adder(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    width: int,
    cin_const: int | None = 0,
    invert_b: bool = False,
    blk: str = "minecraft:green_concrete",
    carry_blk: str = "minecraft:lime_concrete",
) -> dict:
    """
    1-redstone-tick-per-bit Manchester Carry Ripple Adder/Subtractor (pitch = 4).
    Total width: 4 * width. Length: 28 blocks (32 if invert_b=True).
    """
    in_a = []
    in_b = []
    out_sum = []

    for i in range(width):
        xi = x0 + 4 * i
        if invert_b:
            sc.wire_run(xi + 0, y0 + 4, z0 - 4, xi + 0, z0 - 1, support=blk)
            place_not_inline(sc, xi + 2, y0 + 4, z0 - 4, 0, 1, blk=blk)
            in_a.append((xi + 0, y0 + 4, z0 - 5))
            in_b.append((xi + 2, y0 + 4, z0 - 5))
        else:
            in_a.append((xi + 0, y0 + 4, z0 - 1))
            in_b.append((xi + 2, y0 + 4, z0 - 1))

        # Stage 1: HA1 at y0 + 2
        place_half_adder(sc, xi, y0 + 2, z0, blk=blk)

        # P[i] runs at y0 + 3 on x = xi + 0 from z0 + 10 to z0 + 16, then steps down to y0 + 2 at z0 + 17
        for z in range(z0 + 10, z0 + 17):
            sc.wire(xi + 0, y0 + 3, z, support=blk)
        sc.wire(xi + 0, y0 + 2, z0 + 17, support=blk)

        # Tap P[i] east at z0 + 12 to produce ~P[i] via wall torch at (xi+1, y0+2, z0+13) -> wire at (xi+1, y0+1, z0+13)
        sc.wire(xi + 1, y0 + 3, z0 + 12, support=carry_blk)
        sc.wall_torch(xi + 1, y0 + 2, z0 + 13, 0, 1)
        sc.wire(xi + 1, y0 + 1, z0 + 13, support=carry_blk)

        # G[i] drops from (xi+2, y0+3, z0+10) -> (xi+2, y0+2, z0+11) -> (xi+2, y0+1, z0+12) -> rep(+Z) at z0+13!
        sc.wire(xi + 2, y0 + 3, z0 + 10, support=carry_blk)
        sc.wire(xi + 2, y0 + 2, z0 + 11, support=carry_blk)
        sc.wire(xi + 2, y0 + 1, z0 + 12, support=carry_blk)
        sc.rep(xi + 2, y0 + 1, z0 + 13, 0, 1, support=carry_blk)

        # Carry chain row at z0 + 14, y0 + 1:
        sc.wire(xi + 0, y0 + 1, z0 + 14, support=carry_blk)
        sc.comp(xi + 1, y0 + 1, z0 + 14, 1, 0, mode="subtract", support=carry_blk)
        sc.wire(xi + 2, y0 + 1, z0 + 14, support=carry_blk)
        if i < width - 1:
            if (i % 5) == 4:
                sc.rep(xi + 3, y0 + 1, z0 + 14, 1, 0, support=carry_blk)
            else:
                sc.wire(xi + 3, y0 + 1, z0 + 14, support=carry_blk)
        else:
            sc.rep(xi + 3, y0 + 1, z0 + 14, 1, 0, support=carry_blk)

        # Tap Cin_i south from (xi+0, y0+1, z0+14) -> rep(+Z) at z0+15 -> turn east to xi+2 at z0+16 -> climb to y0+2 at z0+17
        sc.rep(xi + 0, y0 + 1, z0 + 15, 0, 1, support=blk)
        sc.wire(xi + 0, y0 + 1, z0 + 16, support=blk)
        sc.wire(xi + 1, y0 + 1, z0 + 16, support=blk)
        sc.wire(xi + 2, y0 + 1, z0 + 16, support=blk)
        sc.wire(xi + 2, y0 + 2, z0 + 17, support=blk)

        # Stage 3: HA2 at y0, z0 + 18 computes Sum[i] = P[i] ^ Cin_i
        place_half_adder(sc, xi, y0, z0 + 18, blk=blk)
        # Clear HA2's unused Cout output repeater at (xi+2, y0+1, z0+27) so P&Cin never leaks onto z0+28!
        sc.set(xi + 2, y0 + 1, z0 + 27, "minecraft:air")
        out_sum.append((xi + 0, y0 + 1, z0 + 28))

    sc.rep(x0 - 1, y0 + 1, z0 + 14, 1, 0, support=carry_blk)
    in_cin = (x0 - 2, y0 + 1, z0 + 14)
    if cin_const == 1:
        sc.set(*in_cin, "minecraft:redstone_block")

    out_cout = (x0 + 4 * width, y0 + 1, z0 + 14)
    return {
        "in_a": in_a,
        "in_b": in_b,
        "in_cin": in_cin,
        "out_sum": out_sum,
        "out_cout": out_cout,
        "bounds": (x0 - 2, y0, z0 - (4 if invert_b else 0), x0 + 4 * width, y0 + 5, z0 + 28),
    }


def place_add3(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    blk: str = "minecraft:purple_concrete",
    blk2: str = "minecraft:magenta_concrete",
) -> dict:
    """
    Compact 8-wide (X: x0..x0+7, air@7) 4-bit Double-Dabble Add-3 cell (Z span: z0..z0+26).
    Every comparator side input is strictly driven by wire or repeater at strength 15!
    Inputs:  [(x0 + 2*b, y0 + 1, z0 - 1) for b in range(4)]
    Outputs: [(x0 + 2*b, y0 + 1, z0 + 26) for b in range(4)]
    """
    # Input repeaters at z0 on Lower Deck (y0 + 1)
    for b in range(4):
        sc.rep(x0 + 2 * b, y0 + 1, z0, 0, 1, support=blk)

    # Tap +x0, +x1, +x2, +x3 up to Upper Deck (y0 + 4) at z0 + 1
    for b in range(4):
        xb = x0 + 2 * b
        sc.set(xb, y0 + 1, z0 + 1, blk)
        sc.rep(xb, y0 + 1, z0 + 2, 0, 1, support=blk)
        sc.torch(xb, y0 + 2, z0 + 1)
        sc.set(xb, y0 + 3, z0 + 1, blk2)
        sc.torch(xb, y0 + 4, z0 + 1)
        sc.wire(xb, y0 + 4, z0 + 2, support=blk2)

    # Stage 1: ge5 = x3 | (x2 & (x1 | x0)) on Upper Deck (y0 + 4, z = z0 + 3 .. z0 + 9)
    #   ~(x0|x1) wall torch at (3, y0+4, z0+5) powers wire at (3, y0+4, z0+6) -> WEST side of sub-comp at (4, y0+4, z0+6)!
    sc.wire(x0 + 0, y0 + 4, z0 + 3, support=blk2)
    sc.wire(x0 + 1, y0 + 4, z0 + 3, support=blk2)
    sc.wire(x0 + 2, y0 + 4, z0 + 3, support=blk2)
    sc.rep(x0 + 2, y0 + 4, z0 + 4, 0, 1, support=blk2)
    sc.set(x0 + 2, y0 + 4, z0 + 5, blk2)
    sc.wall_torch(x0 + 3, y0 + 4, z0 + 5, 1, 0)         # ~(x0 | x1)
    sc.wire(x0 + 3, y0 + 4, z0 + 6, support=blk2)       # strength 15 wire into comparator side!

    sc.wire(x0 + 4, y0 + 4, z0 + 3, support=blk2)
    sc.wire(x0 + 4, y0 + 4, z0 + 4, support=blk2)
    sc.rep(x0 + 4, y0 + 4, z0 + 5, 0, 1, support=blk2)  # x2 strength 15!
    sc.comp(x0 + 4, y0 + 4, z0 + 6, 0, 1, mode="subtract", support=blk2)  # x2 & (x0 | x1)
    sc.wire(x0 + 4, y0 + 4, z0 + 7, support=blk2)
    sc.wire(x0 + 5, y0 + 4, z0 + 7, support=blk2)
    sc.wire_run(x0 + 6, y0 + 4, z0 + 2, x0 + 6, z0 + 7, support=blk2)

    sc.rep(x0 + 6, y0 + 4, z0 + 8, 0, 1, support=blk2)
    sc.rep(x0 + 4, y0 + 4, z0 + 8, 0, 1, support=blk2)
    for x in range(x0 + 1, x0 + 7):
        sc.wire(x, y0 + 4, z0 + 9, support=blk2)  # ge5 bus at z0 + 9 (stops at x0+1, clear of +x0 torch at x0,z0+10)!

    # Stage 2A: ~ge5 inverter on x0 + 3 (2 FULL BLOCKS CLEAR of ~x0 drop on x0 + 5!)
    #   ~ge5 rail at z0 + 13 (y0 + 3, x = x0+1..x0+3) -> drops +ge5 to (1, y0+1, z0+14) and (3, y0+1, z0+14)
    sc.rep(x0 + 3, y0 + 4, z0 + 10, 0, 1, support=blk2)
    sc.set(x0 + 3, y0 + 4, z0 + 11, blk2)
    sc.wall_torch(x0 + 3, y0 + 4, z0 + 12, 0, 1)  # ~ge5
    sc.wire(x0 + 3, y0 + 3, z0 + 12, support=blk2)
    for x in range(x0 + 1, x0 + 4):
        sc.set(x, y0 + 2, z0 + 13, blk2)
        sc.wire(x, y0 + 3, z0 + 13, support=blk2)
    sc.wall_torch(x0 + 1, y0 + 2, z0 + 14, 0, 1)
    sc.wire(x0 + 1, y0 + 1, z0 + 14, support=blk2)  # +ge5 strength 15 into east side of x0 comp!
    sc.wall_torch(x0 + 3, y0 + 2, z0 + 14, 0, 1)
    sc.wire(x0 + 3, y0 + 1, z0 + 14, support=blk2)  # +ge5 strength 15 into west side of x2 comp!

    # Lower Deck x0 (0): z0+3..14 -> sub-comp (x0 & ~ge5) at z0+14
    sc.wire_run(x0 + 0, y0 + 1, z0 + 3, x0 + 0, z0 + 8, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 9, 0, 1, support=blk)
    sc.set(x0 + 0, y0 + 1, z0 + 10, blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 11, 0, 1, support=blk)
    sc.wire(x0 + 0, y0 + 1, z0 + 12, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 13, 0, 1, support=blk)
    sc.comp(x0 + 0, y0 + 1, z0 + 14, 0, 1, mode="subtract", support=blk)  # x0 & ~ge5
    sc.wire_run(x0 + 0, y0 + 1, z0 + 15, x0 + 0, z0 + 17, support=blk)
    for z in range(z0 + 18, z0 + 23):
        sc.rep(x0 + 0, y0 + 1, z, 0, 1, support=blk)  # ignores T at x=1!
    sc.wire(x0 + 0, y0 + 1, z0 + 23, support=blk)
    sc.wire(x0 + 0, y0 + 1, z0 + 24, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 25, 0, 1, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 26, 0, 1, support=blk)  # y0 OUTPUT!

    # Torch tower on (0, y0+1, z0+10): +x0 torch at (0, y0+4, z0+10) -> wire at (0, y0+4, z0+11) into T comp!
    # Also ~x0 torch at (0, y0+6, z0+10) -> across to x=5, drops down to (5, y0+1, z0+17) for x3 & x0!
    sc.torch(x0 + 0, y0 + 2, z0 + 10)
    sc.set(x0 + 0, y0 + 3, z0 + 10, blk2)
    sc.torch(x0 + 0, y0 + 4, z0 + 10)             # +x0 torch
    sc.wire(x0 + 0, y0 + 4, z0 + 11, support=blk2)  # +x0 strength 15 wire into WEST side of T comp at (1, y0+4, z0+11)!
    sc.set(x0 + 0, y0 + 5, z0 + 10, blk2)
    sc.torch(x0 + 0, y0 + 6, z0 + 10)             # ~x0 torch

    # Route ~x0 across y0+6 to x=5, drop to (5, y0+1, z0+17)
    sc.wire_run(x0 + 1, y0 + 6, z0 + 10, x0 + 5, z0 + 10, support=blk2)
    sc.stair_y(x0 + 5, y0 + 6, z0 + 10, y0 + 1, 0, 1, support=blk2)  # ends at (5, y0+1, z0+15)
    sc.rep(x0 + 5, y0 + 1, z0 + 16, 0, 1, support=blk2)
    sc.wire(x0 + 5, y0 + 1, z0 + 17, support=blk2)  # ~x0 strength 15 into west side of (6, y0+1, z0+17)!

    # Compute T = ge5 & ~x0 at (1, y0+4, z0+11), hop over ~ge5 rail (z0+13) AND +ge5 wall torch (z0+14) on y0+5!
    sc.rep(x0 + 1, y0 + 4, z0 + 10, 0, 1, support=blk2)
    sc.comp(x0 + 1, y0 + 4, z0 + 11, 0, 1, mode="subtract", support=blk2)  # T
    sc.wire(x0 + 1, y0 + 4, z0 + 12, support=blk2)
    sc.wire(x0 + 1, y0 + 5, z0 + 13, support=blk2)
    sc.wire(x0 + 1, y0 + 5, z0 + 14, support=blk2)  # leaves (1, y0+3, z0+14) AIR above +ge5 wall torch!
    sc.wire(x0 + 1, y0 + 4, z0 + 15, support=blk2)
    sc.wire(x0 + 1, y0 + 4, z0 + 16, support=blk2)

    # Drop T on x=1 from (1, y0+4, z0+16) -> (1, y0+1, z0+19) -> rep at z0+20 -> wire at z0+21
    sc.stair_y(x0 + 1, y0 + 4, z0 + 16, y0 + 1, 0, 1, support=blk2)  # ends at (1, y0+1, z0+19)
    sc.rep(x0 + 1, y0 + 1, z0 + 20, 0, 1, support=blk2)
    sc.wire(x0 + 1, y0 + 1, z0 + 21, support=blk2)  # T strength 15 into WEST side of (2, y0+1, z0+21) AND rep at z0+22!
    sc.rep(x0 + 1, y0 + 1, z0 + 22, 0, 1, support=blk2)
    sc.rep(x0 + 1, y0 + 1, z0 + 23, 0, 1, support=blk2)  # ignores y0 (x=0) and y1 (x=2) at z0+23!
    sc.wire(x0 + 1, y0 + 1, z0 + 24, support=blk2)  # merges T into y0 at z0+24!

    # Lower Deck x1 (x=2): z0+3..21 (rep at z0+14 ignores +ge5 on sides!)
    sc.wire_run(x0 + 2, y0 + 1, z0 + 3, x0 + 2, z0 + 13, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 14, 0, 1, support=blk)  # ignores +ge5!
    sc.wire(x0 + 2, y0 + 1, z0 + 15, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 16, support=blk)       # tap east to x=3 for +x1 torch tower!
    for z in range(z0 + 17, z0 + 21):
        sc.rep(x0 + 2, y0 + 1, z, 0, 1, support=blk)    # ignores T drop on x=1!
    sc.comp(x0 + 2, y0 + 1, z0 + 21, 0, 1, mode="subtract", support=blk)  # x1 & ~T!

    # Tap x1 east at z0+16 -> (3, y0+1, z0+16) -> rep(+Z) at z0+17 -> solid at (3, y0+1, z0+18) -> +x1 torch at (3, y0+4, z0+18)
    # -> wire at (3, y0+4, z0+19) into EAST side of T & ~x1 comp at (2, y0+4, z0+19)!
    sc.wire(x0 + 3, y0 + 1, z0 + 16, support=blk)
    sc.rep(x0 + 3, y0 + 1, z0 + 17, 0, 1, support=blk)
    sc.set(x0 + 3, y0 + 1, z0 + 18, blk)
    sc.torch(x0 + 3, y0 + 2, z0 + 18)
    sc.set(x0 + 3, y0 + 3, z0 + 18, blk2)
    sc.torch(x0 + 3, y0 + 4, z0 + 18)                 # +x1 torch
    sc.wire(x0 + 3, y0 + 4, z0 + 19, support=blk2)    # +x1 strength 15 wire into EAST side of (2, y0+4, z0+19)!

    # Upper Deck T & ~x1 at (2, y0+4, z0+19) -> step south to z0+21 (leaving (3,y0+4,z0+20) AIR!) -> drop along x=3 to (3, y0+1, z0+24)!
    sc.wire(x0 + 2, y0 + 4, z0 + 16, support=blk2)
    sc.wire(x0 + 2, y0 + 4, z0 + 17, support=blk2)
    sc.rep(x0 + 2, y0 + 4, z0 + 18, 0, 1, support=blk2)
    sc.comp(x0 + 2, y0 + 4, z0 + 19, 0, 1, mode="subtract", support=blk2)  # T & ~x1!
    sc.wire(x0 + 2, y0 + 4, z0 + 20, support=blk2)
    sc.wire(x0 + 2, y0 + 4, z0 + 21, support=blk2)
    sc.wire(x0 + 3, y0 + 4, z0 + 21, support=blk2)
    sc.stair_y(x0 + 3, y0 + 4, z0 + 21, y0 + 1, 0, 1, support=blk2)  # ends at (3, y0+1, z0+24)!
    # Merge (x1 & ~T) at (2, y0+1, z0+22..25) with (T & ~x1) at (3, y0+1, z0+25) -> wait:
    # At z0+24, (1, y0+1, z0+24) is T merging into y0! So put rep on x=2 at z0+24 (ignores x=1!) and merge T&~x1 at z0+25!
    sc.rep(x0 + 2, y0 + 1, z0 + 22, 0, 1, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 23, 0, 1, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 24, 0, 1, support=blk)  # ignores y0 merge at x=1 AND (3, y0+1, z0+24)!
    sc.wire(x0 + 3, y0 + 1, z0 + 25, support=blk2)
    sc.wire(x0 + 2, y0 + 1, z0 + 25, support=blk)       # merges (x1 & ~T) | (T & ~x1) safely at z0+25!
    sc.rep(x0 + 2, y0 + 1, z0 + 26, 0, 1, support=blk)  # y1 OUTPUT!

    # Lower Deck x2 (x=4): z0+3..14 -> sub-comp (x2 & ~ge5), then merge with (x3 & x0) at z0+19 -> y2!
    sc.wire_run(x0 + 4, y0 + 1, z0 + 3, x0 + 4, z0 + 12, support=blk)
    sc.rep(x0 + 4, y0 + 1, z0 + 13, 0, 1, support=blk)
    sc.comp(x0 + 4, y0 + 1, z0 + 14, 0, 1, mode="subtract", support=blk)  # x2 & ~ge5
    sc.rep(x0 + 4, y0 + 1, z0 + 15, 0, 1, support=blk)  # ignores ~x0 drop on x=5!
    sc.rep(x0 + 4, y0 + 1, z0 + 16, 0, 1, support=blk)  # ignores x1 tap at x=3!
    sc.rep(x0 + 4, y0 + 1, z0 + 17, 0, 1, support=blk)  # ignores ~x0 at x=5!
    sc.rep(x0 + 4, y0 + 1, z0 + 18, 0, 1, support=blk)  # ignores strongly powered +x1 block at x=3!
    sc.wire(x0 + 6, y0 + 1, z0 + 18, support=blk)
    sc.wire(x0 + 4, y0 + 1, z0 + 19, support=blk)
    sc.wire(x0 + 5, y0 + 1, z0 + 19, support=blk)
    sc.wire(x0 + 6, y0 + 1, z0 + 19, support=blk)
    for z in range(z0 + 20, z0 + 27):
        sc.rep(x0 + 4, y0 + 1, z, 0, 1, support=blk)    # ignores T&~x1 drop at x=3! y2 OUTPUT at z0+26!

    # Lower Deck x3 (x=6): z0+3..17 -> sub-comp (x3 & x0) -> merges at z0+19
    sc.wire_run(x0 + 6, y0 + 1, z0 + 3, x0 + 6, z0 + 13, support=blk)
    sc.rep(x0 + 6, y0 + 1, z0 + 14, 0, 1, support=blk)
    sc.rep(x0 + 6, y0 + 1, z0 + 15, 0, 1, support=blk)
    sc.rep(x0 + 6, y0 + 1, z0 + 16, 0, 1, support=blk)
    sc.comp(x0 + 6, y0 + 1, z0 + 17, 0, 1, mode="subtract", support=blk)  # x3 & x0

    # Upper Deck y3 = ge5 runs at (6, y0+4, z0+10..21) -> drops to (6, y0+1, z0+24) -> rep at z0+25..26!
    sc.rep(x0 + 6, y0 + 4, z0 + 10, 0, 1, support=blk2)
    sc.rep(x0 + 6, y0 + 4, z0 + 11, 0, 1, support=blk2)
    sc.rep(x0 + 6, y0 + 4, z0 + 12, 0, 1, support=blk2)
    sc.rep(x0 + 6, y0 + 4, z0 + 13, 0, 1, support=blk2)
    sc.wire_run(x0 + 6, y0 + 4, z0 + 14, x0 + 6, z0 + 21, support=blk2)
    sc.stair_y(x0 + 6, y0 + 4, z0 + 21, y0 + 1, 0, 1, support=blk2)  # ends at (6, y0+1, z0+24)
    sc.wire(x0 + 6, y0 + 1, z0 + 25, support=blk2)
    sc.rep(x0 + 6, y0 + 1, z0 + 26, 0, 1, support=blk2)  # y3 OUTPUT!

    return {
        "in_bits": [(x0 + 2 * b, y0 + 1, z0 - 1) for b in range(4)],
        "out_bits": [(x0 + 2 * b, y0 + 1, z0 + 27) for b in range(4)],
        "bounds": (x0, y0, z0, x0 + 6, y0 + 6, z0 + 26),
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    sc = Schematic(origin=(0, 20, 0))
    add14 = place_fast_adder(sc, 4, 0, 4, width=14, cin_const=0, invert_b=False)
    for p in add14["out_sum"]:
        sc.set(*p, "minecraft:redstone_lamp")
    sc.set(*add14["out_cout"], "minecraft:redstone_lamp")

    sub14 = place_fast_adder(sc, 4, 0, 48, width=14, cin_const=1, invert_b=True)
    for p in sub14["out_sum"]:
        sc.set(*p, "minecraft:redstone_lamp")
    sc.set(*sub14["out_cout"], "minecraft:redstone_lamp")

    add3 = place_add3(sc, 70, 0, 4)
    for p in add3["out_bits"]:
        sc.set(*p, "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_fast"
    sc.export_datapack(dp_dir, namespace="test_fast", func_name="build")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_fast:build"))
        r.tick_sprint(60)

        def set_val(ports, val):
            for i, p in enumerate(ports):
                wx, wy, wz = sc.world_pos(*p)
                blk = "minecraft:redstone_block" if ((val >> i) & 1) else "minecraft:air"
                r.cmd(f"setblock {wx} {wy} {wz} {blk}")

        def read_val(ports):
            v = 0
            for i, p in enumerate(ports):
                wx, wy, wz = sc.world_pos(*p)
                v |= r.read_lamp(wx, wy, wz) << i
            return v

        print("\n=== Testing 8-wide Compact ADD3 (0..9) on live MC 26.3 ===")
        for x in range(10):
            set_val(add3["in_bits"], x)
            r.tick_sprint(90)
            got = read_val(add3["out_bits"])
            exp = x + 3 if x >= 5 else x
            ok = "OK" if got == exp else "FAIL"
            print(f"  ADD3({x}) = {got} (exp {exp}) [{ok}]")
            assert ok == "OK"

        print("\n=== Testing 14-bit 1-rt/bit FastRippleAdder on live MC 26.3 ===")
        for a, b in [(0, 0), (1, 1), (1234, 5678), (9999, 9999), (8191, 1), (16383, 1)]:
            set_val(add14["in_a"], a)
            set_val(add14["in_b"], b)
            r.tick_sprint(80)
            s = read_val(add14["out_sum"])
            c = r.read_lamp(*sc.world_pos(*add14["out_cout"]))
            got = s | (c << 14)
            exp = a + b
            ok = "OK" if got == exp else "FAIL"
            print(f"  {a} + {b} = {got} (exp {exp}) [{ok}]")
            assert ok == "OK"

        print("\n=== Testing 14-bit FastSubtractor (A + ~B + 1) on live MC 26.3 ===")
        for a, b in [(5678, 1234), (9999, 9999), (1234, 5678), (0, 9999), (9999, 0)]:
            set_val(sub14["in_a"], a)
            set_val(sub14["in_b"], b)
            r.tick_sprint(80)
            s = read_val(sub14["out_sum"])
            c = r.read_lamp(*sc.world_pos(*sub14["out_cout"]))
            exp_s = (a - b) & 0x3FFF
            exp_c = 1 if a >= b else 0
            ok = "OK" if (s == exp_s and c == exp_c) else "FAIL"
            print(f"  {a} - {b}: diff={s} (exp {exp_s}), cout={c} (exp {exp_c}) [{ok}]")
            assert ok == "OK"

        print("\nALL FAST ADDER + SUBTRACTOR + 8-WIDE ADD3 TESTS PASSED 100% IN REAL MC 26.3!!")
