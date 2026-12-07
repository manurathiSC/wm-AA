# -*- coding: utf-8 -*-
"""SD-T04: timing rules A, B, C against random timing (N4.9 deciding, N4.10 beside, circular shift secondary). 1,000 draws."""
import pickle
import sys
import time
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd

import sd_core as K
import sd_data as D
import sd_t04 as T

NDRAW = 1000
OUT = D.ROOT / "tests" / "SD-T04" / "evidence"
idx, _ = D.load_indices()
st = D.stock_lists()
stk = D.load_stocks(st["stock"].tolist())
series = {**idx, **stk}
grp = {n: "index" for n in idx}
grp.update({r.stock: ("stockA" if r.group.startswith("A") else "stockB") for r in st.itertuples()})
signs = {}
for n in idx:
    sg = D.read_sign(n)
    sg = sg.assign(date=pd.to_datetime(sg["date"]).astype("datetime64[ns]"))
    signs[n] = sg


def pv(real, null):
    null = null[np.isfinite(null)]
    return float((1 + np.sum(null >= real - 1e-12)) / (len(null) + 1))


def window_masks(inp):
    return {"W": np.ones(inp.n, bool), "W1": inp.is_w1, "W2": ~inp.is_w1}


def metrics(E, inp, cost, mask):
    net = T.net_returns(E, inp, cost)[0][mask]
    cs = inp.c[mask]
    eq = np.exp(np.cumsum(np.log1p(net)))
    dd = (eq / np.maximum.accumulate(np.maximum(eq, 1.0)) - 1.0).min()
    tr = eq[-1] - 1
    yrs = mask.sum() / 52.0
    ex = net - cs
    return {"total": tr, "cagr": (1 + tr) ** (1 / yrs) - 1, "maxdd": dd,
            "sharpe": float(ex.mean() / net.std(ddof=1) * np.sqrt(52)) if net.std() > 0 else np.nan,
            "time_in": float(E[0][mask].mean())}


