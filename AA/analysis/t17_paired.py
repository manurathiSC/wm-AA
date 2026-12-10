"""T17 paired check (first plan PLAN.md §3.4, dropped from PLAN_v2; run on Manu's question 2026-12-10).

On every Null B draw (random MAUc1 gold series, real three-index switch; same sampler and seeds as t17_null.py, so the draws
are identical) run Rule 1 (`80-orig`) and Rule 2 (`80-par`) and take Rule 2 minus Rule 1 (CAGR and worst fall).
If Rule 2 still beats Rule 1 by about the real gap under random gold, the gain is structural (the parent beats a
mostly-cash sleeve in OUT-SELL weeks whatever gold does), not gold-timing skill.

Checks: P1 real Rule 1 and Rule 2 reproduce T16 rev1's stored 20.8 bps NAVs (1e-12); P2 every draw's Rule 2 CAGR and
worst fall equal T17 v2 draws.csv (null B) to 1e-12, so the draws are the same; P3 Rule 1's real CAGR / worst fall
percentile against these draws is reported beside T08 C3 for orientation only (different window end).

CLI: python -I analysis/t17_paired.py --run v2_paired --draws 2000 --workers 4
Output: tests/T17/evidence/<run>/{paired.csv, paired_draws.csv, checks.json}; refuses to overwrite.
"""
import sys
import json
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np                      # noqa: E402
import pandas as pd                     # noqa: E402
import t16_rev1_engine as E16           # noqa: E402
import t14_engine as E14                # noqa: E402
import t17_null as N                    # noqa: E402

AA = Path(__file__).resolve().parents[1]
OUT = AA / "tests" / "T17" / "evidence"


def nav_of(rule, bk, idx, s, g, Bm):
    tg = E16.rule_targets(rule, s, g, Bm)
    due = E16.due_list(rule, idx, bk.T, tg, s, g, Bm)
    return E16.simulate(bk, idx, tg, N.COST, due, reg=None)


def run_one(win, p, n):
    bk = E16.Book(p, win)
    dec = bk.decisions()
    idx = dec["decision_idx"].values
    s, g, Bm = E16.arrays_of(dec)
    real = {r: nav_of(r, bk, idx, s, g, Bm) for r in ("80-orig", "80-par")}
    st = {r: E16.stats(v) for r, v in real.items()}

    stored = pd.read_csv(N.T16_EVID / win / "daily_nav.csv")
    stored = stored[(stored["book"] == p) & np.isclose(stored["cost_bps"], N.COST)]
    p1 = {}
    for r, v in real.items():
        sv = stored[stored["run"] == r]["nav"].values
        rel = float(np.max(np.abs(v / sv - 1))) if len(sv) == len(v) else float("nan")
        p1[r] = {"max_rel_diff": rel, "pass": bool(rel < 1e-12)}

    t17 = pd.read_csv(OUT / "v2" / win / "draws.csv")
    t17 = t17[(t17["book"] == p) & (t17["null"] == "B")].sort_values("draw_id")
    bounds = E14.series_bounds(g)
    rows, p2_worst = [], 0.0
    for d in range(n):
        gB = E14.free_length_draw(g, d, bounds, seed=N.SEED_B[win])
        s1 = E16.stats(nav_of("80-orig", bk, idx, s, gB, Bm))
        s2 = E16.stats(nav_of("80-par", bk, idx, s, gB, Bm))
        ref = t17.iloc[d]
        p2_worst = max(p2_worst, abs(s2["cagr"] - ref["cagr"]), abs(s2["max_dd"] - ref["max_dd"]))
        rows.append({"window": win, "book": p, "draw_id": d, "r1_cagr": s1["cagr"], "r1_dd": s1["max_dd"],
                     "r2_cagr": s2["cagr"], "r2_dd": s2["max_dd"]})
    return {"win": win, "book": p, "real": st, "p1": p1, "p2_worst": p2_worst, "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="v2_paired")
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out = OUT / a.run
    if (out / "paired.csv").exists():
        raise SystemExit(f"refusing to overwrite {out / 'paired.csv'}")
    jobs = [(w, p) for w in N.WINDOWS for p in N.BOOKS]
    with ProcessPoolExecutor(max_workers=a.workers, max_tasks_per_child=1) as ex:
        res = [f.result() for f in [ex.submit(run_one, w, p, a.draws) for w, p in jobs]]

    summ, draws, checks = [], [], {}
    for r in res:
        df = pd.DataFrame(r["rows"])
        draws.append(df)
        rs = r["real"]
        for stat, k in (("cagr", "cagr"), ("max_dd", "dd")):
            gap_real = rs["80-par"][stat] - rs["80-orig"][stat]
            gaps = (df[f"r2_{k}"] - df[f"r1_{k}"]).values
            pc, pv = N.pct_stats(gaps, gap_real)
            r1pc, _ = N.pct_stats(df[f"r1_{k}"].values, rs["80-orig"][stat])
            summ.append({"window": r["win"], "book": r["book"], "stat": stat,
                         "rule1_real": rs["80-orig"][stat], "rule2_real": rs["80-par"][stat], "gap_real": gap_real,
                         "gap_draws_median": float(np.median(gaps)), "gap_draws_p5": float(np.percentile(gaps, 5)),
                         "gap_draws_p95": float(np.percentile(gaps, 95)), "share_draws_rule2_ahead": float(np.mean(gaps > N.EPS)),
                         "gap_real_percentile": pc, "gap_real_p_value": pv, "rule1_percentile_vs_random_gold": r1pc,
                         "draws": len(gaps)})
        checks[f"{r['win']}|{r['book']}"] = {"P1": r["p1"], "P2_max_abs_diff_vs_t17_draws": float(r["p2_worst"]),
                                              "pass": bool(all(v["pass"] for v in r["p1"].values()) and r["p2_worst"] < 1e-12)}
    ok = all(c["pass"] for c in checks.values())
    out.mkdir(parents=True, exist_ok=True)
    (out / "checks.json").write_text(json.dumps({"pass": ok, "draws": a.draws, "seeds_null_B": N.SEED_B, "cost_bps": N.COST,
                                                 "command": " ".join(sys.argv), "checks": checks}, indent=1), encoding="utf-8")
    if not ok:
        raise SystemExit("CHECKS FAILED; see checks.json")
    pd.DataFrame(summ).to_csv(out / "paired.csv", index=False)
    pd.concat(draws).to_csv(out / "paired_draws.csv", index=False)
    print(pd.DataFrame(summ).to_string())


if __name__ == "__main__":
    main()
