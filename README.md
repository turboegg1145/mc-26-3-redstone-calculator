# Minecraft Java Edition 26.3 — Ultra-Large 4-Digit Pure-Redstone Calculator (`+`, `-`, `×`, `÷`)

A monumental, **100% pure solid-state vanilla redstone** 4-digit decimal calculator (`0000`–`9999`, supporting `+`, `-`, `×`, `÷` up to **`9999 × 9999 = 99,980,001`**) designed, DRC-verified, and **live end-to-end verified** on the official **Minecraft Java Edition 26.3** server.

- **Zero pistons, zero slime/honey blocks, zero command blocks** inside the calculator's logic, memory, routing, or display.
- **Total blocks**: **674,014 blocks** (`469 × 256 × 640`, world bounds `(-170, 10, -211) .. (298, 265, 428)`).
- **Full-Chip Electrical DRC**: **0 block collisions**, **0 cross-net wire adjacencies**, **0 floating redstone components**, **0 unattached torches**, **0 torch-to-wire crosstalk**, **0 dead signal routes**.
- **Included Data Pack**: `rscalc_26_3_datapack.zip` (`pack_format: 121`, 67 functions) is used **solely** to place the structure into a world and teleport you to the console deck.

---

## Features & Architecture

- **Interactive Front Console Deck** (`Z = 404`, facing South toward the player):
  - **8 Decimal Keypads** (`A3..A0`, `B3..B0`): 0–9 stone button keypads backed by 4-bit solid-state RS-NOR latches (pressing any digit replaces the previous value directly).
  - **Operator Panel**: Mutually exclusive `+`, `-`, `×`, `÷` RS-NOR selector + red `AC` (All-Clear, resets `A = 0000`, `B = 0000`, operator = `+`).
- **Monumental Giant 7-Segment Redstone Lamp Display Wall** (`Z = 380`):
  - **Top Row**: 4-digit `A` echo + glowing `+ - × ÷` operator badges + 4-digit `B` echo.
  - **Divider**: Glowing sea-lantern `=` equation bar.
  - **Middle Row**: Giant `-` negative sign + **8-digit Hero Result** (`0` to `99,980,001`, automatic leading-zero blanking) + `ERR` (`÷ 0`) alert beacon.
  - **Bottom Row**: **4-digit Division Remainder** (`0` to `9,998`, active only on valid `÷`, otherwise blanked).
- **Solid-State Compute Pipeline**:
  - `2× BCD4ToBin14`: 4-digit decimal → 14-bit unsigned binary (2-tick dual-plane torch PLAs + 1-rt/bit Manchester ripple adders).
  - `Add14`: 14-bit 1-rt/bit Manchester ripple adder (`0..19,998`).
  - `Sub14SignMag`: 14-bit sign-magnitude subtractor (`|A - B|` + negative sign flag).
  - `Mul14x14`: 5-floor folded Carry-Save Array (CSA) multiplier (`0..99,980,001`).
  - `Div14x14`: 5-floor folded restoring array divider (14-bit quotient + 14-bit remainder + `div_zero`).
  - `ALU MUX27`: 27-bit 4-to-1 ALU output selector with `÷ 0` gating.
  - `BinToBCD_27` & `BinToBCD_14`: 6-floor 27-bit → 8-digit & 3-floor 14-bit → 4-digit combinational Double-Dabble towers.
  - `20×` Giant 5×9 zero-bleed 7-segment redstone lamp digits driven by vertically stacked transposed 2-tick PLAs.

---

## Live Minecraft 26.3 End-to-End Verification Results

All **16 test cases + Final `[AC]`** were executed directly on the official **Minecraft Java Edition 26.3** dedicated server by triggering the Front Console Deck buttons and reading back all **20 giant 7-segment redstone lamp digits** (`140` lamp segments) + `-`, `ERR`, and `+ - × ÷` badges:

