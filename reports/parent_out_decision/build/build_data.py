import pandas as pd, numpy as np, json, sys, warnings
warnings.filterwarnings("ignore")
AA = "C:/Users/manur/Repos/wm-AA/AA/"
EV = {"T14": AA + "tests/T14/evidence/headline/", "T15": AA + "tests/T15/evidence/headline/"}
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
out = {}

# ---- gold & cash closes (approved files, same ones the engine reads)
g = pd.read_parquet(AA + "analysis/cache/why_gold_ohlc_eikon_extended_2026-11-04.parquet")
g["date"] = pd.to_datetime(g["date"]); g = g.set_index("date").sort_index()
gold = g["close"][~g.index.duplicated(keep="last")]
lb = pd.read_csv(AA + "Historical Data/LBES_Adjusted_Price_data_extended_2026-11-05.csv")
lb["date"] = pd.to_datetime(lb["date"], format="%d/%m/%y %H:%M"); lb = lb.set_index("date")["price"].sort_index()
lb.index = lb.index.normalize()
lb = lb[~lb.index.duplicated(keep="last")]

def asof(s, d):
    return float(s[s.index <= d].iloc[-1])

res = {}
for w in ["w1", "w2"]:
    dec = pd.read_csv(EV["T15"] + w + "/decisions.csv", parse_dates=["decision_date", "trade_date"])
    nav = pd.read_csv(EV["T15"] + w + "/daily_nav.csv", parse_dates=["date"])
    st = pd.read_csv(EV["T15"] + w + "/stats.csv"); st = st[st.variant=="headline"].rename(columns={"run":"kind"})
    st14 = pd.read_csv(EV["T14"] + w + "/stats.csv")
    res[w] = {"books": {}}
    for bk in BOOKS:
        d = dec[dec.book == bk].sort_values("j").reset_index(drop=True)
        hp = nav[(nav.book == bk) & (nav.run == "hold_parent") & (nav.cost_bps == 0.0)].set_index("date")["nav"].sort_index()
        cal = hp.index
        RUNS = ["50-orig", "80-orig", "50-half", "80-half"]
        rn = nav[(nav.book == bk) & (nav.cost_bps == 20.8) & (nav.run.isin(RUNS))].pivot(index="date", columns="run", values="nav").sort_index()
        # period of decision j = trade_date[j] -> trade_date[j+1] (last -> window end)
        tds = list(d.trade_date)
        # fall back: decision trades next session; use as-of closes
        rows = []
        for j in range(len(d)):
            a = tds[j]
            if pd.isna(a): continue
            b = tds[j + 1] if (j + 1 < len(d) and not pd.isna(tds[j + 1])) else cal[-1]
            if a < cal[0]: a = cal[0]
            rows.append(dict(j=j, reg=d.regime[j], a=a, b=b,
                             p=asof(hp, b) / asof(hp, a) - 1,
                             g=asof(gold, b) / asof(gold, a) - 1,
                             c=asof(lb, b) / asof(lb, a) - 1,
                             k=int(d.k[j]), B=d.B[j],
                             **{"r_" + q: asof(rn[q], b) / asof(rn[q], a) - 1 for q in RUNS}))
        r = pd.DataFrame(rows)
        # regime totals (compounded)
        reg = {}
        for name in ["IN", "OUT-BUY", "OUT-SELL"]:
            x = r[r.reg == name]
            reg[name] = dict(weeks=int(len(x)), parent=float((1 + x.p).prod() - 1), gold=float((1 + x.g).prod() - 1),
                             cash=float((1 + x.c).prod() - 1),
                             parent_wk=float(x.p.mean()) if len(x) else 0, gold_wk=float(x.g.mean()) if len(x) else 0, cash_wk=float(x.c.mean()) if len(x) else 0,
                             up_weeks=int((x.p > 0).sum()),
                             **{"r_" + q: float((1 + x["r_" + q]).prod() - 1) for q in RUNS})
        # OUT spells (contiguous non-IN) -> parent return vs sleeve (50/50 gold-cash) return
        r["out"] = r.reg != "IN"
        r["grp"] = (r.out != r.out.shift()).cumsum()
        spells = []
        for _, x in r[r.out].groupby("grp"):
            pr = (1 + x.p).prod() - 1
            gr = (1 + x.g).prod() - 1
            cr = (1 + x.c).prod() - 1
            # 50/50 rebalanced weekly proxy
            sl = ((1 + 0.5 * x.g + 0.5 * x.c)).prod() - 1
            spells.append(dict(start=str(x.a.iloc[0].date()), end=str(x.b.iloc[-1].date()), weeks=int(len(x)), parent=float(pr), gold=float(gr), cash=float(cr),
                               sleeve5050=float(sl), n_sell=int((x.reg == "OUT-SELL").sum())))
        res[w]["books"][bk] = dict(reg=reg, out_spells=spells)
        # weekly series for chart (downsample to weekly decisions)
        sub = nav[(nav.book == bk) & (nav.cost_bps == 20.8) & (nav.run.isin(["hold_parent", "50-orig", "50-half", "50-idx", "50-liq", "80-orig", "80-half", "80-idx", "80-liq"]))]
        pv = sub.pivot(index="date", columns="run", values="nav")
        wk = pv.iloc[::5]
        if wk.index[-1] != pv.index[-1]:
            wk = pd.concat([wk, pv.iloc[[-1]]])
        res[w]["books"][bk]["series"] = {"dates": [str(x.date()) for x in wk.index], **{c: [round(float(v), 4) for v in wk[c]] for c in wk.columns}}
        # regime bands
        bands = []
        for _, x in r.groupby((r.reg != r.reg.shift()).cumsum()):
            bands.append(dict(reg=x.reg.iloc[0], a=str(x.a.iloc[0].date()), b=str(x.b.iloc[-1].date()), weeks=int(len(x))))
        res[w]["books"][bk]["bands"] = bands
        # stats @20.8 lbes full
        s = st[(st.book == bk) & (st.cost_bps == 20.8) & (st.cash == "lbes") & (st.window == "full")]
        s14 = st14[(st14.book == bk) & (st14.cost_bps == 20.8) & (st14.cash == "lbes") & (st14.window == "full")]
        d_ = {}
        for _, row in pd.concat([s, s14]).drop_duplicates("kind").iterrows():
            d_[row["kind"]] = dict(cagr=float(row.cagr), dd=float(row.max_dd), calmar=float(row.calmar), end_nav=float(row.end_nav), trades=int(row.trades))
        res[w]["books"][bk]["stats"] = d_
    # sessions & dates
    res[w]["start"] = str(nav.date.min().date()); res[w]["end"] = str(nav.date.max().date())

from pathlib import Path
json.dump(res, open(Path(__file__).resolve().parent.parent / "data" / "data.json", "w"))
# print summary
for w in res:
    print("=====", w, res[w]["start"], res[w]["end"])
    for bk in BOOKS:
        b = res[w]["books"][bk]
        print(bk)
        for k, v in b["reg"].items():
            print("  ", k, v["weeks"], "parent %.1f%% gold %.1f%% cash %.1f%%  up_weeks %d" % (v["parent"] * 100, v["gold"] * 100, v["cash"] * 100, v["up_weeks"]))
        print("   stats:", {k: (round(v["cagr"] * 100, 2), round(v["dd"] * 100, 1)) for k, v in b["stats"].items() if k in ("hold_parent", "50-orig", "50-half", "50-liq", "50-idx", "80-orig", "80-half", "80-liq", "80-idx")})
        sp = b["out_spells"]
        print("   OUT spells:", len(sp), "parent up in", sum(1 for s in sp if s["parent"] > 0))
