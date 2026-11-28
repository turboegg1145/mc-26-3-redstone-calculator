#!/usr/bin/env python3
"""
Monumental Giant 7-Segment Display Wall, 4-Digit Stacked PLA Display Banks,
Glowing Operator Badges (+ - x /), Negative Sign (-), and ERR (div0) Banner for MC 26.3!
"""
from rs_core import Schematic, TransposeXZView
from rs_cells import place_pla
from rs_display import SEVEN_SEG_MAP, SEG_TUPLE_TO_CHAR, place_giant_seven_seg_digit
from rs_routing import via_up


# Segment ordering for planar zero-collision routing from transposed PLA to Giant 7-Seg Digit:
# Ordered WEST-to-EAST by column (sx = 0, 2, 4), and HIGH-to-LOW within each column so
# higher-Y horizontal wires always pass cleanly OVER lower-Y vertical towers!
#   tuple: (std_seg_idx, sx, sy)
_SEG_ROUTE_ORDER = [
    (5, 0, 6),  # k=0: f (top-left)
    (4, 0, 2),  # k=1: e (bot-left)
    (0, 2, 8),  # k=2: a (top)
    (6, 2, 4),  # k=3: g (middle)
    (3, 2, 0),  # k=4: d (bottom)
    (1, 4, 6),  # k=5: b (top-right)
    (2, 4, 2),  # k=6: c (bot-right)
]


def _place_ordered_7seg_pla(view, x0: int, y0: int, z0: int, with_blank: bool = True) -> dict:
    """2-tick PLA BCD-to-7-segment decoder with outputs ordered per _SEG_ROUTE_ORDER."""
    product_terms = []
    for digit in range(10):
        term = [(b, (digit >> b) & 1) for b in range(4)]
        if with_blank:
            term.append((4, 0))  # blank == 0 to enable digit
        product_terms.append(term)

    output_terms = [[] for _ in range(7)]
    for k, (std_s, _, _) in enumerate(_SEG_ROUTE_ORDER):
        for digit, segs in SEVEN_SEG_MAP.items():
            if std_s in segs:
                output_terms[k].append(digit)

    return place_pla(
        view, x0, y0, z0,
        num_inputs=5 if with_blank else 4,
        product_terms=product_terms,
        output_terms=output_terms,
        in_blk="minecraft:cyan_concrete",
        prod_blk="minecraft:light_blue_concrete",
        out_blk="minecraft:white_concrete",
    )


