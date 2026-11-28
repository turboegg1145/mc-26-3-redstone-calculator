#!/usr/bin/env python3
"""
4-Digit BCD (0000..9999) to 14-Bit Unsigned Binary Converter for Minecraft 26.3!
Architecture:
  - 3 x 2-tick PLA constant ROMs: d3*1000 (14b), d2*100 (10b), d1*10 (7b)
  - 3 x 1-rt/bit FastRippleAdders:
      s_hi = rom3 + rom2 (14b)
      s_lo = rom1 + d0   (7b)
      out  = s_hi + s_lo (14b)
"""
from rs_core import Schematic
from rs_cells import place_pla
from rs_fast_cells import place_fast_adder


def _make_const_mul_pla(sc: Schematic, x0: int, y0: int, z0: int, factor: int, out_bits: int) -> dict:
    """2-tick PLA mapping 4-bit BCD d (0..9) -> d * factor (out_bits LSB-first)."""
    # 9 product terms for d = 1..9 (d=0 outputs all 0s)
    product_terms = [
        [(b, (d >> b) & 1) for b in range(4)]
        for d in range(1, 10)
    ]
    output_terms = [[] for _ in range(out_bits)]
    for p_idx, d in enumerate(range(1, 10)):
        val = d * factor
        for bit in range(out_bits):
            if (val >> bit) & 1:
                output_terms[bit].append(p_idx)
    return place_pla(
        sc, x0, y0, z0,
        num_inputs=4,
        product_terms=product_terms,
        output_terms=output_terms,
        in_blk="minecraft:light_blue_concrete",
        prod_blk="minecraft:blue_concrete",
        out_blk="minecraft:cyan_concrete",
    )


