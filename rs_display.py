#!/usr/bin/env python3
"""
Binary-to-BCD Double-Dabble Converter (using verified 8-wide ADD3 cells),
Leading-Zero Blanking, 2-Tick PLA BCD-to-7-Segment Decoders, and
Giant Zero-Bleed 5x9 7-Segment Redstone Lamp Display Wall for MC 26.3!
"""
from rs_core import Schematic, MirroredZView
from rs_cells import place_pla
from rs_fast_cells import place_add3
from rs_routing import via_up


# Standard 7-segment bitmaps: segs 0..6 = [a, b, c, d, e, f, g]
SEVEN_SEG_MAP = {
    0: [0, 1, 2, 3, 4, 5],
    1: [1, 2],
    2: [0, 1, 3, 4, 6],
    3: [0, 1, 2, 3, 6],
    4: [1, 2, 5, 6],
    5: [0, 2, 3, 5, 6],
    6: [0, 2, 3, 4, 5, 6],
    7: [0, 1, 2],
    8: [0, 1, 2, 3, 4, 5, 6],
    9: [0, 1, 2, 3, 5, 6],
}

# Reverse lookup for decoding lit lamps back into characters during verification!
SEG_TUPLE_TO_CHAR = {
    tuple(1 if s in segs else 0 for s in range(7)): str(d)
    for d, segs in SEVEN_SEG_MAP.items()
}
SEG_TUPLE_TO_CHAR[(0, 0, 0, 0, 0, 0, 0)] = " "


def place_parallel_shift_left(
    sc,
    x0: int,
    y0: int,
    z0: int,
    num_wires: int,
    blk: str = "minecraft:indigo_concrete",
) -> tuple[list[tuple[int, int, int]], list[tuple[int, int, int]]]:
    """
    Shift `num_wires` parallel 2-pitch wires (at x0 + 2*k) left by +2 in X (k -> k+1)
    in a constant 8 blocks of Z (z0 .. z0 + 7) regardless of num_wires!
    Even k stay at y0 + 1; odd k step up to y0 + 4 to cross cleanly over even k!
    Input ports:  (x0 + 2*k, y0 + 1, z0 - 1) for k in 0..num_wires-1
    Output ports: (x0 + 2*(k+1), y0 + 1, z0 + 8) for k in 0..num_wires-1
      (Leaving (x0 + 0, y0 + 1, z0 + 8) free for the newly shifted-in bit!)
    """
    blk_hi = "minecraft:light_blue_concrete"
    blk_lo = "minecraft:blue_concrete"
    in_ports = []
    out_ports = []
    for k in range(num_wires):
        xk = x0 + 2 * k
        in_ports.append((xk, y0 + 1, z0 - 1))
        out_ports.append((xk + 2, y0 + 1, z0 + 8))
        if (k % 2) == 0:
            # Even k stays low at y0 + 1, jogs +2 in X at z0 + 3
            sc.rep(xk, y0 + 1, z0 + 0, 0, 1, support=blk_lo)
            sc.wire(xk, y0 + 1, z0 + 1, support=blk_lo)
            sc.wire(xk, y0 + 1, z0 + 2, support=blk_lo)
            sc.wire(xk, y0 + 1, z0 + 3, support=blk_lo)
            sc.wire(xk + 1, y0 + 1, z0 + 3, support=blk_lo)
            sc.wire(xk + 2, y0 + 1, z0 + 3, support=blk_lo)
            sc.wire(xk + 2, y0 + 1, z0 + 4, support=blk_lo)
            sc.wire(xk + 2, y0 + 1, z0 + 5, support=blk_lo)
            sc.wire(xk + 2, y0 + 1, z0 + 6, support=blk_lo)
            sc.rep(xk + 2, y0 + 1, z0 + 7, 0, 1, support=blk_lo)
        else:
            # Odd k steps up to y0 + 4 (z0..z0+3), jogs +2 in X at z0 + 3 (y0+4), steps down to y0 + 1 (z0+4..z0+6)
            sc.rep(xk, y0 + 1, z0 + 0, 0, 1, support=blk_hi)
            sc.wire(xk, y0 + 2, z0 + 1, support=blk_hi)
            sc.wire(xk, y0 + 3, z0 + 2, support=blk_hi)
            sc.wire(xk, y0 + 4, z0 + 3, support=blk_hi)
            sc.wire(xk + 1, y0 + 4, z0 + 3, support=blk_hi)
            sc.wire(xk + 2, y0 + 4, z0 + 3, support=blk_hi)
            sc.wire(xk + 2, y0 + 3, z0 + 4, support=blk_hi)
            sc.wire(xk + 2, y0 + 2, z0 + 5, support=blk_hi)
            sc.wire(xk + 2, y0 + 1, z0 + 6, support=blk_hi)
            sc.rep(xk + 2, y0 + 1, z0 + 7, 0, 1, support=blk_hi)
    return in_ports, out_ports


