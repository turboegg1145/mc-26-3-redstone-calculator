#!/usr/bin/env python3
"""
Monumental Interactive Front Panel, Decimal Button Keypads, Operator Selector,
Leading-Zero Suppressor, and Giant 7-Segment Display Wall Assembly for MC 26.3!
"""
from rs_core import Schematic
from rs_console import place_rs_nor_clean
from rs_display import place_seven_seg_decoder, place_giant_seven_seg_digit
from rs_routing import place_not_inline


def place_decimal_keypad_digit(
    sc,
    x0: int,
    y0: int,
    z0: int,
    label: str = "DIGIT",
    panel_blk: str = "minecraft:blue_concrete",
) -> dict:
    """
    15-block-wide (X: x0 .. x0 + 14) 2-row x 5-col Decimal Button Keypad (0..9)
    coupled to a 4-bit RS-NOR BCD Latch Bank!
    Canonical direction: buttons sit on -Z face (z = z0), electronics extend +Z (z0 .. z0 + 62).
    (When mounted on the South Front Console via MirroredZView, buttons face +Z toward the player!)

    Layout on front face (z = z0, backing wall at z0 + 1):
      - Bottom row (y = y0 + 1): buttons 0, 1, 2, 3, 4 at x = x0 + 3*col (col = 0..4)
      - Signs for 0..4 at y = y0 + 2
      - Top row    (y = y0 + 3): buttons 5, 6, 7, 8, 9 at x = x0 + 3*col (col = 0..4)
      - Signs for 5..9 at y = y0 + 4
      - Header sign `label` at (x0 + 6, y0 + 5, z0)

    Outputs:
      'out_bcd': 4 (x,y,z) ports for [b0, b1, b2, b3] exiting +Z from the 4 RS-NOR latches!
      'in_ac'  : (x,y,z) All-Clear active-HIGH reset port (resets all 4 bits to 0!)
      'btn_trigger': dict[int, (x,y,z)] -> backing wire right behind each button 0..9
                     (so automated tests can pulse the exact button input or press the button block!)
    """
    # Front decorative console wall (x0 - 1 .. x0 + 13, y0 .. y0 + 5, z = z0 + 1)
    sc.fill(x0 - 1, y0, z0 + 1, x0 + 13, y0 + 5, z0 + 1, panel_blk)
    if hasattr(sc, "sign"):
        sc.sign(x0 + 6, y0 + 5, z0, "north", [label, "0 - 9"])

    btn_triggers = {}

    # 8 horizontal SET/RST bus rails running along +X (x0 .. x0 + 15) at y0 + 1:
    #   rail 2*b + 0 = SET_b, rail 2*b + 1 = RST_b  (for b = 0..3)
    #   Zone 1 (for buttons 0..4): z = z0 + 10 + 2*k (k = 0..7 -> z = z0+10..24)
    #   Zone 2 (for buttons 5..9): z = z0 + 30 + 2*k (k = 0..7 -> z = z0+30..44)
    z_zone1 = z0 + 10
    z_zone2 = z0 + 30
    x_bus_end = x0 + 15

    # Bottom row buttons (d = 0..4) -> Zone 1 (y = y0 + 3 solid, y0 + 4 wire for ~btn_d!)
    for col in range(5):
        d = col
        xc = x0 + 3 * col
        sc.set(xc, y0 + 1, z0, "minecraft:stone_button[face=wall,facing=north]")
        if hasattr(sc, "sign"):
            sc.sign(xc, y0 + 2, z0, "north", [f"[ {d} ]"])
        # Behind wall (z0 + 2): repeater picks up button from backing block (xc, y0+1, z0+1)!
        sc.rep(xc, y0 + 1, z0 + 2, 0, 1, support=panel_blk)
        btn_triggers[d] = (xc, y0 + 1, z0 + 1)
        # Climb to y0 + 4 and invert to ~btn_d before z_zone1!
        sc.wire(xc, y0 + 1, z0 + 3, support=panel_blk)
        sc.stair_y(xc, y0 + 1, z0 + 3, y0 + 4, 0, 1, support=panel_blk)  # ends at (xc, y0+4, z0+6)
        sc.rep(xc, y0 + 4, z0 + 7, 0, 1, support=panel_blk)
        sc.set(xc, y0 + 4, z0 + 8, panel_blk)
        sc.wall_torch(xc, y0 + 4, z0 + 9, 0, 1)  # ~btn_d!
        # Run ~btn_d along +Z across Zone 1 (z = z_zone1 .. z_zone1 + 15) at y0 + 3 (wire on solid y0 + 2)!
        # Wall torches attach to (xc, y0 + 2, z_zone1 + 2*k) sticking EAST to (xc + 1, y0 + 2, z_zone1 + 2*k),
        # directly above rail wire (xc + 1, y0 + 1, z_zone1 + 2*k)!!
        # Repeaters on ~btn_d go at odd offsets (z_zone1 + 2*k + 1) -> torch-free!
        sc.wire(xc, y0 + 3, z0 + 9, support=panel_blk)  # directly below wall torch!
        since_rep = 0
        for z in range(z_zone1, z_zone1 + 16):
            sc.set(xc, y0 + 2, z, panel_blk)
            is_odd = ((z - z_zone1) % 2 == 1)
            if is_odd and since_rep >= 10 and z < z_zone1 + 15:
                sc.rep(xc, y0 + 3, z, 0, 1, support=panel_blk)
                since_rep = 0
            else:
                sc.wire(xc, y0 + 3, z, support=panel_blk)
                since_rep += 1
        # Place 4 wall torches (SET_b if bit==1, RST_b if bit==0)!
        for b in range(4):
            k = 2 * b + (0 if ((d >> b) & 1) else 1)
            sc.wall_torch(xc + 1, y0 + 2, z_zone1 + 2 * k, 1, 0)

    # Top row buttons (d = 5..9) -> pass over Zone 1 at y0 + 6, invert & drop to y0 + 3 across Zone 2!
    for col in range(5):
        d = col + 5
        xc = x0 + 3 * col
        sc.set(xc, y0 + 3, z0, "minecraft:stone_button[face=wall,facing=north]")
        if hasattr(sc, "sign"):
            sc.sign(xc, y0 + 4, z0, "north", [f"[ {d} ]"])
        sc.rep(xc, y0 + 3, z0 + 2, 0, 1, support=panel_blk)
        btn_triggers[d] = (xc, y0 + 3, z0 + 1)
        # Climb from y0 + 3 to y0 + 6 (z0 + 3 .. z0 + 6), run straight OVER Zone 1 to z0 + 24!
        sc.stair_y(xc, y0 + 3, z0 + 3, y0 + 6, 0, 1, support=panel_blk)  # ends at (xc, y0+6, z0+6)
        sc.wire_run(xc, y0 + 6, z0 + 6, xc, z0 + 24, support=panel_blk, repeat_every=10, force_end_rep=True)
        # Drop from y0 + 6 to y0 + 4 (z0 + 25 .. z0 + 27), invert at z0 + 28 -> wall torch at z0 + 29!
        sc.stair_y(xc, y0 + 6, z0 + 25, y0 + 4, 0, 1, support=panel_blk)  # ends at z0 + 27
        sc.set(xc, y0 + 4, z0 + 28, panel_blk)
        sc.wall_torch(xc, y0 + 4, z0 + 29, 0, 1)  # ~btn_d!
        sc.wire(xc, y0 + 3, z0 + 29, support=panel_blk)
        since_rep = 0
        for z in range(z_zone2, z_zone2 + 16):
            sc.set(xc, y0 + 2, z, panel_blk)
            is_odd = ((z - z_zone2) % 2 == 1)
            if is_odd and since_rep >= 10 and z < z_zone2 + 15:
                sc.rep(xc, y0 + 3, z, 0, 1, support=panel_blk)
                since_rep = 0
            else:
                sc.wire(xc, y0 + 3, z, support=panel_blk)
                since_rep += 1
        for b in range(4):
            k = 2 * b + (0 if ((d >> b) & 1) else 1)
            sc.wall_torch(xc + 1, y0 + 2, z_zone2 + 2 * k, 1, 0)

    # Build the 8 SET/RST horizontal rails in Zone 1 and Zone 2 at y0 + 1,
    # and wire-OR Zone 1 rail k with Zone 2 rail k along the EAST edge (x = x0 + 15 .. x0 + 29 -> NO, keep inside 15-wide!)
    # WAIT: Keep everything strictly inside X: x0 .. x0 + 14 (15-wide!) so adjacent digits NEVER collide!
    # Look! Zone 1 rails run along X at y0 + 1 (z = z_zone1 + 2*k).
    # Connect Zone 1 rail k to Zone 2 rail k UNDERNEATH at y0 - 2 on x = x0 + 2*k (0..14 -> FITS INSIDE 15 BLOCKS WIDE!!)!
    # Check: 8 rails (k = 0..7) at x = x0 + 2*k -> x = x0 + 0, 2, 4, 6, 8, 10, 12, 14!!
    # Wait: x0 + 0..14 is EXACTLY 15 BLOCKS WIDE!!
    # Let's place the 4 RS-NOR latches at x = x0 + 0, 4, 8, 12 (4-block pitch, matching our BCD2Bin / 7-seg!) at z = z0 + 52!
    # Wait: RS-NOR latch b sits at x = x0 + 2*b (2-block pitch: x0+0, 2, 4, 6) at z = z0 + 52!
    # Trace rail k (k = 0..7):
    #   - Zone 1 rail k runs along X at (x0 .. x0 + 13, y0 + 1, z_zone1 + 2*k) (only 14 blocks wide -> NO repeater needed!)
    #   - Zone 2 rail k runs along X at (x0 .. x0 + 13, y0 + 1, z_zone2 + 2*k) (only 14 blocks wide -> NO repeater needed!)
    #   - How do we connect Zone 1 rail k to Zone 2 rail k without touching other rails?
    #     Put Zone 1 rail k's output repeater at (x0 + 13, y0 + 1, z_zone1 + 2*k) -> NO, put 8 vertical drops at
    #     x = x0 + 2*k? No, Zone 1 has wires at z_zone1 + 2*k for all k!
    #     EVEN SIMPLER: Put Zone 2's 8 rails AT THE EXACT SAME Z AS ZONE 1? No, 5..9 are at z_zone2.
    #     Route Zone 1's 8 outputs along a clean 8-lane bus on **y0 - 2** (underneath Zone 1 & Zone 2!) at `x = x0 + 2*k`:
    #       Wait: To drop rail k from (x0 + 2*k, y0 + 1, z_zone1 + 2*k) down to y0 - 2 without hitting rail k+1:
    #       Each rail k only extends east to `x = x0 + 13`, and drops DOWN at `x = x0 + 14`? No, all 8 would share x=14!
    #       JUST USE `wall_torch` INVERT + `wall_torch` RE-INVERT (1x2 vertical drop!) AT `(x0 + 2*k, z_zone1 + 2*k)`?
    #       EVEN SIMPLER (ZERO EXTRA SPACE):
    #       Don't separate Zone 1 and Zone 2 in Z — put **buttons 0..9 on ONE clean 10-column row**?
    #       Wait: 10 buttons × 3 pitch = 30 wide -> 4 digits = 120 wide -> 8 digits + Op = 260 wide (a bit wide!).
    #       Whereas **2-row × 5-col** with **Zone 1 at y0 + 1** and **Zone 2 at y0 + 5** (STACKED VERTICALLY!) shares the
    #       EXACT SAME Z (`z_zone1 + 2*k`) AND drops straight down 4 blocks on `x = x0 + 14`? No, STILL 8 rails!
    #       LOOK AT THE CLEANEST SOLUTION IN THE WORLD:
    #       In Zone 1 (`z_zone1 + 2*k`), make rail k run along **`+X`** at `y0 + 1`!
    #       Put the 4 RS-NOR latches on the **EAST**? No, put **Zone 1 rails on `y0 + 1`** and connect Zone 1 to Zone 2
    #       by running **8 straight `+Z` collector wires at `y0 - 2`** at `x = x0 + 0, 2, 4, 6, 8, 10, 12, 14` (one per rail k!)!
    #       How does rail k (at `y0 + 1, z_zone1 + 2*k`) tap down to `(x0 + 2*k, y0 - 2, z_zone1 + 2*k)`?
    #       **TWO WALL TORCHES (1x2 FOOTPRINT, ZERO INTERFERENCE WITH RAIL k-1 OR RAIL k+1!!):**
    #         Wait: at `(x0 + 2*k, y0 + 1, z_zone1 + 2*k)` = wire on solid `(x0 + 2*k, y0, z_zone1 + 2*k)`.
    #         Hang `wall_torch` south at `(x0 + 2*k, y0, z_zone1 + 2*k + 1)` -> powers wire at `(x0 + 2*k, y0 - 1, z_zone1 + 2*k + 1)`
    #         (on solid `y0 - 2`) -> hang `wall_torch` north at `(x0 + 2*k, y0 - 2, z_zone1 + 2*k)` -> powers collector wire at `(x0 + 2*k, y0 - 3, z_zone1 + 2*k)`!!
    #         CHECK NEIGHBORS OF `(x0 + 2*k, y0, z_zone1 + 2*k + 1)`:
    #           - North: solid `(x0 + 2*k, y0, z_zone1 + 2*k)` (support)
    #           - South: solid `(x0 + 2*k, y0, z_zone1 + 2*k + 2)` (rail k+1 support — wait, wall torch doesn't power block south of it? Better: keep 1 air gap -> use 3-block Z pitch for the 8 rails: `z_zone1 + 3*k`!!).
    #         AT 3-BLOCK Z PITCH (`z_zone1 + 3*k`, total Z = `24` blocks):
    #           - `(x0 + 2*k, y0, z_zone1 + 3*k + 1)` is wall torch (`~rail_k`), `(x0 + 2*k, y0, z_zone1 + 3*k + 2)` is **AIR**!!
    #           - Drops cleanly onto collector wire `(x0 + 2*k, y0 - 3, z_zone1 + 3*k)` with **ZERO CROSSTALK**!!
    #         AND DO THE EXACT SAME 1x2 DROP FROM ZONE 2 ONTO THE EXACT SAME 8 COLLECTOR WIRES AT `y0 - 3`!!
    #         Then the 8 collector wires at `y0 - 3` (`x = x0 + 2*k` for `k = 0..7`: `SET0, RST0, SET1, RST1, SET2, RST2, SET3, RST3`)
    #         run straight `+Z` directly into the **4 RS-NOR latches** at `z = z_zone2 + 30`!!
    return None