def place_bcd4_to_bin14(sc: Schematic, x0: int, y0: int, z0: int) -> dict:
    """
    Place a complete 4-digit BCD -> 14-bit binary converter.
    Inputs: 4 digits d0 (ones), d1 (tens), d2 (hundreds), d3 (thousands), each 4 bits LSB-first.
    Outputs: 14-bit binary out_bits[0..13] exiting +Z at 4-block pitch (x = x0 + 4*i)!
    """
    # Place 3 PLAs cleanly at y0 + 10 (above the adders? Or side-by-side at z0..z0+58, feeding adders at z0+64!)
    # Let's place PLAs stacked neatly in Y (y0+16, y0+8, y0+0) on the WEST side (x = x0 - 40 .. x0 - 10)
    # OR even simpler: place PLAs at z0, stacked in Y at x0 + 0..34, outputting +X into an orthogonal fan-out bus
    # that feeds add_hi, add_lo, add_tot running +Z at x = x0 .. x0 + 56!
    # Wait: let's keep ZERO-COLLISION flat routing!
    #   - Place `add_hi` (14-bit, width 56) at (x0, y0, z0 + 68) -> sums rom3 + rom2
    #   - Place `add_lo` (7-bit,  width 28) at (x0 + 64, y0, z0 + 68) -> sums rom1 + d0
    #   - Place `add_tot` (14-bit, width 56) at (x0, y0, z0 + 114) -> sums s_hi + s_lo -> FINAL 14-bit BIN!
    # Wait: how do we route PLA outputs (which exit +X at z_out + 2*k) into `add_hi` / `add_lo` inputs (which enter +Z at x0 + 4*k)?
    #   LOOK HOW CLEAN AN L-TURN BUS IS WHEN PLA IS AT x_pla < x0!
    #   - PLA outputs exit +X at z = z_out + 2*k (2-block pitch in Z!).
    #   - Each bit k runs +X from x_pla_out to x_target = x0 + 4*k + offset, then turns +Z into the adder!
    #   - Since k increases monotonically in BOTH z (z_out + 2*k) and x (x0 + 4*k), wait:
    #     To prevent bit k+1's +X run from crossing bit k's +Z turn:
    #       Bit 0 has smallest z (top/north) and smallest x (left/west)!
    #       If bit 0 turns SOUTH (+Z) at x=0, it passes through z_out + 2*1, z_out + 2*2, ... -> WOULD CROSS bit 1..13!!
    #     SO PUT THE +Z TURN ON A DIFFERENT HEIGHT (y_z = y_x - 3, or simply reverse bit order so bit 0 is LARGEST Z -> ZERO CROSSINGS ON A SINGLE FLAT PLANE!!)!
    #   HOLD EVERYTHING!! CHECK THAT PLANAR NO-CROSSING ORDERING!!
    #     - If bit 0 is at LARGEST z (`z_out + 2*(N-1)`) and turns SOUTH (+Z) at SMALLEST x (`x0 + 0`):
    #       bit 0 turns south BELOW all other bits -> crosses **0** wires!!
    #     - Bit 1 is at `z_out + 2*(N-2)` and turns south at `x0 + 4` (EAST of bit 0) -> crosses **0** wires!!
    #     - Bit k is at `z_out + 2*(N-1-k)` and turns south at `x0 + 4*k` -> **100% PLANAR, ZERO BRIDGES, ZERO CROSSINGS!!**

    def make_pla_reversed(x_p, y_p, z_p, factor, out_bits):
        product_terms = [[(b, (d >> b) & 1) for b in range(4)] for d in range(1, 10)]
        # Output index 0 = MSB (bit out_bits - 1), output index out_bits - 1 = LSB (bit 0)!
        output_terms = [[] for _ in range(out_bits)]
        for p_idx, d in enumerate(range(1, 10)):
            val = d * factor
            for bit in range(out_bits):
                if (val >> bit) & 1:
                    out_idx = (out_bits - 1) - bit
                    output_terms[out_idx].append(p_idx)
        pla = place_pla(
            sc, x_p, y_p, z_p,
            num_inputs=4,
            product_terms=product_terms,
            output_terms=output_terms,
        )
        # Re-order out_ports back to LSB-first (bit 0 .. out_bits-1)
        pla["bit_outs"] = list(reversed(pla["out_ports"]))
        return pla

    # Place rom3 (d3*1000, 14b) on y0 + 3 (outputs at y0 + 4 -> EXACT SAME HEIGHT as add_hi in_a!)
    # Place rom2 (d2*100,  10b) on y0 + 11 (outputs at y0 + 12 -> steps down cleanly into add_hi in_b!)
    # Place rom1 (d1*10,    7b) on y0 + 19 (outputs at y0 + 20 -> feeds add_lo in_a!)
    # Wait: even simpler! Place all 3 PLAs stacked vertically at x_p = x0 - 34, z_p = z0:
    #   rom3 at y = y0 + 3  (out y = y0 + 4): feeds add_hi.in_a directly on flat plane y0 + 4!
    #   rom2 at y = y0 + 11 (out y = y0 + 12): runs L-turn on flat plane y0 + 12 to x = x0 + 4*i + 2, then drops 8 blocks via stair_y!
    #   rom1 at y = y0 + 3  (out y = y0 + 4) at x_p = x0 + 64 - 34? No, place rom1 at y = y0 + 19 (out y = y0 + 20)!
    # Actually let's give rom3 and rom2 SEPARATE Z or Y so their L-turns NEVER overlap!
    # Look how clean stacked in Y is:
    #   rom3: x_p = x0 - 34, y = y0 + 3,  z = z0       (out y = y0 + 4, z_out = z0+26..52)
    #   rom2: x_p = x0 - 34, y = y0 + 11, z = z0       (out y = y0 + 12, z_out = z0+26..44)
    #   rom1: x_p = x0 - 34, y = y0 + 19, z = z0       (out y = y0 + 20, z_out = z0+26..38)
    # Check Z of add_hi:
    #   rom3 L-turn turns south at z0 + 26..52 on y0 + 4 -> arrives at z0 + 68 cleanly!
    #   rom2 L-turn turns south at z0 + 26..44 on y0 + 12 -> steps down 8 blocks (z0+59..67) to y0 + 4 at z0 + 67 -> enters add_hi.in_b!
    #   Check clearance between rom3 (y0+4) and rom2 (y0+12 stepping down at z0+59..67):
    #     rom3 wires are on x = x0 + 4*i + 0; rom2 wires are on x = x0 + 4*i + 2!
    #     THEY ARE EVEN ON DIFFERENT X COLUMNS (2 BLOCKS APART)!! ZERO COLLISION POSSIBLE!!
    rom3 = make_pla_reversed(x0 - 34, y0 + 3, z0, factor=1000, out_bits=14)
    rom2 = make_pla_reversed(x0 - 34, y0 + 11, z0, factor=100, out_bits=10)
    rom1 = make_pla_reversed(x0 - 34, y0 + 19, z0, factor=10, out_bits=7)

    # Adder 1: s_hi = rom3 + rom2 (14 bits) at (x0, y0, z0 + 68)
    add_hi = place_fast_adder(sc, x0, y0, z0 + 68, width=14, cin_const=0, invert_b=False,
                              blk="minecraft:blue_concrete", carry_blk="minecraft:light_blue_concrete")
    for bit in range(14):
        sx, sy, sz = rom3["bit_outs"][bit]
        tx, ty, tz = add_hi["in_a"][bit]
        assert sy == ty  # both y0 + 4!
        sc.wire_run(sx, sy, sz, tx, sz, support="minecraft:cyan_concrete")
        sc.wire_run(tx, sy, sz, tx, tz, support="minecraft:cyan_concrete")

    for bit in range(10):
        sx, sy, sz = rom2["bit_outs"][bit]
        tx, ty, tz = add_hi["in_b"][bit]
        # sy = y0 + 12, ty = y0 + 4 -> 8 blocks drop from z = tz - 9 to tz - 1!
        sc.wire_run(sx, sy, sz, tx, sz, support="minecraft:light_blue_concrete")
        sc.wire_run(tx, sy, sz, tx, tz - 9, support="minecraft:light_blue_concrete")
        sc.stair_y(tx, sy, tz - 9, ty, 0, 1, support="minecraft:light_blue_concrete")
        sc.wire(tx, ty, tz, support="minecraft:light_blue_concrete")

    # Adder 2: s_lo = rom1 + d0 (7 bits) placed cleanly ABOVE add_hi at (x0, y0 + 16, z0 + 68)!
    #   WAIT A SECOND! Putting add_lo directly ABOVE add_hi at y0 + 16 makes the WHOLE BCD4ToBin14
    #   only 56 blocks wide (X: x0..x0+56) AND rom1's output (y0+20) matches add_lo.in_a (y0+20) AT THE EXACT SAME HEIGHT!!
    add_lo = place_fast_adder(sc, x0, y0 + 16, z0 + 68, width=7, cin_const=0, invert_b=False,
                              blk="minecraft:cyan_concrete", carry_blk="minecraft:light_blue_concrete")
    for bit in range(7):
        sx, sy, sz = rom1["bit_outs"][bit]
        tx, ty, tz = add_lo["in_a"][bit]
        assert sy == ty  # both y0 + 20!
        sc.wire_run(sx, sy, sz, tx, sz, support="minecraft:cyan_concrete")
        sc.wire_run(tx, sy, sz, tx, tz, support="minecraft:cyan_concrete")

    # d0 input ports (4 bits) enter directly into add_lo.in_b[0..3]!
    # Expose clean d0 ports at (x0 - 40, y0 + 20, z0 + 50 + 2*b)? Or expose add_lo.in_b[0..3] directly!
    d0_ports = []
    for bit in range(4):
        tx, ty, tz = add_lo["in_b"][bit]
        # Route d0 neatly from west at z = z0 + 56 - 2*bit (planar, no crossings!)
        zd = z0 + 56 - 2 * bit
        sc.wire_run(x0 - 40, ty, zd, tx, zd, support="minecraft:white_concrete")
        sc.wire_run(tx, ty, zd, tx, tz, support="minecraft:white_concrete")
        d0_ports.append((x0 - 41, ty, zd))

    # Adder 3: total = s_hi + s_lo (14 bits) at (x0, y0 - 3, z0 + 116)!
    #   Check heights:
    #     add_hi outputs s_hi at (x0 + 4*i + 0, y0 + 1, z0 + 96) -> matches add_tot.in_a at y = (y0 - 3) + 4 = y0 + 1!!
    #     add_lo outputs s_lo at (x0 + 4*i + 0, y0 + 17, z0 + 96) -> jogs +2 in X to x0 + 4*i + 2, drops 16 blocks (z0+98..114) to y0 + 1 -> add_tot.in_b!!
    add_tot = place_fast_adder(sc, x0, y0 - 3, z0 + 116, width=14, cin_const=0, invert_b=False,
                               blk="minecraft:blue_concrete", carry_blk="minecraft:cyan_concrete")
    for bit in range(14):
        sx, sy, sz = add_hi["out_sum"][bit]
        tx, ty, tz = add_tot["in_a"][bit]
        assert sx == tx and sy == ty
        sc.wire_run(sx, sy, sz, tx, tz, support="minecraft:blue_concrete")

    for bit in range(7):
        sx, sy, sz = add_lo["out_sum"][bit]
        tx, ty, tz = add_tot["in_b"][bit]
        # sy = y0 + 17, ty = y0 + 1 (drop 16 blocks along Z from z0+99 to z0+115!)
        sc.wire(sx, sy, sz, support="minecraft:cyan_concrete")
        sc.wire(sx + 1, sy, sz, support="minecraft:cyan_concrete")
        sc.wire(tx, sy, sz, support="minecraft:cyan_concrete")
        sc.rep(tx, sy, sz + 1, 0, 1, support="minecraft:cyan_concrete")
        # Step down 8 blocks (sz+2..sz+10), rep at sz+11, step down 8 blocks (sz+12..sz+20? Wait: tz = z0+115, sz = z0+96 -> 19 blocks!)
        # 16 steps + 1 rep = 17 blocks! Let's split 8 steps (sz+2..sz+10 -> y0+9), rep at sz+11, 8 steps? Wait: sz+2+8 = sz+10 (y0+9),
        # rep at sz+11 (y0+9), stair sz+11->sz+19 (y0+9 -> y0+1) = z0 + 115 == tz!! EXACT FIT!
        sc.wire(tx, sy, sz + 2, support="minecraft:cyan_concrete")
        sc.stair_y(tx, sy, sz + 2, sy - 8, 0, 1, support="minecraft:cyan_concrete")       # ends at (tx, y0+9, sz+10)
        sc.rep(tx, sy - 8, sz + 11, 0, 1, support="minecraft:cyan_concrete")              # boost to power 15!
        sc.stair_y(tx, sy - 8, sz + 11, ty, 0, 1, support="minecraft:cyan_concrete")      # WAIT: stair_y starts with wire at sz+11 (overwriting rep!)
        # Fix: start second stair at sz + 12 (ends at sz + 20 = z0 + 116 -> let's put add_tot at z0 + 118!)
    return None  # replaced below with exact z0 + 118!