def place_bin_to_bcd(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    n_bits: int,
    n_digits: int,
    stages_per_floor: int = 4,
) -> dict:
    """
    Folded Multi-Floor Combinational Double-Dabble Binary-to-BCD Converter!
    Uses verified 8-wide ADD3 cells + constant-length parallel shift-left stages,
    snaking cleanly up floors (+Z / -Z via MirroredZView) so even 27-bit -> 8-digit
    fits inside a compact ~68 x 68 x 145 block tower!

    Bit ordering:
      Input binary bits[0..n_bits-1] (LSB first: bit 0 = 2^0, bit n_bits-1 = MSB).
      Output BCD digits[0..n_digits-1] (digit 0 = ones, each digit has 4 bits LSB-first).
      In X: digit d sits at x = x0 + 8*d, bit b sits at x = x0 + 8*d + 2*b.

    Optimization:
      Steps 0, 1, 2 never need ADD3 (a 3-bit value <= 7, wait: after step 2 it can be 0..7 so
      step 3 is the FIRST step that needs ADD3 on digit 0!).
      So we start directly at step = 3 with initial register:
        wire 0 = bits[n_bits - 3]
        wire 1 = bits[n_bits - 2]
        wire 2 = bits[n_bits - 1]
        wires 3.. = 0!
      And each stage s (for s = 3 .. n_bits - 1) does:
        1) ADD3 on every digit d where s >= 3*(d + 1) (other active digits pass straight through)
        2) Shift left by 1 bit, bringing in bits[n_bits - 1 - s] at wire 0!
    """
    assert n_bits >= 4
    total_wires = 4 * n_digits
    num_stages = n_bits - 3  # stages s = 3 .. n_bits - 1
    stage_len = 28 + 8       # 27 (ADD3) + 1 wire + 8 (shift) = 36 blocks per stage (even!)
    floor_h = 12             # 3 * 4 blocks vertical spacing per floor (via_up steps_of_4=3!)
    z_floor_end = z0 + stages_per_floor * stage_len

    bit_in_ports: dict[int, tuple[int, int, int]] = {}
    # Initial 3 MSB bits enter at floor 0, z = z0 - 1, y = y0 + 1
    bit_in_ports[n_bits - 3] = (x0 + 0, y0 + 1, z0 - 1)
    bit_in_ports[n_bits - 2] = (x0 + 2, y0 + 1, z0 - 1)
    bit_in_ports[n_bits - 1] = (x0 + 4, y0 + 1, z0 - 1)

    cur_y = y0
    num_floors = (num_stages + stages_per_floor - 1) // stages_per_floor
    last_out_ports = None

    for idx in range(num_stages):
        s = idx + 3  # Double-Dabble step index (3 .. n_bits - 1)
        floor = idx // stages_per_floor
        pos_in_floor = idx % stages_per_floor
        cur_y = y0 + floor * floor_h
        going_neg_z = (floor % 2 == 1)

        if going_neg_z:
            z_pivot = z0 + (stages_per_floor * stage_len) // 2
            view = MirroredZView(sc, z_pivot)
        else:
            view = sc

        zs = z0 + pos_in_floor * stage_len
        max_before = (1 << s) - 1
        max_after = (1 << (s + 1)) - 1
        active_digits = min(n_digits, len(str(max_before)))
        active_wires = min(4 * active_digits, total_wires)

        # 1) Place ADD3 on eligible digits (z = zs .. zs + 26, outputs at zs + 27 -> 1 wire at zs + 27 -> shift at zs + 28!)
        for d in range(active_digits):
            xd = x0 + 8 * d
            if max_before >= 5 * (10 ** d):
                place_add3(view, xd, cur_y, zs)
                for b in range(4):
                    view.wire(xd + 2 * b, cur_y + 1, zs + 27, support="minecraft:purple_concrete")
            else:
                for b in range(4):
                    w_idx = 4 * d + b
                    if w_idx < active_wires:
                        view.wire_run(xd + 2 * b, cur_y + 1, zs, xd + 2 * b, zs + 27,
                                      support="minecraft:purple_concrete", repeat_every=10, force_end_rep=True)

        # 2) Shift left by 1 bit at zs + 28 .. zs + 35 (exits at zs + 36!)
        wires_to_shift = min(active_wires, total_wires - 1)
        place_parallel_shift_left(view, x0, cur_y, zs + 28, num_wires=wires_to_shift)

        # New incoming bit bits[n_bits - 1 - s] enters at wire 0 (x0 + 0) right after the shift!
        in_bit_idx = n_bits - 1 - s
        view.wire(x0 - 1, cur_y + 1, zs + 34, support="minecraft:cyan_concrete")
        view.wire(x0 + 0, cur_y + 1, zs + 34, support="minecraft:cyan_concrete")
        view.rep(x0 + 0, cur_y + 1, zs + 35, 0, 1, support="minecraft:cyan_concrete")
        local_port = (x0 - 2, cur_y + 1, zs + 34)
        world_local_port = view.map_pos(local_port) if going_neg_z else local_port
        bit_in_ports[in_bit_idx] = world_local_port

        # 3) Floor turnaround or final outputs
        next_digits = min(n_digits, len(str(max_after)))
        next_active = min(4 * next_digits, total_wires)
        if pos_in_floor == stages_per_floor - 1 and idx < num_stages - 1:
            z_end_local = zs + stage_len  # == z_floor_end
            for k in range(next_active):
                xk = x0 + 2 * k
                view.wire(xk, cur_y + 1, z_end_local, support="minecraft:magenta_concrete")
                if going_neg_z:
                    via_up(sc, xk, cur_y + 1, z0 - 2, steps_of_4=3,
                           in_dir=(0, -1), out_dir=(0, 1), blk="minecraft:magenta_concrete")
                else:
                    via_up(sc, xk, cur_y + 1, z_floor_end + 2, steps_of_4=3,
                           in_dir=(0, 1), out_dir=(0, -1), blk="minecraft:magenta_concrete")
        elif idx == num_stages - 1:
            out_dir_z = -1 if going_neg_z else 1
            z_out_local = zs + stage_len
            digits_out = []
            for d in range(n_digits):
                d_ports = []
                for b in range(4):
                    xk = x0 + 8 * d + 2 * b
                    p_local = (xk, cur_y + 1, z_out_local)
                    p_world = view.map_pos(p_local) if going_neg_z else p_local
                    d_ports.append(p_world)
                digits_out.append(d_ports)
            last_out_ports = (digits_out, out_dir_z)

    return {
        "in_bits": [bit_in_ports[i] for i in range(n_bits)],
        "out_digits": last_out_ports[0],   # list of n_digits lists of 4 (x,y,z) ports
        "out_dir_z": last_out_ports[1],    # +1 or -1
        "num_floors": num_floors,
        "top_y": y0 + (num_floors - 1) * floor_h,
    }


