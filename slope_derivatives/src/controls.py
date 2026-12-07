# -*- coding: utf-8 -*-
"""Controls (N6.7): negative (return-shuffled series, no structure) and positive (planted effect). Writes controls.json."""
import json
import sys
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd

import sd_data as D
import sd_core as K

NEG_COPIES, NEG_D, POS_D = 10, 400, 1000
idx, _ = D.load_indices()
st = D.stock_lists()
stocks = D.load_stocks(st[st["group"] == "A_most_held"]["stock"].tolist())
real = {**idx, **stocks}
cash = D.read_cash()


def shuffled(s: D.Series, seed):
    rng = np.random.default_rng(seed)
    r = np.diff(np.log(s.c))
    r = r[rng.permutation(len(r))]
    c = s.c[0] * np.exp(np.r_[0.0, np.cumsum(r)])
    df = pd.DataFrame({"date": pd.to_datetime(s.dates), "open": c, "high": c, "low": c, "close": c})
    return D.Series(s.name + "_shuf", df, cash)


# names of the six pre-registered contrasts, the deciding (volatility-stratified) versions
CONTRASTS = ["H1str_wf8", "H1str_wf13", "H2str_ret8", "H2str_ret13", "H3str_wf8", "H3str_wf13"]
neg_p, neg_rows = [], []
for si, (name, s) in enumerate(real.items()):
    for rep in range(NEG_COPIES):
        sy = shuffled(s, 7000 + 100 * si + rep)
        p = K.Panel(sy, 13)
        r = K.run_nulls(p, "P8", NEG_D, 11 + si, with_shift=False)
        row = {"series": name, "rep": rep}
        for c in CONTRASTS:
            j = r["names"].index(c)
            pv = K.pval(r["real"][j], r["nulls"][:, j], K.direction(c))
            row[c] = pv
            neg_p.append(pv)
        neg_rows.append(row)
neg_p = np.array(neg_p)
neg = {"series": len(real), "copies_each": NEG_COPIES, "draws": NEG_D, "tests": int(len(neg_p)),
       "share_p_le_0.05": float(np.mean(neg_p <= 0.05)), "share_p_le_0.10": float(np.mean(neg_p <= 0.10)),
       "median_p": float(np.median(neg_p))}
# binomial band for 'near 5%': 3 sd (tests are correlated within a series copy, so this is generous to the pass)
n = len(neg_p)
neg["pass_band_0.05"] = [0.0, float(0.05 + 3 * np.sqrt(0.05 * 0.95 / n) * 2)]
neg["pass"] = bool(neg["share_p_le_0.05"] <= neg["pass_band_0.05"][1])

# positive control: +0.6 pp over 8 weeks and +1 pp over 13 weeks after every "rising, speeding up" week (states 6, 7)
# (pre-registered size = scale 1). Scales 2, 4, 6 are a power curve added AFTER the scale-1 result (disclosed), to say what the test can see.
SCALES = [1, 2, 4, 6]
pos_rows = []
for scale in SCALES:
    for si, name in enumerate(idx):
        p = K.Panel(idx[name], 13)
        lab = p.label[p.t0:]
        in_s2 = np.isin(lab, [6, 7]).astype(float)
        p.Yz = p.Yz.copy()
        p.Yz[:, 0] += scale * 0.006 * in_s2 * p.M[:, 0]
        p.Yz[:, 1] += scale * 0.010 * in_s2 * p.M[:, 1]
        for pname in ("P8", "P4"):
            r = K.run_nulls(p, pname, POS_D, 500 + si, with_shift=False)
            row = {"scale": scale, "series": name, "partition": pname}
            for nm in ("H2str_ret8", "H2str_ret13", "SBraw_ret8", "SBraw_ret13"):
                if nm in r["names"]:
                    j = r["names"].index(nm)
                    row[nm] = K.pval(r["real"][j], r["nulls"][:, j], K.direction(nm))
            # null spread of the statistic: the MDE ingredient (N6.6)
            j = r["names"].index("SBraw_ret13")
            row["null_sd_SBraw_ret13"] = float(np.nanstd(r["nulls"][:, j]))
            if "H2str_ret13" in r["names"]:
                j2 = r["names"].index("H2str_ret13")
                row["null_sd_H2str_ret13"] = float(np.nanstd(r["nulls"][:, j2]))
            pos_rows.append(row)
pos = pd.DataFrame(pos_rows)
cols = ["H2str_ret8", "H2str_ret13", "SBraw_ret8", "SBraw_ret13"]
det = {}
for scale in SCALES:
    sub = pos[pos["scale"] == scale]
    det[str(scale)] = {c: float((sub[c].dropna() <= 0.05).mean()) for c in cols}
posd = {"planted_scale1": "+0.6pp (8w) and +1.0pp (13w) after every D1>=0,D2>=0 week; scales 2,4,6 added after scale 1 failed",
        "draws": POS_D, "rows": pos_rows, "detection_rate_p_le_0.05_by_scale": det}
posd["pass"] = bool(det["1"]["H2str_ret13"] >= 2 / 3 and det["1"]["SBraw_ret13"] >= 2 / 3)
out = {"negative": neg, "positive": posd, "all_pass": bool(neg["pass"] and posd["pass"])}
(D.ROOT / "tests" / "SD-T02" / "evidence" / "controls.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
pd.DataFrame(neg_rows).to_csv(D.ROOT / "tests" / "SD-T02" / "evidence" / "controls_negative_rows.csv", index=False)
print(json.dumps({"negative": neg, "positive_detect": det, "all_pass": out["all_pass"]}, indent=1, default=float))
print(pos.round(4).to_string())
