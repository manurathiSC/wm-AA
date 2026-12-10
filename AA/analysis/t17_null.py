"""T17 (PLAN_v2.md): Rule 2 (`80-par`) against random timing. Curves and percentiles only; no verdict.

Null A: N4.10 on Rule 2's 1/0 series e (random step-aside spell starts and lengths, same count and total weeks).
Null B: N4.10-g on the MAUc1 gold series g with the real three-index switch (Rule 2 run on the drawn gold path).

Imports the rev1 engine (t16_rev1_engine) and the T14 samplers (t14_engine); edits neither.

CLI: python analysis/t17_null.py --run v2 --window both --draws 2000 --workers 4 [--books ...] [--quick]
Output: tests/T17/evidence/<run>/<window>/ ; refuses to overwrite an existing percentiles.csv.
"""
import sys
import json
import time
import argparse
import platform
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np                      # noqa: E402
import pandas as pd                     # noqa: E402
import t16_rev1_engine as E16           # noqa: E402
import t14_engine as E14                # noqa: E402

AA = Path(__file__).resolve().parents[1]
T16_EVID = AA / "tests" / "T16" / "evidence" / "rev1"
T16_LOGS = AA / "tests" / "T16" / "logs" / "rev1"
T14_DRAWS = AA / "tests" / "T14" / "evidence" / "headline"
T17_EVID = AA / "tests" / "T17" / "evidence"

RULE = "80-par"
EPS = 1e-12
SEED_A = (18, 6)
SEED_B = {"w1": (14, 11, 6), "w2": (18, 11, 6)}
COST = E16.PRIMARY                      # 20.8 bps round trip
BOOKS = list(E16.PARENTS)
WINDOWS = ["w1", "w2"]
N_SAMPLE = 20
BAND_Q = [5, 25, 50, 75, 95]


def run_e(bk, idx, e):
    """Any 1/0 series run as Rule 2 (PLAN 4.2). Returns (daily NAV, number of trades)."""
    e = np.asarray(e, float)
    gw = np.full(len(e), 0.8)
    tg = {"e": e, "gw": gw, "gold": (1 - e) * 0.8, "cash": (1 - e) * 0.2, "iw": np.zeros((len(e), 3))}
    due = E16.trades_due(idx, bk.T, e, gw)
    return E16.simulate(bk, idx, tg, COST, due), len(due)


def runs_of(x):
    """Spells as (state, length) for a 0/1 array."""
    return E14.spells(np.asarray(x).astype(int))


def draw_ok(draw, real, bounds):
    """K3 for one draw: same length, first state, spell count per state, total weeks per state, every spell length inside the bounds."""
    draw = np.asarray(draw).astype(int)
    real = np.asarray(real).astype(int)
    if len(draw) != len(real) or draw[0] != real[0]:
        return False
    rd, rr = runs_of(draw), runs_of(real)
    for st in (1, 0):
        ld = [c for v, c in rd if v == st]
        lr = [c for v, c in rr if v == st]
        if len(ld) != len(lr) or sum(ld) != sum(lr):
            return False
        if not all(bounds[st][0] <= c <= bounds[st][1] for c in ld):
            return False
    return True


def pct_stats(null, x):
    """PLAN 4.5 / AGENT N6.1."""
    null = np.asarray(null, float)
    D = len(null)
    pct = 100.0 * (np.sum(null < x - EPS) + np.sum(null <= x + EPS)) / (2 * D)
    p = (1 + np.sum(null >= x - EPS)) / (D + 1)
    return float(pct), float(p)


def bands(navs):
    """Per-session percentiles across draws: growth of 100 and fall from the previous high."""
    peak = np.maximum.accumulate(navs, axis=1)
    dd = navs / peak - 1
    return {"growth": np.percentile(100 * navs, BAND_Q, axis=0), "drawdown": np.percentile(dd, BAND_Q, axis=0)}