def place_seven_seg_decoder(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    with_blank: bool = True,
) -> dict:
    """
    2-Tick Universal PLA BCD-to-7-Segment Decoder!
    Inputs: 4 BCD bits (b0..b3) + optional 5th input `blank` (1 = all segments OFF).
    Outputs: 7 segments [a, b, c, d, e, f, g].
    """
    product_terms = []
    for digit in range(10):
        term = [(b, (digit >> b) & 1) for b in range(4)]
        if with_blank:
            term.append((4, 0))  # blank must be 0
        product_terms.append(term)

    output_terms = [[] for _ in range(7)]
    for digit, segs in SEVEN_SEG_MAP.items():
        for s in segs:
            output_terms[s].append(digit)

    return place_pla(
        sc, x0, y0, z0,
        num_inputs=5 if with_blank else 4,
        product_terms=product_terms,
        output_terms=output_terms,
        in_blk="minecraft:cyan_concrete",
        prod_blk="minecraft:light_blue_concrete",
        out_blk="minecraft:white_concrete",
    )


def place_giant_seven_seg_digit(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    frame_blk: str = "minecraft:black_concrete",
) -> dict:
    """
    Zero-bleed Giant 5x9 7-Segment Redstone Lamp Digit on plane z = z0!
    Player stands on +Z side looking NORTH (-Z): left = smaller X, right = larger X.
    Wait: facing player on +Z side -> repeaters enter from the BACK (-Z side: z = z0 - 1) pointing +Z!
    Every 3-lamp segment is driven by ONE repeater pointing into its middle lamp (zero adjacent segment bleed!).

    Returns dict:
      'seg_in': list of 7 (x, y, z) input ports (at z = z0 - 2, feeding repeater at z = z0 - 1 pointing +Z!)
      'lamp_probes': list of 7 (x, y, z) middle lamp coordinates for live verification!
    """
    # Black bezel frame (7 wide: x0-1 .. x0+5, 11 tall: y0-1 .. y0+9)
    sc.fill(x0 - 1, y0 - 1, z0, x0 + 5, y0 + 9, z0, frame_blk)

    # 7 segments: each is 3 lamps, middle lamp index 1 is driven by repeater at z0 - 1!
    seg_lamps = [
        [(x0 + 1, y0 + 8), (x0 + 2, y0 + 8), (x0 + 3, y0 + 8)],  # 0: a (top)
        [(x0 + 4, y0 + 7), (x0 + 4, y0 + 6), (x0 + 4, y0 + 5)],  # 1: b (top-right)
        [(x0 + 4, y0 + 3), (x0 + 4, y0 + 2), (x0 + 4, y0 + 1)],  # 2: c (bot-right)
        [(x0 + 1, y0 + 0), (x0 + 2, y0 + 0), (x0 + 3, y0 + 0)],  # 3: d (bottom)
        [(x0 + 0, y0 + 3), (x0 + 0, y0 + 2), (x0 + 0, y0 + 1)],  # 4: e (bot-left)
        [(x0 + 0, y0 + 7), (x0 + 0, y0 + 6), (x0 + 0, y0 + 5)],  # 5: f (top-left)
        [(x0 + 1, y0 + 4), (x0 + 2, y0 + 4), (x0 + 3, y0 + 4)],  # 6: g (middle)
    ]

    seg_in = []
    lamp_probes = []
    for lamps in seg_lamps:
        for lx, ly in lamps:
            sc.set(lx, ly, z0, "minecraft:redstone_lamp")
        mx, my = lamps[1]  # middle lamp
        lamp_probes.append((mx, my, z0))
        sc.rep(mx, my, z0 - 1, 0, 1, support="minecraft:gray_concrete")
        seg_in.append((mx, my, z0 - 2))

    return {
        "seg_in": seg_in,
        "lamp_probes": lamp_probes,
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    # Live MC 26.3 Unit Test of the FULL 27-bit -> 8-digit Double Dabble Converter!
    # Tests 0, 42, 9999, 12345678, and 99980001 (9999 * 9999)!
    sc = Schematic(origin=(0, 20, 0))
    b2d = place_bin_to_bcd(sc, 6, 0, 6, n_bits=27, n_digits=8, stages_per_floor=4)
    for d in range(8):
        for b in range(4):
            sc.set(*b2d["out_digits"][d][b], "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_b2d"
    sc.export_datapack(dp_dir, namespace="test_b2d", func_name="build")
    print(f"27-bit -> 8-digit BinToBCD built: {len(sc.blocks)} blocks, bounds={sc.bounds()}, floors={b2d['num_floors']}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_b2d:build"))
        r.tick_sprint(300)

        for val in [0, 42, 9999, 7006652, 12345678, 99980001]:
            for i in range(27):
                wx, wy, wz = sc.world_pos(*b2d["in_bits"][i])
                blk = "minecraft:redstone_block" if ((val >> i) & 1) else "minecraft:air"
                r.cmd(f"setblock {wx} {wy} {wz} {blk}")
            r.tick_sprint(950)
            digits = []
            for d in range(8):
                dv = 0
                for b in range(4):
                    dv |= r.read_lamp(*sc.world_pos(*b2d["out_digits"][d][b])) << b
                digits.append(dv)
            got = sum(digits[d] * (10 ** d) for d in range(8))
            ok = "OK" if got == val else "FAIL"
            print(f"  Bin2BCD({val:8d}) -> digits={list(reversed(digits))} -> {got:8d} [{ok}]")
            assert ok == "OK"

        print("\nFULL 27-BIT -> 8-DIGIT DOUBLE DABBLE (UP TO 99,980,001) PASSED 100% IN REAL MC 26.3!!")
