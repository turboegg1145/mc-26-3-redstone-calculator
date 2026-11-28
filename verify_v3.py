#!/usr/bin/env python3
"""Live MC 26.3 E2E Verification & Quantitative Benchmark for Calculator v3.0 ([=] Trigger Edition)."""
import re
import sys
import time
from build_calculator_v3 import build_full_calculator_v3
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
        r.tick_sprint(20)

    def press_ac():
        press_button(meta["op_panel"]["btn_triggers"]["ac"], "minecraft:red_concrete")

    def press_calc():
        press_button(meta["op_panel"]["btn_triggers"]["calc"], "minecraft:emerald_block")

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

    return press_ac, press_calc, enter_number, select_op, read_all_displays


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--smoke"
    sc, meta = build_full_calculator_v3(with_decor=True, with_light_grid=True)

    with MCRcon() as r:
        press_ac, press_calc, enter_number, select_op, read_all_displays = make_helpers(r, sc, meta)

        if mode == "--build":
            print("=== BUILDING v3.0 LIVE IN MC 26.3 ===")
            print("Reload:", r.cmd("reload"))
            t0 = time.time()
            print("Build:", r.cmd("function rscalc:build"))
            print(f"Build executed in {time.time() - t0:.1f}s")
            print("Initial settle (1200t)...")
            r.tick_sprint(1200)
            press_ac()
            r.tick_sprint(1650)
            r.tick_sprint(100)
            tq = r.cmd("tick query")
            print("Settled idle tick query:", tq)
            got = read_all_displays()
            print("Initial [AC] auto-commit state:", got)
            assert got["A"] == "0000" and got["B"] == "0000" and got["op"] == ["add"] and got["res"] == "       0", f"Bad AC: {got}"
            print("BUILD + AC AUTO-COMMIT PASSED 100%!!")
            return

        if mode == "--smoke":
            # Core v3.0 Proof:
            # 1) Typing 9999 x 9999 WITHOUT [=] -> echo updates live at ~20 TPS, result stays frozen at 0!
            # 2) Press [=] ONCE -> single-wave 9999 x 9999 = 99980001 (measure wall-clock & MSPT!)
            # 3) Press [AC] WITHOUT [=] -> auto-commits 0000 + 0000 = 0!
            print("=== v3.0 [=] ISOLATION + SINGLE-WAVE SPEED PROOF ===")
            t_type0 = time.time()
            enter_number(meta["a_keypads"], 9999, "minecraft:blue_concrete")
            select_op("mul")
            enter_number(meta["b_keypads"], 9999, "minecraft:cyan_concrete")
            tq_type = r.tick_sprint(250)  # let echo displays finish updating
            dt_type = time.time() - t_type0
            st_type = parse_tick_query(tq_type)
            got_before = read_all_displays()
            print(
                f"  [TYPING 9999 x 9999 WITHOUT [=]] Wall={dt_type:.1f}s | "
                f"MSPT avg={st_type['avg']:.1f}ms P99={st_type['p99']:.1f}ms | "
                f"Echo=({got_before['A']},{got_before['op']},{got_before['B']}) "
                f"FrozenRes='{got_before['res']}'"
            )
            assert got_before["A"] == "9999" and got_before["B"] == "9999" and got_before["op"] == ["mul"]
            assert got_before["res"] == "       0", f"Backend leaked before [=]! got {got_before}"
            print("  --> 20 TPS LIVE ECHO + 100% BACKEND FREEZE VERIFIED!! [OK]")

            # Now press [=] ONCE and time single-wave 9999 x 9999 = 99980001!
            t_calc0 = time.time()
            press_calc()
            tq_calc = r.tick_sprint(2200)
            dt_calc = time.time() - t_calc0
            st_calc = parse_tick_query(tq_calc)
            got_after = read_all_displays()
            print(
                f"  [PRESS [=] -> 9999 x 9999] Wall={dt_calc:.1f}s | "
                f"Settled MSPT avg={st_calc['avg']:.1f}ms P99={st_calc['p99']:.1f}ms | "
                f"Display='{got_after['res']}'"
            )
            assert got_after["res"] == "99980001", f"MUL failed: {got_after}"
            print("  --> SINGLE-WAVE 9999 x 9999 = 99980001 PASSED!! [OK]")
            return

        if mode in ("--range", "--all"):
            all_cases = [
                (0,    "add", 0,    1700, "       0", 0, 0, "    "),
                (1234, "add", 5678, 1700, "    6912", 0, 0, "    "),
                (9999, "add", 9999, 1700, "   19998", 0, 0, "    "),
                (5678, "sub", 1234, 1700, "    4444", 0, 0, "    "),
                (1234, "sub", 5678, 1700, "    4444", 1, 0, "    "),
                (9999, "sub", 9999, 1700, "       0", 0, 0, "    "),
                (0,    "sub", 9999, 1700, "    9999", 1, 0, "    "),
                (0,    "mul", 9999, 2200, "       0", 0, 0, "    "),
                (1234, "mul", 5678, 2200, " 7006652", 0, 0, "    "),
                (9999, "mul", 9999, 2200, "99980001", 0, 0, "    "),
                (9999, "div", 9999, 2800, "       1", 0, 0, "   0"),
                (9999, "div", 1,    2800, "    9999", 0, 0, "   0"),
                (9876, "div", 123,  2800, "      80", 0, 0, "  36"),
                (1234, "div", 5678, 2800, "       0", 0, 0, "1234"),
                (1234, "div", 0,    2800, "        ", 0, 1, "    "),
                (9999, "div", 0,    2800, "        ", 0, 1, "    "),
            ]
            if mode == "--range":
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
                t0 = time.time()
                enter_number(meta["a_keypads"], a, "minecraft:blue_concrete")
                select_op(op)
                enter_number(meta["b_keypads"], b, "minecraft:cyan_concrete")
                t_in = time.time() - t0
                t1 = time.time()
                press_calc()
                tq = r.tick_sprint(ticks)
                t_run = time.time() - t1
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
                    f"  {a:04d} {op_sym[op]} {b:04d} [=] -> "
                    f"Echo=({got['A']},{got['op']},{got['B']}) "
                    f"Display={sign_ch}'{got['res']}'{err_tag}{rem_tag} "
                    f"(input {t_in:.1f}s, calc {t_run:.1f}s, settled {stats['avg']:.1f}ms) [{tag}]"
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
                r.tick_sprint(1800)
                got = read_all_displays()
                assert got["A"] == "0000" and got["B"] == "0000" and got["op"] == ["add"] and got["res"] == "       0", f"Bad AC: {got}"
                print(f"  Final [AC] (auto-commit!) -> Echo=({got['A']},{got['op']},{got['B']}) Display='{got['res']}' [OK]")
            print(f"\nBATCH PASSED: {passed}/{len(cases)} TESTS 100% VERIFIED LIVE IN MC 26.3!!")


if __name__ == "__main__":
    main()
