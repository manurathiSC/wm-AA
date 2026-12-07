# -*- coding: utf-8 -*-
"""SD-T03 descriptive profile: what happened at each level (PLAN section 7). No null, no claim. Writes tests/SD-T03/evidence/*.csv."""
import sys
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd

import sd_calc as C
import sd_core as K
import sd_data as D

OUT = D.ROOT / "tests" / "SD-T03" / "evidence"
idx, _ = D.load_indices()
st = D.stock_lists()
stk = D.load_stocks(st["stock"].tolist())
series = {**idx, **stk}
grp = {n: "index" for n in idx}
grp.update({r.stock: ("stockA" if r.group.startswith("A") else "stockB") for r in st.itertuples()})
HS = (4, 8, 13)


def cell_name(part, c):
    if part == "P4":
        return C.P4_NAMES[c]
    if part == "P8":
        return C.STATE_NAMES[c]
    if part.startswith("QD"):
        return f"Q{c + 1}" + (" (lowest)" if c == 0 else " (highest)" if c == 4 else "")
    return f"D1Q{c // 5 + 1} x D2Q{c % 5 + 1}"


def prof_rows(name, p, fw, part, path, start, nc, wn, m, T):
    """m: boolean mask over the scored window (full length)."""
    rows = []
    sl = slice(start, None)
    mm = m[sl]
    pth = path[mm]
    lab_sp, ln_sp = K.spells(pth)
    nW = len(pth)
    for c in range(nc):
        cm = pth == c
        spells_c = int((lab_sp == c).sum())
        for h in HS:
            ret, worst, vol, cash = (a[p.t0:][sl][mm][cm] for a in fw[h])
            ok = np.isfinite(ret)
            if ok.sum() == 0:
                rows.append({"series": name, "group": grp[name], "window": wn, "partition": part, "cell": c, "cell_name": cell_name(part, c), "h": h,
                             "weeks": 0, "spells": spells_c, "share_time": cm.mean() if nW else np.nan, "thin": spells_c < K.THIN})
                continue
            r_, w_, v_, c_ = ret[ok], worst[ok], vol[ok], cash[ok]
            sr = np.exp(r_) - 1
            rows.append({"series": name, "group": grp[name], "window": wn, "partition": part, "cell": c, "cell_name": cell_name(part, c), "h": h,
                         "weeks": int(ok.sum()), "spells": spells_c, "share_time": float(cm.mean()), "thin": spells_c < K.THIN,
                         "mean_ret": float(sr.mean()), "median_ret": float(np.median(sr)), "share_lower": float((sr < 0).mean()),
                         "mean_worst": float(w_.mean()), "median_worst": float(np.median(w_)), "share_deep": float((w_ <= -T).mean()),
                         "fwd_vol_ann": float(np.nanmean(v_)), "ret_per_worst": float(sr.mean() / abs(w_.mean())) if w_.mean() != 0 else np.nan,
                         "excess_over_cash_log": float((r_ - c_).mean())})
    return rows


rows = []
for name, s in series.items():
    fw = {h: s.forward(h) for h in HS}
    p = K.Panel(s, 13, fw=fw)
    T = 0.10 if grp[name] == "index" else 0.20
    wins = {"W": np.ones(p.N, bool), "W1": p.is_w1, "W2": ~p.is_w1}
    paths = p.paths()
    q1, q2 = p.q[0], p.q[1]
    ok = (q1 >= 0) & (q2 >= 0)
    gstart = int(np.argmax(ok))
    paths["GRID"] = ((q1 * 5 + q2)[gstart:], gstart, 25)
    for part, (path, start, nc) in paths.items():
        if part == "GRID" and grp[name] != "index":
            continue
        for wn, m in wins.items():
            rows += prof_rows(name, p, fw, part, path, start, nc, wn, m, T)
prof = pd.DataFrame(rows)
prof.to_csv(OUT / "profile_by_level.csv", index=False)

# cross-segment: cells defined on the Nifty 100 state, outcome = Midcap 100 (or Smallcap 100) minus Nifty 100 forward log return
fN = {h: idx["N100"].forward(h) for h in HS}
fM = {h: idx["MC100"].forward(h) for h in HS}
fS = {h: idx["SC100"].forward(h) for h in HS}
pN = K.Panel(idx["N100"], 13, fw=fN)
cs_rows = []
for part in ("P4", "P8"):
    path, start, nc = pN.paths()[part]
    for wn, m in {"W": np.ones(pN.N, bool), "W1": pN.is_w1, "W2": ~pN.is_w1}.items():
        pth = path[m]
        lab_sp, _ = K.spells(pth)
        for c in range(nc):
            cm = pth == c
            for h in HS:
                for seg, fx in (("MC100-N100", fM), ("SC100-N100", fS)):
                    d = (fx[h][0] - fN[h][0])[pN.t0:][m][cm]
                    d = d[np.isfinite(d)]
                    cs_rows.append({"cells_on": "N100", "partition": part, "cell": c, "cell_name": cell_name(part, c), "window": wn, "h": h, "segment": seg,
                                    "weeks": len(d), "spells": int((lab_sp == c).sum()), "mean_rel_ret_log": float(d.mean()) if len(d) else np.nan,
                                    "median_rel_ret_log": float(np.median(d)) if len(d) else np.nan, "share_segment_ahead": float((d > 0).mean()) if len(d) else np.nan})
pd.DataFrame(cs_rows).to_csv(OUT / "cross_segment_by_nifty_level.csv", index=False)

# allocation sheet (descriptive): each index, P4 and P8 cells, full window
sheet = []
v3 = pd.read_csv(OUT / "sd_t03_verdicts.csv")
t3 = pd.read_csv(OUT / "sd_t03_levels_differ.csv")
for name in idx:
    for part in ("P4", "P8"):
        for c in sorted(prof[(prof.series == name) & (prof.partition == part)]["cell"].unique()):
            a = prof[(prof.series == name) & (prof.partition == part) & (prof.cell == c) & (prof.window == "W")]
            a13 = a[a.h == 13].iloc[0]
            a8 = a[a.h == 8].iloc[0]
            st_ = t3[(t3.series == name) & (t3.partition == part) & (t3.outcome == "ret13")]["stability_W1_W2"].iloc[0]
            usable = bool(v3[(v3.partition == part) & (v3.outcome == "ret13")]["usable"].iloc[0])
            sheet.append({"series": name, "partition": part, "cell": c, "cell_name": a13["cell_name"], "share_of_time": a13["share_time"], "spells": a13["spells"],
                          "thin": a13["thin"], "exp_ret_8w": a8["mean_ret"], "exp_ret_13w": a13["mean_ret"], "excess_over_cash_13w_log": a13["excess_over_cash_log"],
                          "mean_worst_fall_13w": a13["mean_worst"], "share_deep_fall_13w": a13["share_deep"], "ret_per_worst_13w": a13["ret_per_worst"],
                          "W1_W2_rank_stability_of_partition": st_, "partition_usable_for_allocation": usable})
pd.DataFrame(sheet).to_csv(OUT / "allocation_sheet.csv", index=False)
print("profile rows", len(prof), "cross-segment rows", len(cs_rows), "sheet rows", len(sheet))
