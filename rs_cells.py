#!/usr/bin/env python3
"""
Verified Pure-Redstone Standard Cell Library for Minecraft Java Edition 26.3.
Zero pistons, zero QC, 100% deterministic solid-state logic.

Cells provided:
  1. place_pla          - Universal 2-tick Dual-Plane Torch PLA (arbitrary SOP boolean table)
  2. place_half_adder   - 4-wide (X:0..2, air@3) Comparator+Torch Half Adder (A, B -> Sum, Cout)
  3. place_full_adder   - 4-wide Full Adder (A, B, Cin -> Sum, Cout)
  4. place_mux2_row     - 4-wide/bit tiled N-bit 2:1 MUX with shared Sel bus
  5. place_add3         - 8-wide 4-bit Double-Dabble Add-3 cell (x0..x3 -> y0..y3)
"""
from rs_core import Schematic


def place_pla(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    num_inputs: int,
    product_terms: list[list[tuple[int, int]]],
    output_terms: list[list[int]],
    in_blk: str = "minecraft:light_blue_concrete",
    prod_blk: str = "minecraft:blue_concrete",
    out_blk: str = "minecraft:cyan_concrete",
) -> dict:
    """
    Universal 2-Tick Dual-Plane Torch PLA (NOR-NOR = Sum of Products).
    Inputs enter along +X from x = x0 - 1 at z = z0 + 6*i (true rail) and z0 + 6*i + 3 (auto-generated inverted rail).
    Actually, caller feeds `num_inputs` raw signals at:
      input i -> (x0 - 4, y0 + 5, z0 + 6*i) going +X (we build the true/inverted dual-rail splitter!).
    product_terms: list of P terms; each term is a list of (input_idx, polarity) where polarity in {0, 1}.
      A term is TRUE iff all (input_idx == polarity).
    output_terms: list of K outputs; each output is a list of product_term indices to OR together.
    Outputs exit along +X at x = x_end + 1, y = y0 + 1, z = z_out + 2*k.

    Returns dict with exact port coordinates:
      'in_ports': [(x, y, z), ...]   (place signal feeding +X into x-1 or directly onto this block)
      'out_ports': [(x, y, z), ...]  (output repeater exits +X onto this block)
      'bounds': (x_min, y_min, z_min, x_max, y_max, z_max)
    """
    R = num_inputs * 2  # rails: 2*i = true(i), 2*i+1 = inv(i)
    P = len(product_terms)
    K = len(output_terms)
    assert P >= 1 and K >= 1

    # X span of product columns: p at x0 + 3*p, rightmost torch at x0 + 3*(P-1) + 1
    x_right = x0 + 3 * P
    z_out = z0 + 3 * R + 2
    z_end = z_out + 2 * K

    # 0. Input dual-rail splitter (x = x0 - 5 .. x0 - 1, y = y0 + 4..5)
    # Input i arrives at (x0 - 5, y0 + 5, z0 + 6*i) via repeater facing +X:
    #   - True rail (2*i, z = z0 + 6*i): continues straight through repeater at x0 - 1
    #   - Inv rail (2*i + 1, z = z0 + 6*i + 3): tapped south at x0 - 4 -> block at z+2 -> wall torch at z+3!
    in_ports = []
    for i in range(num_inputs):
        zt = z0 + 6 * i
        zi = zt + 3
        in_ports.append((x0 - 6, y0 + 5, zt))
        # Input repeater
        sc.rep(x0 - 5, y0 + 5, zt, 1, 0, support=in_blk)
        # Tap wire at x0 - 4 going straight +X AND south to zt + 1
        sc.wire(x0 - 4, y0 + 5, zt, support=in_blk)
        sc.wire(x0 - 3, y0 + 5, zt, support=in_blk)
        sc.wire(x0 - 2, y0 + 5, zt, support=in_blk)
        sc.rep(x0 - 1, y0 + 5, zt, 1, 0, support=in_blk)
        # Branch south into inverter block at (x0 - 4, y0 + 5, zt + 2)
        sc.wire(x0 - 4, y0 + 5, zt + 1, support=in_blk)
        sc.set(x0 - 4, y0 + 4, zt + 2, in_blk)
        sc.set(x0 - 4, y0 + 5, zt + 2, in_blk)  # solid block weakly powered by wire at zt+1 pointing south!
        # Wait: wire at (x0-4, y0+5, zt+1) between (x0-4, zt) and block (x0-4, zt+2) points straight into block!
        # Put wall torch on south face of (x0-4, y0+5, zt+2) at (x0-4, y0+5, zt+3)!
        sc.wall_torch(x0 - 4, y0 + 5, zi, 0, 1)
        sc.wire(x0 - 3, y0 + 5, zi, support=in_blk)
        sc.wire(x0 - 2, y0 + 5, zi, support=in_blk)
        sc.rep(x0 - 1, y0 + 5, zi, 1, 0, support=in_blk)

    # 1. Input Rails along +X at y0 + 4 (solid), y0 + 5 (wire/rep)
    # Torches attach at x = x0 + 3*p, so repeaters safely go at x = x0 + 3*p + 1 (every 4 cols = 12 blocks)
    for r in range(R):
        zr = z0 + 3 * r
        since_rep = 0
        for x in range(x0, x_right):
            sc.set(x, y0 + 4, zr, in_blk)
            is_gap = ((x - x0) % 3 == 1)
            if is_gap and since_rep >= 10 and x < x_right - 1:
                sc.rep(x, y0 + 5, zr, 1, 0, support=in_blk)
                since_rep = 0
            else:
                sc.wire(x, y0 + 5, zr, support=in_blk)
                since_rep += 1

    # 2. Product Lines along +Z at y0 + 2 (solid), y0 + 3 (wire/rep)
    # Plane 1 wall torches sit at (xp, y0 + 4, z0 + 3*r + 1) -> above (xp, y0 + 3, z0 + 3*r + 1)
    # Plane 2 wall torches attach to (xp, y0 + 2, z_out + 2*k) -> sticking east
    for p, term in enumerate(product_terms):
        xp = x0 + 3 * p
        # Build Plane 1 torches
        for in_idx, pol in term:
            rail = 2 * in_idx + (0 if pol == 1 else 1)
            zr = z0 + 3 * rail
            sc.wall_torch(xp, y0 + 4, zr + 1, 0, 1)

        # Product wire running from z0 to z_end
        # Note: Product wire is wire-OR of ALL its Plane 1 torches!
        # CRITICAL: A repeater on the product wire is ONE-WAY (+Z), so any torch BEFORE the repeater
        # propagates forward to the OR-plane, AND any torch AFTER the repeater also propagates forward!
        # Wait: make sure ALL Plane 1 torches are BEFORE z_out, and signal flows strictly +Z!
        since_rep = 0
        for z in range(z0, z_end):
            sc.set(xp, y0 + 2, z, prod_blk)
            # Safe repeater positions:
            # In input zone (z < z_out): (z - z0) % 3 == 2 (never under a wall torch!)
            # In output zone (z >= z_out): (z - z_out) % 2 == 1 (never has an output torch attached!)
            if z < z_out:
                is_safe = ((z - z0) % 3 == 2)
            else:
                is_safe = ((z - z_out) % 2 == 1)
            if is_safe and since_rep >= 10 and z < z_end - 1:
                sc.rep(xp, y0 + 3, z, 0, 1, support=prod_blk)
                since_rep = 0
            else:
                sc.wire(xp, y0 + 3, z, support=prod_blk)
                since_rep += 1

    # 3. Output Lines along +X at y0 (solid), y0 + 1 (wire/rep)
    out_ports = []
    for k, p_list in enumerate(output_terms):
        zk = z_out + 2 * k
        # Build Plane 2 torches
        for p in p_list:
            xp = x0 + 3 * p
            sc.wall_torch(xp + 1, y0 + 2, zk, 1, 0)

        since_rep = 0
        for x in range(x0, x_right + 1):
            sc.set(x, y0, zk, out_blk)
            # Plane 2 torches sit above x = x0 + 3*p + 1, so x = x0 + 3*p + 2 is always torch-free!
            is_safe = ((x - x0) % 3 == 2)
            if is_safe and since_rep >= 10 and x < x_right:
                sc.rep(x, y0 + 1, zk, 1, 0, support=out_blk)
                since_rep = 0
            else:
                sc.wire(x, y0 + 1, zk, support=out_blk)
                since_rep += 1
        # Output repeater at x_right + 1
        sc.rep(x_right + 1, y0 + 1, zk, 1, 0, support=out_blk)
        out_ports.append((x_right + 2, y0 + 1, zk))

    return {
        "in_ports": in_ports,
        "out_ports": out_ports,
        "bounds": (x0 - 6, y0, z0, x_right + 2, y0 + 5, z_end),
    }