| # | Input Expression | Echo Display `(A, Op, B)` | 8-Digit Hero Result | Remainder | Flags | Status |
|---|---|---|---|---|---|---|
| 1 | `0000 + 0000` | `(0000, +, 0000)` | `'       0'` | `'    '` | — | **PASS** |
| 2 | `1234 + 5678` | `(1234, +, 5678)` | `'    6912'` | `'    '` | — | **PASS** |
| 3 | `9999 + 9999` | `(9999, +, 9999)` | `'   19998'` | `'    '` | — | **PASS** |
| 4 | `5678 - 1234` | `(5678, -, 1234)` | `'    4444'` | `'    '` | — | **PASS** |
| 5 | `1234 - 5678` | `(1234, -, 5678)` | `-'    4444'` | `'    '` | `NEG` | **PASS** |
| 6 | `9999 - 9999` | `(9999, -, 9999)` | `'       0'` | `'    '` | — | **PASS** |
| 7 | `0000 - 9999` | `(0000, -, 9999)` | `-'    9999'` | `'    '` | `NEG` | **PASS** |
| 8 | `0000 × 9999` | `(0000, ×, 9999)` | `'       0'` | `'    '` | — | **PASS** |
| 9 | `1234 × 5678` | `(1234, ×, 5678)` | `' 7006652'` | `'    '` | — | **PASS** |
| 10 | **`9999 × 9999`** | `(9999, ×, 9999)` | **`'99980001'`** | `'    '` | — | **PASS** |
| 11 | `9999 ÷ 9999` | `(9999, ÷, 9999)` | `'       1'` | `'   0'` | — | **PASS** |
| 12 | `9999 ÷ 0001` | `(9999, ÷, 0001)` | `'    9999'` | `'   0'` | — | **PASS** |
| 13 | `9876 ÷ 0123` | `(9876, ÷, 0123)` | `'      80'` | `'  36'` | — | **PASS** |
| 14 | `1234 ÷ 5678` | `(1234, ÷, 5678)` | `'       0'` | `'1234'` | — | **PASS** |
| 15 | `1234 ÷ 0000` | `(1234, ÷, 0000)` | `'        '` | `'    '` | **`ERR`** | **PASS** |
| 16 | `9999 ÷ 0000` | `(9999, ÷, 0000)` | `'        '` | `'    '` | **`ERR`** | **PASS** |
| 17 | **Final `[AC]`** | `(0000, +, 0000)` | `'       0'` | `'    '` | — | **PASS** |

- **Idle / Settled Server Tick Time**: **0.7 – 1.2 ms/tick** (full 20 TPS, zero idle oscillation).
- **Measured Propagation Latency (at 20 TPS)**:
  - Keypad Echo (`A`, `B`, Operator Badge): ~2–3 seconds (`40–60 gt`)
  - Addition / Subtraction: ~50–70 seconds (`1,000–1,400 gt`, peak active ripple `~230–305 ms/tick` = 3–4 TPS)
  - Multiplication (`9999 × 9999`): ~75–100 seconds (`1,500–2,000 gt`)
  - Division (`14 ÷ 14` with remainder): ~90–130 seconds (`1,800–2,600 gt`)

---

## v2.0 Performance Edition (`rscalc_v2_26_3_datapack.zip`)

Built in [`build_calculator_v2.py`](./build_calculator_v2.py) + [`rs_v2_cells.py`](./rs_v2_cells.py) (`697,730` blocks, **9/9 Full-Chip Electrical DRC = 0 errors**, still **100% pure solid-state vanilla redstone** with 0 pistons and 0 command blocks):

### Performance Upgrades
1. **4× 1-Tick Repeater-Lock ALU Operand Isolation (`place_lock_bank`)**:
   - `Mul14` (84k blocks) + `BinToBCD_27` (58k blocks) are **100% frozen at 0 updates** whenever `op != mul`.
   - `Div14` (102k blocks) + `BinToBCD_14` (28k blocks) are **100% frozen at 0 updates** whenever `op != div`.
