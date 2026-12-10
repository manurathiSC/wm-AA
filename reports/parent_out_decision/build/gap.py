import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings("ignore")
EV = "C:/Users/manur/Repos/wm-AA/AA/tests/T15/evidence/headline/"
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
OUT = {}
for w in ["w1", "w2"]:
    nav = pd.read_csv(EV + w + "/daily_nav.csv", parse_dates=["date"])
    nav = nav[nav.cost_bps == 20.8]
    L = pd.read_csv(EV + w + "/regime_ledger.csv", parse_dates=["a_session", "b_session"])
    L = L[L.level == "spell"]
    OUT[w] = {}
    for base in ["80", "50"]:
        OUT[w][base] = {}
        for bk in BOOKS:
            p = nav[(nav.book == bk) & (nav.run.isin([base + "-orig", base + "-half"]))].pivot(index="date", columns="run", values="nav").sort_index()
            r = p[base + "-half"] / p[base + "-orig"]
            yrs = (len(p) - 1) / 252
            cg_o = p[base + "-orig"].iloc[-1] ** (1 / yrs) - 1
            cg_h = p[base + "-half"].iloc[-1] ** (1 / yrs) - 1
            # per spell ratio change
            sp = L[L.book == bk].sort_values("spell_no")
            spells = []
            in_spell = pd.Series(False, index=r.index)
            for _, x in sp.iterrows():
                a = r[r.index <= x.a_session].index[-1]
                b = r[r.index <= x.b_session].index[-1]
                ch = r[b] / r[a] - 1
                in_spell[(r.index > a) & (r.index <= b)] = True
                spells.append(dict(n=int(x.spell_no), start=str(x.first_decision), a=str(a.date()), b=str(b.date()), weeks=int(x.weeks),
                                   rel=float(ch), parent=float(x.parent_return), gold=float(x.goldbees_return)))
            dr = r.pct_change().fillna(0)
            inside = float((1 + dr[in_spell]).prod() - 1)
            outside = float((1 + dr[~in_spell]).prod() - 1)
            # leave-one-out CAGR gap: divide out the spell's ratio change from the half NAV end
            end_o, end_h = p[base + "-orig"].iloc[-1], p[base + "-half"].iloc[-1]
            for s in spells:
                eh = end_h / (1 + s["rel"])
                s["gap_wo"] = float((eh ** (1 / yrs) - 1 - cg_o) * 100)
            order = sorted(spells, key=lambda s: -s["rel"])
            eh = end_h
            top = []
            for k, s in enumerate(order[:3]):
                eh = eh / (1 + s["rel"])
                top.append(float((eh ** (1 / yrs) - 1 - cg_o) * 100))
            # calendar-year contribution
            ye = r.groupby(r.index.year).last()
            prev = r.iloc[0]
            years = []
            for y, v in ye.items():
                years.append(dict(y=int(y), rel=float(v / prev - 1)))
                prev = v
            def seg(a, b):
                x = r[(r.index >= pd.Timestamp(a)) & (r.index <= pd.Timestamp(b))]
                return float(x.iloc[-1] / x.iloc[0] - 1)
            periods = ([("2014-09-01", "2016-02-29"), ("2016-03-01", "2019-01-02")] if w == "w1" else
                       [("2019-01-02", "2021-12-31"), ("2022-01-01", "2025-12-31"), ("2026-01-01", "2026-10-30"), ("2021-11-01", "2026-10-30")])
            per = [dict(a=a, b=b, rel=seg(a, b)) for a, b in periods]
            wk = r.iloc[::5]
            if wk.index[-1] != r.index[-1]:
                wk = pd.concat([wk, r.iloc[[-1]]])
            OUT[w][base][bk] = dict(gap=float((cg_h - cg_o) * 100), cagr_o=float(cg_o * 100), cagr_h=float(cg_h * 100),
                                    final_rel=float(r.iloc[-1] - 1), inside=inside, outside=outside, spells=spells, top_removed=top, years=years,
                                    series=dict(d=[str(x.date()) for x in wk.index], v=[round(float(x - 1) * 100, 3) for x in wk.values]),
                                    max_rel=float(r.max() - 1), max_date=str(r.idxmax().date()), periods=per)
from pathlib import Path
json.dump(OUT, open(Path(__file__).resolve().parent.parent / "data" / "gap.json", "w"))
for w in OUT:
    for base in ["80", "50"]:
        print("=====", w, base)
        for bk in BOOKS:
            o = OUT[w][base][bk]
            print(bk, "gap %.2f pp (%.2f vs %.2f) final rel %+.1f%%  inside spells %+.1f%% outside %+.2f%%" % (o["gap"], o["cagr_h"], o["cagr_o"], o["final_rel"] * 100, o["inside"] * 100, o["outside"] * 100))
            print("   years:", " ".join("%d:%+.1f" % (y["y"], y["rel"] * 100) for y in o["years"]))
            print("   spells:", " ".join("%s(%dw):%+.1f[wo %.2f]" % (s["start"], s["weeks"], s["rel"] * 100, s["gap_wo"]) for s in o["spells"]))
            print("   gap after removing top1/2/3 spells:", ["%.2f" % x for x in o["top_removed"]])
            print("   periods:", " ".join("%s..%s:%+.1f%%" % (q["a"], q["b"], q["rel"] * 100) for q in o["periods"]))
