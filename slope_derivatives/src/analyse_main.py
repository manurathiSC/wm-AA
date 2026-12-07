# -*- coding: utf-8 -*-
"""Reads main_results.pkl, applies the pre-registered criteria of PLAN sections 6 and 7. Writes SD-T02 / SD-T03 CSVs and verdicts."""
import json
import pickle
import sys
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd
from scipy.stats import rankdata

import sd_data as D
import sd_core as K

T2 = D.ROOT / "tests" / "SD-T02" / "evidence"
T3 = D.ROOT / "tests" / "SD-T03" / "evidence"
R = pickle.load(open(T2 / "main_results.pkl", "rb"))
res, meta = R["results"], R["meta"]
grp = meta["groups"]
IDX = [n for n in meta["series"] if grp[n] == "index"]
SA = [n for n in meta["series"] if grp[n] == "stockA"]
SB = [n for n in meta["series"] if grp[n] == "stockB"]
HOPED = {"H1": -1, "H2": +1, "H3": -1}


def val(name, w, part, stat, key="real"):
    r = res[(name, w, part)]
    return r[key][r["names"].index(stat)]


# ====================================== SD-T02: contrasts H1-H3 =======================================================
rows = []
for name in IDX + SA + SB:
    for H, outs in (("H1", ("wf8", "wf13")), ("H2", ("ret8", "ret13")), ("H3", ("wf8", "wf13"))):
        for o in outs:
            h = int(o.replace("ret", "").replace("wf", ""))
            st_ = f"{H}str_{o}"
            rw_ = f"{H}raw_{o}"
            r = res[(name, 13, "P8")]
            j = r["names"].index(st_)
            rows.append({"series": name, "group": grp[name], "H": H, "h": h, "stat": st_,
                         "real_strat": r["real"][j], "real_raw": val(name, 13, "P8", rw_), "null_median": r["null_median"][j], "null_sd": r["null_sd"][j],
                         "p_perm": r["p_perm"][j], "p_perm_raw": val(name, 13, "P8", rw_, "p_perm"),
                         "shift_better": int(r["shift_better"][j]), "shift_K": r["shift_K"],
                         "W1": r["real_W1"][j], "W2": r["real_W2"][j],
                         "sign_ok_both": bool(np.sign(r["real_W1"][j]) == HOPED[H] and np.sign(r["real_W2"][j]) == HOPED[H]),
                         "MDE_2.5sd": 2.5 * r["null_sd"][j]})
t2 = pd.DataFrame(rows)
t2["p_holm"] = np.nan
for g in ("index", "stockA", "stockB"):
    m = t2["group"] == g
    t2.loc[m, "p_holm"] = K.holm(t2.loc[m, "p_perm"].values)
t2["pass"] = (t2["p_holm"] <= 0.05) & t2["sign_ok_both"]
# secondary null disagreement (deciding = spell permutation): shift says real beats >= 95% of shifts?
t2["shift_agrees"] = (t2["shift_better"] / t2["shift_K"]) >= 0.95
t2.to_csv(T2 / "sd_t02_contrasts.csv", index=False)

verd2 = []
for H in ("H1", "H2", "H3"):
    for h in (8, 13):
        sub = t2[(t2.group == "index") & (t2.H == H) & (t2.h == h)]
        verd2.append({"H": H, "h": h, "indices_pass": int(sub["pass"].sum()), "of": len(sub), "passes_at_h": bool(sub["pass"].sum() >= 2)})
v2 = pd.DataFrame(verd2)
sup = {}
for H in ("H1", "H2", "H3"):
    s_ = v2[v2.H == H]
    sup[H] = "SUPPORTED" if s_["passes_at_h"].all() else ("horizon-specific, not supported" if s_["passes_at_h"].any() else "NOT supported")
v2["overall"] = v2["H"].map(sup)
v2.to_csv(T2 / "sd_t02_verdicts.csv", index=False)
stock_rows = []
for g, lst in (("stockA", SA), ("stockB", SB)):
    for H in ("H1", "H2", "H3"):
        for h in (8, 13):
            sub = t2[(t2.group == g) & (t2.H == H) & (t2.h == h)]
            stock_rows.append({"group": g, "H": H, "h": h, "stocks_pass": int(sub["pass"].sum()), "sign_ok_both": int(sub["sign_ok_both"].sum()),
                               "n": len(sub), "supported_on_stocks": bool(sub["pass"].sum() >= 3 and sub["sign_ok_both"].sum() >= 6)})
pd.DataFrame(stock_rows).to_csv(T2 / "sd_t02_stock_verdicts.csv", index=False)

# ====================================== SD-T03: do the levels differ ===================================================
def cell_means(cells, which, k):
    cnt, sm = cells[which]
    c, s = cnt.sum(1)[:, k], sm.sum(1)[:, k]
    return np.where(c > 0, s / np.where(c > 0, c, 1), np.nan), c