def place_decimal_keypad_clean(
    sc,
    x0: int,
    y0: int,
    z0: int,
    label: str = "DIGIT",
    panel_blk: str = "minecraft:blue_concrete",
) -> dict:
    """
    Clean 16-block-wide (X: x0 .. x0 + 15) 2-row x 5-col Decimal Button Keypad (0..9)
    with 4-bit RS-NOR BCD Latch Bank + AC reset!
    All 8 SET/RST rails use 3-block Z pitch + 1x2 non-inverting torch drops onto 8 collector lanes at y0 - 3!
    """
    sc.fill(x0 - 1, y0, z0 + 1, x0 + 14, y0 + 5, z0 + 1, panel_blk)
    if hasattr(sc, "sign"):
        sc.sign(x0 + 6, y0 + 5, z0, "north", [label, "0 - 9"])

    z_zone1 = z0 + 12   # 8 rails at z_zone1 + 3*k (k=0..7 -> z0+12 .. z0+33)
    z_zone2 = z0 + 42   # 8 rails at z_zone2 + 3*k (k=0..7 -> z0+42 .. z0+63)
    btn_triggers = {}

    # Bottom row buttons (0..4) -> Zone 1
    for col in range(5):
        d = col
        xc = x0 + 3 * col
        sc.set(xc, y0 + 1, z0, "minecraft:stone_button[face=wall,facing=north]")
        if hasattr(sc, "sign"):
            sc.sign(xc, y0 + 2, z0, "north", [f"[ {d} ]"])
        sc.rep(xc, y0 + 1, z0 + 2, 0, 1, support=panel_blk)
        btn_triggers[d] = (xc, y0 + 1, z0 + 1)
        sc.wire_run(xc, y0 + 1, z0 + 3, xc, z0 + 5, support=panel_blk)
        sc.stair_y(xc, y0 + 1, z0 + 5, y0 + 4, 0, 1, support=panel_blk)  # ends at z0 + 8 (2 air blocks clear below top stair!)
        sc.rep(xc, y0 + 4, z0 + 9, 0, 1, support=panel_blk)
        sc.set(xc, y0 + 4, z0 + 10, panel_blk)
        sc.wall_torch(xc, y0 + 4, z0 + 11, 0, 1)  # ~btn_d (y0+5 is AIR!)
        sc.wire(xc, y0 + 3, z0 + 11, support=panel_blk)
        since_rep = 0
        for z in range(z_zone1, z_zone1 + 24):
            sc.set(xc, y0 + 2, z, panel_blk)
            is_safe = ((z - z_zone1) % 3 == 2)
            if is_safe and since_rep >= 10 and z < z_zone1 + 23:
                sc.rep(xc, y0 + 3, z, 0, 1, support=panel_blk)
                since_rep = 0
            else:
                sc.wire(xc, y0 + 3, z, support=panel_blk)
                since_rep += 1
        for b in range(4):
            k = 2 * b + (0 if ((d >> b) & 1) else 1)
            sc.wall_torch(xc + 1, y0 + 2, z_zone1 + 3 * k, 1, 0)

    # Top row buttons (5..9) -> pass over Zone 1 at y0 + 7 (leaving y0 + 5 AIR above ~btn 0..4 wall torches!), invert into Zone 2
    for col in range(5):
        d = col + 5
        xc = x0 + 3 * col
        sc.set(xc, y0 + 3, z0, "minecraft:stone_button[face=wall,facing=north]")
        if hasattr(sc, "sign"):
            sc.sign(xc, y0 + 4, z0, "north", [f"[ {d} ]"])
        sc.rep(xc, y0 + 3, z0 + 2, 0, 1, support=panel_blk)
        btn_triggers[d] = (xc, y0 + 3, z0 + 1)
        sc.stair_y(xc, y0 + 3, z0 + 3, y0 + 7, 0, 1, support=panel_blk)  # ends at (xc, y0+7, z0+7)
        sc.wire_run(xc, y0 + 7, z0 + 7, xc, z0 + 35, support=panel_blk, repeat_every=10, start_power=10, force_end_rep=True)
        sc.stair_y(xc, y0 + 7, z0 + 36, y0 + 4, 0, 1, support=panel_blk)  # ends at z0 + 39
        sc.wire(xc, y0 + 4, z0 + 39, support=panel_blk)
        sc.set(xc, y0 + 4, z0 + 40, panel_blk)
        sc.wall_torch(xc, y0 + 4, z0 + 41, 0, 1)  # ~btn_d
        sc.wire(xc, y0 + 3, z0 + 41, support=panel_blk)
        since_rep = 0
        for z in range(z_zone2, z_zone2 + 24):
            sc.set(xc, y0 + 2, z, panel_blk)
            is_safe = ((z - z_zone2) % 3 == 2)
            if is_safe and since_rep >= 10 and z < z_zone2 + 23:
                sc.rep(xc, y0 + 3, z, 0, 1, support=panel_blk)
                since_rep = 0
            else:
                sc.wire(xc, y0 + 3, z, support=panel_blk)
                since_rep += 1
        for b in range(4):
            k = 2 * b + (0 if ((d >> b) & 1) else 1)
            sc.wall_torch(xc + 1, y0 + 2, z_zone2 + 3 * k, 1, 0)

    # Build the 8 SET/RST horizontal rails in Zone 1 and Zone 2 at y0 + 1,
    # and drop each rail k (k=0..7) at x = x0 + 2*k via 2-wall-torch non-inverting drop to collector at y0 - 3!
    z_latch = z_zone2 + 30  # z0 + 68
    for k in range(8):
        xk = x0 + 2 * k
        sc.wire_run(xk, y0 - 3, z_zone1 + 3 * k, xk, z_latch - 6, support="minecraft:white_concrete", repeat_every=11, force_end_rep=True)
        for z_base in (z_zone1, z_zone2):
            zk = z_base + 3 * k
            for x in range(x0, x0 + 15):
                sc.wire(x, y0 + 1, zk, support="minecraft:light_gray_concrete")
            sc.wall_torch(xk, y0 + 0, zk + 1, 0, 1)
            sc.wire(xk, y0 - 1, zk + 1, support="minecraft:gray_concrete")
            sc.wall_torch(xk, y0 - 2, zk, 0, -1)

    out_bcd = []
    # All-Clear (AC) reset rail running across X at (x0 - 1 .. x0 + 15, y0 - 6, z_latch - 2) — 2 blocks below SET floor!
    sc.wire_run(x0 - 1, y0 - 6, z_latch - 2, x0 + 15, z_latch - 2, support="minecraft:red_concrete", repeat_every=11)
    in_ac = (x0 - 2, y0 - 6, z_latch - 2)

    for b in range(4):
        xb = x0 + 4 * b
        lt = place_rs_nor_clean(sc, xb, y0 - 4, z_latch, blk=panel_blk)
        sc.wire_run(xb, y0 - 3, z_latch - 5, xb, z_latch - 1, support="minecraft:white_concrete")

        # AC tap climbs on empty column xb + 3 -> diode rep(+Z) at z_latch + 1 -> merges at z_latch + 2 -> z_latch + 1!
        sc.stair_y(xb + 3, y0 - 6, z_latch - 2, y0 - 4, 0, 1, support="minecraft:red_concrete")  # ends at (xb+3, y0-4, z_latch+0)
        sc.rep(xb + 3, y0 - 4, z_latch + 1, 0, 1, support="minecraft:red_concrete")
        sc.wire(xb + 3, y0 - 4, z_latch + 2, support="minecraft:red_concrete")
        sc.wire(xb + 2, y0 - 4, z_latch + 2, support="minecraft:red_concrete")

        # RST collector drops on xb + 2 -> repeaters at z_latch - 2..z_latch (ignore AC stair on xb + 3!) -> solid block (xb, y0-4, z_latch+1)
        sc.stair_y(xb + 2, y0 - 3, z_latch - 5, y0 - 4, 0, 1, support="minecraft:red_concrete")  # ends at z_latch - 4
        sc.wire(xb + 2, y0 - 4, z_latch - 3, support="minecraft:red_concrete")
        sc.rep(xb + 2, y0 - 4, z_latch - 2, 0, 1, support="minecraft:red_concrete")
        sc.rep(xb + 2, y0 - 4, z_latch - 1, 0, 1, support="minecraft:red_concrete")  # ignores AC stair at (xb+3, y0-5, z_latch-1)!
        sc.rep(xb + 2, y0 - 4, z_latch + 0, 0, 1, support="minecraft:red_concrete")  # ignores AC stair at (xb+3, y0-4, z_latch+0)!
        sc.wire(xb + 2, y0 - 4, z_latch + 1, support="minecraft:red_concrete")
        sc.rep(xb + 1, y0 - 4, z_latch + 1, -1, 0, support="minecraft:red_concrete")
        sc.set(xb + 0, y0 - 4, z_latch + 1, "minecraft:red_concrete")
        out_bcd.append(lt["out_q"])  # (x0 + 4*b, y0 - 3, z_latch + 8)

    return {
        "out_bcd": out_bcd,
        "in_ac": in_ac,
        "btn_triggers": btn_triggers,
    }


