#!/usr/bin/env python3
"""Live MC 26.3 E2E Verification & Quantitative Performance Benchmark for Calculator v2.0."""
import re
import sys
import time
from build_calculator_v2 import build_full_calculator_v2
from rs_wall import read_display_bank_str
from mc_rcon import MCRcon


def parse_tick_query(txt: str) -> dict:
    m_avg = re.search(r"Average time per tick:\s*([\d.]+)ms", txt)
    m_p50 = re.search(r"P50:\s*([\d.]+)ms", txt)
    m_p95 = re.search(r"P95:\s*([\d.]+)ms", txt)
    m_p99 = re.search(r"P99:\s*([\d.]+)ms", txt)
    return {
        "avg": float(m_avg.group(1)) if m_avg else -1.0,
        "p50": float(m_p50.group(1)) if m_p50 else -1.0,
        "p95": float(m_p95.group(1)) if m_p95 else -1.0,
        "p99": float(m_p99.group(1)) if m_p99 else -1.0,
    }


def make_helpers(r: MCRcon, sc, meta: dict):
    def press_button(local_pos, restore_blk="minecraft:blue_concrete"):
        wx, wy, wz = sc.world_pos(*local_pos)
        r.cmd(f"setblock {wx} {wy} {wz} minecraft:redstone_block")
        r.tick_sprint(20)
        r.cmd(f"setblock {wx} {wy} {wz} {restore_blk}")
        r.tick_sprint(30)

    def press_ac():
        press_button(meta["op_panel"]["btn_triggers"]["ac"], "minecraft:red_concrete")

    def enter_number(kp_list, val: int, blk: str):
        s = f"{val:04d}"
        for idx in range(4):
            d = int(s[idx])
            press_button(kp_list[idx]["btn_triggers"][d], blk)

    def select_op(op_key: str):
        colors = {
            "add": "minecraft:lime_concrete",
            "sub": "minecraft:cyan_concrete",
            "mul": "minecraft:orange_concrete",
            "div": "minecraft:red_concrete",
        }
        press_button(meta["op_panel"]["btn_triggers"][op_key], colors[op_key])

    def read_all_displays():
        s_a = read_display_bank_str(r, sc, meta["bank_a"])
        s_b = read_display_bank_str(r, sc, meta["bank_b"])
        s_rhi = read_display_bank_str(r, sc, meta["bank_r_hi"])
        s_rlo = read_display_bank_str(r, sc, meta["bank_r_lo"])
        s_rem = read_display_bank_str(r, sc, meta["bank_rem"])
        neg = r.read_lamp(*sc.world_pos(*meta["giant_minus"]["lamp_probe"]))
        err = r.read_lamp(*sc.world_pos(*meta["giant_err"]["lamp_probe"]))
        ops = [
            k for k, p in meta["op_badges"]["lamp_probes"].items()
            if r.read_lamp(*sc.world_pos(*p))
        ]
        return {
            "A": s_a, "B": s_b, "op": ops,
            "res": s_rhi + s_rlo, "rem": s_rem, "neg": neg, "err": err,
        }

    return press_ac, enter_number, select_op, read_all_displays


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--all"
    sc, meta = build_full_calculator_v2(with_decor=True, with_light_grid=True)

    with MCRcon() as r:
        press_ac, enter_number, select_op, read_all_displays = make_helpers(r, sc, meta)

        if mode in ("--build", "--all"):
            print("=== BUILDING v2.0 LIVE IN MC 26.3 ===")
            print("Reload:", r.cmd("reload"))
            t0 = time.time()
            print("Build:", r.cmd("function rscalc:build"))
            print(f"Build executed in {time.time() - t0:.1f}s")
            print("Initial settle (1200t)...")
            r.tick_sprint(1200)
            press_ac()
            r.tick_sprint(1000)
            # Sample idle MSPT over 100 clean ticks
            r.tick_sprint(100)
            tq = r.cmd("tick query")
            print("Settled idle tick query:", tq)
            got = read_all_displays()
            print("Initial [AC] state:", got)
            if mode == "--build":
                return

        if mode in ("--bench", "--all"):
            print("\n=== QUANTITATIVE LATENCY & MSPT BENCHMARK (v2.0) ===")
            bench_cases = [
                ("ADD (1234 + 5678 = 6912)",      1234, "add", 5678, "    6912", 0, 0, "    ", 1200),
                ("SUB (1234 - 5678 = -4444)",     1234, "sub", 5678, "    4444", 1, 0, "    ", 1200),
                ("MUL (9999 x 9999 = 99980001)",  9999, "mul", 9999, "99980001", 0, 0, "    ", 2000),
                ("DIV (9876 / 0123 = 80 R 36)",   9876, "div", 123,  "      80", 0, 0, "  36", 2400),
            ]
            # Start from clean AC state before each benchmark
            for label, a, op, b, exp_res, exp_neg, exp_err, exp_rem, max_ticks in bench_cases:
                press_ac()
                r.tick_sprint(1000)
                # Switch operator FIRST, enter A, then measure from last digit of B (true worst-case full ripple)
                select_op(op)
                enter_number(meta["a_keypads"], a, "minecraft:blue_concrete")
                r.tick_sprint(400)  # let A+op settle so we measure clean operand change wave
                # Enter B digits quickly
                enter_number(meta["b_keypads"], b, "minecraft:cyan_concrete")
                # Now sprint in 50-tick windows to measure EXACT settling tick + Peak P99 MSPT!
                elapsed_ticks = 0
                first_match_tick = None
                stable_count = 0
                peak_p99 = 0.0
                peak_avg = 0.0
                window_mspts = []
                step = 50
                while elapsed_ticks < max_ticks:
                    t0 = time.time()
                    tq = r.tick_sprint(step)
                    dt_ms = (time.time() - t0) * 1000.0
                    elapsed_ticks += step
                    stats = parse_tick_query(tq)
                    if stats["p99"] > peak_p99:
                        peak_p99 = stats["p99"]
                    if stats["avg"] > peak_avg:
                        peak_avg = stats["avg"]
                    window_mspts.append(stats["avg"])
                    got = read_all_displays()
                    matched = (
                        got["A"] == f"{a:04d}"
                        and got["B"] == f"{b:04d}"
                        and got["op"] == [op]
                        and got["res"] == exp_res
                        and got["neg"] == exp_neg
                        and got["err"] == exp_err
                        and got["rem"] == exp_rem
                    )
                    if matched:
                        if first_match_tick is None:
                            first_match_tick = elapsed_ticks
                        stable_count += 1
                        if stable_count >= 3:
                            break
                    else:
                        first_match_tick = None
                        stable_count = 0
                # Extra settle read for idle MSPT
                tq_idle = r.tick_sprint(100)
                idle_stats = parse_tick_query(tq_idle)
                got = read_all_displays()
                ok = (
                    got["A"] == f"{a:04d}" and got["B"] == f"{b:04d}" and got["op"] == [op]
                    and got["res"] == exp_res and got["neg"] == exp_neg
                    and got["err"] == exp_err and got["rem"] == exp_rem
                )
                print(
                    f"  [{('PASS' if ok else 'FAIL')}] {label}\n"
                    f"      Settled <= {first_match_tick} gt ({(first_match_tick or max_ticks)/20.0:.1f}s @ 20 TPS) "
                    f"| Peak Avg MSPT: {peak_avg:.2f} ms | Peak P99 MSPT: {peak_p99:.2f} ms | Idle MSPT: {idle_stats['avg']:.2f} ms\n"
                    f"      Display: sign={'-' if got['neg'] else ' '} '{got['res']}' rem='{got['rem']}' err={got['err']}"
                )
                if not ok:
                    print(f"      EXPECTED: res='{exp_res}' neg={exp_neg} err={exp_err} rem='{exp_rem}'")
                    sys.exit(1)
            if mode == "--bench":
                return

        if mode in ("--e2e-1", "--e2e-2", "--e2e", "--range", "--all"):
            print(f"\n=== FULL 16-CASE + AC LIVE E2E VERIFICATION ({mode}) ===")
            suite_1 = [
                (0,    "add", 0,    1650, "       0", 0, 0, "    "),
                (1234, "add", 5678, 1650, "    6912", 0, 0, "    "),
                (9999, "add", 9999, 1650, "   19998", 0, 0, "    "),
                (5678, "sub", 1234, 1650, "    4444", 0, 0, "    "),
                (1234, "sub", 5678, 1650, "    4444", 1, 0, "    "),
                (9999, "sub", 9999, 1650, "       0", 0, 0, "    "),
                (0,    "sub", 9999, 1650, "    9999", 1, 0, "    "),
                # Operator-switch unlock test: stay on A=0000, B=9999 -> switch sub->mul!
                (0,    "mul", 9999, 2200, "       0", 0, 0, "    "),
            ]
            suite_2 = [
                (1234, "mul", 5678, 2200, " 7006652", 0, 0, "    "),
                (9999, "mul", 9999, 2200, "99980001", 0, 0, "    "),
                # Operator-switch unlock test: A=9999, B=9999 -> switch mul->div without changing A or B!
                (9999, "div", 9999, 2800, "       1", 0, 0, "   0"),
                (9999, "div", 1,    2800, "    9999", 0, 0, "   0"),
                (9876, "div", 123,  2800, "      80", 0, 0, "  36"),
                (1234, "div", 5678, 2800, "       0", 0, 0, "1234"),
                (1234, "div", 0,    2800, "        ", 0, 1, "    "),
                (9999, "div", 0,    2800, "        ", 0, 1, "    "),
            ]
            all_cases = suite_1 + suite_2
            run_ac = False
            if mode == "--e2e-1":
                cases = suite_1
            elif mode == "--e2e-2":
                cases = suite_2
                run_ac = True
            elif mode == "--range":
                s_idx = int(sys.argv[2])
                e_idx = int(sys.argv[3])
                cases = all_cases[s_idx:e_idx]
                run_ac = (e_idx >= len(all_cases))
            else:
                cases = all_cases
                run_ac = True

            op_sym = {"add": "+", "sub": "-", "mul": "x", "div": "/"}
            passed = 0
            for a, op, b, ticks, exp_res, exp_neg, exp_err, exp_rem in cases:
                enter_number(meta["a_keypads"], a, "minecraft:blue_concrete")
                select_op(op)
                enter_number(meta["b_keypads"], b, "minecraft:cyan_concrete")
                tq = r.tick_sprint(ticks)
                stats = parse_tick_query(tq)
                got = read_all_displays()
                ok = (
                    got["A"] == f"{a:04d}"
                    and got["B"] == f"{b:04d}"
                    and got["op"] == [op]
                    and got["res"] == exp_res
                    and got["neg"] == exp_neg
                    and got["err"] == exp_err
                    and got["rem"] == exp_rem
                )
                tag = "OK" if ok else "FAIL"
                sign_ch = "-" if got["neg"] else " "
                err_tag = " [ERR]" if got["err"] else ""
                rem_tag = f" R='{got['rem']}'" if got["rem"].strip() else ""
                print(
                    f"  {a:04d} {op_sym[op]} {b:04d} -> "
                    f"Echo=({got['A']},{got['op']},{got['B']}) "
                    f"Display={sign_ch}'{got['res']}'{err_tag}{rem_tag} "
                    f"(avg {stats['avg']:.1f}ms, P99 {stats['p99']:.1f}ms) [{tag}]"
                )
                if not ok:
                    print(
                        f"    EXPECTED: A='{a:04d}' op=['{op}'] B='{b:04d}' "
                        f"res='{exp_res}' neg={exp_neg} err={exp_err} rem='{exp_rem}'"
                    )
                    sys.exit(1)
                passed += 1

            if run_ac:
                press_ac()
                r.tick_sprint(1650)
                got = read_all_displays()
                assert got["A"] == "0000" and got["B"] == "0000" and got["op"] == ["add"] and got["res"] == "       0"
                print(f"  Final [AC] -> Echo=({got['A']},{got['op']},{got['B']}) Display='{got['res']}' [OK]")
            print(f"\nBATCH PASSED: {passed}/{len(cases)} TESTS 100% VERIFIED LIVE IN MC 26.3!!")


if __name__ == "__main__":
    main()
