# -*- coding: utf-8 -*-
"""Validity gates V1-V4 (PLAN section 5). Writes tests/SD-T01/evidence/gates.json; exit 1 if any gate fails."""
import json
import sys
sys.modules["numexpr"] = None
import numpy as np

import sd_calc as C
import sd_data as D
import sd_verify as V

rng = np.random.default_rng(20261208)
res = {}

# ---- V1: reproduces the note ------------------------------------------------------------------------------------
S_oct, D1_oct, D2_oct, D3_oct, x_nov = 8.92502, 0.014179, -0.000273, -0.000155, 8.93845
S_nov = C.ema([S_oct, x_nov], 6)[1]
dS = S_nov - S_oct
D1n = C.ema([D1_oct, dS], 6)[1]
dD1 = D1n - D1_oct
D2n = C.ema([D2_oct, dD1], 6)[1]
dD2 = D2n - D2_oct
D3n = C.ema([D3_oct, dD2], 6)[1]
v1a = {"S": (round(S_nov, 5), 8.92886), "D1": (round(D1n, 6), 0.011224), "D2": (round(D2n, 6), -0.001039), "D3": (round(D3n, 6), -0.000330)}
v1a_ok = all(abs(a - b) < 1e-9 for a, b in v1a.values())
prices = [7481.3, 7711.3, 7669.4, 7726.7, 7619.4]
S, D1, D2, D3 = C.derivs(prices, 1)
raw = {"D1_pct": (round(100 * D1[-1], 2), -1.40), "D2_pp": (round(100 * D2[-1], 2), -2.14), "D3_pp": (round(100 * D3[-1], 2), -3.43)}
v1b_ok = all(abs(a - b) < 1e-9 for a, b in raw.values())
res["V1"] = {"smoothed_step": v1a, "smoothed_ok": bool(v1a_ok), "raw_w1": raw, "raw_ok": bool(v1b_ok), "pass": bool(v1a_ok and v1b_ok)}

# ---- data for V2-V4 ----------------------------------------------------------------------------------------------
idx, ov = D.load_indices()
st = D.stock_lists()
stocks = D.load_stocks(st["stock"].tolist())
allser = {**idx, **stocks}

# ---- V2: no look-ahead (truncate, recompute, same) ---------------------------------------------------------------
fails, checks = 0, 0
for name, s in allser.items():
    for w in (6, 13, 26):
        full = C.derivs(s.wclose, w)
        for T in rng.integers(D.BURN + 30, s.nw, size=20):
            tr = C.derivs(s.wclose[:T], w)
            for a, b in zip(full, tr):
                checks += 1
                if not np.array_equal(a[:T], b):
                    fails += 1
res["V2"] = {"checks": checks, "failures": fails, "pass": fails == 0}

# ---- V3: independent implementation agrees, and planted corruptions are caught ----------------------------------
mism, comps = 0, 0
burn_label_diff, burn_max_mag = 0, 0.0
for name, s in allser.items():
    for w in (6, 13, 26):
        a = C.derivs(s.wclose, w)
        b = V.derivs2(s.wclose, w)
        for x, y in zip(a, b):
            comps += len(x)
            mism += int((np.abs(x - y) > 1e-12).sum())
        la, lb = C.state8(a[1], a[2], a[3]), V.label2(b[1], b[2], b[3])
        comps += len(la) - D.BURN
        mism += int((la[D.BURN:] != lb[D.BURN:]).sum())          # scored weeks only
        nb = int((la[:D.BURN] != lb[:D.BURN]).sum())             # burn-in: sign of a value that is 0 in exact arithmetic
        burn_label_diff += nb
        if nb:
            burn_max_mag = max(burn_max_mag, float(np.abs(np.r_[a[2][:D.BURN] - b[2][:D.BURN]]).max()))
        qa = C.expanding_band(a[1], D.BURN, 104)
        qb = V.band2(b[1], D.BURN, 104)
        comps += len(qa)
        mism += int((qa != qb).sum())


def agree(a, b):
    return all(np.allclose(x, y, atol=1e-12) for x, y in zip(a, b))


caught, planted = 0, 0
s = idx["N100"]
base = C.derivs(s.wclose, 13)
ver = V.derivs2(s.wclose, 13)
corr = []
for i in range(8):                                   # shift one derivative one week
    k = 1 + (i % 3)
    c = [x.copy() for x in base]
    c[k] = np.roll(c[k], 1)
    corr.append(c)
for i in range(6):                                   # wrong w
    corr.append(list(C.derivs(s.wclose, [12, 14, 6, 26, 7, 20][i])))
for i in range(5):                                   # a dropped bar
    p = np.delete(s.wclose, 200 + 37 * i)
    corr.append(list(C.derivs(p, 13)) + [None]) if False else corr.append([np.r_[x, x[-1]] for x in C.derivs(p, 13)])
for i in range(5):                                   # two closes swapped
    p = s.wclose.copy()
    j = 150 + 40 * i
    p[j], p[j + 1] = p[j + 1], p[j]
    corr.append(list(C.derivs(p, 13)))
for c in corr:
    planted += 1
    if not agree(c, ver):
        caught += 1
res["V3"] = {"comparisons": int(comps), "mismatches": int(mism), "burn_in_label_differences_not_scored": burn_label_diff, "burn_in_max_abs_D2_difference": burn_max_mag, "planted": planted, "caught": caught,
             "pass": bool(mism == 0 and caught == planted and planted >= 20)}

# ---- V4: calendar -------------------------------------------------------------------------------------------------
cal = {}
cal["overlap_D25_D25d"] = ov
cal["same_sessions_three_indices"] = bool(np.array_equal(idx["N100"].dates, idx["MC100"].dates) and np.array_equal(idx["N100"].dates, idx["SC100"].dates))
cal["index_sessions"] = {k: int(len(v.dates)) for k, v in idx.items()}
cal["index_first_last"] = {k: [str(v.dates[0]), str(v.dates[-1])] for k, v in idx.items()}
gaps = {}
for name, s in idx.items():
    d = s.wdates.astype("datetime64[D]")
    g = np.diff(d).astype(int)
    gaps[name] = {"weeks": int(s.nw), "max_gap_days": int(g.max()), "gaps_over_9_days": int((g > 9).sum())}
cal["week_gaps"] = gaps
cal["smallcap_first_row_ok"] = bool(str(idx["SC100"].dates[0]) >= D.IDX_START)
cal["stock_weeks"] = {k: int(v.nw) for k, v in list(stocks.items())[:3]}
ok = (cal["same_sessions_three_indices"] and cal["smallcap_first_row_ok"]
      and all((o["max_abs_close_diff"] in (0.0, None)) for o in ov.values()) and all(g["gaps_over_9_days"] == 0 for g in gaps.values()))
cal["pass"] = bool(ok)
res["V4"] = cal

res["all_pass"] = all(res[k]["pass"] for k in ("V1", "V2", "V3", "V4"))
out = D.ROOT / "tests" / "SD-T01" / "evidence" / "gates.json"
out.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
print(json.dumps({k: (v["pass"] if isinstance(v, dict) else v) for k, v in res.items()}))
print(json.dumps(res, indent=1, default=str)[:3500])
sys.exit(0 if res["all_pass"] else 1)
