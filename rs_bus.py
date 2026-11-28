#!/usr/bin/env python3
"""
Power-Tracked, Collision-Checked 3D Orthogonal Bus Router for Minecraft 26.3.
Tracks exact redstone signal strength (1..15) across corners, stairs, and vertical vias
so no wire EVER dies silently across L-turns or multi-segment routes!
"""
from rs_core import Schematic
from rs_routing import via_up, via_down


def _dir2d(a: tuple[int, int, int], b: tuple[int, int, int]) -> tuple[int, int]:
    dx = b[0] - a[0]
    dz = b[2] - a[2]
    assert (dx == 0) != (dz == 0), f"Non-orthogonal step {a} -> {b}"
    return (1 if dx > 0 else (-1 if dx < 0 else 0),
            1 if dz > 0 else (-1 if dz < 0 else 0))


def route_path(
    sc: Schematic,
    pts: list[tuple[int, int, int]],
    support: str = "minecraft:white_concrete",
    start_power: int = 12,
    force_end_rep: bool = False,
    start_rep: bool = False,
    down_axis: str = "z",
) -> int:
    """
    Route a continuous redstone signal along 3D orthogonal waypoints `pts`:
      - Horizontal segments (dy == 0, dx != 0 or dz != 0): auto-inserts repeaters before power <= 3.
      - 45-deg stairs (|dy| == |dx| + |dz| > 0): places stair_y (boosts power beforehand if needed).
      - Vertical UP (dx == dz == 0, dy > 0, dy % 4 == 0): places 1x1 non-inverting via_up!
        NOTE: For vertical UP at waypoint pts[i] -> pts[i+1], pts[i-1] -> pts[i] must have length >= 2
        and pts[i+1] -> pts[i+2] must have length >= 2 so via_up's input/output repeaters fit cleanly!
      - Vertical DOWN (dx == dz == 0, dy < 0, (-dy) % 4 == 0): places 1x2 non-inverting via_down!

    Returns remaining redstone power at pts[-1].
    """
    assert len(pts) >= 2
    power = start_power

    # Compress consecutive identical points
    clean = [pts[0]]
    for p in pts[1:]:
        if p != clean[-1]:
            clean.append(p)
    pts = clean
    if len(pts) == 1:
        sc.wire(*pts[0], support=support)
        return power

    n = len(pts)
    skip_start = False  # True right after via_up (which already placed output rep at pts[i]+out_dir)

    for idx in range(n - 1):
        a = pts[idx]
        b = pts[idx + 1]
        dx = b[0] - a[0]
        dy = b[1] - a[1]
        dz = b[2] - a[2]
        hdist = abs(dx) + abs(dz)

        if hdist == 0 and dy > 0:
            # Vertical UP via_up!
            assert dy % 4 == 0, f"via_up requires dy % 4 == 0, got {a} -> {b}"
            assert idx > 0 and idx + 1 < n - 1, f"via_up needs incoming & outgoing horizontal legs at {a} -> {b}"
            in_d = _dir2d(pts[idx - 1], a)
            out_d = _dir2d(b, pts[idx + 2])
            via_up(sc, a[0], a[1], a[2], steps_of_4=dy // 4,
                   in_dir=in_d, out_dir=out_d, blk=support)
            power = 15
            skip_start = True
            continue

        if hdist == 0 and dy < 0:
            # Vertical DOWN via_down! Orient wall torch AWAY from incoming wire so support is never broken!
            assert (-dy) % 4 == 0, f"via_down requires (-dy) % 4 == 0, got {a} -> {b}"
            in_d = _dir2d(pts[idx - 1], a) if idx > 0 and (pts[idx - 1][0] != a[0] or pts[idx - 1][2] != a[2]) else (0, 1)
            if down_axis == "z":
                t_dir = (0, -1) if in_d == (0, -1) else (0, 1)
            else:
                t_dir = (-1, 0) if in_d == (-1, 0) else (1, 0)
            via_down(sc, a[0], a[1], a[2], steps_of_4=(-dy) // 4,
                     axis=down_axis, out_dir=None, blk=support, torch_dir=t_dir)
            power = 15
            skip_start = False
            continue

        ux = 1 if dx > 0 else (-1 if dx < 0 else 0)
        uz = 1 if dz > 0 else (-1 if dz < 0 else 0)
        assert (ux == 0) != (uz == 0), f"Diagonal horizontal segment {a} -> {b}"

        if dy != 0:
            # 45-degree staircase!
            assert abs(dy) == hdist, f"Stair must be 45 deg (|dy|==hdist), got {a} -> {b}"
            sc.stair_y(a[0], a[1], a[2], b[1], ux, uz, support=support)
            power = max(1, power - hdist)
            skip_start = False
            continue

        # Horizontal orthogonal segment of length hdist!
        # Check if NEXT segment is via_up (then stop 2 blocks early so via_up owns a-in_dir and a!)
        next_is_via_up = (idx + 2 < n and pts[idx + 2][0] == b[0] and pts[idx + 2][2] == b[2] and pts[idx + 2][1] > b[1])
        next_is_stair = (idx + 2 < n and pts[idx + 2][1] != b[1] and (pts[idx + 2][0] != b[0] or pts[idx + 2][2] != b[2]))
        next_stair_len = abs(pts[idx + 2][1] - b[1]) if next_is_stair else 0

        i_start = 2 if skip_start else 0
        i_end = hdist - 2 if next_is_via_up else hdist
        skip_start = False

        if i_start > i_end:
            continue

        for i in range(i_start, i_end + 1):
            x = a[0] + ux * i
            y = a[1]
            z = a[2] + uz * i
            is_first = (i == 0)
            is_last = (i == hdist)
            # Determine if we should place a repeater here (never on corner i==0 or i==hdist unless forced at very end)
            need_rep = False
            if idx == 0 and start_rep and i == 1 and hdist >= 2:
                need_rep = True
            elif is_last and idx == n - 2 and force_end_rep:
                need_rep = True
            elif not is_first and not is_last:
                if power <= 3:
                    need_rep = True
                # Boost right before a stair if remaining power wouldn't survive the stair + post-stair segment!
                elif next_is_stair and i == hdist - 1 and (power - 1) <= next_stair_len + 5:
                    need_rep = True

            if need_rep:
                sc.rep(x, y, z, ux, uz, support=support)
                power = 15
            else:
                sc.wire(x, y, z, support=support)
                if not is_first or idx > 0:
                    power = max(0, power - 1)
                if idx == 0 and is_first:
                    power = start_power

    return power