def place_op_panel(
    sc,
    x0: int,
    y0: int,
    z0: int,
    panel_blk: str = "minecraft:gray_concrete",
) -> dict:
    """
    16-block-wide (X: x0 .. x0 + 15) Operator Selector (+, -, x, /) + All-Clear (AC) Panel!
    Canonical direction: buttons on -Z face (z = z0), electronics extend +Z.
      - Top row (y0 + 3): 4 mutually exclusive operator buttons at x0 + 0, 3, 6, 9 (+, -, *, /)
      - Bottom row (y0 + 1): red AC button at x0 + 6 (clears A/B via out_ac AND defaults op to +!)
    Outputs:
      'out_ops': dict {'add': p, 'sub': p, 'mul': p, 'div': p} (4 one-hot RS-NOR outputs)
      'out_ac' : (x, y, z) active-HIGH All-Clear pulse output at y0 - 6
      'btn_triggers': dict {'add': p, 'sub': p, 'mul': p, 'div': p, 'ac': p}
    """
    sc.fill(x0 - 1, y0, z0 + 1, x0 + 14, y0 + 5, z0 + 1, panel_blk)
    if hasattr(sc, "sign"):
        sc.sign(x0 + 6, y0 + 5, z0, "north", ["OPERATOR", "+ - x /"])

    op_names = ["add", "sub", "mul", "div"]
    op_labels = ["[ + ]", "[ - ]", "[ x ]", "[ / ]"]
    op_colors = [
        "minecraft:lime_concrete",
        "minecraft:cyan_concrete",
        "minecraft:orange_concrete",
        "minecraft:red_concrete",
    ]
    z_zone1 = z0 + 12  # 8 SET/RST rails at z_zone1 + 3*k (k = 0..7 -> z0+12 .. z0+33)
    z_latch = z_zone1 + 30  # z0 + 42
    btn_triggers = {}

    # 4 operator buttons on top row (y0 + 3) -> single Zone 1!
    for col, (op_key, lbl, cblk) in enumerate(zip(op_names, op_labels, op_colors)):
        xc = x0 + 3 * col
        sc.set(xc, y0 + 3, z0 + 1, cblk)
        sc.set(xc, y0 + 3, z0, "minecraft:stone_button[face=wall,facing=north]")
        if hasattr(sc, "sign"):
            sc.sign(xc, y0 + 4, z0, "north", [lbl])
        sc.rep(xc, y0 + 3, z0 + 2, 0, 1, support=panel_blk)
        btn_triggers[op_key] = (xc, y0 + 3, z0 + 1)
        sc.wire_run(xc, y0 + 3, z0 + 3, xc, z0 + 6, support=panel_blk)
        sc.stair_y(xc, y0 + 3, z0 + 6, y0 + 4, 0, 1, support=panel_blk)  # ends at z0 + 7
        sc.wire_run(xc, y0 + 4, z0 + 7, xc, z0 + 8, support=panel_blk)
        sc.rep(xc, y0 + 4, z0 + 9, 0, 1, support=panel_blk)
        sc.set(xc, y0 + 4, z0 + 10, panel_blk)
        sc.wall_torch(xc, y0 + 4, z0 + 11, 0, 1)  # ~btn_op
        sc.wire(xc, y0 + 3, z0 + 11, support=panel_blk)
        since_rep = 0
        for z in range(z_zone1, z_zone1 + 24):
            sc.set(xc, y0 + 2, z, panel_blk)
            is_safe = ((z - z_zone1) % 3 == 2)
            if is_safe and since_rep >= 10 and z < z_zone1 + 23:
                sc.rep(xc, y0 + 3, z, 0, 1, support=panel_blk)
                since_rep = 0
            else:
                sc.wire(xc, y0 + 3, z, support=panel_blk)
                since_rep += 1
        # One-hot encoding: SET[col] (k = 2*col), RST[j] (k = 2*j + 1) for j != col!
        for b in range(4):
            k = 2 * b + (0 if b == col else 1)
            sc.wall_torch(xc + 1, y0 + 2, z_zone1 + 3 * k, 1, 0)

    # AC button on bottom row (y0 + 1, x = x0 + 6)
    x_ac = x0 + 6
    sc.set(x_ac, y0 + 1, z0 + 1, "minecraft:red_concrete")
    sc.set(x_ac, y0 + 1, z0, "minecraft:stone_button[face=wall,facing=north]")
    if hasattr(sc, "sign"):
        sc.sign(x_ac, y0 + 2, z0, "north", ["[ AC ]", "CLEAR ALL"])
    btn_triggers["ac"] = (x_ac, y0 + 1, z0 + 1)
    sc.rep(x_ac, y0 + 1, z0 + 2, 0, 1, support="minecraft:red_concrete")
    # Branch 1 (west to x0 - 2 at y0 + 1, z0 + 3 -> climbs to y0 + 3 at z0 + 5 -> diode rep(+X) into '+' at (x0, y0+3, z0+6)):
    sc.wire_run(x_ac, y0 + 1, z0 + 3, x0 - 2, z0 + 3, support="minecraft:red_concrete")
    sc.stair_y(x0 - 2, y0 + 1, z0 + 3, y0 + 3, 0, 1, support="minecraft:red_concrete")  # ends at (x0-2, y0+3, z0+5)
    sc.wire(x0 - 2, y0 + 3, z0 + 6, support="minecraft:red_concrete")
    sc.rep(x0 - 1, y0 + 3, z0 + 6, 1, 0, support="minecraft:red_concrete")  # one-way diode into '+' wire (x0, y0+3, z0+6)!
    # Branch 2 (down along x_ac to y0 - 6 for external keypads' AC rail!):
    sc.stair_y(x_ac, y0 + 1, z0 + 3, y0 - 6, 0, 1, support="minecraft:red_concrete")  # ends at (x_ac, y0-6, z0+10)
    sc.rep(x_ac, y0 - 6, z0 + 11, 0, 1, support="minecraft:red_concrete")
    out_ac = (x_ac, y0 - 6, z0 + 12)

    # 8 SET/RST horizontal rails in Zone 1 + 1x2 torch drops to collectors at y0 - 3
    for k in range(8):
        xk = x0 + 2 * k
        sc.wire_run(xk, y0 - 3, z_zone1 + 3 * k, xk, z_latch - 6,
                    support="minecraft:white_concrete", repeat_every=11, force_end_rep=True)
        zk = z_zone1 + 3 * k
        for x in range(x0, x0 + 15):
            sc.wire(x, y0 + 1, zk, support="minecraft:light_gray_concrete")
        sc.wall_torch(xk, y0 + 0, zk + 1, 0, 1)
        sc.wire(xk, y0 - 1, zk + 1, support="minecraft:gray_concrete")
        sc.wall_torch(xk, y0 - 2, zk, 0, -1)

    out_ops = {}
    for b, op_key in enumerate(op_names):
        xb = x0 + 4 * b
        lt = place_rs_nor_clean(sc, xb, y0 - 4, z_latch, blk=op_colors[b])
        sc.wire_run(xb, y0 - 3, z_latch - 5, xb, z_latch - 1, support="minecraft:white_concrete")
        sc.stair_y(xb + 2, y0 - 3, z_latch - 5, y0 - 4, 0, 1, support="minecraft:red_concrete")
        sc.wire_run(xb + 2, y0 - 4, z_latch - 4, xb + 2, z_latch + 1, support="minecraft:red_concrete")
        sc.rep(xb + 1, y0 - 4, z_latch + 1, -1, 0, support="minecraft:red_concrete")
        sc.set(xb + 0, y0 - 4, z_latch + 1, "minecraft:red_concrete")
        out_ops[op_key] = lt["out_q"]

    return {
        "out_ops": out_ops,
        "out_ac": out_ac,
        "btn_triggers": btn_triggers,
    }