def place_4digit_display_bank(
    sc: Schematic,
    x0: int,
    y_disp: int,
    z_face: int,
    with_blank: bool = True,
    z_pla_shift: int = 0,
    frame_blk: str = "minecraft:black_concrete",
    border_blk: str = "minecraft:gray_concrete",
) -> dict:
    """
    Place 4 Giant 5x9 7-Segment Redstone Lamp Digits on plane z = z_face (facing +Z toward player),
    together with 4 vertically stacked transposed 2-tick 7-Segment PLAs directly behind them
    (Y: y_disp - 29 .. y_disp + 10, X: x0 - 2 .. x0 + 49, Z: z_face - 62 - z_pla_shift .. z_face)!

    Digit ordering in `digits_in` and `lamp_probes`:
      index 0 = LEFTMOST (MSB, xd = x0 + 0,  bottom PLA y_pla = y_disp - 29)
      index 1 =           (xd = x0 + 10, PLA y_pla = y_disp - 21)
      index 2 =           (xd = x0 + 20, PLA y_pla = y_disp - 13)
      index 3 = RIGHTMOST (LSB, xd = x0 + 30, top PLA    y_pla = y_disp - 5)

    Returns dict:
      'in_bcd': list of 4 lists of 4 (x,y,z) ports (for index 0..3, each [b0, b1, b2, b3] entering +Z)
      'in_blank': list of 4 (x,y,z) ports (or None if with_blank=False), entering +Z
      'lamp_probes': list of 4 lists of 7 (x,y,z) lamp coords in standard [a,b,c,d,e,f,g] order!
    """
    # Sleek continuous display bezel
    sc.fill(x0 - 2, y_disp - 2, z_face, x0 + 36, y_disp + 10, z_face, border_blk)
    sc.fill(x0 - 1, y_disp - 1, z_face, x0 + 35, y_disp + 9, z_face, frame_blk)

    ox = x0 + (4 if with_blank else 10)  # guarantees PLA outputs start at x0 + 36 for both modes!
    oz = z_face - 56 - z_pla_shift       # PLA outputs exit +Z at z_pla_out = z_face - 25 - z_pla_shift!
    z_pla_out = oz + 31

    in_bcd = []
    in_blank = []
    lamp_probes = []
    wire_blks = [
        "minecraft:light_blue_concrete",
        "minecraft:lime_concrete",
        "minecraft:yellow_concrete",
        "minecraft:orange_concrete",
    ]

    for idx in range(4):
        xd = x0 + 10 * idx
        y_pla = y_disp - 29 + 8 * idx
        y_lane = y_pla + 1
        wblk = wire_blks[idx]

        # 1) Giant 5x9 7-segment digit at (xd, y_disp, z_face)
        dig = place_giant_seven_seg_digit(sc, xd, y_disp, z_face, frame_blk=frame_blk)
        lamp_probes.append(dig["lamp_probes"])

        # 2) Transposed 7-segment PLA at (ox, y_pla, oz)
        tview = TransposeXZView(sc, ox=ox, oz=oz)
        pla = _place_ordered_7seg_pla(tview, 0, y_pla, 0, with_blank=with_blank)
        world_in = [tview.map_pos(p) for p in pla["in_ports"]]
        in_bcd.append(world_in[:4])
        in_blank.append(world_in[4] if with_blank else None)

        # 3) Planar zero-collision 3D fanout from PLA outputs to the 7 giant digit repeaters!
        for k, (_, sx, sy) in enumerate(_SEG_ROUTE_ORDER):
            x_src = x0 + 36 + 2 * k
            z_turn = z_pla_out + 2 + 2 * k
            x_tower = xd + sx
            y_target = y_disp + sy

            # Boost PLA output to full power 15 at z_pla_out, then run +Z to z_turn
            sc.rep(x_src, y_lane, z_pla_out, 0, 1, support=wblk)
            sc.wire_run(x_src, y_lane, z_pla_out + 1, x_src, z_turn, support=wblk, repeat_every=9)

            if sy % 4 == 0:
                # Straight west to via_up input repeater at (x_tower + 1, y_lane, z_turn)
                sc.wire_run(x_src, y_lane, z_turn, x_tower + 2, z_turn,
                            support=wblk, repeat_every=9, start_power=5)
                steps = (y_target - y_lane) // 4
                via_up(sc, x_tower, y_lane, z_turn, steps_of_4=steps,
                       in_dir=(-1, 0), out_dir=(0, 1), blk=wblk)
            else:
                # Climb +2 in Y along -X (x_tower+4 -> x_tower+2) before via_up!
                sc.wire_run(x_src, y_lane, z_turn, x_tower + 4, z_turn,
                            support=wblk, repeat_every=9, start_power=5)
                sc.stair_y(x_tower + 4, y_lane, z_turn, y_lane + 2, -1, 0, support=wblk)
                steps = (y_target - (y_lane + 2)) // 4
                via_up(sc, x_tower, y_lane + 2, z_turn, steps_of_4=steps,
                       in_dir=(-1, 0), out_dir=(0, 1), blk=wblk)

            # Horizontal +Z run at y_target from via_up output (z_turn + 2) into giant digit (z_face - 2)
            sc.wire_run(x_tower, y_target, z_turn + 2, x_tower, z_face - 2,
                        support=wblk, repeat_every=11)

    return {
        "in_bcd": in_bcd,
        "in_blank": in_blank,
        "lamp_probes": lamp_probes,
    }


def place_giant_minus_sign(sc: Schematic, x0: int, y0: int, z_face: int,
                           frame_blk: str = "minecraft:black_concrete") -> dict:
    """
    Giant glowing '-' Negative Sign indicator (5-lamp horizontal bar, centered at y0 + 4) on z = z_face.
    Driven by ONE input port at (x0 + 2, y0 + 4, z_face - 2) pointing +Z!
    """
    sc.fill(x0 - 1, y0 - 1, z_face, x0 + 5, y0 + 9, z_face, frame_blk)
    for dx in range(1, 4):
        sc.set(x0 + dx, y0 + 4, z_face, "minecraft:redstone_lamp")
    sc.rep(x0 + 2, y0 + 4, z_face - 1, 0, 1, support="minecraft:red_concrete")
    return {
        "in_neg": (x0 + 2, y0 + 4, z_face - 2),
        "lamp_probe": (x0 + 2, y0 + 4, z_face),
    }