def run_one(win, p, n):
    """One (window, book). Runs in its own process (max_tasks_per_child=1), so E16.USED holds only this job's files."""
    t0 = time.time()
    bk = E16.Book(p, win)
    dec = bk.decisions()
    idx = dec["decision_idx"].values
    s, g, Bm = E16.arrays_of(dec)
    e_real = E16.rule_targets(RULE, s, g, Bm)["e"].astype(int)
    T = bk.T
    dates = [str(d.date()) for d in bk.cal]

    nav_real, _ = run_e(bk, idx, e_real)
    hold, _ = run_e(bk, idx, np.ones(len(idx), dtype=int))
    st_real = E16.stats(nav_real)
    st_hold = E16.stats(hold)

    # ---- K1: the run_e path reproduces T16 rev1's stored Rule 2 NAV and hold-the-parent NAV (cost 20.8) ----
    stored = pd.read_csv(T16_EVID / win / "daily_nav.csv")
    stored = stored[(stored["book"] == p) & np.isclose(stored["cost_bps"], COST)]
    k1 = {}
    for run_name, arr in (("80-par", nav_real), ("hold_parent", hold)):
        sub = stored[stored["run"] == run_name]
        same_dates = len(sub) == T and list(sub["date"]) == dates
        rel = float(np.max(np.abs(arr - sub["nav"].values) / np.abs(sub["nav"].values))) if len(sub) == T else float("nan")
        k1[run_name] = {"rows": int(len(sub)), "dates_equal": bool(same_dates), "max_rel_diff": rel, "pass": bool(same_dates and rel < 1e-12)}
    k1_pass = all(v["pass"] for v in k1.values())

    # ---- K2: Null B's path with the real gold series reproduces e_real and its NAV ----
    e_from_g = E16.rule_targets(RULE, s, g, Bm)["e"].astype(int)
    nav_k2, _ = run_e(bk, idx, e_from_g)
    k2_pass = bool(np.array_equal(e_from_g, e_real) and np.array_equal(nav_k2, nav_real))

    # ---- K5: real counts vs T16 rev1's spell-count log ----
    ent = json.loads((T16_LOGS / "step_1_spell_counts.json").read_text(encoding="utf-8"))[win]
    logj = ent["full"][p] if win == "w1" else ent[p]["full"]   # W1: [full][book]; W2: [book][full]
    r_e = runs_of(e_real)
    out_lengths = sorted(c for v, c in r_e if v == 0)
    exp = {"decisions": logj["weeks"], "e1": logj["weeks_80par_holds_parent"], "e0": logj["weeks_OUT_BUY"],
           "spells": logj["OUT_BUY_spells"], "lengths": sorted(logj["OUT_BUY_lengths"])}
    got = {"decisions": len(e_real), "e1": int(e_real.sum()), "e0": int((1 - e_real).sum()),
           "spells": sum(1 for v, _ in r_e if v == 0), "lengths": out_lengths}
    k5_pass = all(exp[k] == got[k] for k in exp)
    k5 = {"expected_from_log": {k: exp[k] for k in exp}, "real": got, "first_e": int(e_real[0]), "pass": bool(k5_pass)}

    # ---- Null A ----
    bounds_A = E14.series_bounds(e_real)
    navA = np.empty((n, T))
    statA, tradesA, stepA, statesA, k3_A = [], [], [], np.empty((n, len(e_real)), np.uint8), 0
    for d in range(n):
        eA = E14.free_length_draw(e_real, d, bounds_A, seed=SEED_A)
        nav, nd = run_e(bk, idx, eA)
        navA[d] = nav
        st = E16.stats(nav)
        statA.append((st["cagr"], st["max_dd"], st["end_nav"]))
        stepA.append(int((1 - eA).sum()))
        tradesA.append(nd)
        statesA[d] = eA
        k3_A += draw_ok(eA, e_real, bounds_A)

    # ---- Null B ----
    bounds_B = E14.series_bounds(g)
    navB = np.empty((n, T))
    statB, tradesB, stepB, statesB, k3_B, k4_fail = [], [], [], np.empty((n, len(g)), np.uint8), 0, 0
    npz_ref = None
    if win == "w1":
        npz_ref = np.load(T14_DRAWS / "w1" / "draw_states.npz")[f"{p}|full|gold|N4.10-g"]
    for d in range(n):
        gB = E14.free_length_draw(g, d, bounds_B, seed=SEED_B[win])
        k3_B += draw_ok(gB, g, bounds_B)
        if npz_ref is not None and not np.array_equal(gB.astype(np.uint8), npz_ref[d]):
            k4_fail += 1
        eB = E16.rule_targets(RULE, s, gB, Bm)["e"].astype(int)
        nav, nd = run_e(bk, idx, eB)
        navB[d] = nav
        st = E16.stats(nav)
        statB.append((st["cagr"], st["max_dd"], st["end_nav"]))
        stepB.append(int((1 - eB).sum()))
        tradesB.append(nd)
        statesB[d] = gB

    k3_pass = (k3_A == n) and (k3_B == n)
    k4 = {"applies": win == "w1", "draws_compared": n if win == "w1" else 0, "mismatched_draws": k4_fail if win == "w1" else 0}
    k4["pass"] = bool(k4_fail == 0) if win == "w1" else True
    k3 = {"null_A_ok": int(k3_A), "null_B_ok": int(k3_B), "draws": n, "pass": bool(k3_pass)}

    # ---- percentiles ----
    rows, draws_rows = [], []
    arr_stat = {"A": np.array(statA), "B": np.array(statB)}
    for nul, stepv, tr in (("A", stepA, tradesA), ("B", stepB, tradesB)):
        arr = arr_stat[nul]
        for k, d in enumerate(range(n)):
            draws_rows.append({"window": win, "book": p, "null": nul, "draw_id": d, "cagr": arr[k, 0], "max_dd": arr[k, 1],
                               "end_nav": arr[k, 2], "step_aside_weeks": stepv[k], "trades": tr[k]})
        for stat, x, col in (("cagr", st_real["cagr"], 0), ("max_dd", st_real["max_dd"], 1)):
            null = arr[:, col]
            pc, pv = pct_stats(null, x)
            q = np.percentile(null, BAND_Q)
            rows.append({"window": win, "book": p, "null": nul, "stat": stat, "rule2": float(x),
                         "null_p5": q[0], "null_p25": q[1], "null_median": q[2], "null_p75": q[3], "null_p95": q[4],
                         "percentile": pc, "p_value": pv, "draws": n, "null_min": np.nan, "null_max": np.nan})
    # step-aside weeks: real vs the null B draws (min / median / max)
    sb = np.array(stepB)
    rows.append({"window": win, "book": p, "null": "B", "stat": "step_aside_weeks", "rule2": float(int((1 - e_real).sum())),
                 "null_p5": np.nan, "null_p25": np.nan, "null_median": float(np.median(sb)), "null_p75": np.nan, "null_p95": np.nan,
                 "percentile": np.nan, "p_value": np.nan, "draws": n, "null_min": float(sb.min()), "null_max": float(sb.max())})

    # ---- curves ----
    band_frames, sample_frames = [], []
    for nul, M in (("A", navA), ("B", navB)):
        bd = bands(M)
        for kind, rule2_v, hold_v in (("growth", 100 * nav_real, 100 * hold), ("drawdown", nav_real / np.maximum.accumulate(nav_real) - 1,
                                                                             hold / np.maximum.accumulate(hold) - 1)):
            bf = pd.DataFrame(bd[kind].T, columns=[f"p{q}" for q in BAND_Q])
            bf.insert(0, "date", dates)
            bf.insert(0, "kind", kind)
            bf.insert(0, "null", nul)
            bf.insert(0, "book", p)
            bf.insert(0, "window", win)
            bf["rule2"] = rule2_v
            bf["hold_parent"] = hold_v
            band_frames.append(bf)
        for d in range(min(N_SAMPLE, n)):
            sample_frames.append(pd.DataFrame({"window": win, "book": p, "null": nul, "draw_id": d, "date": dates, "nav": M[d]}))

    state_arrays = {f"{p}|A": statesA, f"{p}|B": statesB}
    return {
        "window": win, "book": p, "T": T, "used": dict(E16.USED), "seconds": time.time() - t0,
        "k1": {"pass": k1_pass, "detail": k1}, "k2": {"pass": k2_pass}, "k3": k3, "k4": k4, "k5": k5,
        "rule2": {"cagr": st_real["cagr"], "max_dd": st_real["max_dd"]}, "hold_parent": {"cagr": st_hold["cagr"], "max_dd": st_hold["max_dd"]},
        "step_aside_real": int((1 - e_real).sum()), "first_e": int(e_real[0]), "decisions": int(len(e_real)),
        "rows": rows, "draws": draws_rows, "bands": pd.concat(band_frames, ignore_index=True),
        "samples": pd.concat(sample_frames, ignore_index=True), "states": state_arrays,
        "dates": dates,
    }