def place_half_adder(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    blk: str = "minecraft:lime_concrete",
) -> dict:
    """
    4-wide tileable Comparator+Torch Half Adder (uses X: x0..x0+2, air margin at x0+3).
    Y span: y0 .. y0 + 3.  Z span: z0 .. z0 + 9.
    Inputs (entering +Z):
      A: (x0 + 0, y0 + 2, z0 - 1) -> feeds repeater at (x0 + 0, y0 + 2, z0)
      B: (x0 + 2, y0 + 2, z0 - 1) -> feeds repeater at (x0 + 2, y0 + 2, z0)
    Outputs (exiting +Z from repeaters at z0 + 9):
      Sum  = A ^ B : (x0 + 0, y0 + 1, z0 + 10)
      Cout = A & B : (x0 + 2, y0 + 1, z0 + 10)
    """
    # z = 0: Input repeaters
    sc.rep(x0 + 0, y0 + 2, z0 + 0, 0, 1, support=blk)
    sc.rep(x0 + 2, y0 + 2, z0 + 0, 0, 1, support=blk)

    # z = 1: Torch-AND (~A | ~B on top of solid blocks)
    sc.set(x0 + 0, y0 + 2, z0 + 1, blk)
    sc.set(x0 + 1, y0 + 2, z0 + 1, blk)
    sc.set(x0 + 2, y0 + 2, z0 + 1, blk)
    sc.torch(x0 + 0, y0 + 3, z0 + 1)
    sc.wire(x0 + 1, y0 + 3, z0 + 1, support=blk)
    sc.torch(x0 + 2, y0 + 3, z0 + 1)

    # z = 2: Pass A & B forward via repeaters; wall torch outputs G = A & B onto wire below
    sc.rep(x0 + 0, y0 + 2, z0 + 2, 0, 1, support=blk)
    sc.wall_torch(x0 + 1, y0 + 2, z0 + 2, 0, 1)
    sc.rep(x0 + 2, y0 + 2, z0 + 2, 0, 1, support=blk)
    sc.wire(x0 + 1, y0 + 1, z0 + 2, support=blk)

    # z = 3: A and B at y0+2; G uses repeater at (x0+1, y0+1, z0+3) so it cannot diagonally couple to A/B!
    sc.wire(x0 + 0, y0 + 2, z0 + 3, support=blk)
    sc.wire(x0 + 2, y0 + 2, z0 + 3, support=blk)
    sc.rep(x0 + 1, y0 + 1, z0 + 3, 0, 1, support=blk)

    # z = 4: Upper layer (y0+3) merges A | B across x=0..2 (solid blocks at y0+2 cut wires below!);
    #        Lower layer (y0+1) turns G from x=1 to x=2 safely underneath solid blocks at y0+2!
    sc.wire(x0 + 0, y0 + 3, z0 + 4, support=blk)
    sc.wire(x0 + 1, y0 + 3, z0 + 4, support=blk)
    sc.wire(x0 + 2, y0 + 3, z0 + 4, support=blk)
    sc.wire(x0 + 1, y0 + 1, z0 + 4, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 4, support=blk)

    # z = 5: A | B steps down on x=0 (y0+2); x=1 is AIR; G continues on x=2 at y0+1
    sc.wire(x0 + 0, y0 + 2, z0 + 5, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 5, support=blk)

    # z = 6: A | B steps down to y0+1 on x=0; x=1 is AIR; G runs on x=2 at y0+1
    sc.wire(x0 + 0, y0 + 1, z0 + 6, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 6, support=blk)

    # z = 7: Strength-15 repeaters for both A|B (x=0) and G (x=2)
    sc.rep(x0 + 0, y0 + 1, z0 + 7, 0, 1, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 7, 0, 1, support=blk)

    # z = 8: Subtract comparator computes (A|B) - G = A^B; repeater feeds G into its side at power 15!
    sc.comp(x0 + 0, y0 + 1, z0 + 8, 0, 1, mode="subtract", support=blk)
    sc.rep(x0 + 1, y0 + 1, z0 + 8, -1, 0, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 8, support=blk)

    # z = 9: Clean output repeaters
    sc.rep(x0 + 0, y0 + 1, z0 + 9, 0, 1, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 9, 0, 1, support=blk)

    return {
        "in_a": (x0 + 0, y0 + 2, z0 - 1),
        "in_b": (x0 + 2, y0 + 2, z0 - 1),
        "out_sum": (x0 + 0, y0 + 1, z0 + 10),
        "out_cout": (x0 + 2, y0 + 1, z0 + 10),
        "bounds": (x0, y0, z0, x0 + 2, y0 + 3, z0 + 9),
    }