def place_giant_err_badge(sc: Schematic, x0: int, y0: int, z_face: int) -> dict:
    """
    Giant glowing 'ERR' (/0) alert badge on z = z_face (width 7: x0-1..x0+5, height 11: y0-1..y0+9).
    Lights up a bold 3x3 redstone lamp beacon + red concrete surround + '[ ERR: /0 ]' sign!
    """
    sc.fill(x0 - 1, y0 - 1, z_face, x0 + 5, y0 + 9, z_face, "minecraft:red_concrete")
    sc.fill(x0 + 0, y0 + 1, z_face, x0 + 4, y0 + 7, z_face, "minecraft:black_concrete")
    # 3-lamp cross / beacon driven by single repeater at (x0 + 2, y0 + 4, z_face - 1)
    for dx, dy in [(2, 4), (1, 4), (3, 4), (2, 5), (2, 3)]:
        sc.set(x0 + dx, y0 + dy, z_face, "minecraft:redstone_lamp")
    sc.rep(x0 + 2, y0 + 4, z_face - 1, 0, 1, support="minecraft:red_concrete")
    sc.sign(x0 + 2, y0 + 8, z_face + 1, "south", ["ERR", "DIV BY 0"])
    return {
        "in_err": (x0 + 2, y0 + 4, z_face - 2),
        "lamp_probe": (x0 + 2, y0 + 4, z_face),
    }


def place_giant_op_badges(sc: Schematic, x0: int, y0: int, z_face: int) -> dict:
    """
    4 Giant Glowing Operator Indicator Badges side-by-side with distinct pixel-art lamp shapes:
      [+] (ADD): 3x3 glowing plus cross
      [-] (SUB): 3x1 glowing horizontal minus bar
      [x] (MUL): 3x3 glowing diagonal multiplication cross
      [/] (DIV): 3x5 glowing division sign (top dot + horizontal bar + bottom dot)
    Total width = 20 blocks (x0 .. x0 + 19), height = 11 (y0 - 1 .. y0 + 9).
    Input port `in_ops[key]` enters at (xb + 2, y0 + 4, z_face - 5) pointing +Z.
    """
    specs = [
        ("add", "minecraft:lime_concrete",   ["  +  ", " ADD "]),
        ("sub", "minecraft:cyan_concrete",   ["  -  ", " SUB "]),
        ("mul", "minecraft:orange_concrete", ["  x  ", " MUL "]),
        ("div", "minecraft:red_concrete",    ["  /  ", " DIV "]),
    ]
    shapes = {
        "add": [(2, 4), (1, 4), (3, 4), (2, 5), (2, 3)],
        "sub": [(1, 4), (2, 4), (3, 4)],
        "mul": [(1, 5), (3, 5), (2, 4), (1, 3), (3, 3)],
        "div": [(2, 6), (1, 4), (2, 4), (3, 4), (2, 2)],
    }
    in_ops = {}
    lamp_probes = {}
    for idx, (key, cblk, lines) in enumerate(specs):
        xb = x0 + 5 * idx
        sc.fill(xb, y0 - 1, z_face, xb + 4, y0 + 9, z_face, cblk)
        sc.fill(xb + 1, y0 + 1, z_face, xb + 3, y0 + 7, z_face, "minecraft:black_concrete")

        for dx, dy in shapes[key]:
            sc.set(xb + dx, y0 + dy, z_face, "minecraft:redstone_lamp")

        if key in ("add", "sub"):
            # Input repeater at z_face - 4 -> wire -> output repeater at z_face - 1 lights all lamps of '+' or '-'
            sc.rep(xb + 2, y0 + 4, z_face - 4, 0, 1, support=cblk)
            sc.wire_run(xb + 2, y0 + 4, z_face - 3, xb + 2, z_face - 2, support=cblk)
            sc.rep(xb + 2, y0 + 4, z_face - 1, 0, 1, support=cblk)
        elif key == "mul":
            # Rear fanout for 3x3 'x' (all support blocks 100% disjoint!):
            sc.rep(xb + 2, y0 + 4, z_face - 4, 0, 1, support=cblk)
            sc.set(xb + 2, y0 + 4, z_face - 3, cblk)
            # Center lamp (2, 4)
            sc.rep(xb + 2, y0 + 4, z_face - 2, 0, 1, support=cblk)
            sc.set(xb + 2, y0 + 4, z_face - 1, cblk)
            # Upper corners (1, 5) & (3, 5)
            for dx in (1, 2, 3):
                sc.wire(xb + dx, y0 + 5, z_face - 3, support=cblk)
            sc.wire(xb + 1, y0 + 5, z_face - 2, support=cblk)
            sc.wire(xb + 3, y0 + 5, z_face - 2, support=cblk)
            sc.rep(xb + 1, y0 + 5, z_face - 1, 0, 1, support=cblk)
            sc.rep(xb + 3, y0 + 5, z_face - 1, 0, 1, support=cblk)
            # Lower corners (1, 3) & (3, 3)
            for dx in (1, 2, 3):
                sc.wire(xb + dx, y0 + 3, z_face - 3, support=cblk)
            sc.wire(xb + 1, y0 + 3, z_face - 2, support=cblk)
            sc.wire(xb + 3, y0 + 3, z_face - 2, support=cblk)
            sc.rep(xb + 1, y0 + 3, z_face - 1, 0, 1, support=cblk)
            sc.rep(xb + 3, y0 + 3, z_face - 1, 0, 1, support=cblk)
        elif key == "div":
            # Rear fanout for 3x5 '÷' (top climbs via dx=1, bottom drops via dx=3 -> zero cut stairs!):
            sc.rep(xb + 2, y0 + 4, z_face - 4, 0, 1, support=cblk)
            sc.set(xb + 2, y0 + 4, z_face - 3, cblk)
            # Center horizontal bar (1..3, 4): repeater directly into (2, 4, z_face) strongly powers all 3 lamps!
            sc.wire(xb + 2, y0 + 4, z_face - 2, support=cblk)
            sc.rep(xb + 2, y0 + 4, z_face - 1, 0, 1, support=cblk)
            # Top dot (2, 6) via dx=1
            sc.wire(xb + 2, y0 + 5, z_face - 3, support=cblk)
            sc.wire(xb + 1, y0 + 5, z_face - 3, support=cblk)
            sc.wire(xb + 1, y0 + 6, z_face - 2, support=cblk)
            sc.wire(xb + 2, y0 + 6, z_face - 2, support=cblk)
            sc.rep(xb + 2, y0 + 6, z_face - 1, 0, 1, support=cblk)
            # Bottom dot (2, 2) via dx=3 (air at (3,3,z-2) keeps step-down wire unbroken!)
            sc.wire(xb + 2, y0 + 3, z_face - 3, support=cblk)
            sc.wire(xb + 3, y0 + 3, z_face - 3, support=cblk)
            sc.wire(xb + 3, y0 + 2, z_face - 2, support=cblk)
            sc.wire(xb + 2, y0 + 2, z_face - 2, support=cblk)
            sc.rep(xb + 2, y0 + 2, z_face - 1, 0, 1, support=cblk)

        sc.sign(xb + 2, y0 + 8, z_face + 1, "south", lines)
        in_ops[key] = (xb + 2, y0 + 4, z_face - 5)
        lamp_probes[key] = (xb + 2, y0 + 4, z_face)
    return {
        "in_ops": in_ops,
        "lamp_probes": lamp_probes,
    }


