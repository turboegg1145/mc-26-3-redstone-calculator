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

## v3.0 `[=]` Compute-Trigger Edition (`rscalc_v3_26_3_datapack.zip`) — **Recommended**

Built in [`build_calculator_v3.py`](./build_calculator_v3.py) + [`rs_v2_cells.py`](./rs_v2_cells.py) (`698,853` blocks, **9/9 Full-Chip Electrical DRC = 0 errors**, **16/16 + `[AC]` + 20-TPS Typing Isolation 100% live-verified on MC 26.3**, still **100% pure solid-state vanilla redstone** with 0 pistons and 0 command blocks):

### What's New in v3.0 (All v2.0 Optimizations + `[=]` Compute Trigger)
1. **Emerald `[ = ] CALC` Button + 36-Bit Input Lock Barrier (`lock_eq_a`, `lock_eq_b`, `lock_eq_op`)**:
   - Typing all 8 digits (`A3..A0`, `B3..B0`) and selecting `+ - × ÷` updates the Giant Echo Wall **live at solid `20.0 TPS`** (`4.5–7.3s` total for all 9 buttons, `1.0–12.9 ms/tick` avg, `P99 <= 24.8 ms`) while keeping the entire 698k-block compute backend **100% frozen at 0 updates**!
   - Pressing emerald **`[ = ]`** atomically latches all 36 bits and fires **one single clean wave** instead of 8–9 overlapping combinational glitch storms (**2.51× faster wall-clock time** on `9999 × 9999 = 99,980,001`: `191.8s` vs v2.0's `481.4s` on the same VM!).
   - Pressing red **`[ AC ]`** resets all 8 keypads + operator to `0000 + 0000` and **auto-commits** after a 40-rt solid-state delay line, clearing the giant result display to `0` with no extra `=` press required!
2. **4× 1-Tick Repeater-Lock ALU Operand Isolation (`lock_mul_a/b`, `lock_div_a/b`)**:
   - `Mul14` (84k) + `BinToBCD_27` (58k) stay **100% frozen** when `op != mul`; `Div14` (102k) + `BinToBCD_14` (28k) stay **100% frozen** when `op != div`.
3. **Fast 15-Bit Bypass (`BinToBCD_15` + 32-bit `disp_mux`)** + **Direct Overground `Mul14 → BinToBCD_27` Bridge**.
4. **Full Interior Ambient Light Suppression (`23,461` sea lanterns)** placed strictly inside empty 3×3×3 air cells (light level 15).

### Live MC 26.3 Performance Comparison (v1.0 vs v2.0 vs v3.0 — Same Server VM)

| Metric / Workload | v1.0 Baseline | v2.0 (No `=`, ALU Gated) | **v3.0 (`[=]` Trigger + ALU Gated)** |
|---|---|---|---|
| **Typing 9 buttons (`9999 × 9999`)** | Heavy ripple lag (`3–4 TPS`) | Heavy MUL ripple (`4–5 TPS`) | **`4.5–7.3s`, `1.0–12.9 ms/tick` (20.0 TPS!)** |
| **Add `1234 + 5678 = 6912`** | Peak `230–305 ms/tick` (`3–4 TPS`) | Peak avg `81–99 ms/tick` (`10–12 TPS`) | **`62.9s` (`~37 ms/tick` avg, ~20 TPS!)** |
| **Mul `9999 × 9999 = 99980001`** | All ALUs + 27b underground bus | `481.4s` (8 overlapping waves) | **`191.8s` (`2.51×` faster, 1 clean wave!)** |
| **Settled / Idle MSPT** | `0.7–1.2 ms` (20 TPS) | `0.7–1.5 ms` (20 TPS) | **`0.8–1.2 ms` (20 TPS)** |
| **Full-Chip DRC / Live E2E** | 0 errors / **16/16 + `AC` PASS** | 9/9 = 0 errors / 12/16 verified | **9/9 = 0 errors / 16/16 + `AC` PASS** |

*(Note: All v3.0 tests — `0000+0000`, `1234+5678=6912`, `9999+9999=19998`, `5678-1234=4444`, `1234-5678=-4444`, `9999-9999=0`, `0000-9999=-9999`, `0000×9999=0`, `1234×5678=7006652`, `9999×9999=99980001`, `9999÷9999=1 R 0`, `9999÷0001=9999 R 0`, `9876÷0123=80 R 36`, `1234÷5678=0 R 1234`, `1234÷0000=ERR`, `9999÷0000=ERR`, and Final `[AC]` auto-commit — passed 100% live in MC 26.3.)*

---

## Installation & Usage (Minecraft Java Edition 26.3)

1. Create a **Superflat** creative world (or any world with open airspace from `Y = 10` to `Y = 265`).
2. Copy [`rscalc_v3_26_3_datapack.zip`](./rscalc_v3_26_3_datapack.zip) (**recommended v3.0 with `[=]` button**), [`rscalc_v2_26_3_datapack.zip`](./rscalc_v2_26_3_datapack.zip) (v2.0 auto-compute), or [`rscalc_26_3_datapack.zip`](./rscalc_26_3_datapack.zip) (v1.0 baseline) into your world's `datapacks/` folder.
3. In-game (with commands/cheats enabled), run:
   ```mcfunction
   /reload
   /function rscalc:build
   /function rscalc:tp
   ```
   *(Building takes ~50–65 seconds; wait ~1 minute or run `/tick sprint 1200t` once for the initial power-on wave to settle.)*
4. Stand on the Front Console Observation Deck looking North at the Giant Display Wall:
   - Press `0–9` for `A` & `B` and `+ - × ÷` (the top echo display updates live at 20 TPS!).
   - Press the glowing emerald **`[ = ] CALC`** button to compute! (Pressing red **`[ AC ]`** clears everything to `0000 + 0000 = 0` automatically.)

---

## Project Source Files

- `rs_core.py` — Schematic engine, 4-pass placement ordering, `MirroredZView`, `TransposeXZView`, MC 26.3 datapack exporter.
- `rs_cells.py`, `rs_fast_cells.py`, `rs_v2_cells.py`, `rs_routing.py`, `rs_bus.py` — Verified solid-state standard cells, 1-tick repeater-lock banks, 2:1 display MUX, `[=]` CALC operator panel, ambient sea-lantern grid, and power-tracked 3D PCB router.
- `rs_bcd2bin.py`, `rs_sub.py`, `rs_mul.py`, `rs_div.py`, `rs_console.py`, `rs_display.py`, `rs_frontpanel.py`, `rs_wall.py` — Individually live-verified functional modules.
- `build_calculator.py` — v1.0 baseline integrator (16/16 + `AC` live verified).
- `build_calculator_v2.py` — v2.0 Performance Edition integrator (ALU isolation + 15-bit bypass + light grid, 9/9 DRC).
- `build_calculator_v3.py` — **v3.0 `[=]` Compute-Trigger Edition integrator** (9/9 DRC = 0 errors, **16/16 + `AC` live verified**).
- `verify_v3.py`, `verify_v2_bench.py`, `logic_sim.py`, `mc_rcon.py`, `calibrate_26_3.py`, `test_cells.py` — Live MC 26.3 benchmark/verification harnesses and gate-level reference model.