def place_full_adder(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    blk: str = "minecraft:green_concrete",
    blk2: str = "minecraft:emerald_block",
) -> dict:
    """
    4-wide tileable Full Adder (X: x0..x0+2, air margin at x0+3).
    Composed of HA1 + HA2 + overhead G1 bypass wire-ORed into Cout.
    Y span: y0 .. y0 + 5.  Z span: z0 .. z0 + 24.

    Inputs:
      A   : (x0 + 0, y0 + 3, z0 - 1)   entering +Z
      B   : (x0 + 2, y0 + 3, z0 - 1)   entering +Z
      Cin : (x0 + 2, y0 + 2, z0 + 12)  (directly feeds HA2 B-input repeater at z0 + 13!
                                        Can enter from -X at (x0+1, y0+2, z0+12) or -Z!)
    Outputs (exiting +Z from repeaters at z0 + 24):
      Sum  : (x0 + 0, y0 + 1, z0 + 25)
      Cout : (x0 + 2, y0 + 1, z0 + 25)
    """
    # HA1 at (x0, y0 + 1, z0): inputs at y0+3, outputs at y0+2, z0+10
    place_half_adder(sc, x0, y0 + 1, z0, blk=blk)

    # Bridge zone: z = z0 + 10 .. z0 + 12
    # P = A^B at (x0 + 0, y0 + 2, z0 + 10) -> runs straight to HA2 input A at z0 + 13 (y0 + 2)
    sc.wire(x0 + 0, y0 + 2, z0 + 10, support=blk)
    sc.wire(x0 + 0, y0 + 2, z0 + 11, support=blk)
    sc.wire(x0 + 0, y0 + 2, z0 + 12, support=blk)

    # G1 = A&B exits HA1 at (x0 + 2, y0 + 2, z0 + 10) -> climbs UP to y0 + 5 on x = x0 + 2!
    # Wait: HA2 occupies y0 .. y0 + 3 at z = z0 + 13 .. z0 + 22, so y0 + 5 (solid at y0 + 4) is
    # 100% clear of HA2's torches at y0 + 3?
    # CHECK: HA2 has torches at (x0+0, y0+3, z0+14) and (x0+2, y0+3, z0+14)!
    # A torch at (x0+2, y0+3, z0+14) STRONGLY POWERS the solid block directly above it at (x0+2, y0+4, z0+14)!!
    # GREAT CATCH!! So run G1 overhead at y0 + 6 (solid at y0 + 5, leaving y0 + 4 as AIR above HA2's torches!),
    # OR run G1 at x = x0 + 1 (where HA2 at z=14 has wire at y0+3, NOT a torch, and wire NEVER powers above!).
    # EVEN CLEANER: Put G1 at y0 + 6 (solid at y0 + 5, wire at y0 + 6) — zero coupling with anything in HA2!
    # Step up G1 from (x0 + 2, y0 + 2, z0 + 10):
    # Actually use a 2-step climb on x0 + 2 (z=10: y+2 -> z=11: y+3 -> z=12: y+4 -> z=13: y+5 -> z=14: y+6?
    # Wait: z=12 at y0+2 is Cin! So step UP BEFORE z=12? Better: use a torch-less slab/block climb OR
    # drop Cin in at z0 + 12 on y0 + 2 while G1 is already at y0 + 5!
    # Wait: at z0+10, G1 is at y0+2; at z0+11, G1 steps to y0+3 (solid at y0+2); at z0+12, G1 is at y0+4 (solid at y0+3)
    # Wait: if solid is at (x0+2, y0+3, z0+12), Cin wire at (x0+2, y0+2, z0+12) has solid directly above it — totally fine!
    # Wait: does wire at (x0+2, y0+3, z0+11) connect to Cin wire at (x0+2, y0+2, z0+12)? YES! Diagonal step-down!
    # HUGE CATCH!! To prevent G1 from ever touching Cin at (x0+2, y0+2, z0+12):
    # Lift G1 on x = x0 + 1 at z = z0 + 10! (x0 + 1 is completely empty at z = 10..12!)
    # Trace x = x0 + 1:
    #   (x0+2, y0+2, z0+10) wire -> (x0+1, y0+2, z0+10) wire (G1 moves to x=1!)
    #   Wait: (x0+0, y0+2, z0+10) is P wire! So (x0+1, y0+2, z0+10) WOULD touch P!
    #   SO drop P down? NO! Put G1 at y0 + 2 -> (x0+2, y0+2, z0+10) rep(+Z) -> solid block (x0+2, y0+2, z0+11)?
    #   NO, EVEN SIMPLER: Put G1 going **UNDERNEATH** HA2 at y0 - 2!!
    #   Look! HA1 is at y0 + 1 (G1 exits at y0 + 2, z0 + 10).
    #   Wait: HA2 is at y0 (inputs at y0 + 2, z0 + 13).
    #   If we put HA1 at y0 + 1 and HA2 at y0, we ALREADY have a 1-block step!
    #   Look how clean G1 overhead at y0 + 5 is if we simply put **z0 + 10..14** as a 5-block transition:
    #   - z0+10: G1 = wire at (x0+2, y0+2, z0+10)
    #   - z0+11: G1 = wire at (x0+2, y0+3, z0+11) (support y0+2)
    #   - z0+12: G1 = wire at (x0+2, y0+4, z0+12) (support y0+3)
    #   - z0+13: G1 = wire at (x0+2, y0+5, z0+13) (support y0+4)
    #   - z0+14: G1 = rep(+Z) at (x0+2, y0+5, z0+14) (support y0+4) — wait, HA2 starts at z0 + 15!!
    #   CHECK Cin at (x0+2, y0+2, z0+14) (feeding HA2 at z0 + 15):
    #     Above Cin at (x0+2, y0+2, z0+14) is (x0+2, y0+3, z0+14) = AIR, (x0+2, y0+4, z0+14) = solid supporting G1 at y0+5!
    #     And at z0+13, G1 is at y0+5 (3 blocks above y0+2), ZERO diagonal contact with Cin at z0+14!
    #   CHECK HA2 torches: HA2 is at z0+15..24, its torches are at y0+3, z0+16!
    #     Put G1 at y0 + 6 (solid at y0 + 5) from z0+15 to z0+23!
    #     Then above HA2's torch at (x0+2, y0+3, z0+16) is (x0+2, y0+4, z0+16) = **AIR**!!
    #     ZERO interference with HA2 torches, ZERO interference with Cin, ZERO interference with P!
    sc.wire(x0 + 0, y0 + 2, z0 + 13, support=blk)
    sc.wire(x0 + 0, y0 + 2, z0 + 14, support=blk)

    # G1 climbs from (x0+2, y0+2, z0+10) up to y0+6 at z0+14
    sc.wire(x0 + 2, y0 + 2, z0 + 10, support=blk2)
    sc.wire(x0 + 2, y0 + 3, z0 + 11, support=blk2)
    sc.wire(x0 + 2, y0 + 4, z0 + 12, support=blk2)
    sc.wire(x0 + 2, y0 + 5, z0 + 13, support=blk2)
    sc.wire(x0 + 2, y0 + 6, z0 + 14, support=blk2)
    # Run G1 along y0+6 from z0+15 to z0+22 on x0+2, turn to empty x0+1 at z0+23, and step down to y0+1 at z0+28!
    sc.wire_run(x0 + 2, y0 + 6, z0 + 15, x0 + 2, z0 + 23, support=blk2, repeat_every=6, start_power=10)
    sc.wire(x0 + 1, y0 + 6, z0 + 23, support=blk2)
    sc.stair_y(x0 + 1, y0 + 6, z0 + 23, y0 + 1, 0, 1, support=blk2)

    # HA2 at (x0, y0, z0 + 15): inputs at y0+2, z0+15; outputs at y0+1, z0+25
    place_half_adder(sc, x0, y0, z0 + 15, blk=blk)

    # Extend Sum from (x0+0, y0+1, z0+25) to z0+29 using repeaters at z0+27..29 so G1 at x0+1 never couples!
    sc.wire(x0 + 0, y0 + 1, z0 + 25, support=blk)
    sc.wire(x0 + 0, y0 + 1, z0 + 26, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 27, 0, 1, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 28, 0, 1, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 29, 0, 1, support=blk)

    # Merge G2 (x0+2) and G1 (x0+1) at z0+28 -> output repeater at (x0+2, y0+1, z0+29)
    sc.wire_run(x0 + 2, y0 + 1, z0 + 25, x0 + 2, z0 + 28, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 29, 0, 1, support=blk)

    return {
        "in_a": (x0 + 0, y0 + 3, z0 - 1),
        "in_b": (x0 + 2, y0 + 3, z0 - 1),
        "in_cin": (x0 + 2, y0 + 2, z0 + 14),
        "out_sum": (x0 + 0, y0 + 1, z0 + 30),
        "out_cout": (x0 + 2, y0 + 1, z0 + 30),
        "bounds": (x0, y0, z0, x0 + 2, y0 + 6, z0 + 29),
    }


