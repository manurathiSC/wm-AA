"""T17 results page: Rule 2 (`80-par`) against random timing, both nulls explained with examples.

Reads only stored evidence (no backtest is re-run):
  tests/T17/evidence/<run>/{w1,w2}/{percentiles,draws,curve_bands,sample_curves}.csv, draw_states.npz, checks.json
  tests/T16/evidence/rev1/{w1,w2}/decisions.csv  (the real switch state, gold signal and Rule 2's 1/0 series)
Writes tests/T17/evidence/<run>/report.html (one self-contained file, charts drawn in the browser).

Build gates (the page is not written if any fails):
  G1 every percentile in percentiles.csv is recomputed from draws.csv (AGENT N6.1) to 1e-9
  G2 Rule 2's 1/0 series from decisions.csv equals 'IN or gold SELL' and has the stored step-aside weeks
  G3 the first 12 Null B gold draws, run through Rule 2 with the real switch, give draws.csv's step_aside_weeks
  G4 the first 12 Null A draws have draws.csv's step_aside_weeks

CLI: python -I tests/T17/build_page.py --run v2
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

AA = Path(__file__).resolve().parents[2]
EVID = AA / "tests" / "T17" / "evidence"
T16 = AA / "tests" / "T16" / "evidence" / "rev1"
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
WINDOWS = ["w1", "w2"]
EPS = 1e-12
N_STRIP = 12      # draws shown in the worked example
N_SAMPLE = 5      # single draws drawn over the fan
STEP = 3          # keep every 3rd session in the curves (plus each series' lowest point)
BINS = 40


def r(x, n=5):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(f"{x:.{n}g}")


def pct_counts(null, x):
    below = int(np.sum(null < x - EPS))
    tie = int(np.sum(null <= x + EPS)) - below
    return below, tie, 100.0 * (2 * below + tie) / (2 * len(null))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="v2")
    a = ap.parse_args()
    run = EVID / a.run
    D = {"run": a.run, "pct": [], "step": [], "hold": {}, "curves": {}, "hist": {}, "strips": {}, "checks": {}, "win": {}}
    gates = {"G1": 0, "G2": 0, "G3": 0, "G4": 0}

    for w in WINDOWS:
        pc = pd.read_csv(run / w / "percentiles.csv")
        dr = pd.read_csv(run / w / "draws.csv")
        cb = pd.read_csv(run / w / "curve_bands.csv")
        sc = pd.read_csv(run / w / "sample_curves.csv")
        st = np.load(run / w / "draw_states.npz")
        ck = json.loads((run / w / "checks.json").read_text(encoding="utf-8"))
        dec = pd.read_csv(T16 / w / "decisions.csv")
        D["checks"][w] = {k: bool(v["pass"]) for k, v in ck["checks"].items()}
        D["checks"][w]["draws"] = ck["draws"]
        D["hold"][w] = {b: {"cagr": ck["hold_parent_cagr_max_dd"][b]["cagr"], "dd": ck["hold_parent_cagr_max_dd"][b]["max_dd"]} for b in BOOKS}
        D["win"][w] = {"start": str(cb["date"].min()), "end": str(cb["date"].max())}

        for _, row in pc.iterrows():
            b, nul, stat = row["book"], row["null"], row["stat"]
            if stat == "step_aside_weeks":
                D["step"].append({"w": w, "b": b, "real": int(row["rule2"]), "med": r(row["null_median"]),
                                  "min": int(row["null_min"]), "max": int(row["null_max"])})
                continue
            col = "cagr" if stat == "cagr" else "max_dd"
            null = dr[(dr["book"] == b) & (dr["null"] == nul)][col].values
            below, tie, p = pct_counts(null, row["rule2"])
            assert len(null) == row["draws"] and abs(p - row["percentile"]) < 1e-9, (w, b, nul, stat, p, row["percentile"])
            gates["G1"] += 1
            D["pct"].append({"w": w, "b": b, "n": nul, "s": stat, "r2": row["rule2"], "p5": row["null_p5"], "p25": row["null_p25"],
                             "p50": row["null_median"], "p75": row["null_p75"], "p95": row["null_p95"], "pct": row["percentile"],
                             "below": below, "tie": tie, "draws": int(row["draws"])})
            hp = json.loads((run / w / "checks.json").read_text(encoding="utf-8"))["hold_parent_cagr_max_dd"][b][col]
            lo, hi = float(null.min()), float(null.max())
            lo, hi = min(lo, row["rule2"], hp), max(hi, row["rule2"], hp)   # the parent's line always fits
            cnt, edges = np.histogram(null, bins=BINS, range=(lo, hi))
            D["hist"][f"{w}|{b}|{nul}|{stat}"] = {"lo": lo, "hi": hi, "c": cnt.tolist()}

        for b in BOOKS:
            d = dec[dec["book"] == b].sort_values("j")
            sw, g, e = d["state"].astype(int).values, d["g"].astype(int).values, d["e_80-par"].round().astype(int).values
            assert np.array_equal(e, np.where((sw == 1) | (g == 0), 1, 0)), (w, b)
            real_step = [s for s in D["step"] if s["w"] == w and s["b"] == b][0]["real"]
            assert int((1 - e).sum()) == real_step
            gates["G2"] += 1
            A, B = st[f"{b}|A"], st[f"{b}|B"]
            assert A.shape[1] == len(e) == B.shape[1]
            stepA = dr[(dr["book"] == b) & (dr["null"] == "A")].sort_values("draw_id")["step_aside_weeks"].values
            stepB = dr[(dr["book"] == b) & (dr["null"] == "B")].sort_values("draw_id")["step_aside_weeks"].values
            eB = []
            for k in range(N_STRIP):
                eb = np.where((sw == 1) | (B[k] == 0), 1, 0)
                assert int((1 - eb).sum()) == stepB[k], (w, b, k)
                assert int((1 - A[k]).sum()) == stepA[k], (w, b, k)
                eB.append("".join(map(str, eb)))
            gates["G3"] += 1
            gates["G4"] += 1
            D["strips"][f"{w}|{b}"] = {
                "dates": d["decision_date"].tolist(), "sw": "".join(map(str, sw)), "g": "".join(map(str, g)), "e": "".join(map(str, e)),
                "A": ["".join(map(str, A[k])) for k in range(N_STRIP)],
                "B": ["".join(map(str, B[k])) for k in range(N_STRIP)], "eB": eB,
                "stepA": stepA[:N_STRIP].tolist(), "stepB": stepB[:N_STRIP].tolist()}

            for nul in ("A", "B"):
                gr = cb[(cb["book"] == b) & (cb["null"] == nul) & (cb["kind"] == "growth")].reset_index(drop=True)
                dd = cb[(cb["book"] == b) & (cb["null"] == nul) & (cb["kind"] == "drawdown")].reset_index(drop=True)
                assert list(gr["date"]) == list(dd["date"])
                keep = set(range(0, len(gr), STEP)) | {len(gr) - 1}
                for col in ("rule2", "hold_parent", "p5", "p50"):
                    keep.add(int(dd[col].values.argmin()))
                keep = sorted(keep)
                cur = {"d": gr["date"].values[keep].tolist()}
                for kind, f in (("g", gr), ("dd", dd)):
                    cur[kind] = {c: [r(v) for v in f[c].values[keep]] for c in ("p5", "p25", "p50", "p75", "p95", "rule2", "hold_parent")}
                ss = sc[(sc["book"] == b) & (sc["null"] == nul)]
                cur["s"] = []
                for k in range(N_SAMPLE):
                    nv = ss[ss["draw_id"] == k]["nav"].values
                    assert len(nv) == len(gr)
                    cur["s"].append([r(100 * v) for v in nv[keep]])
                D["curves"][f"{w}|{b}|{nul}"] = cur

    assert gates["G1"] == 32 and gates["G2"] == 8, gates
    D["gates"] = gates
    tpl = (Path(__file__).parent / "page_template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*DATA*/null", json.dumps(D, separators=(",", ":")))
    out = run / "report.html"
    out.write_text(html, encoding="utf-8")
    print(f"gates {gates}; wrote {out} ({out.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
