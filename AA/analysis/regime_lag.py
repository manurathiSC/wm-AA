"""Ad-hoc (Manu, 2026-12-04, follow-up to outsell_anatomy.py).

Q1. Is the parent's drawdown in OUT-SELL weeks worse than in the other regimes, and is the drawdown
    the parent carries into an OUT-SELL spell made in the OUT-BUY weeks before it?
Q2. Does the three-index supertrend switch react late, both on the way out (the fall happens before
    the exit) and on the way back in (the rally happens before the re-entry)? Break the parent's
    return around each OUT episode into: fall before the exit, fall avoided after it, rally missed
    before re-entry, rally caught after re-entry.

Same inputs and conventions as outsell_anatomy.py (run it first: this reads its weekly_spans.csv).
Descriptive, post-hoc, seen data, no null, no chance claim.

    python analysis/regime_lag.py
"""
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import outsell_anatomy as oa  # noqa: E402

EV = oa.AA / "analysis" / "evidence" / "regime_lag"
EV.mkdir(parents=True, exist_ok=True)
SPANS = oa.OUT / "weekly_spans.csv"
REG = ["IN", "OUT-BUY", "OUT-SELL"]
EVENT_W = 20          # weeks either side of a switch event
R = {}


def decisions():
    w = pd.read_csv(SPANS)
    d = w[w.book == "SCMO_0003"].sort_values("trade_date").reset_index(drop=True)
    return w, d


def runs_of(arr, pred):
    return oa.runs(np.array([pred(x) for x in arr]))


_LEVELS = {}


def gold_cash_levels(b):
    """GOLDBEES and cash (LBES) levels on the book's sessions, W1 then W2 (same instruments, so no rescaling)."""
    if not _LEVELS:
        fr = [pd.read_csv(oa.AA / "tests" / "T16" / "evidence" / "headline" / w / "regime_basis_levels.csv")
              for w in ["w1", "w2"]]
        x = pd.concat(fr).drop_duplicates(["book", "date"], keep="last")
        for bb, g in x.groupby("book"):
            _LEVELS[bb] = g.set_index("date")[["GOLDBEES", "cash"]].sort_index()
    return _LEVELS[b]