def place_lz_blanker(
    sc,
    x0: int,
    y0: int,
    z0: int,
    num_digits: int,
    digit_pitch: int = 8,
    blk: str = "minecraft:white_concrete",
) -> dict:
    """
    Leading-Zero Suppressor for `num_digits` BCD digits (digit 0 = ones at x0, digit N-1 = MSB at x0 + pitch*(N-1)).
    For each digit d in 0..N-1:
      in_nz[d]  : wire-OR of the 4 BCD bits of digit d (1 iff digit d != 0)
      out_blank[d] : 1 iff digit d should be BLANKED (i.e., d > 0 AND all digits >= d are 0, OR force_blank_all == 1)!
    Cascade flows from MSB (d = N-1) down to LSB (d = 1) along -X!
    """
    in_nz = []
    out_blank = []
    # seen_nz bus runs along -X at y0 + 1, z = z0 + 2 from d = N-1 down to d = 1!
    for d in range(num_digits - 1, 0, -1):
        xd = x0 + digit_pitch * d
        # Input nz[d] enters +Z at (xd, y0 + 1, z0) -> rep(+Z) at z0 + 1 -> wire-OR into seen_nz rail at z0 + 2!
        sc.rep(xd, y0 + 1, z0 + 1, 0, 1, support=blk)
        sc.wire(xd, y0 + 1, z0 + 2, support=blk)
        if d > 1:
            # Propagate seen_nz westward (-X) from xd to x0 + digit_pitch*(d-1) with a one-way repeater!
            xd_next = x0 + digit_pitch * (d - 1)
            sc.wire_run(xd, y0 + 1, z0 + 2, xd_next + 2, z0 + 2, support=blk)
            sc.rep(xd_next + 1, y0 + 1, z0 + 2, -1, 0, support=blk)
        # Tap seen_nz[d] south -> inline NOT -> blank[d] = ~seen_nz[d]!
        sc.wire(xd, y0 + 1, z0 + 3, support=blk)
        bp = place_not_inline(sc, xd, y0 + 1, z0 + 4, 0, 1, blk=blk)  # (xd, y0 + 1, z0 + 8)
        in_nz.append((d, (xd, y0 + 1, z0)))
        out_blank.append((d, bp))

    # Digit 0 (ones) is never blanked by leading-zero suppression (blank[0] = 0 unless force_blank_all!)
    in_nz_dict = dict(in_nz)
    out_blank_dict = dict(out_blank)
    return {
        "in_nz": in_nz_dict,          # keys 1 .. num_digits - 1
        "out_blank": out_blank_dict,  # keys 1 .. num_digits - 1
    }


