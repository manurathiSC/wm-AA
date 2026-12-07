# -*- coding: utf-8 -*-
"""SD-T02 and SD-T03 nulls and real statistics for every series. Saves tests/SD-T02/evidence/main_results.pkl.

usage: python run_main.py [--draws 5000] [--only N100]
"""
import argparse
import pickle
import sys
import time
sys.modules["numexpr"] = None
import numpy as np

import sd_data as D
import sd_core as K

ap = argparse.ArgumentParser()
ap.add_argument("--draws", type=int, default=5000)
ap.add_argument("--only", default=None)
ap.add_argument("--w", type=int, nargs="*", default=None)
a = ap.parse_args()

idx, _ = D.load_indices()
st = D.stock_lists()
stk = D.load_stocks(st["stock"].tolist())
groups = {n: "index" for n in idx}
groups.update({r.stock: ("stockA" if r.group.startswith("A") else "stockB") for r in st.itertuples()})
series = {**idx, **stk}
names = list(series)
PNAMES = ["P8", "P4", "QD1", "QD2", "QD3"]

results = {}
t_all = time.time()
for si, name in enumerate(names):
    if a.only and name != a.only:
        continue
    s = series[name]
    fw = {h: s.forward(h) for h in (4, 8, 13)}
    ws = [13] + ([6, 26] if groups[name] == "index" else [])
    if a.w:
        ws = a.w
    for w in ws:
        p = K.Panel(s, w, fw=fw)
        for pi, pname in enumerate(PNAMES):
            if w != 13 and pname not in ("P8", "P4"):
                continue
            t = time.time()
            seed = 100000 + 1000 * si + 100 * pi + w
            r = K.run_nulls(p, pname, a.draws, seed, with_shift=True)
            real, nulls, shifts = r["real"], r["nulls"], r["shifts"]
            nm = r["names"]
            out = {"names": nm, "real": real, "keep": r["keep"], "spells": r["spells"], "n": r["n"],
                   "n_spells_total": r["n_spells_total"], "kind": r["kind"], "draws": a.draws}
            out["p_perm"] = np.array([K.pval(real[j], nulls[:, j], K.direction(nm[j])) for j in range(len(nm))])
            out["null_median"] = np.nanmedian(nulls, axis=0)
            out["null_sd"] = np.nanstd(nulls, axis=0)
            better, kk = [], len(shifts)
            for j in range(len(nm)):
                sh = shifts[:, j]
                sh = sh[np.isfinite(sh)]
                dr = K.direction(nm[j])
                better.append(int((real[j] > sh).sum()) if dr > 0 else int((real[j] < sh).sum()))
            out["shift_better"] = np.array(better)
            out["shift_K"] = kk
            # real cell sums on the full window and on W1 / W2 (for stability and the sign checks)
            full = K.real_cells(p, pname)
            w1 = K.real_cells(p, pname, sl=p.is_w1)
            w2 = K.real_cells(p, pname, sl=~p.is_w1)
            out["cells"] = {"full": full, "W1": w1, "W2": w2}
            path, st0, nc = p.paths()[pname]
            kind = r["kind"]
            keep = r["keep"]
            out["real_W1"] = K.stats_vec(w1[0], w1[1], keep, kind)
            out["real_W2"] = K.stats_vec(w2[0], w2[1], keep, kind)
            results[(name, w, pname)] = out
            print(f"{name:14s} w={w:2d} {pname:3s} {time.time() - t:5.1f}s  spells {r['n_spells_total']:3d}", flush=True)
meta = {"draws": a.draws, "series": names, "groups": groups, "seconds": time.time() - t_all}
dst = D.ROOT / "tests" / "SD-T02" / "evidence" / ("main_results.pkl" if not a.only else f"main_results_{a.only}.pkl")
with open(dst, "wb") as f:
    pickle.dump({"results": results, "meta": meta}, f)
print("saved", dst, "in", round(time.time() - t_all), "s")