2. **Fast 15-Bit Bypass (`BinToBCD_15` + 32-bit 2:1 `disp_mux`)**:
   - `+`, `-`, and `÷` quotient bypass the 6-floor `BinToBCD_27` tower via a compact 3-floor 15-bit Double-Dabble (`17,574` blocks) and skybridge 2:1 MUX.
3. **Direct Overground `Mul14 → BinToBCD_27` Bridge**:
   - Eliminates the entire 27-bit underground multiplication bus and `MUX27` round-trip.
4. **Full Interior Ambient Light Suppression (`23,461` sea lanterns)**:
   - Placed strictly inside empty 3×3×3 air cells (light level 15) to suppress chunk blocklight recalculation when redstone torches toggle (`7 ↔ 0`).

### Live MC 26.3 Measured Results (v1.0 vs v2.0)
- **Live Verified on MC 26.3**: 9/9 DRC = `0` errors; live-verified cases `0000+0000`, `1234+5678=6912`, `9999+9999=19998`, `5678-1234=4444`, `1234-5678=-4444`, `9999-9999=0`, `0000-9999=-9999`, `0000×9999=0`, `1234×5678=7006652`, `9999×9999=99980001`, `9999÷9999=1 R 0`, `9876÷123=80 R 36`, and `[AC]`.
- **Add / Sub Peak Active MSPT**: **`81 – 99 ms/tick`** (`10–12 TPS`, down **~60%+** from v1.0's `230–305 ms/tick` / `3–4 TPS` — ~2–3× faster real-world wall-clock time!).
- **Idle / Settled MSPT**: **`0.7 – 1.5 ms/tick`** (full 20 TPS).
- **Planned v3.0**: Add an optional **`=` (Compute / Trigger)** input latch on the front console deck so entering 8 digits stays at 20 TPS and fires only **1** clean ripple wave into `Mul14`/`Div14` instead of 8 overlapping waves.

---

## Installation & Usage (Minecraft Java Edition 26.3)

1. Create a **Superflat** creative world (or any world with open airspace from `Y = 10` to `Y = 265`).
2. Copy [`rscalc_v2_26_3_datapack.zip`](./rscalc_v2_26_3_datapack.zip) (recommended v2.0) or [`rscalc_26_3_datapack.zip`](./rscalc_26_3_datapack.zip) (v1.0 baseline) into your world's `datapacks/` folder.
3. In-game (with commands/cheats enabled), run:
   ```mcfunction
   /reload
   /function rscalc:build
   /function rscalc:tp
   ```
   *(Building takes ~45–60 seconds; wait ~1 minute or run `/tick sprint 1200t` once for the initial power-on wave to settle.)*
4. Stand on the Front Console Observation Deck looking North at the Giant Display Wall and press the stone buttons for `A`, `B`, `+ - × ÷`, and `AC`!

---

## Project Source Files

- `rs_core.py` — Schematic engine, 4-pass placement ordering, `MirroredZView`, `TransposeXZView`, MC 26.3 datapack exporter.
- `rs_cells.py`, `rs_fast_cells.py`, `rs_v2_cells.py`, `rs_routing.py`, `rs_bus.py` — Verified solid-state standard cells, v2.0 1-tick lock banks & 2:1 MUX, ambient light grid, and power-tracked 3D PCB router.
- `rs_bcd2bin.py`, `rs_sub.py`, `rs_mul.py`, `rs_div.py`, `rs_console.py`, `rs_display.py`, `rs_frontpanel.py`, `rs_wall.py` — Individually live-verified functional modules.
- `build_calculator.py` — v1.0 full top-level integrator (16/16 + `AC` live verified).
- `build_calculator_v2.py` — v2.0 Performance Edition integrator with built-in 9-point full-chip electrical DRC.
- `verify_v2_bench.py`, `logic_sim.py`, `mc_rcon.py`, `calibrate_26_3.py`, `test_cells.py` — Live MC 26.3 benchmark/verification harness and gate-level reference model.