def rho(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3:
        return np.nan
    ra, rb = rankdata(a[ok]), rankdata(b[ok])
    if ra.std() == 0 or rb.std() == 0:
        return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


OUTS = ["ret8", "ret13", "wf8", "wf13"]
rows = []
stab = {}
for name in IDX + SA + SB:
    for part in ("P4", "P8", "QD1", "QD2", "QD3"):
        r = res[(name, 13, part)]
        keep = r["keep"]
        for k, o in enumerate(OUTS):
            m1, c1 = cell_means(r["cells"], "W1", k)
            m2, c2 = cell_means(r["cells"], "W2", k)
            use = keep & (c1 >= 5) & (c2 >= 5)
            stab[(name, part, o)] = rho(np.where(use, m1, np.nan), np.where(use, m2, np.nan))
            mf, cf = cell_means(r["cells"], "full", k)
            rows.append({"series": name, "group": grp[name], "partition": part, "outcome": o, "h": int(o[-2:] if o[-2:].isdigit() else o[-1]),
                         "cells_tested": int(keep.sum()), "SB_raw": val(name, 13, part, "SBraw_" + o), "SB_null_median": r["null_median"][r["names"].index("SBraw_" + o)],
                         "SB_null_sd": r["null_sd"][r["names"].index("SBraw_" + o)],
                         "p_raw": val(name, 13, part, "SBraw_" + o, "p_perm"), "p_strat": val(name, 13, part, "SBstr_" + o, "p_perm"),
                         "shift_better": int(val(name, 13, part, "SBraw_" + o, "shift_better")), "shift_K": r["shift_K"],
                         "spread": val(name, 13, part, "SPR_" + o), "p_spread": val(name, 13, part, "SPR_" + o, "p_perm"),
                         "mono_abs": val(name, 13, part, "MONO_" + o) if part.startswith("QD") else np.nan,
                         "p_mono": val(name, 13, part, "MONO_" + o, "p_perm") if part.startswith("QD") else np.nan,
                         "stability_W1_W2": stab[(name, part, o)], "MDE_SB_2.5sd": 2.5 * r["null_sd"][r["names"].index("SBraw_" + o)]})
t3 = pd.DataFrame(rows)
t3["family"] = np.where(t3["partition"].isin(["P4", "P8"]), "primary", "secondary")
t3["p_holm"] = np.nan
for g in ("index", "stockA", "stockB"):
    for fam in ("primary", "secondary"):
        m = (t3["group"] == g) & (t3["family"] == fam)
        t3.loc[m, "p_holm"] = K.holm(t3.loc[m, "p_raw"].values)
t3["differs"] = t3["p_holm"] <= 0.05
t3.to_csv(T3 / "sd_t03_levels_differ.csv", index=False)

# cross-index stability: mean pairwise Spearman of full-window cell means across the three indices
cross = []
for part in ("P4", "P8", "QD1", "QD2", "QD3"):
    for k, o in enumerate(OUTS):
        M_, keeps = {}, {}
        for n in IDX:
            M_[n], _ = cell_means(res[(n, 13, part)]["cells"], "full", k)
            keeps[n] = res[(n, 13, part)]["keep"]
        pr = []
        for a_, b_ in (("N100", "MC100"), ("N100", "SC100"), ("MC100", "SC100")):
            use = keeps[a_] & keeps[b_]
            pr.append(rho(np.where(use, M_[a_], np.nan), np.where(use, M_[b_], np.nan)))
        cross.append({"partition": part, "outcome": o, "pairs": pr, "mean_pairwise": float(np.nanmean(pr)) if np.isfinite(pr).any() else np.nan})
cr = pd.DataFrame(cross)
cr.to_csv(T3 / "sd_t03_cross_index_stability.csv", index=False)

verd3 = []
for part in ("P4", "P8", "QD1", "QD2", "QD3"):
    for o in OUTS:
        sub = t3[(t3.group == "index") & (t3.partition == part) & (t3.outcome == o)]
        crm = cr[(cr.partition == part) & (cr.outcome == o)]["mean_pairwise"].iloc[0]
        verd3.append({"partition": part, "outcome": o, "h": int(o[-2:]) if o[-2:].isdigit() else int(o[-1]), "indices_differ": int(sub["differs"].sum()),
                      "stable_indices": int((sub["stability_W1_W2"] >= 0.6).sum()), "cross_index_rho": crm,
                      "differs_2of3": bool(sub["differs"].sum() >= 2), "stable": bool((sub["stability_W1_W2"] >= 0.6).sum() >= 2 and crm >= 0.5)})
v3 = pd.DataFrame(verd3)
v3["kind"] = v3["outcome"].str[:-1].str.rstrip("0123456789")
v3["usable"] = False
for part in v3.partition.unique():
    for kind in ("ret", "wf"):
        m = (v3.partition == part) & (v3.kind == kind)
        ok = bool(v3.loc[m, "differs_2of3"].all() and v3.loc[m, "stable"].all())
        v3.loc[m, "usable"] = ok
v3.to_csv(T3 / "sd_t03_verdicts.csv", index=False)

pd.set_option("display.width", 230)
pd.set_option("display.max_columns", 40)
print("=== SD-T02 contrasts, indices ===")
print(t2[t2.group == "index"][["series", "H", "h", "real_strat", "real_raw", "p_perm", "p_holm", "shift_better", "shift_K", "W1", "W2", "sign_ok_both", "MDE_2.5sd", "pass"]].round(4).to_string(index=False))
print(v2.to_string(index=False))
print("=== SD-T02 stocks ===")
print(pd.DataFrame(stock_rows).to_string(index=False))
print("=== SD-T03 primary, indices (raw p) ===")
x = t3[(t3.group == "index") & (t3.family == "primary")]
print(x[["series", "partition", "outcome", "cells_tested", "SB_raw", "p_raw", "p_strat", "p_holm", "stability_W1_W2", "spread", "p_spread"]].round(4).to_string(index=False))
print(v3.to_string(index=False))
n_pass = {g: int(t3[(t3.group == g) & (t3.family == "primary")]["differs"].sum()) for g in ("index", "stockA", "stockB")}
print("primary differs counts", n_pass, "of", {g: int(((t3.group == g) & (t3.family == "primary")).sum()) for g in ("index", "stockA", "stockB")})