def per_book(b, dec):
    nav = oa.chained(b, "hold_parent")
    dates = np.array(nav.index.tolist())
    j = oa.held_regime(dec, dates)
    reg = dec["regime"].values[j]
    v = nav.values
    lv = np.log(v)
    r = np.diff(lv)
    hr = reg[:-1]
    pk = np.maximum.accumulate(lv)
    du = np.diff(pk - lv)
    out = {"regime": [], "entry_split": [], "episodes": [], "chained": {}}

    # ---- Q1a: per-regime daily drawdown behaviour, normalised per session
    for g in REG:
        m = hr == g
        rr = r[m]
        out["regime"].append({
            "book": b, "regime": g, "sessions": int(m.sum()),
            "ann_return": float(np.exp(rr.mean() * 252) - 1),
            "ann_vol": float(rr.std() * np.sqrt(252)),
            "ann_downside": float(np.sqrt(np.mean(np.minimum(rr, 0) ** 2)) * np.sqrt(252)),
            "created_per_100": float(np.clip(du[m], 0, None).sum() / m.sum() * 100),
            "repaired_per_100": float(-np.clip(du[m], None, 0).sum() / m.sum() * 100),
            "new_low_share": float((du[m] > 1e-12).mean()),
            "worst_day": float(np.expm1(rr.min())),
            "days_below_m2": float((rr < np.log(0.98)).mean()),
        })
        # chained curve of only this regime's sessions: its own worst fall
        c = np.concatenate([[0.0], np.cumsum(rr)])
        out["chained"][g] = float(np.expm1((c - np.maximum.accumulate(c)).min()))

    # ---- Q1b: where the drawdown carried into each spell was made (peak -> entry, by regime)
    for g in REG:
        for a, z in oa.runs(reg == g):
            if a == 0:
                continue
            p = int(np.flatnonzero(lv[:a + 1] >= pk[a] - 1e-12)[-1])    # last session at the running peak
            seg_r, seg_h = r[p:a], hr[p:a]
            row = {"book": b, "regime": g, "entry": str(dates[a]), "peak": str(dates[p]),
                   "dd_at_entry_log": float(lv[a] - pk[a]),
                   "prev": reg[a - 1]}
            for h in REG:
                row[f"made_in_{h}"] = float(seg_r[seg_h == h].sum())
            out["entry_split"].append(row)

    # ---- stop-loss inside OUT-SELL (holding the parent as 80-par does): leave for cash (0 return,
    #      cash's ~0.1%/week ignored) for the rest of the spell once the parent is s below its entry level
    out["stops"] = []
    for n, (a, z) in enumerate(oa.runs(reg == "OUT-SELL"), start=1):
        z = min(z, len(v) - 1)
        seg = v[a:z + 1] / v[a]
        for s in [0.0, 0.03, 0.05, 0.08, 0.10]:
            if s == 0.0:
                path, hit = seg, False
            else:
                hitpos = np.flatnonzero(seg <= 1 - s)
                hit = len(hitpos) > 0
                path = seg.copy()
                if hit:
                    path[hitpos[0]:] = seg[hitpos[0]]
            out["stops"].append({"book": b, "spell": n, "start": str(dates[a]), "stop": s, "hit": bool(hit),
                                 "ret": float(path[-1] - 1),
                                 "worst": float((path / np.maximum.accumulate(path) - 1).min())})

    # ---- what the books and gold did while OUT (T16 rev1 rule NAVs at 20.8 bps; GOLDBEES / cash levels
    #      from T16's regime_basis_levels.csv; all on the parent's sessions)
    def lvl_run(run):
        x = oa.chained(b, run).reindex(dates).ffill().values
        return np.log(x)
    lvO, lvPar = lvl_run("80-orig"), lvl_run("80-par")
    lev = gold_cash_levels(b).reindex(dates).ffill()
    lvG, lvC = np.log(lev["GOLDBEES"].values), np.log(lev["cash"].values)
    rO, rPar, rG, rC = np.diff(lvO), np.diff(lvPar), np.diff(lvG), np.diff(lvC)

    # ---- Q2: OUT episodes (maximal runs of non-IN sessions) between IN spells
    out_runs = oa.runs(reg != "IN")
    in_runs = oa.runs(reg == "IN")
    for a, z in out_runs:
        prev_in = [x for x in in_runs if x[1] == a]
        next_in = [x for x in in_runs if x[0] == z]
        if not prev_in or z >= len(v) - 1:
            continue                                    # need an IN spell before and a re-entry inside the window
        ia = prev_in[0][0]
        p = ia + int(np.argmax(lv[ia:a + 1]))           # peak of the preceding IN spell (up to the exit)
        t = a + int(np.argmin(lv[a:z + 1]))             # lowest close while OUT
        nz = next_in[0][1] if next_in else len(v)
        q = z + int(np.argmax(lv[z:min(nz, len(v) - 1) + 1]))   # peak of the following IN spell
        seg_r, seg_h = r[a:z], hr[a:z]
        reb_r, reb_h = r[t:z], hr[t:z]
        out["episodes"].append({
            "book": b, "peak": str(dates[p]), "exit": str(dates[a]), "trough": str(dates[t]),
            "reentry": str(dates[z]), "next_peak": str(dates[q]),
            "out_sessions": z - a, "peak_to_exit_sessions": a - p, "trough_to_reentry_sessions": z - t,
            "fall_before_exit": float(lv[a] - lv[p]),          # given up while still IN (exit lag)
            "fall_avoided": float(lv[t] - lv[a]),               # fall after the exit (the switch's benefit)
            "rally_missed": float(lv[z] - lv[t]),               # rise from the OUT low to re-entry (re-entry lag)
            "rally_caught": float(lv[q] - lv[z]),               # rise after re-entry to the next IN peak
            "out_net": float(lv[z] - lv[a]),
            "out_in_OUT-SELL": float(seg_r[seg_h == "OUT-SELL"].sum()),
            "out_in_OUT-BUY": float(seg_r[seg_h == "OUT-BUY"].sum()),
            "missed_in_OUT-SELL": float(reb_r[reb_h == "OUT-SELL"].sum()),
            "missed_in_OUT-BUY": float(reb_r[reb_h == "OUT-BUY"].sum()),
            "path": "-".join(pd.Series(reg[a:z]).loc[lambda s: s != s.shift()].str.replace("OUT-", "").tolist()),
            # exit -> re-entry, log, split by the regime held: the parent (above), today's rule, 80-par, gold, cash
            **{f"{nm}_in_{g}": float(rr[a:z][seg_h == g].sum())
               for nm, rr in [("orig", rO), ("par", rPar), ("gold", rG), ("cash", rC)] for g in ["OUT-BUY", "OUT-SELL"]},
            "orig_out": float(lvO[z] - lvO[a]), "par_out": float(lvPar[z] - lvPar[a]),
            "gold_out": float(lvG[z] - lvG[a]),
        })
    return out