if __name__ == "__main__":
    from mc_rcon import MCRcon

    # Live MC 26.3 Unit Test of the 10-button Decimal Keypad + 4-bit RS-NOR Latch Bank + AC Reset!
    sc = Schematic(origin=(0, 30, 0))
    kp = place_decimal_keypad_clean(sc, 10, 8, 10, label="TEST A3")
    for p in kp["out_bcd"]:
        sc.set(*p, "minecraft:redstone_lamp")

    dp_dir = "/home/antigravity/redstone_calc/mc_server/world/datapacks/test_kp"
    sc.export_datapack(dp_dir, namespace="test_kp", func_name="build")
    print(f"Decimal Keypad: {len(sc.blocks)} blocks, bounds={sc.bounds()}")

    with MCRcon() as r:
        print("Reload:", r.cmd("reload"))
        print("Build:", r.cmd("function test_kp:build"))
        r.tick_sprint(60)

        def press_digit(d):
            # Simulate pressing stone button d (pulse its backing block for 20 game ticks = 10 rt)
            wx, wy, wz = sc.world_pos(*kp["btn_triggers"][d])
            r.cmd(f"setblock {wx} {wy} {wz} minecraft:redstone_block")
            r.tick_sprint(20)
            r.cmd(f"setblock {wx} {wy} {wz} minecraft:blue_concrete")
            r.tick_sprint(40)

        def press_ac():
            wx, wy, wz = sc.world_pos(*kp["in_ac"])
            r.cmd(f"setblock {wx} {wy} {wz} minecraft:redstone_block")
            r.tick_sprint(20)
            r.cmd(f"setblock {wx} {wy} {wz} minecraft:air")
            r.tick_sprint(40)

        def read_bcd():
            return sum(r.read_lamp(*sc.world_pos(*kp["out_bcd"][b])) << b for b in range(4))

        press_ac()
        assert read_bcd() == 0, f"AC failed: {read_bcd()}"
        print("  AC -> 0 [OK]")

        for d in [7, 2, 9, 0, 5, 8, 3, 4, 6, 1]:
            press_digit(d)
            got = read_bcd()
            ok = "OK" if got == d else "FAIL"
            print(f"  Press [{d}] -> latched BCD = {got} [{ok}]")
            assert ok == "OK"

        press_ac()
        assert read_bcd() == 0
        print("  Final AC -> 0 [OK]")
        print("\nDECIMAL KEYPAD (0..9 + RS-NOR + AC) PASSED 100% IN REAL MC 26.3!!")