def read_display_bank_str(rcon, sc: Schematic, bank: dict) -> str:
    """Read all 4 giant 7-segment digits of a display bank directly from live MC redstone lamps."""
    chars = []
    for probes in bank["lamp_probes"]:
        tup = tuple(rcon.read_lamp(*sc.world_pos(*p)) for p in probes)
        chars.append(SEG_TUPLE_TO_CHAR.get(tup, "?"))
    return "".join(chars)


if __name__ == "__main__":
    from mc_rcon import MCRcon

    # Live MC 26.3 Unit Test of the 4-Digit Giant 7-Segment Display Bank (with blanking!)
    sc = Schematic(origin=(0, 40, 0))
    bank = place_4digit_display_bank(sc, 10, 32, 80, with_blank=True)

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_wall"
    sc.export_datapack(dp_dir, namespace="test_wall", func_name="build")
    print(f"4-Digit Giant Display Bank: {len(sc.blocks)} blocks, bounds={sc.bounds()}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_wall:build"))
        r.tick_sprint(60)

        cases = [
            ([1, 2, 3, 4], [0, 0, 0, 0], "1234"),
            ([9, 8, 7, 6], [0, 0, 0, 0], "9876"),
            ([0, 0, 4, 2], [1, 1, 0, 0], "  42"),
            ([0, 0, 0, 0], [1, 1, 1, 0], "   0"),
            ([0, 5, 0, 9], [1, 0, 0, 0], " 509"),
            ([1, 2, 3, 4], [1, 1, 1, 1], "    "),
        ]
        for digs, blks, exp_str in cases:
            for idx in range(4):
                for b in range(4):
                    wx, wy, wz = sc.world_pos(*bank["in_bcd"][idx][b])
                    r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if ((digs[idx] >> b) & 1) else 'minecraft:air'}")
                wx, wy, wz = sc.world_pos(*bank["in_blank"][idx])
                r.cmd(f"setblock {wx} {wy} {wz} {'minecraft:redstone_block' if blks[idx] else 'minecraft:air'}")
            r.tick_sprint(100)
            got_str = read_display_bank_str(r, sc, bank)
            ok = "OK" if got_str == exp_str else "FAIL"
            print(f"  digits={digs} blank={blks} -> lamps='{got_str}' (exp '{exp_str}') [{ok}]")
            assert ok == "OK"

        print("\n4-DIGIT GIANT 7-SEGMENT DISPLAY BANK PASSED 100% IN REAL MC 26.3!!")