def event_paths(w, dec, kind):
    """Mean parent path (log, 0 at the event's trade session) from -EVENT_W to +EVENT_W weeks around
    each switch exit (IN -> OUT) or re-entry (OUT -> IN)."""
    reg = dec["regime"].values
    if kind == "exit":
        ev = [i for i in range(1, len(reg)) if reg[i] != "IN" and reg[i - 1] == "IN"]
    else:
        ev = [i for i in range(1, len(reg)) if reg[i] == "IN" and reg[i - 1] != "IN"]
    piv = w.pivot(index="span", columns="book", values="r").sort_index()
    mean_r = piv.mean(axis=1).values            # mean of the selected parents' weekly log returns
    rows = []
    for e in ev:
        lo, hi = e - EVENT_W, e + EVENT_W
        if lo < 0 or hi > len(mean_r):
            continue
        before = -np.cumsum(mean_r[lo:e][::-1])[::-1]      # level at week e-k relative to week e
        after = np.cumsum(mean_r[e:hi])
        path = np.concatenate([before, [0.0], after])        # index 0 = e-EVENT_W ... EVENT_W = event
        rows.append({"event": dec["decision_date"].iloc[e], "regime_to": reg[e], "regime_from": reg[e - 1],
                     "path": [float(x) for x in path]})
    return rows


def bucket_all(w):
    """Parent's per-week return in all OUT weeks, by regime x k and regime x laggard gap."""
    x = w[w.regime != "IN"].copy()
    x["gapb"] = pd.cut(x["binding_gap"], [-1, -0.10, -0.05, -0.02, 0.0],
                       labels=["more than 10% below", "5-10% below", "2-5% below", "within 2%"]).astype(str)
    res = {}
    for col in ["k", "gapb"]:
        t = x.groupby(["regime", col, "book"]).agg(r=("r", "sum"), n=("r", "size"),
                                                   up=("r", lambda s: float((s > 0).mean())),
                                                   worst=("r", "min")).reset_index()
        t = t.groupby(["regime", col]).agg(log=("r", "mean"), weeks=("n", "mean"), hit=("up", "mean"),
                                           worst=("worst", "mean")).reset_index()
        t["per_week_pct"] = (np.exp(t["log"] / t["weeks"]) - 1) * 100
        t["worst_week"] = np.expm1(t["worst"])
        res[col] = t
    return res


def weekly_loss_table(w):
    rows = []
    for (b, g), x in w.groupby(["book", "regime"]):
        rr = np.expm1(x["r"].values)
        q = np.sort(rr)[:max(1, int(round(0.05 * len(rr))))]
        rows.append({"book": b, "regime": g, "weeks": len(rr), "share_below_m3": float((rr < -0.03).mean()),
                     "share_below_m5": float((rr < -0.05).mean()), "worst_week": float(rr.min()),
                     "cvar5_week": float(q.mean()), "mean_week": float(rr.mean()),
                     "share_up": float((rr > 0).mean())})
    return pd.DataFrame(rows)