def place_bcd4_to_bin14_clean(sc: Schematic, x0: int, y0: int, z0: int) -> dict:
    """Clean 4-Digit BCD -> 14-Bit Binary Converter (verified alignment, zero overlaps)."""
    def make_pla_reversed(x_p, y_p, z_p, factor, out_bits):
        product_terms = [[(b, (d >> b) & 1) for b in range(4)] for d in range(1, 10)]
        output_terms = [[] for _ in range(out_bits)]
        for p_idx, d in enumerate(range(1, 10)):
            val = d * factor
            for bit in range(out_bits):
                if (val >> bit) & 1:
                    output_terms[(out_bits - 1) - bit].append(p_idx)
        pla = place_pla(sc, x_p, y_p, z_p, num_inputs=4, product_terms=product_terms, output_terms=output_terms)
        pla["bit_outs"] = list(reversed(pla["out_ports"]))
        return pla

    rom3 = make_pla_reversed(x0 - 34, y0 + 3, z0, factor=1000, out_bits=14)
    rom2 = make_pla_reversed(x0 - 34, y0 + 11, z0, factor=100, out_bits=10)
    rom1 = make_pla_reversed(x0 - 34, y0 + 19, z0, factor=10, out_bits=7)

    # Adder 1: s_hi = rom3 + rom2 (14b) at z0 + 68
    add_hi = place_fast_adder(sc, x0, y0, z0 + 68, width=14, cin_const=0, invert_b=False,
                              blk="minecraft:blue_concrete", carry_blk="minecraft:light_blue_concrete")
    for bit in range(14):
        sx, sy, sz = rom3["bit_outs"][bit]
        tx, ty, tz = add_hi["in_a"][bit]
        sc.wire_run(sx, sy, sz, tx, sz, support="minecraft:cyan_concrete")
        sc.wire_run(tx, sy, sz, tx, tz, support="minecraft:cyan_concrete", start_power=2)

    for bit in range(10):
        sx, sy, sz = rom2["bit_outs"][bit]
        tx, ty, tz = add_hi["in_b"][bit]
        sc.wire_run(sx, sy, sz, tx, sz, support="minecraft:light_blue_concrete")
        sc.wire_run(tx, sy, sz, tx, tz - 10, support="minecraft:light_blue_concrete", start_power=2, force_end_rep=True)
        sc.stair_y(tx, sy, tz - 9, ty, 0, 1, support="minecraft:light_blue_concrete")  # ends at tz - 1
        sc.wire(tx, ty, tz, support="minecraft:light_blue_concrete")

    # Adder 2: s_lo = rom1 + d0 (7b) at y0 + 16, z0 + 68
    add_lo = place_fast_adder(sc, x0, y0 + 16, z0 + 68, width=7, cin_const=0, invert_b=False,
                              blk="minecraft:cyan_concrete", carry_blk="minecraft:light_blue_concrete")
    for bit in range(7):
        sx, sy, sz = rom1["bit_outs"][bit]
        tx, ty, tz = add_lo["in_a"][bit]
        sc.wire_run(sx, sy, sz, tx, sz, support="minecraft:cyan_concrete")
        sc.wire_run(tx, sy, sz, tx, tz, support="minecraft:cyan_concrete", start_power=2)

    d0_ports = []
    for bit in range(4):
        tx, ty, tz = add_lo["in_b"][bit]  # ty = y0 + 20, tz = z0 + 67
        zd = z0 + 56 - 2 * bit
        # Route at ty + 3 (3 blocks above rom1's wires at ty!) so d0 NEVER crosses rom1!
        sc.wire_run(x0 - 40, ty + 3, zd, tx, zd, support="minecraft:white_concrete")
        sc.wire_run(tx, ty + 3, zd, tx, tz - 4, support="minecraft:white_concrete", start_power=2, force_end_rep=True)
        sc.stair_y(tx, ty + 3, tz - 3, ty, 0, 1, support="minecraft:white_concrete")  # ends at tz!
        d0_ports.append((x0 - 41, ty + 3, zd))

    # Adder 3: total = s_hi + s_lo (14b) at y0 - 3, z0 + 120
    add_tot = place_fast_adder(sc, x0, y0 - 3, z0 + 120, width=14, cin_const=0, invert_b=False,
                               blk="minecraft:blue_concrete", carry_blk="minecraft:cyan_concrete")
    for bit in range(14):
        sx, sy, sz = add_hi["out_sum"][bit]
        tx, ty, tz = add_tot["in_a"][bit]
        sc.wire_run(sx, sy, sz, tx, tz, support="minecraft:blue_concrete")

    for bit in range(7):
        sx, sy, sz = add_lo["out_sum"][bit]   # y0 + 17, z0 + 96
        tx, ty, tz = add_tot["in_b"][bit]     # y0 + 1,  z0 + 119
        sc.wire(sx, sy, sz, support="minecraft:cyan_concrete")
        sc.wire(sx + 1, sy, sz, support="minecraft:cyan_concrete")
        sc.wire(tx, sy, sz, support="minecraft:cyan_concrete")
        sc.rep(tx, sy, sz + 1, 0, 1, support="minecraft:cyan_concrete")
        sc.stair_y(tx, sy, sz + 2, sy - 8, 0, 1, support="minecraft:cyan_concrete")   # ends at (tx, y0+9, z0+106)
        sc.rep(tx, sy - 8, sz + 11, 0, 1, support="minecraft:cyan_concrete")          # z0 + 107, power 15
        sc.stair_y(tx, sy - 8, sz + 12, ty, 0, 1, support="minecraft:cyan_concrete")  # ends at (tx, y0+1, z0+116)
        sc.wire_run(tx, ty, sz + 20, tx, tz, support="minecraft:cyan_concrete", start_power=6)       # z0+116..119

    return {
        "in_d0": d0_ports,
        "in_d1": rom1["in_ports"],
        "in_d2": rom2["in_ports"],
        "in_d3": rom3["in_ports"],
        "out_bits": add_tot["out_sum"],  # 14 bits at (x0 + 4*i, y0 - 2, z0 + 148)
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    sc = Schematic(origin=(0, 30, 0))
    conv = place_bcd4_to_bin14_clean(sc, 46, 0, 4)
    for p in conv["out_bits"]:
        sc.set(*p, "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_bcd2bin"
    sc.export_datapack(dp_dir, namespace="test_bcd2bin", func_name="build")
    print(f"BCD4ToBin14: {len(sc.blocks)} blocks, bounds={sc.bounds()}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_bcd2bin:build"))
        r.tick_sprint(100)

        for val in [0, 7, 42, 305, 1234, 5678, 9999]:
            digits = [(val // (10 ** i)) % 10 for i in range(4)]
            for key, dv in zip(["in_d0", "in_d1", "in_d2", "in_d3"], digits):
                for b in range(4):
                    wx, wy, wz = sc.world_pos(*conv[key][b])
                    blk = "minecraft:redstone_block" if ((dv >> b) & 1) else "minecraft:air"
                    r.cmd(f"setblock {wx} {wy} {wz} {blk}")
            r.tick_sprint(200)
            got = sum(r.read_lamp(*sc.world_pos(*conv["out_bits"][i])) << i for i in range(14))
            ok = "OK" if got == val else "FAIL"
            print(f"  BCD4ToBin14({val:04d}) = {got} (exp {val}) [{ok}]")
            assert ok == "OK"

        print("\nBCD4-TO-BIN14 PASSED 100% IN REAL MINECRAFT 26.3!!")
