#!/usr/bin/env python3
"""
3D Bus Routing, Vertical Vias, and Signal-Safe Interconnects for Minecraft 26.3.
Provides non-inverting 1x1 upward torch towers, 1x2 downward wall-torch towers,
and orthogonal bus routing with automatic repeater insertion.
"""
from rs_core import Schematic


def via_up(sc: Schematic, x: int, y_in: int, z: int, steps_of_4: int,
           in_dir: tuple[int, int], out_dir: tuple[int, int],
           blk: str = "minecraft:white_concrete") -> tuple[int, int, int]:
    """
    Non-inverting 1x1 vertical upward via raising signal by 4 * steps_of_4 blocks.
    Input repeater placed at (x - in_dx, y_in, z - in_dz) pointing into solid block (x, y_in, z).
    Wait: caller feeds signal into (x - in_dx, y_in, z - in_dz) (or onto block (x, y_in, z) via repeater).
    Output repeater placed at (x + out_dx, y_out, z + out_dz) where y_out = y_in + 4 * steps_of_4.
    Returns output port (x + 2*out_dx, y_out, z + 2*out_dz).
    """
    assert steps_of_4 >= 1
    idx, idz = in_dir
    odx, odz = out_dir
    sc.rep(x - idx, y_in, z - idz, idx, idz, support=blk)
    cy = y_in
    for _ in range(steps_of_4):
        sc.set(x, cy, z, blk)
        sc.torch(x, cy + 1, z)
        sc.set(x, cy + 2, z, blk)
        sc.torch(x, cy + 3, z)
        cy += 4
    sc.set(x, cy, z, blk)
    sc.rep(x + odx, cy, z + odz, odx, odz, support=blk)
    return (x + 2 * odx, cy, z + 2 * odz)


def via_down(sc: Schematic, x: int, y_in: int, z: int, steps_of_4: int,
             axis: str = "z", out_dir: tuple[int, int] | None = (0, 1),
             blk: str = "minecraft:white_concrete",
             torch_dir: tuple[int, int] | None = None) -> tuple[int, int, int]:
    """
    Non-inverting 1x2 vertical downward via dropping signal by 4 * steps_of_4 blocks.
    Uses alternating wall torches powering wire directly beneath them (empirically verified in MC 26.3!).
    Uses (x, z) and (x + dx, z + dz) where (dx, dz) = torch_dir (default (0,1) for 'z', (1,0) for 'x').
    If out_dir is None, ends cleanly with power-15 wire at (x, y_out, z) without placing a trailing repeater.
    """
    assert steps_of_4 >= 1
    if torch_dir is not None:
        dx, dz = torch_dir
    else:
        dx, dz = (0, 1) if axis == "z" else (1, 0)
    cy = y_in
    sc.wire(x, cy, z, support=blk)
    for _ in range(steps_of_4):
        sc.set(x, cy - 1, z, blk)
        sc.wall_torch(x + dx, cy - 1, z + dz, dx, dz)
        sc.wire(x + dx, cy - 2, z + dz, support=blk)
        sc.set(x + dx, cy - 3, z + dz, blk)
        sc.wall_torch(x, cy - 3, z, -dx, -dz)
        sc.wire(x, cy - 4, z, support=blk)
        cy -= 4
    if out_dir is None:
        return (x, cy, z)
    odx, odz = out_dir
    sc.rep(x + odx, cy, z + odz, odx, odz, support=blk)
    return (x + 2 * odx, cy, z + 2 * odz)


def place_not_inline(sc: Schematic, x: int, y: int, z: int, dx: int, dz: int,
                     blk: str = "minecraft:white_concrete") -> tuple[int, int, int]:
    """
    3-block inline inverter along (dx, dz):
      (x, y, z)         : repeater entering solid block
      (x+dx, y, z+dz)   : solid block
      (x+2dx, y, z+2dz) : wall torch sticking out in (dx, dz)
      (x+3dx, y, z+3dz) : output repeater
    Returns output port (x + 4*dx, y, z + 4*dz).
    """
    sc.rep(x, y, z, dx, dz, support=blk)
    sc.set(x + dx, y, z + dz, blk)
    sc.wall_torch(x + 2 * dx, y, z + 2 * dz, dx, dz)
    sc.rep(x + 3 * dx, y, z + 3 * dz, dx, dz, support=blk)
    return (x + 4 * dx, y, z + 4 * dz)


def place_and2_inline(sc: Schematic, x0: int, y0: int, z0: int,
                      blk: str = "minecraft:orange_concrete") -> dict:
    """
    4-wide (X:0..2, air@3) compact 2-input AND gate (A at x0, B at x0+2, entering +Z).
    Output at (x0 + 0, y0 + 1, z0 + 5) (or x0 + 1). Let's output at (x0 + 0, y0 + 1, z0 + 5)!
    """
    sc.rep(x0 + 0, y0 + 1, z0 + 0, 0, 1, support=blk)
    sc.rep(x0 + 2, y0 + 1, z0 + 0, 0, 1, support=blk)
    sc.set(x0 + 0, y0 + 1, z0 + 1, blk)
    sc.set(x0 + 1, y0 + 1, z0 + 1, blk)
    sc.set(x0 + 2, y0 + 1, z0 + 1, blk)
    sc.torch(x0 + 0, y0 + 2, z0 + 1)
    sc.wire(x0 + 1, y0 + 2, z0 + 1, support=blk)
    sc.torch(x0 + 2, y0 + 2, z0 + 1)
    sc.wall_torch(x0 + 1, y0 + 1, z0 + 2, 0, 1)
    sc.wire(x0 + 1, y0 + 1, z0 + 3, support=blk)
    sc.wire(x0 + 0, y0 + 1, z0 + 3, support=blk)
    sc.rep(x0 + 0, y0 + 1, z0 + 4, 0, 1, support=blk)
    return {
        "in_a": (x0 + 0, y0 + 1, z0 - 1),
        "in_b": (x0 + 2, y0 + 1, z0 - 1),
        "out": (x0 + 0, y0 + 1, z0 + 5),
    }


def route_L(sc: Schematic, x1: int, y: int, z1: int, x2: int, z2: int,
            x_first: bool = True, blk: str = "minecraft:white_concrete",
            force_end_rep: bool = False):
    """Route a flat L-shaped wire on height y from (x1, z1) to (x2, z2)."""
    if x1 == x2 or z1 == z2:
        sc.wire_run(x1, y, z1, x2, z2, support=blk, force_end_rep=force_end_rep)
        return
    if x_first:
        sc.wire_run(x1, y, z1, x2, z1, support=blk, force_end_rep=False)
        sc.wire_run(x2, y, z1, x2, z2, support=blk, force_end_rep=force_end_rep)
    else:
        sc.wire_run(x1, y, z1, x1, z2, support=blk, force_end_rep=False)
        sc.wire_run(x1, y, z2, x2, z2, support=blk, force_end_rep=force_end_rep)
