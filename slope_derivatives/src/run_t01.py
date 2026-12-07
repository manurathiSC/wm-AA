# -*- coding: utf-8 -*-
"""SD-T01: levels and states. Descriptive only: no null, no claim. Writes CSVs to tests/SD-T01/evidence/."""
import sys
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd

import sd_calc as C
import sd_data as D
import sd_core as K
import sd_verify as V

OUT = D.ROOT / "tests" / "SD-T01" / "evidence"
idx, _ = D.load_indices()
st = D.stock_lists()
stk = D.load_stocks(st["stock"].tolist())
series = {**idx, **stk}
grp = {n: "index" for n in idx}
grp.update({r.stock: ("stockA" if r.group.startswith("A") else "stockB") for r in st.itertuples()})

PCT = [5, 25, 50, 75, 95]
rows_dist, rows_state, rows_trans, rows_grid = [], [], [], []
panels = {}


def windows(p):
    d = p.dates
    return {"W": np.ones(len(d), bool), "W1": d <= np.datetime64(D.W1_END), "W2": d > np.datetime64(D.W1_END)}


for name, s in series.items():
    for w in (6, 13, 26):
        if grp[name] != "index" and w != 13:
            continue
        p = K.Panel(s, w, fw={h: (np.full(s.nw, np.nan),) * 4 for h in (4, 8, 13)})
        panels[(name, w)] = p
        sl = slice(p.t0, s.nw)
        sig = pd.Series(s.wret).rolling(52).std().values[sl]
        for wn, m in windows(p).items():
            for k, nm in enumerate(("D1", "D2", "D3")):
                d = (p.D1, p.D2, p.D3)[k][sl][m]
                for unit, v in (("pct_per_week", 100 * d), ("vol_units", d / sig[m])):
                    v = v[np.isfinite(v)]
                    rows_dist.append({"series": name, "group": grp[name], "w": w, "window": wn, "derivative": nm, "unit": unit,
                                      **{f"p{q}": float(np.percentile(v, q)) for q in PCT}, "share_nonneg": float((v >= 0).mean()), "weeks": len(v)})
            lab = p.label[sl][m]
            lb, ln = K.spells(lab)
            for sidx in range(8):
                sp = ln[lb == sidx]
                rows_state.append({"series": name, "group": grp[name], "w": w, "window": wn, "state": sidx, "name": C.STATE_NAMES[sidx],
                                   "regime": C.P4_NAMES[sidx >> 1], "weeks": int((lab == sidx).sum()), "share": float((lab == sidx).mean()),
                                   "spells": int(len(sp)), "median_spell": float(np.median(sp)) if len(sp) else np.nan,
                                   "max_spell": int(sp.max()) if len(sp) else 0})
        if w == 13:
            lab = p.label[sl]
            T = np.zeros((8, 8), int)
            for a_, b_ in zip(lab[:-1], lab[1:]):
                T[a_, b_] += 1
            for i in range(8):
                for j in range(8):
                    rows_trans.append({"series": name, "from": i, "to": j, "count": int(T[i, j]), "prob": float(T[i, j] / max(T[i].sum(), 1))})
            if grp[name] == "index":
                q1, q2 = p.q[0], p.q[1]
                ok = (q1 >= 0) & (q2 >= 0)
                for i in range(5):
                    for j in range(5):
                        rows_grid.append({"series": name, "D1_quintile": i + 1, "D2_quintile": j + 1, "weeks": int(((q1 == i) & (q2 == j) & ok).sum())})

pd.DataFrame(rows_dist).to_csv(OUT / "levels_distribution.csv", index=False)
pd.DataFrame(rows_state).to_csv(OUT / "state_table.csv", index=False)
pd.DataFrame(rows_trans).to_csv(OUT / "transitions_w13.csv", index=False)
pd.DataFrame(rows_grid).to_csv(OUT / "band_grid_indices_w13.csv", index=False)

# ---- cross-index agreement ---------------------------------------------------------------------------------------
rows_ag = []
for w in (6, 13, 26):
    P = {n: panels[(n, w)] for n in idx}
    L = {n: P[n].label[P[n].t0:] for n in idx}
    for wn, m in windows(P["N100"]).items():
        l = {n: L[n][m] for n in idx}
        d1 = {n: (l[n] >> 2) for n in idx}
        p4 = {n: (l[n] >> 1) for n in idx}
        rows_ag.append({"w": w, "window": wn, "weeks": int(m.sum()),
                        "all_three_same_P4": float(((p4["N100"] == p4["MC100"]) & (p4["N100"] == p4["SC100"])).mean()),
                        "all_three_D1_nonneg": float(((d1["N100"] == 1) & (d1["MC100"] == 1) & (d1["SC100"] == 1)).mean()),
                        "all_three_D1_neg": float(((d1["N100"] == 0) & (d1["MC100"] == 0) & (d1["SC100"] == 0)).mean()),
                        "N100_MC100_same_P8": float((l["N100"] == l["MC100"]).mean()),
                        "N100_SC100_same_P8": float((l["N100"] == l["SC100"]).mean()),
                        "MC100_SC100_same_P8": float((l["MC100"] == l["SC100"]).mean()),
                        "N100_MC100_same_P4": float((p4["N100"] == p4["MC100"]).mean()),
                        "N100_SC100_same_P4": float((p4["N100"] == p4["SC100"]).mean()),
                        "MC100_SC100_same_P4": float((p4["MC100"] == p4["SC100"]).mean())})
