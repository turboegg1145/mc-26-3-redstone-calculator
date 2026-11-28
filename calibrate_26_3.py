#!/usr/bin/env python3
"""Empirically verify MC 26.3 redstone component orientations, PLA, and comparator gates."""
from mc_rcon import MCRcon

with MCRcon() as r:
    # Check gamerule names in 26.3
    print("Gamerule check:")
    for gr in ["max_command_sequence_length", "maxCommandChainLength", "command_modification_block_limit", "max_block_modifications"]:
        print(f"  {gr}: {r.cmd(f'gamerule {gr}')}")

    # Raise gamerules for large builds
    r.cmd("gamerule max_block_modifications 2000000")
    r.cmd("gamerule max_command_sequence_length 2000000")
    # Forceload test region (0..64, 0..64)
    print("Forceload:", r.cmd("forceload add 0 0 64 64"))
    r.cmd("fill 0 10 0 60 30 60 minecraft:air")

    # 1. Test repeater facing=west vs facing=east
    # Place redstone_block at (5, 11, 5), repeater at (6, 11, 5), redstone_lamp at (7, 11, 5)
    r.cmd("fill 4 10 4 10 10 10 minecraft:stone")
    r.cmd("setblock 5 11 5 minecraft:redstone_block")
    r.cmd("setblock 7 11 5 minecraft:redstone_lamp")
    for facing in ["west", "east"]:
        r.cmd(f"setblock 6 11 5 minecraft:repeater[facing={facing}]")
        r.tick_sprint(10)
        lit = r.read_lamp(7, 11, 5)
        print(f"Repeater at +X from source (5->7), facing={facing}: lamp lit={lit}")

    # 2. Test repeater facing=north vs south (5,11,5 -> 5,11,7)
    r.cmd("setblock 6 11 5 minecraft:air")
    r.cmd("setblock 7 11 5 minecraft:air")
    r.cmd("setblock 5 11 7 minecraft:redstone_lamp")
    for facing in ["north", "south"]:
        r.cmd(f"setblock 5 11 6 minecraft:repeater[facing={facing}]")
        r.tick_sprint(10)
        lit = r.read_lamp(5, 11, 7)
        print(f"Repeater at +Z from source (5->7), facing={facing}: lamp lit={lit}")

    # 3. Test comparator subtract mode: back=(15,11,5), comp=(16,11,5), side=(16,11,6), out=(17,11,5)
    r.cmd("fill 14 10 4 20 10 10 minecraft:stone")
    r.cmd("setblock 16 11 5 minecraft:comparator[facing=west,mode=subtract]")
    r.cmd("setblock 17 11 5 minecraft:redstone_lamp")
    print("Comparator subtract (facing=west, source at -X=15, side at +Z=6, out at +X=17):")
    for a in [0, 1]:
        for b in [0, 1]:
            r.cmd(f"setblock 15 11 5 {'minecraft:redstone_block' if a else 'minecraft:air'}")
            r.cmd(f"setblock 16 11 6 {'minecraft:redstone_block' if b else 'minecraft:air'}")
            r.tick_sprint(10)
            lit = r.read_lamp(17, 11, 5)
            print(f"  A={a}, B={b} -> out={lit} (expected {a & (1 - b)})")

    # 4. Test wall torch on side of solid block powering wire directly underneath it!
    # Solid block at (25, 14, 5), wire on top at (25, 15, 5), wall torch at (25, 14, 6) facing=south
    # Product solid block at (25, 12, 6), wire at (25, 13, 6), lamp at (25, 13, 7)
    r.cmd("fill 23 10 3 30 20 15 minecraft:air")
    r.cmd("setblock 25 14 5 minecraft:white_concrete")
    r.cmd("setblock 25 15 5 minecraft:redstone_wire")
    r.cmd("setblock 25 14 6 minecraft:redstone_wall_torch[facing=south]")
    r.cmd("setblock 25 12 6 minecraft:blue_concrete")
    r.cmd("setblock 25 13 6 minecraft:redstone_wire")
    r.cmd("setblock 25 12 7 minecraft:blue_concrete")
    r.cmd("setblock 25 13 7 minecraft:redstone_lamp")
    print("Wall-torch-above-wire PLA test:")
    for inp in [0, 1]:
        r.cmd(f"setblock 24 15 5 {'minecraft:redstone_block' if inp else 'minecraft:air'}")
        r.tick_sprint(10)
        lit = r.read_lamp(25, 13, 7)
        print(f"  Input={inp} -> wire below wall torch -> lamp={lit} (expected {1 - inp})")