rows, bench_rows = [], []
store = {}
t_all = time.time()
for si, (name, s) in enumerate(series.items()):
    ws = [13] + ([6, 26] if grp[name] == "index" else [])
    for w in ws:
        p = K.Panel(s, w, fw={h: (np.full(s.nw, np.nan),) * 4 for h in (4, 8, 13)})
        inp = T.Inputs(s, p.t0)
        masks = window_masks(inp)
        rp = T.rule_paths(p)
        for rname in "ABC":
            E = rp[rname][p.t0:p.t0 + inp.n][None, :]
            E1 = E[0]
            rng = np.random.default_rng(900000 + 1000 * si + 10 * w + "ABC".index(rname))
            d49 = T.draw_N49(E1, rng, NDRAW)
            d410, bnds = (T.draw_N410(E1, np.random.default_rng(910000 + 1000 * si + 10 * w + "ABC".index(rname)), NDRAW) if rname in "AB" else (None, None))
            kmin = max(52, int(T.spells_levels(E1)[1].max()))
            dsh, ks = T.draw_shift(E1, kmin)
            rec = {"series": name, "group": grp[name], "w": w, "rule": rname, "periods": inp.n, "first": str(inp.dates[0]), "last": str(inp.dates[-1])}
            for cname, cost in T.COST_SIDE.items():
                real_net = T.net_returns(E, inp, cost)
                for wn, m in masks.items():
                    real_tr = float(T.total_return(real_net[:, m])[0])
                    n49 = T.total_return(T.net_returns(d49, inp, cost)[:, m])
                    if cname == "20.8bps":
                        rec[f"real_{wn}"] = real_tr
                        rec[f"null49_median_{wn}"] = float(np.median(n49))
                        rec[f"null49_p5_{wn}"] = float(np.percentile(n49, 5))
                        rec[f"null49_p95_{wn}"] = float(np.percentile(n49, 95))
                        rec[f"null49_sd_{wn}"] = float(n49.std())
                        rec[f"edge_{wn}"] = real_tr - float(np.median(n49))
                        rec[f"pct49_{wn}"] = float(100 * (np.sum(n49 < real_tr - 1e-12) + 0.5 * np.sum(np.abs(n49 - real_tr) <= 1e-12)) / NDRAW)
                    if wn == "W":
                        rec[f"p49_{cname}"] = pv(real_tr, n49)
                        if d410 is not None:
                            n410 = T.total_return(T.net_returns(d410, inp, cost))
                            rec[f"p410_{cname}"] = pv(real_tr, n410)
                            if cname == "20.8bps":
                                rec["null410_median_W"] = float(np.median(n410))
                        if cname == "20.8bps":
                            nsh = T.total_return(T.net_returns(dsh, inp, cost))
                            rec["shift_better"] = int((real_tr > nsh).sum())
                            rec["shift_K"] = int(len(ks))
                            rec["shift_p"] = pv(real_tr, nsh)
            for wn, m in masks.items():
                rec[f"trips_{wn}"] = T.round_trips(E1[m])
            rec["time_in_W"] = float(E1.mean())
            if bnds:
                rec.update({f"N410_{k}": v for k, v in bnds.items()})
            # R4: leave the longest invested spell out (set to cash) in the real path and in the null's source
            lv, ln = T.spells_levels(E1)
            on = np.flatnonzero(lv > 0)
            j = on[np.argmax(ln[on])]
            starts = np.r_[0, np.cumsum(ln)]
            E4 = E1.copy()
            E4[starts[j]:starts[j + 1]] = 0.0
            d4 = T.draw_N49(E4, np.random.default_rng(920000 + 1000 * si + 10 * w + "ABC".index(rname)), NDRAW)
            real4 = float(T.total_return(T.net_returns(E4[None, :], inp, T.COST_SIDE["20.8bps"]))[0])
            n4 = T.total_return(T.net_returns(d4, inp, T.COST_SIDE["20.8bps"]))
            rec["R4_real"], rec["R4_p49"], rec["R4_edge"] = real4, pv(real4, n4), real4 - float(np.median(n4))
            rows.append(rec)
            for wn, m in masks.items():
                for cname in ("20.8bps",):
                    mt = metrics(E, inp, T.COST_SIDE[cname], m)
                    bench_rows.append({"series": name, "group": grp[name], "w": w, "window": wn, "what": f"rule_{rname}", **mt, "round_trips": T.round_trips(E1[m])})
            if w == 13 and rname == "A":
                for wn, m in masks.items():
                    bench_rows.append({"series": name, "group": grp[name], "w": 13, "window": wn, "what": "buy_and_hold", **metrics(np.ones((1, inp.n)), inp, T.COST_SIDE["20.8bps"], m), "round_trips": 1})
                if name in signs:
                    wk = pd.DataFrame({"date": pd.to_datetime(inp.dates).astype("datetime64[ns]")})
                    mg = pd.merge_asof(wk.sort_values("date"), signs[name].sort_values("date"), on="date", direction="nearest", tolerance=pd.Timedelta(days=3))
                    Es = (mg["SIGN"] == "BUY").astype(float).values[None, :]
                    for wn, m in masks.items():
                        bench_rows.append({"series": name, "group": grp[name], "w": 13, "window": wn, "what": "supertrend_SIGN", **metrics(Es, inp, T.COST_SIDE["20.8bps"], m),
                                           "round_trips": T.round_trips(Es[0][m])})
            if w == 13:
                f = float(E1.mean())
                for wn, m in masks.items():
                    bench_rows.append({"series": name, "group": grp[name], "w": 13, "window": wn, "what": f"constant_mix_at_rule_{rname}_exposure", **metrics(np.full((1, inp.n), f), inp, 0.0, m),
                                       "round_trips": 0})
        print(f"{name:14s} w={w:2d} done {time.time() - t_all:6.0f}s", flush=True)
res = pd.DataFrame(rows)
res.to_csv(OUT / "sd_t04_rules.csv", index=False)
pd.DataFrame(bench_rows).to_csv(OUT / "sd_t04_benchmarks.csv", index=False)
print("saved; rows", len(res))