pd.DataFrame(rows_ag).to_csv(OUT / "cross_index_agreement.csv", index=False)

# ---- agreement with the existing weekly supertrend (D03), from 2011-11-25 ------------------------------------------
rows_st, sign = [], {}
for n in idx:
    sg = D.read_sign(n)
    p = panels[(n, 13)]
    wk = pd.DataFrame({"date": pd.to_datetime(p.dates).astype("datetime64[ns]"), "d1pos": (p.D1[p.t0:] >= 0)})
    sg = sg.assign(date=pd.to_datetime(sg["date"]).astype("datetime64[ns]"))
    mg = pd.merge_asof(wk.sort_values("date"), sg.sort_values("date"), on="date", direction="nearest", tolerance=pd.Timedelta(days=3))
    sign[n] = mg
    ok = mg["SIGN"].notna()
    buy = mg["SIGN"] == "BUY"
    for wn, m in windows(p).items():
        mm = ok.values & m
        rows_st.append({"series": n, "window": wn, "weeks": int(mm.sum()), "share_D1pos_equals_BUY": float((mg["d1pos"].values[mm] == buy.values[mm]).mean()),
                        "D1pos_and_SELL": float((mg["d1pos"].values[mm] & ~buy.values[mm]).mean()),
                        "D1neg_and_BUY": float((~mg["d1pos"].values[mm] & buy.values[mm]).mean()),
                        "share_BUY": float(buy.values[mm].mean()), "share_D1pos": float(mg["d1pos"].values[mm].mean())})
allbuy = np.all([(sign[n]["SIGN"] == "BUY").values for n in idx], axis=0)
alld1 = np.all([sign[n]["d1pos"].values for n in idx], axis=0)
okall = np.all([sign[n]["SIGN"].notna().values for n in idx], axis=0)
m_ = windows(panels[("N100", 13)])
for wn, m in m_.items():
    mm = okall & m
    rows_st.append({"series": "all three (IN vs all D1>=0)", "window": wn, "weeks": int(mm.sum()), "share_D1pos_equals_BUY": float((allbuy[mm] == alld1[mm]).mean()),
                    "D1pos_and_SELL": float((alld1[mm] & ~allbuy[mm]).mean()), "D1neg_and_BUY": float((~alld1[mm] & allbuy[mm]).mean()),
                    "share_BUY": float(allbuy[mm].mean()), "share_D1pos": float(alld1[mm].mean())})
pd.DataFrame(rows_st).to_csv(OUT / "supertrend_agreement.csv", index=False)

# ---- order of turns, against what random returns give (mechanics baseline, not a test) -------------------------------
def crossings(d, sgn):
    """weeks (indices) where d crosses zero upward (sgn=+1) or downward (sgn=-1)."""
    s_ = d >= 0
    up = np.flatnonzero((~s_[:-1]) & s_[1:]) + 1
    dn = np.flatnonzero(s_[:-1] & (~s_[1:])) + 1
    return up if sgn > 0 else dn


def lead_stats(D1, D2, D3, start):
    out = {}
    for sgn, tag in ((+1, "trough"), (-1, "peak")):
        c1 = crossings(D1, sgn)
        c1 = c1[c1 >= start + 60]
        for nm, dd in (("D2", D2), ("D3", D3)):
            c2 = crossings(dd, sgn)
            lags = []
            for t in c1:
                prev = c2[c2 <= t]
                if len(prev):
                    lags.append(t - prev[-1])
            out[(tag, nm)] = np.array(lags, float)
    return out


rows_turn = []
rng = np.random.default_rng(20261209)
NB = 1000
for name in list(idx) + st[st["group"] == "A_most_held"]["stock"].tolist():
    p = panels[(name, 13)]
    real = lead_stats(p.D1, p.D2, p.D3, p.t0)
    s = series[name]
    r = s.wret[1:]
    base = {k: [] for k in real}
    for b in range(NB):
        rr = r[rng.permutation(len(r))]
        pr = np.exp(np.r_[0.0, np.cumsum(rr)]) * s.wclose[0]
        _, d1, d2, d3 = V.derivs2(pr, 13)
        ls = lead_stats(d1, d2, d3, p.t0)
        for k in ls:
            base[k].append(np.median(ls[k]) if len(ls[k]) else np.nan)
    for k, v in real.items():
        bm = np.array(base[k], float)
        rows_turn.append({"series": name, "turn": k[0], "derivative": k[1], "n_turns": len(v),
                          "median_weeks_after_that_crossing": float(np.median(v)) if len(v) else np.nan,
                          "p25": float(np.percentile(v, 25)) if len(v) else np.nan, "p75": float(np.percentile(v, 75)) if len(v) else np.nan,
                          "random_returns_median_of_medians": float(np.nanmedian(bm)), "random_p5": float(np.nanpercentile(bm, 5)),
                          "random_p95": float(np.nanpercentile(bm, 95))})
pd.DataFrame(rows_turn).to_csv(OUT / "turn_order.csv", index=False)
print("SD-T01 written:", [f.name for f in sorted(OUT.glob("*.csv"))])