def make_view(w, dec, books, sel, write=False):
    """Every page figure for the parents in `sel` (all four -> their mean; one -> that parent)."""
    V = {}
    wv = w[w.book.isin(sel)]
    bs = {b: books[b] for b in sel}

    reg = pd.DataFrame([x for b in bs.values() for x in b["regime"]])
    reg_m = reg.groupby("regime").mean(numeric_only=True)
    reg_m["chained_worst_fall"] = pd.DataFrame({b: v["chained"] for b, v in bs.items()}).T.mean()
    wl = weekly_loss_table(wv)
    wl_m = wl.groupby("regime").mean(numeric_only=True)
    V["regime_daily"] = reg_m.reset_index().to_dict(orient="records")
    V["regime_weekly"] = wl_m.reset_index().to_dict(orient="records")

    es = pd.DataFrame([x for b in bs.values() for x in b["entry_split"]])
    esm = es.groupby(["regime", "entry"]).mean(numeric_only=True).reset_index()
    esm["prev"] = es.groupby(["regime", "entry"])["prev"].first().values
    agg = esm.groupby(["regime", "prev"]).agg(spells=("entry", "size"), dd=("dd_at_entry_log", "mean"),
                                              IN=("made_in_IN", "mean"), OB=("made_in_OUT-BUY", "mean"),
                                              OS=("made_in_OUT-SELL", "mean")).reset_index()
    V["entry_split"] = agg.to_dict(orient="records")

    ep = pd.DataFrame([x for b in bs.values() for x in b["episodes"]])
    epm = ep.groupby(["exit", "reentry"]).mean(numeric_only=True).reset_index()
    epm["path"] = ep.groupby(["exit", "reentry"])["path"].first().values
    for c in ["peak", "trough", "next_peak"]:
        epm[c] = ep.groupby(["exit", "reentry"])[c].agg(lambda s: s.mode().iloc[0]).values
    V["episodes"] = epm.to_dict(orient="records")
    tot = epm[["fall_before_exit", "fall_avoided", "rally_missed", "rally_caught", "out_net",
               "out_in_OUT-SELL", "out_in_OUT-BUY", "missed_in_OUT-SELL", "missed_in_OUT-BUY",
               "orig_out", "par_out", "gold_out"] +
              [f"{nm}_in_{g}" for nm in ["orig", "par", "gold", "cash"] for g in ["OUT-BUY", "OUT-SELL"]]].sum()
    V["episode_totals"] = tot.to_dict()
    V["episode_counts"] = {"n": int(len(epm)), "out_net_positive": int((epm.out_net > 0).sum()),
                           "median_peak_to_exit_sessions": float(epm.peak_to_exit_sessions.median()),
                           "median_trough_to_reentry_sessions": float(epm.trough_to_reentry_sessions.median()),
                           "exit_lag_share": float(tot.fall_before_exit / (tot.fall_before_exit + tot.fall_avoided)),
                           "reentry_lag_share": float(tot.rally_missed / (tot.rally_missed + tot.rally_caught))}

    for kind in ["exit", "reentry"]:
        V[f"event_{kind}"] = event_paths(wv, dec, kind)

    bk = bucket_all(wv)
    V["out_buckets"] = {k: t.to_dict(orient="records") for k, t in bk.items()}

    st = pd.DataFrame([x for b in bs.values() for x in b["stops"]])
    sm = st.groupby(["stop", "spell", "start"]).agg(ret=("ret", "mean"), worst=("worst", "mean"),
                                                    hit=("hit", "mean")).reset_index()
    stot = st.groupby(["stop", "book"]).agg(growth=("ret", lambda x: float(np.prod(1 + x) - 1)),
                                            worst=("worst", "min"), stops=("hit", "sum")).groupby("stop").mean()
    V["stoploss"] = stot.reset_index().to_dict(orient="records")

    if write:   # the all-books CSVs (the mean view's inputs and results)
        reg.to_csv(EV / "regime_daily_by_book.csv", index=False)
        wl.to_csv(EV / "regime_weekly_by_book.csv", index=False)
        es.to_csv(EV / "entry_dd_split_by_book.csv", index=False)
        esm.to_csv(EV / "entry_dd_split.csv", index=False)
        ep.to_csv(EV / "out_episodes_by_book.csv", index=False)
        epm.to_csv(EV / "out_episodes.csv", index=False)
        for k, t in bk.items():
            t.to_csv(EV / f"out_weeks_by_{k}.csv", index=False)
        st.to_csv(EV / "outsell_stoploss_by_book.csv", index=False)
        sm.to_csv(EV / "outsell_stoploss.csv", index=False)
        print("== per-regime daily\n", reg_m.round(4).to_string())
        print("\n== per-regime weekly\n", wl_m.round(4).to_string())
        print("\n== drawdown carried into each spell (log)\n", agg.round(4).to_string())
        print("\n== OUT episode totals (log)\n", tot.round(3).to_string(), "\n", V["episode_counts"])
        print("\n== stop-loss inside OUT-SELL\n", stot.round(4).to_string())
    return V


def main():
    w, dec = decisions()
    books = {b: per_book(b, dec) for b in oa.BOOKS}
    mean_view = make_view(w, dec, books, oa.BOOKS, write=True)
    R.update(mean_view)                     # top level = the mean of the four parents
    R["views"] = {"mean": mean_view}
    for b in oa.BOOKS:
        R["views"][b] = make_view(w, dec, books, [b])
        c = R["views"][b]["episode_counts"]
        print(f"{b}: exit lag {c['exit_lag_share']:.2f}, re-entry lag {c['reentry_lag_share']:.2f}, "
              f"OUT net {R['views'][b]['episode_totals']['out_net']:.2f}")
    (EV / "summary.json").write_text(json.dumps(R, indent=1, default=str))


if __name__ == "__main__":
    main()
