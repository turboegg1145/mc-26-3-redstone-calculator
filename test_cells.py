#!/usr/bin/env python3
"""
Exhaustive Live Minecraft 26.3 Verification of Standard Cells:
  1. Universal 2-tick PLA (tested with the exact ADD3 4-bit truth table!)
  2. 4-wide Half Adder (all 4 combinations)
  3. 4-wide Full Adder (all 8 combinations)
  4. Tiled 4-bit 2:1 MUX (multiple combinations with Sel=0 and Sel=1)
"""
from rs_core import Schematic
from rs_cells import place_pla, place_half_adder, place_full_adder, place_mux2_row
from mc_rcon import MCRcon


def build_and_verify():
    sc = Schematic(origin=(0, 20, 0))

    # 1. Half Adder at (0, 0, 0)
    ha = place_half_adder(sc, 0, 0, 0)
    # Put output lamps right after output repeaters
    sc.set(*ha["out_sum"], "minecraft:redstone_lamp")
    sc.set(*ha["out_cout"], "minecraft:redstone_lamp")

    # 2. Full Adder at (12, 0, 0)
    fa = place_full_adder(sc, 12, 0, 0)
    sc.set(*fa["out_sum"], "minecraft:redstone_lamp")
    sc.set(*fa["out_cout"], "minecraft:redstone_lamp")

    # 3. 4-bit 2:1 MUX at (30, 0, 0)
    mux = place_mux2_row(sc, 30, 0, 0, width=4, pitch=4)
    for out_p in mux["out"]:
        sc.set(*out_p, "minecraft:redstone_lamp")

    # 4. Universal PLA implementing ADD3 (4 inputs -> 4 outputs, x in 0..9) at (10, 0, 45)
    # Exact 8 product terms for ADD3(x0, x1, x2, x3) for x in 0..9:
    #   P0: x3=1, x0=0  (x=8 -> y=11 = 1011 -> y3, y1, y0)
    #   P1: x3=1, x0=1  (x=9 -> y=12 = 1100 -> y3, y2)
    #   P2: x2=1, x1=1, x0=1 (x=7 -> y=10 = 1010 -> y3, y1)
    #   P3: x2=1, x1=1, x0=0 (x=6 -> y=9  = 1001 -> y3, y0)
    #   P4: x2=1, x1=0, x0=1 (x=5 -> y=8  = 1000 -> y3)
    #   P5: x2=1, x1=0, x0=0 (x=4 -> y=4  = 0100 -> y2)
    #   P6: x2=0, x1=1       (x=2,3 -> y=2,3 -> y1)
    #   P7: x3=0, x2=0, x0=1 (x=1,3 -> y=1,3 -> y0)
    add3_prods = [
        [(3, 1), (0, 0)],          # P0: 8
        [(3, 1), (0, 1)],          # P1: 9
        [(2, 1), (1, 1), (0, 1)],  # P2: 7
        [(2, 1), (1, 1), (0, 0)],  # P3: 6
        [(2, 1), (1, 0), (0, 1)],  # P4: 5
        [(2, 1), (1, 0), (0, 0)],  # P5: 4
        [(2, 0), (1, 1)],          # P6: 2,3
        [(3, 0), (2, 0), (0, 1)],  # P7: 1,3
    ]
    add3_outs = [
        [0, 3, 7],        # y0
        [0, 2, 6],        # y1
        [1, 5],           # y2
        [0, 1, 2, 3, 4],  # y3
    ]
    pla = place_pla(sc, 10, 0, 45, num_inputs=4, product_terms=add3_prods, output_terms=add3_outs)
    for out_p in pla["out_ports"]:
        sc.set(*out_p, "minecraft:redstone_lamp")

    # Export datapack directly into running MC 26.3 server
    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_cells"
    sc.export_datapack(dp_dir, namespace="test_cells", func_name="build")

    with MCRcon() as r:
        print("Reloading datapacks:", r.cmd("reload"))
        print("Building test_cells:", r.cmd("function test_cells:build"))
        r.tick_sprint(30)

        def set_bit(local_pos, val):
            wx, wy, wz = sc.world_pos(*local_pos)
            blk = "minecraft:redstone_block" if val else "minecraft:air"
            r.cmd(f"setblock {wx} {wy} {wz} {blk}")

        def get_lamp(local_pos):
            wx, wy, wz = sc.world_pos(*local_pos)
            return r.read_lamp(wx, wy, wz)

        # Test 1: Half Adder (all 4)
        print("\n=== Testing HalfAdder on live MC 26.3 ===")
        for a in (0, 1):
            for b in (0, 1):
                set_bit(ha["in_a"], a)
                set_bit(ha["in_b"], b)
                r.tick_sprint(30)
                s = get_lamp(ha["out_sum"])
                c = get_lamp(ha["out_cout"])
                exp_s, exp_c = a ^ b, a & b
                status = "OK" if (s == exp_s and c == exp_c) else "FAIL"
                print(f"  A={a}, B={b} -> Sum={s} (exp {exp_s}), Cout={c} (exp {exp_c}) [{status}]")
                assert status == "OK"

        # Test 2: Full Adder (all 8)
        print("\n=== Testing FullAdder on live MC 26.3 ===")
        for a in (0, 1):
            for b in (0, 1):
                for cin in (0, 1):
                    set_bit(fa["in_a"], a)
                    set_bit(fa["in_b"], b)
                    set_bit(fa["in_cin"], cin)
                    r.tick_sprint(50)
                    s = get_lamp(fa["out_sum"])
                    c = get_lamp(fa["out_cout"])
                    tot = a + b + cin
                    exp_s, exp_c = tot & 1, (tot >> 1) & 1
                    status = "OK" if (s == exp_s and c == exp_c) else "FAIL"
                    print(f"  A={a}, B={b}, Cin={cin} -> Sum={s} (exp {exp_s}), Cout={c} (exp {exp_c}) [{status}]")
                    assert status == "OK"

        # Test 3: 4-bit 2:1 MUX
        print("\n=== Testing 4-bit 2:1 MUX on live MC 26.3 ===")
        for d0, d1, sel in [(0b1010, 0b0101, 0), (0b1010, 0b0101, 1), (0b1100, 0b0011, 0), (0b1100, 0b0011, 1), (0b1111, 0b0000, 1)]:
            for i in range(4):
                set_bit(mux["in_d0"][i], (d0 >> i) & 1)
                set_bit(mux["in_d1"][i], (d1 >> i) & 1)
            set_bit(mux["in_sel"], sel)
            r.tick_sprint(30)
            got = sum(get_lamp(mux["out"][i]) << i for i in range(4))
            exp = d1 if sel else d0
            status = "OK" if got == exp else "FAIL"
            print(f"  D0={d0:04b}, D1={d1:04b}, Sel={sel} -> Out={got:04b} (exp {exp:04b}) [{status}]")
            assert status == "OK"

        # Test 4: Universal 2-tick PLA (ADD3 0..9)
        print("\n=== Testing Universal 2-Tick PLA (ADD3 0..9) on live MC 26.3 ===")
        for x in range(10):
            for i in range(4):
                set_bit(pla["in_ports"][i], (x >> i) & 1)
            r.tick_sprint(30)
            got = sum(get_lamp(pla["out_ports"][i]) << i for i in range(4))
            exp = x + 3 if x >= 5 else x
            status = "OK" if got == exp else "FAIL"
            print(f"  x={x} ({x:04b}) -> y={got} ({got:04b}, exp {exp}) [{status}]")
            assert status == "OK"

        print("\nALL STANDARD CELL TESTS PASSED 100% IN REAL MINECRAFT 26.3!!")


if __name__ == "__main__":
    build_and_verify()