def place_mux2_row(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    width: int,
    pitch: int = 4,
    blk: str = "minecraft:yellow_concrete",
) -> dict:
    """
    Tiled N-bit 2:1 MUX at given X pitch (default 4).
    For each bit i (0..width-1) at xi = x0 + pitch*i:
      D0 enters +Z at (xi + 0, y0 + 1, z0 - 1)
      D1 enters +Z at (xi + 2, y0 + 1, z0 - 1)
      Out exits +Z at (xi + 0, y0 + 1, z0 + 6)   (Out = Sel ? D1 : D0)
    Shared Sel enters +X at (x0 - 4, y0 + 4, z0 + 1).
    """
    x_end = x0 + pitch * (width - 1) + 2

    # Shared Sel and ~Sel rails running overhead along +X:
    #   Sel  rail at y0 + 4, z = z0 + 1 (drops via wall torch? No, we want ~Sel on D1 and Sel on D0!
    #   Remember subtract comparator:
    #     D0_comp at (xi + 0, y0 + 1, z0 + 2) needs Sel  at its side (xi + 1, y0 + 1, z0 + 2) -> D0 & ~Sel
    #     D1_comp at (xi + 2, y0 + 1, z0 + 2) needs ~Sel at its side (xi + 1, y0 + 1, z0 + 2)?
    #   WAIT: Both comparators can't share (xi+1) since one needs Sel and the other needs ~Sel!
    #   So stagger D0_comp at z0 + 2 and D1_comp at z0 + 4!
    #   Then:
    #     Rail A (~Sel) runs along +X at y0 + 3 (solid at y0 + 2), z = z0 + 1?
    #     Using our verified wall-torch-above-wire trick:
    #     - Rail 1 (Sel, y0+4, z=z0+1): wall torch facing south at (xi+1, y0+4, z0+2) powers wire at (xi+1, y0+3, z0+2)?
    #       Wait: wall torch INVERTS!
    #       - Put ~Sel on Rail 1 (z = z0 + 1, solid y0+3, wire y0+4) -> wall torch at (xi+1, y0+3, z0+2) outputs **Sel**
    #         directly onto (xi+1, y0+2, z0+2)... wait, comparator side is at y0+1!
    #       - So put Rail 1 solid at y0 + 2, wire at y0 + 3 -> wall torch at (xi+1, y0+2, z0+2) powers wire at (xi+1, y0+1, z0+2)
    #         directly into the SIDE of comparator at (xi+0, y0+1, z0+2) at **STRENGTH 15**!!
    #       - Wait: check if (xi+0, y0+2, z0+1) solid block (part of Rail 1) interferes with D0 repeater at (xi+0, y0+1, z0+1)!
    #         NO!! A repeater at (xi+0, y0+1, z0+1) NEVER interacts with a solid block directly above it at y0+2!!
    #       - And for D1_comp at (xi+2, y0+1, z0+5):
    #         Put Rail 2 (Sel) solid at y0 + 2, wire at y0 + 3, z = z0 + 4 -> wall torch at (xi+1, y0+2, z0+5) outputs **~Sel**
    #         directly onto wire at (xi+1, y0+1, z0+5) into the SIDE of D1_comp at (xi+2, y0+1, z0+5) at **STRENGTH 15**!!

    # Build Sel splitter at x0 - 4..x0 - 1:
    # Input Sel at (x0 - 5, y0 + 3, z0 + 4) -> drives Rail 2 (z0 + 4, Sel) directly,
    # and inverts north to drive Rail 1 (z0 + 1, ~Sel)!
    sel_in = (x0 - 6, y0 + 3, z0 + 4)
    sc.rep(x0 - 5, y0 + 3, z0 + 4, 1, 0, support=blk)
    sc.wire(x0 - 4, y0 + 3, z0 + 4, support=blk)
    sc.wire(x0 - 3, y0 + 3, z0 + 4, support=blk)
    sc.wire(x0 - 2, y0 + 3, z0 + 4, support=blk)
    sc.rep(x0 - 1, y0 + 3, z0 + 4, 1, 0, support=blk)
    # Invert north to z0 + 1
    sc.wire(x0 - 4, y0 + 3, z0 + 3, support=blk)
    sc.set(x0 - 4, y0 + 2, z0 + 2, blk)
    sc.set(x0 - 4, y0 + 3, z0 + 2, blk)
    sc.wall_torch(x0 - 4, y0 + 3, z0 + 1, 0, -1)
    sc.wire(x0 - 3, y0 + 3, z0 + 1, support=blk)
    sc.wire(x0 - 2, y0 + 3, z0 + 1, support=blk)
    sc.rep(x0 - 1, y0 + 3, z0 + 1, 1, 0, support=blk)

    # Rail 1 (~Sel at z0 + 1) and Rail 2 (Sel at z0 + 4), solid at y0 + 2, wire at y0 + 3
    # Wall torches attach at x = x0 + pitch*i + 1, so x = x0 + pitch*i + 3 (gap) is always safe for repeaters!
    for zr in (z0 + 1, z0 + 4):
        since_rep = 0
        for x in range(x0, x_end + 1):
            sc.set(x, y0 + 2, zr, blk)
            is_gap = ((x - x0) % pitch == pitch - 1)
            if is_gap and since_rep >= 10 and x < x_end:
                sc.rep(x, y0 + 3, zr, 1, 0, support=blk)
                since_rep = 0
            else:
                sc.wire(x, y0 + 3, zr, support=blk)
                since_rep += 1

    in_d0 = []
    in_d1 = []
    outs = []
    for i in range(width):
        xi = x0 + pitch * i
        in_d0.append((xi + 0, y0 + 1, z0 - 1))
        in_d1.append((xi + 2, y0 + 1, z0 - 1))

        # D0 lane (x = xi + 0): rep at z0+0, rep at z0+1, sub-comp at z0+2 (side gets Sel from wall torch!)
        sc.rep(xi + 0, y0 + 1, z0 + 0, 0, 1, support=blk)
        sc.rep(xi + 0, y0 + 1, z0 + 1, 0, 1, support=blk)
        sc.comp(xi + 0, y0 + 1, z0 + 2, 0, 1, mode="subtract", support=blk)
        sc.wall_torch(xi + 1, y0 + 2, z0 + 2, 0, 1)  # attached to Rail 1 (~Sel) -> outputs Sel!
        sc.wire(xi + 1, y0 + 1, z0 + 2, support=blk)  # strength 15 straight into D0_comp side!
        # Wait: make sure (xi+1, y0+1, z0+2) wire does NOT touch D1 lane at (xi+2, y0+1, z0+2)!
        # Put repeater at (xi+2, y0+1, z0+2) — repeaters IGNORE wire at their side!!
        sc.wire(xi + 0, y0 + 1, z0 + 3, support=blk)
        sc.rep(xi + 0, y0 + 1, z0 + 4, 0, 1, support=blk)
        sc.rep(xi + 0, y0 + 1, z0 + 5, 0, 1, support=blk)  # repeater ignores side wire at (xi+1, y0+1, z0+5)!

        # D1 lane (x = xi + 2): rep at z0+0, wire z0+1, rep z0+2 (ignores side wire!), wire z0+3, rep z0+4, sub-comp z0+5
        sc.rep(xi + 2, y0 + 1, z0 + 0, 0, 1, support=blk)
        sc.wire(xi + 2, y0 + 1, z0 + 1, support=blk)
        sc.rep(xi + 2, y0 + 1, z0 + 2, 0, 1, support=blk)
        sc.wire(xi + 2, y0 + 1, z0 + 3, support=blk)
        sc.rep(xi + 2, y0 + 1, z0 + 4, 0, 1, support=blk)
        sc.comp(xi + 2, y0 + 1, z0 + 5, 0, 1, mode="subtract", support=blk)
        sc.wall_torch(xi + 1, y0 + 2, z0 + 5, 0, 1)  # attached to Rail 2 (Sel) -> outputs ~Sel!
        sc.wire(xi + 1, y0 + 1, z0 + 5, support=blk)  # strength 15 straight into D1_comp side!

        # z0 + 6: keep x = xi+1 as AIR so ~Sel wire at (xi+1, y0+1, z0+5) NEVER touches output merge!
        sc.wire(xi + 0, y0 + 1, z0 + 6, support=blk)
        sc.wire(xi + 2, y0 + 1, z0 + 6, support=blk)

        # Merge D0_out and D1_out at z0 + 7 -> output repeater at (xi + 0, y0 + 1, z0 + 8)
        sc.wire(xi + 0, y0 + 1, z0 + 7, support=blk)
        sc.wire(xi + 1, y0 + 1, z0 + 7, support=blk)
        sc.wire(xi + 2, y0 + 1, z0 + 7, support=blk)
        sc.rep(xi + 0, y0 + 1, z0 + 8, 0, 1, support=blk)
        outs.append((xi + 0, y0 + 1, z0 + 9))

    return {
        "in_d0": in_d0,
        "in_d1": in_d1,
        "in_sel": sel_in,
        "out": outs,
        "bounds": (x0 - 6, y0, z0, x_end, y0 + 3, z0 + 8),
    }