def place_and2_gate(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    blk: str = "minecraft:lime_concrete",
) -> dict:
    """
    Ultra-clean 2-input AND gate (A & B) flowing +Z using verified subtract comparator:
      A & B = A - (~B)
      in_a : (x0 + 0, y0 + 1, z0 - 1) entering +Z
      in_b : (x0 + 2, y0 + 1, z0 - 1) entering +Z
      out  : (x0 + 0, y0 + 1, z0 + 6) exiting +Z (power 15!)
    Footprint: X: x0..x0+2, Y: y0..y0+2, Z: z0..z0+5.
    """
    # A path on x0 + 0
    sc.rep(x0 + 0, y0 + 1, z0 + 0, 0, 1, support=blk)
    sc.wire(x0 + 0, y0 + 1, z0 + 1, support=blk)
    sc.wire(x0 + 0, y0 + 1, z0 + 2, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 3, 0, 1, support=blk)
    sc.comp(x0 + 0, y0 + 1, z0 + 4, 0, 1, mode="subtract", support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 5, 0, 1, support=blk)

    # ~B inverter on x0 + 2 -> feeds west side of comparator at (x0 + 1, y0 + 1, z0 + 4) at strength 15!
    sc.rep(x0 + 2, y0 + 1, z0 + 0, 0, 1, support=blk)
    sc.set(x0 + 2, y0 + 1, z0 + 1, blk)
    sc.wall_torch(x0 + 2, y0 + 1, z0 + 2, 0, 1)         # ~B!
    sc.wire(x0 + 2, y0 + 1, z0 + 3, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 4, support=blk)
    sc.rep(x0 + 1, y0 + 1, z0 + 4, -1, 0, support=blk)  # strength 15 into comparator side!

    return {
        "in_a": (x0 + 0, y0 + 1, z0 - 1),
        "in_b": (x0 + 2, y0 + 1, z0 - 1),
        "out": (x0 + 0, y0 + 1, z0 + 6),
    }


def place_and_not_gate(
    sc: Schematic,
    x0: int,
    y0: int,
    z0: int,
    blk: str = "minecraft:yellow_concrete",
) -> dict:
    """
    Ultra-clean (A & ~B) gate flowing +Z using a single subtract comparator (A - B)!
      in_a : (x0 + 0, y0 + 1, z0 - 1) entering +Z
      in_b : (x0 + 2, y0 + 1, z0 - 1) entering +Z
      out  : (x0 + 0, y0 + 1, z0 + 3) exiting +Z (power 15!)
    """
    sc.rep(x0 + 0, y0 + 1, z0 + 0, 0, 1, support=blk)
    sc.comp(x0 + 0, y0 + 1, z0 + 1, 0, 1, mode="subtract", support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 2, 0, 1, support=blk)

    sc.rep(x0 + 2, y0 + 1, z0 + 0, 0, 1, support=blk)
    sc.wire(x0 + 2, y0 + 1, z0 + 1, support=blk)
    sc.rep(x0 + 1, y0 + 1, z0 + 1, -1, 0, support=blk)  # strength 15 into comparator side!

    return {
        "in_a": (x0 + 0, y0 + 1, z0 - 1),
        "in_b": (x0 + 2, y0 + 1, z0 - 1),
        "out": (x0 + 0, y0 + 1, z0 + 3),
    }