# K6 expected: the window's inputs from the rev1 run
def expected_inputs(win):
    df = pd.read_csv(T16_EVID / win / "inputs.csv")
    return {(r["file"], r["sha256"]) for _, r in df.iterrows()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--window", choices=["w1", "w2", "both"], default="both")
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--books", nargs="+", default=None)
    ap.add_argument("--quick", action="store_true", help="smoke test: the first book and 20 draws")
    a = ap.parse_args()

    wins = WINDOWS if a.window == "both" else [a.window]
    books = a.books or BOOKS
    n = a.draws
    if a.quick:
        books, n = BOOKS[:1], 20
    if a.books is None and not a.quick:
        books = BOOKS
    for p in books:
        if p not in BOOKS:
            raise SystemExit(f"unknown book {p}")

    outroot = T17_EVID / a.run
    for win in wins:
        if (outroot / win / "percentiles.csv").exists():
            raise SystemExit(f"refusing to overwrite {outroot / win / 'percentiles.csv'}; pick a new --run name")

    t_start = time.time()
    jobs = [(w, p) for w in wins for p in books]
    results = {}
    with ProcessPoolExecutor(max_workers=max(1, a.workers), max_tasks_per_child=1) as ex:
        futs = {ex.submit(run_one, w, p, n): (w, p) for (w, p) in jobs}
        for f in futs:
            r = f.result()
            results[(r["window"], r["book"])] = r
            print(f"[{r['window']} {r['book']}] decisions {r['decisions']}, draws {n}, {r['seconds']:.1f}s  "
                  f"K1 {r['k1']['pass']} K2 {r['k2']['pass']} K3 {r['k3']['pass']} K4 {r['k4']['pass']} K5 {r['k5']['pass']}", flush=True)

    all_ok = True
    for win in wins:
        recs = [results[(win, p)] for p in books]
        used = {}
        for r in recs:
            for rel, info in r["used"].items():
                used[rel] = info["sha256"]
        got_inputs = {(rel, sha) for rel, sha in used.items()}
        exp_inputs = expected_inputs(win)
        # file names in inputs.csv are relative to AA with forward slashes, as in USED
        k6_missing = sorted(exp_inputs - got_inputs)
        k6_extra = sorted(got_inputs - exp_inputs)
        # full run: identical sets. quick run (one book): the files opened must be a subset of T16 rev1's inputs (same sha), the rest belong to the other books
        k6_pass = (not k6_extra) if a.quick else (not k6_missing and not k6_extra)
        k6 = {"pass": k6_pass, "mode": "subset (quick)" if a.quick else "identical", "missing_from_run": k6_missing,
              "not_in_inputs_csv": k6_extra, "files_opened": len(got_inputs), "inputs_csv_rows": len(exp_inputs)}

        k1 = all(r["k1"]["pass"] for r in recs)
        k2 = all(r["k2"]["pass"] for r in recs)
        k3 = all(r["k3"]["pass"] for r in recs)
        k4 = all(r["k4"]["pass"] for r in recs)
        k5 = all(r["k5"]["pass"] for r in recs)
        checks = {"K1": {"pass": k1, "per_book": {r["book"]: r["k1"]["detail"] for r in recs}},
                  "K2": {"pass": k2, "per_book": {r["book"]: r["k2"]["pass"] for r in recs}},
                  "K3": {"pass": k3, "per_book": {r["book"]: r["k3"] for r in recs}},
                  "K4": {"pass": k4, "per_book": {r["book"]: r["k4"] for r in recs}},
                  "K5": {"pass": k5, "per_book": {r["book"]: r["k5"] for r in recs}},
                  "K6": k6}
        ok = all(c["pass"] for c in checks.values())
        all_ok &= ok
        outdir = outroot / win
        outdir.mkdir(parents=True, exist_ok=True)
        meta = {"run": a.run, "window": win, "draws": n, "books": books, "quick": a.quick, "rule": RULE, "cost_bps": COST,
                "seeds": {"null_A": list(SEED_A), "null_B": list(SEED_B[win])},
                "rule2_cagr_max_dd": {r["book"]: r["rule2"] for r in recs},
                "hold_parent_cagr_max_dd": {r["book"]: r["hold_parent"] for r in recs},
                "seconds_per_book": {r["book"]: round(r["seconds"], 1) for r in recs},
                "elapsed_s_total": round(time.time() - t_start, 1),
                "versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
                "command": " ".join(sys.argv), "pass": ok}
        (outdir / "checks.json").write_text(json.dumps({**meta, "checks": checks}, indent=1, default=str), encoding="utf-8")
        if not ok:
            failed = [k for k, c in checks.items() if not c["pass"]]
            print(f"{win}: CHECKS FAILED {failed}; percentiles.csv NOT written. See {outdir / 'checks.json'}")
            continue

        pct = pd.concat([pd.DataFrame(r["rows"]) for r in recs], ignore_index=True)
        pct.to_csv(outdir / "percentiles.csv", index=False)
        pd.DataFrame([row for r in recs for row in r["draws"]]).to_csv(outdir / "draws.csv", index=False)
        pd.concat([r["bands"] for r in recs], ignore_index=True).to_csv(outdir / "curve_bands.csv", index=False)
        pd.concat([r["samples"] for r in recs], ignore_index=True).to_csv(outdir / "sample_curves.csv", index=False)
        np.savez_compressed(outdir / "draw_states.npz", **{k: v for r in recs for k, v in r["states"].items()})
        print(f"{win}: all checks pass; wrote {outdir}")
    if not all_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
