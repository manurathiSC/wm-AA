# -*- coding: utf-8 -*-
"""SD-T04 verdicts (PLAN section 8): Holm over 9 (indices) / 24 (each stock group), edge in both windows, >= 8 round trips per window."""
import sys
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd

import sd_core as K
import sd_data as D

OUT = D.ROOT / "tests" / "SD-T04" / "evidence"
r = pd.read_csv(OUT / "sd_t04_rules.csv")
b = pd.read_csv(OUT / "sd_t04_benchmarks.csv")
pri = r[r.w == 13].copy()
pri["p_holm"] = np.nan
for g in ("index", "stockA", "stockB"):
    m = pri.group == g
    pri.loc[m, "p_holm"] = K.holm(pri.loc[m, "p49_20.8bps"].values)
pri["reportable"] = (pri["trips_W1"] >= 8) & (pri["trips_W2"] >= 8)
pri["edge_both"] = (pri["edge_W1"] > 0) & (pri["edge_W2"] > 0)
pri["pass"] = (pri["p_holm"] <= 0.05) & pri["edge_both"] & pri["reportable"]
pri["MDE_total_return_2.5sd"] = 2.5 * pri["null49_sd_W"]
pri.to_csv(OUT / "sd_t04_primary.csv", index=False)

# robustness: Holm over the sweep of 3 rules x 3 w for each index (replaces best-of-sweep with shared randomness, see METHODS)
sw = r[r.group == "index"].copy()
sw["p_holm_sweep"] = np.nan
for n in sw.series.unique():
    m = sw.series == n
    sw.loc[m, "p_holm_sweep"] = K.holm(sw.loc[m, "p49_20.8bps"].values)
sw.to_csv(OUT / "sd_t04_sweep.csv", index=False)

v = []
for rule in "ABC":
    s = pri[(pri.group == "index") & (pri.rule == rule)]
    v.append({"rule": rule, "indices_pass": int(s["pass"].sum()), "of": len(s), "verdict": "PASS" if s["pass"].sum() >= 2 else "FAIL"})
v = pd.DataFrame(v)
v.to_csv(OUT / "sd_t04_verdicts.csv", index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 50)
c = ["series", "rule", "real_W", "null49_median_W", "pct49_W", "p49_20.8bps", "p_holm", "p410_20.8bps", "shift_better", "shift_K", "edge_W1", "edge_W2", "trips_W", "trips_W1", "trips_W2", "time_in_W", "reportable", "pass", "MDE_total_return_2.5sd"]
print(pri[pri.group == "index"][c].round(4).to_string(index=False))
print(v.to_string(index=False))
print("--- cost variants and R4 (indices) ---")
print(pri[pri.group == "index"][["series", "rule", "p49_0bps", "p49_20.8bps", "p49_50bps", "R4_real", "R4_p49", "R4_edge"]].round(4).to_string(index=False))
print("--- stocks: passes ---")
print(pri[pri.group != "index"].groupby(["group", "rule"]).agg(n=("pass", "size"), passes=("pass", "sum"), reportable=("reportable", "sum"), edge_both=("edge_both", "sum"), min_p=("p49_20.8bps", "min")).to_string())
print("--- benchmarks, indices, whole window ---")
x = b[(b.group == "index") & (b.window == "W")]
print(x[["series", "what", "total", "cagr", "maxdd", "sharpe", "time_in", "round_trips"]].round(3).to_string(index=False))
