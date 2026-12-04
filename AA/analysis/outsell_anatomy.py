"""Ad-hoc (Manu, 2026-12-04): anatomy of the OUT-SELL regime.

Questions
  1. How often is an OUT-SELL spell followed by IN, and how often by OUT-BUY? What flips it out
     (the last index turning BUY, or gold turning BUY), and which index is the last hold-out?
  2. Inside an OUT-SELL spell, is there a drawdown phase followed by a momentum (recovery) phase,
     and which part carries the parent's OUT-SELL return? This reconciles T16's inference page
     (OUT-SELL has many drawdown days) with reports/parent_out_decision (the parent did well in
     OUT-SELL).

Inputs (all approved, or derived from approved data by completed tests)
  - T16 rev1 evidence: tests/T16/evidence/rev1/{w1,w2}/decisions.csv and daily_nav.csv
    (hold_parent, hold_<index>, eq3_index_basket; 0 bps; W1 rebuilt parents, W2 published NAVs).
  - D03 Master signals to 2026-11-20 (Historical Data/extended_2026-11-20/Master/), D24c MAUc1
    weekly to 2026-11-20. Used for the supertrend band (ST) of each index and for the longer
    regime history 2011-11-25 -> 2026-11-20 (Smallcap 100 signal rows usable from 2011-11-25).

Conventions
  - Weekly regime as T16: IN = all three index SIGNs BUY; OUT-BUY / OUT-SELL by the MAUc1 SIGN.
  - Session attribution as T16 regime_basis (E13): the return of session i belongs to the regime
    held at the close of session i-1 (the latest decision traded on or before it).
  - Gap to band of an index on SELL = Index / ST - 1 (negative; it flips to BUY when the weekly
    close goes above ST, the upper band). "Binding gap" = the most negative gap among the indices
    on SELL, i.e. the index furthest from turning BUY.
  - Descriptive, post-hoc, seen data, no null, no chance claim.

    python analysis/outsell_anatomy.py
"""
import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

AA = Path(__file__).resolve().parents[1]
T16 = AA / "tests" / "T16" / "evidence" / "rev1"
HD = AA / "Historical Data" / "extended_2026-11-20"
OUT = AA / "analysis" / "evidence" / "outsell_anatomy"
OUT.mkdir(parents=True, exist_ok=True)
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
IDX = ["Nifty100", "MC100", "SC100"]
NAME = {"Nifty100": "Nifty 100", "MC100": "Midcap 100", "SC100": "Smallcap 100"}
SC100_FROM = "2011-11-25"
RESULTS = {}


# ---------------------------------------------------------------- weekly signals
def load_master():
    m = {}
    for i in IDX:
        x = pd.read_excel(HD / "Master" / f"Master_{i}.xlsx")[["Date", "SIGN", "ST", "Index"]]
        x["Date"] = pd.to_datetime(x["Date"])
        m[i] = x.dropna(subset=["SIGN"]).sort_values("Date").reset_index(drop=True)
    g = pd.read_csv(HD / "MAUc1_from_2003" / "mauc1_supertrend_weekly_extended.csv")
    g["Date"] = pd.to_datetime(g["review"])
    m["MAUc1"] = g.dropna(subset=["SIGN"])[["Date", "SIGN", "ST", "close"]].rename(
        columns={"close": "Index"}).sort_values("Date").reset_index(drop=True)
    return m


def asof(m, dates):
    """Latest Master row on or before each decision date, for every signal."""
    d = pd.DataFrame({"decision_date": pd.to_datetime(dates)}).sort_values("decision_date")
    for k, x in m.items():
        y = x.rename(columns={"Date": f"date_{k}", "SIGN": f"sign_{k}", "ST": f"st_{k}", "Index": f"close_{k}"})
        d = pd.merge_asof(d, y, left_on="decision_date", right_on=f"date_{k}", direction="backward")
    return d


def add_regime(d):
    buy = np.column_stack([(d[f"sign_{i}"] == "BUY").values for i in IDX])
    d["k"] = buy.sum(axis=1)
    d["regime"] = np.where(d["k"] == 3, "IN", np.where(d["sign_MAUc1"] == "BUY", "OUT-BUY", "OUT-SELL"))
    for i in IDX:
        d[f"gap_{i}"] = d[f"close_{i}"] / d[f"st_{i}"] - 1
    sell_gaps = np.where(~buy, np.column_stack([d[f"gap_{i}"] for i in IDX]), np.nan)
    d["binding_gap"] = np.nanmin(np.where(np.isnan(sell_gaps), np.inf, sell_gaps), axis=1)
    d.loc[d["k"] == 3, "binding_gap"] = np.nan
    d["binding_idx"] = [IDX[int(j)] if np.isfinite(r[j]) else None
                        for r, j in zip(np.where(np.isnan(sell_gaps), np.inf, sell_gaps),
                                        np.argmin(np.where(np.isnan(sell_gaps), np.inf, sell_gaps), axis=1))]
    d.loc[d["k"] == 3, "binding_idx"] = None
    return d


def t16_decisions():
    fr = []
    for w in ["w1", "w2"]:
        x = pd.read_csv(T16 / w / "decisions.csv")
        x = x[x.book == "SCMO_0003"][["decision_date", "trade_date", "regime", "k"]].assign(window=w)
        fr.append(x)
    w1, w2 = fr
    # W1's last decision (2019-01-02) is not traded; W2 starts with the same date.
    assert w1.iloc[-1]["decision_date"] == w2.iloc[0]["decision_date"] == "2019-01-02"
    assert w1.iloc[-1]["regime"] == w2.iloc[0]["regime"]
    d = pd.concat([w1.iloc[:-1], w2]).reset_index(drop=True)
    return d


# ---------------------------------------------------------------- spells
def spells(d):
    """Run-length spells of the weekly regime with entry / exit causes."""
    r = d["regime"].values
    out, a = [], 0
    for z in range(1, len(r) + 1):
        if z == len(r) or r[z] != r[a]:
            s = {"regime": r[a], "first": d["decision_date"].iloc[a].strftime("%Y-%m-%d"),
                 "last": d["decision_date"].iloc[z - 1].strftime("%Y-%m-%d"), "weeks": z - a,
                 "a": a, "z": z,
                 "prev": r[a - 1] if a > 0 else None, "next": r[z] if z < len(r) else None}
            if a > 0:
                s["entry_flips"] = [f"{k}->{d[f'sign_{k}'].iloc[a]}" for k in IDX + ["MAUc1"]
                                    if d[f"sign_{k}"].iloc[a] != d[f"sign_{k}"].iloc[a - 1]]
            if z < len(r):
                s["exit_flips"] = [f"{k}->{d[f'sign_{k}'].iloc[z]}" for k in IDX + ["MAUc1"]
                                   if d[f"sign_{k}"].iloc[z] != d[f"sign_{k}"].iloc[z - 1]]
            kp = d["k"].iloc[a:z].tolist()
            s["k_path"] = "-".join(str(v) for i, v in enumerate(kp) if i == 0 or v != kp[i - 1])
            s["k_at_exit"] = int(d["k"].iloc[z - 1])
            s["max_k"] = int(max(kp))
            out.append(s)
            a = z
    return out


def transition_table(sp):
    rows = {}
    for s in sp:
        if s["next"] is None or s["prev"] is None and False:
            continue
        rows.setdefault(s["regime"], {}).setdefault(s["next"], 0)
        rows[s["regime"]][s["next"]] += 1
    return rows


def path_to_in(sp):
    """For each completed OUT-SELL spell: does the book reach IN directly or via OUT-BUY, and how long."""
    res = []
    for n, s in enumerate(sp):
        if s["regime"] != "OUT-SELL" or s["next"] is None:
            continue
        weeks_out = s["weeks"]
        path = ["OUT-SELL"]
        m = n + 1
        while m < len(sp) and sp[m]["regime"] != "IN":
            path.append(sp[m]["regime"])
            weeks_out += sp[m]["weeks"]
            m += 1
        res.append({"first": s["first"], "direct": s["next"] == "IN", "path": " > ".join(path) + (" > IN" if m < len(sp) else " (open)"),
                    "weeks_to_IN_from_entry": weeks_out if m < len(sp) else None,
                    "reached_IN": m < len(sp)})
    return res


def spell_summary(sp, d, label):
    os_ = [s for s in sp if s["regime"] == "OUT-SELL"]
    done = [s for s in os_ if s["next"] is not None]
    trans = transition_table(sp)
    # exit cause for OUT-SELL
    exit_cause = {}
    holdout = {}
    for s in done:
        flips = s["exit_flips"]
        idx_buy = [f.split("->")[0] for f in flips if f.split("->")[0] in IDX and f.endswith("BUY")]
        gold_buy = "MAUc1->BUY" in flips
        if s["next"] == "IN":
            c = "last index turned BUY" + (" (gold also turned BUY)" if gold_buy else "")
            for i in idx_buy:
                holdout[i] = holdout.get(i, 0) + 1
        else:
            c = "gold turned BUY" + (" (an index also flipped)" if any(f.split("->")[0] in IDX for f in flips) else "")
        exit_cause[c] = exit_cause.get(c, 0) + 1
        s["exit_cause"] = c
        s["exit_index"] = idx_buy
    entry = {}
    for s in os_:
        if s["prev"] is None:
            s["entry_cause"] = "window start"
        elif s["prev"] == "IN":
            s["entry_cause"] = "an index turned SELL (from IN)"
        else:
            s["entry_cause"] = "gold turned SELL (from OUT-BUY)"
        entry[s["entry_cause"]] = entry.get(s["entry_cause"], 0) + 1
    # entry x exit
    ex = {}
    for s in done:
        key = f"{s['prev']} > OUT-SELL > {s['next']}"
        ex[key] = ex.get(key, 0) + 1
    p2i = path_to_in(sp)
    # base rate: among completed OUT spells of either flavour, share that go straight to IN
    out = {
        "label": label, "weeks": int(len(d)),
        "first": d["decision_date"].iloc[0].strftime("%Y-%m-%d"),
        "last": d["decision_date"].iloc[-1].strftime("%Y-%m-%d"),
        "regime_weeks": d["regime"].value_counts().to_dict(),
        "n_spells": {g: sum(s["regime"] == g for s in sp) for g in ["IN", "OUT-BUY", "OUT-SELL"]},
        "transitions": trans, "os_exit_cause": exit_cause, "os_last_holdout": holdout,
        "os_entry_cause": entry, "os_entry_exit": ex,
        "os_k_at_exit_to_IN": pd.Series([s["k_at_exit"] for s in done if s["next"] == "IN"]).value_counts().to_dict(),
        "os_k_path_to_IN": [s["k_path"] for s in done if s["next"] == "IN"],
        "os_path_to_IN": p2i,
        "os_weeks": [s["weeks"] for s in os_],
        "ob_weeks": [s["weeks"] for s in sp if s["regime"] == "OUT-BUY"],
    }
    return out


# ---------------------------------------------------------------- daily paths
_NAV_CACHE = {}


def load_nav(w):
    if w not in _NAV_CACHE:
        n = pd.read_csv(T16 / w / "daily_nav.csv", usecols=["book", "date", "cost_bps", "run", "nav"])
        # hold_* and eq3 runs are stored at 20.8 only; they never trade after the free first fill
        _NAV_CACHE[w] = n[n.cost_bps == 20.8]
    return _NAV_CACHE[w]


def chained(book, run):
    parts = []
    for w in ["w1", "w2"]:
        n = load_nav(w)
        parts.append(n[(n.book == book) & (n.run == run)].set_index("date")["nav"])
    w1, w2 = parts
    s2 = w2.index[0]
    base = w1.loc[s2] if s2 in w1.index else w1.iloc[-1]
    w2 = w2 * base / w2.iloc[0]
    return pd.concat([w1[w1.index < s2], w2])


def held_regime(dec, dates):
    td = pd.to_datetime(dec["trade_date"]).values
    s = pd.to_datetime(pd.Series(dates)).values
    j = np.searchsorted(td, s, side="right") - 1
    return np.clip(j, 0, None)


def runs(mask):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def daily_analysis(dec):
    """Per book: OUT-SELL spells on sessions, trough split, felt vs created drawdown."""
    rows, dd_rows, week_rows = [], [], []
    for b in BOOKS:
        nav = chained(b, "hold_parent")
        eq3 = chained(b, "eq3_index_basket").reindex(nav.index).ffill()
        dates = nav.index.tolist()
        j = held_regime(dec, dates)            # decision governing the close of each session
        reg = dec["regime"].values[j]
        v = nav.values
        lv = np.log(v)
        pk = np.maximum.accumulate(lv)
        ddv = np.exp(lv - pk) - 1
        r = np.diff(lv)                         # log return of session i+1, held at close i
        hr = reg[:-1]
        du = np.diff(pk - lv)                   # change in underwater depth (log)
        under = (pk - lv)[1:] > 1e-12           # session ends below the running peak
        for g in ["IN", "OUT-BUY", "OUT-SELL"]:
            m = hr == g
            dd_rows.append({
                "book": b, "regime": g, "sessions": int(m.sum()),
                "log_return": float(r[m].sum()),
                "underwater_share": float(under[m].mean()),
                "new_low_share": float((du[m] > 1e-12).mean()),
                "created_dd": float(np.clip(du[m], 0, None).sum()),
                "repaired_dd": float(-np.clip(du[m], None, 0).sum()),
                "felt_share": float((ddv[1:][m] ** 2).sum() / (ddv[1:] ** 2).sum()),
                "avg_depth": float(ddv[1:][m].mean()),
                "underwater_and_rising": float((under[m] & (r[m] > 0)).mean()),
            })
        # OUT-SELL spells: sessions a+1..z belong to the spell (NAV path v[a..z])
        spell_no = 0
        for a, z in runs(reg == "OUT-SELL"):
            if z >= len(v):
                z = len(v) - 1
            if z <= a:
                continue
            spell_no += 1
            seg = v[a:z + 1]
            t = int(np.argmin(seg))
            e = eq3.values[a:z + 1]
            te = int(np.argmin(e))
            # the regime run that follows (parent over it), e.g. the OUT-BUY spell after an OUT-SELL exit
            z2 = z
            while z2 < len(v) - 1 and reg[z2] == reg[z]:
                z2 += 1
            rows.append({
                "book": b, "spell": spell_no, "first_decision": dec["decision_date"].iloc[j[a]].strftime("%Y-%m-%d"),
                "next_regime": reg[z] if z < len(v) - 1 else None,
                "next_ret": v[z2] / v[z] - 1 if z < len(v) - 1 else np.nan,
                "next_sessions": z2 - z,
                "start": dates[a], "end": dates[z],
                "sessions": z - a, "trough": dates[a + t],
                "ret": seg[-1] / seg[0] - 1,
                "fall_sessions": t, "fall": seg[t] / seg[0] - 1,
                "recovery_sessions": z - a - t, "recovery": seg[-1] / seg[t] - 1,
                "dd_at_entry": float(ddv[a]), "dd_at_exit": float(ddv[z]),
                "deepest_dd_in_spell": float(ddv[a:z + 1].min()),
                "eq3_ret": e[-1] / e[0] - 1, "eq3_fall": e[te] / e[0] - 1, "eq3_recovery": e[-1] / e[te] - 1,
                "eq3_fall_sessions": te,
            })
        # weekly spans: decision j governs sessions whose return belongs to it
        span = j[:-1]
        wk = pd.DataFrame({"span": span, "r": r, "reg": hr}).groupby("span").agg(r=("r", "sum"), n=("r", "size"))
        wk["book"] = b
        week_rows.append(wk.reset_index())
    return pd.DataFrame(rows), pd.DataFrame(dd_rows), pd.concat(week_rows)


# ---------------------------------------------------------------- main
def main():
    m = load_master()
    dec = t16_decisions()
    sig = asof(m, dec["decision_date"])
    sig = add_regime(sig)
    dec["decision_date"] = pd.to_datetime(dec["decision_date"])
    dec = dec.merge(sig, on="decision_date", suffixes=("", "_rb"))
    mism = int((dec["regime"] != dec["regime_rb"]).sum() + (dec["k"] != dec["k_rb"]).sum())
    print(f"rebuilt regime vs T16 on {len(dec)} decisions 2014-09-01 -> 2026-11-20: {mism} mismatches")
    assert mism == 0
    RESULTS["rebuild_check"] = {"decisions": int(len(dec)), "mismatches": mism}

    # longer history: decision dates = Nifty 100 Master weeks from 2011-11-25
    ld = m["Nifty100"].loc[m["Nifty100"]["Date"] >= SC100_FROM, "Date"]
    ld = ld[ld <= dec["decision_date"].max()]
    long = add_regime(asof(m, ld))
    ov = long.merge(dec[["decision_date", "regime"]], on="decision_date", suffixes=("", "_t16"))
    lm = int((ov["regime"] != ov["regime_t16"]).sum())
    print(f"long history on T16 dates: {len(ov)} shared weeks, {lm} regime mismatches")
    RESULTS["long_overlap"] = {"shared_weeks": int(len(ov)), "mismatches": lm}

    sp16 = spells(dec)
    spl = spells(long)
    RESULTS["t16"] = spell_summary(sp16, dec, "2014-09-01 -> 2026-11-20 (T16 decisions)")
    RESULTS["long"] = spell_summary(spl, long, "2011-11-25 -> 2026-11-20 (Master + MAUc1 rebuild)")
    pd.DataFrame([{k: (", ".join(v) if isinstance(v, list) else v) for k, v in s.items() if k not in ("a", "z")}
                  for s in spl]).to_csv(OUT / "spells_2011_2026.csv", index=False)
    pd.DataFrame([{k: (", ".join(v) if isinstance(v, list) else v) for k, v in s.items() if k not in ("a", "z")}
                  for s in sp16]).to_csv(OUT / "spells_2014_2026.csv", index=False)

    # weekly feature table for OUT-SELL weeks (T16 window)
    dec = dec.sort_values("trade_date").reset_index(drop=True)
    dec["spell_id"] = (dec["regime"] != dec["regime"].shift()).cumsum()
    g = dec.groupby("spell_id")
    dec["wk_in_spell"] = g.cumcount() + 1
    dec["spell_weeks"] = g["regime"].transform("size")
    dec["wk_to_exit"] = dec["spell_weeks"] - dec["wk_in_spell"] + 1     # 1 = last week of the spell
    nxt = {s["first"]: s["next"] for s in sp16}
    prv = {s["first"]: s["prev"] for s in sp16}
    first_of = g["decision_date"].transform("first").dt.strftime("%Y-%m-%d")
    dec["spell_next"] = first_of.map(nxt)
    dec["spell_prev"] = first_of.map(prv)
    # gap change over the week for the index that is binding now (its own gap a week earlier)
    prev_gap = np.full(len(dec), np.nan)
    for n in range(1, len(dec)):
        bi = dec["binding_idx"].iloc[n]
        if isinstance(bi, str):
            prev_gap[n] = dec[f"gap_{bi}"].iloc[n - 1]
    dec["binding_gap_prev"] = prev_gap
    dec["first_week"] = dec["wk_in_spell"] == 1

    spl_daily, ddtab, wk = daily_analysis(dec)
    wk = wk.merge(dec.reset_index().rename(columns={"index": "span"}), on="span")
    wk.to_csv(OUT / "weekly_spans.csv", index=False)
    spl_daily.to_csv(OUT / "outsell_spells_daily.csv", index=False)
    ddtab.to_csv(OUT / "drawdown_by_regime.csv", index=False)

    RESULTS["drawdown_by_regime_mean"] = ddtab.groupby("regime").mean(numeric_only=True).round(4).to_dict(orient="index")

    # spell table: mean of four books
    sm = spl_daily.groupby(["spell", "first_decision", "start", "end"]).mean(numeric_only=True).reset_index()
    assert spl_daily.groupby("spell")["first_decision"].nunique().max() == 1   # spells align across books
    att = {s["first"]: s for s in sp16 if s["regime"] == "OUT-SELL"}
    dd_ = dec.set_index(dec["decision_date"].dt.strftime("%Y-%m-%d"))
    for c in ["prev", "next", "weeks", "k_path", "entry_cause", "exit_cause"]:
        sm[c] = [att[f].get(c) for f in sm["first_decision"]]
    sm["exit_index"] = [", ".join(NAME[i] for i in att[f].get("exit_index", [])) for f in sm["first_decision"]]
    sm["entry_binding_idx"] = [NAME.get(dd_.loc[f, "binding_idx"], "") for f in sm["first_decision"]]
    sm["entry_binding_gap"] = [dd_.loc[f, "binding_gap"] for f in sm["first_decision"]]
    sm["entry_sells"] = [", ".join(NAME[i] for i in IDX if dd_.loc[f, f"sign_{i}"] == "SELL") for f in sm["first_decision"]]
    sm.to_csv(OUT / "outsell_spell_table.csv", index=False)
    RESULTS["spells_mean"] = sm.round(4).to_dict(orient="records")
    # spell types by where the trough fell (hindsight): at / near the start vs inside the spell
    sm["type"] = np.where(sm["fall"] > -0.01, "trough at entry (pure recovery)", "fell further inside the spell")
    ty = sm.groupby("type").agg(spells=("spell", "size"), weeks=("weeks", "sum"),
                                mean_ret=("ret", "mean"), mean_dd_at_entry=("dd_at_entry", "mean"),
                                mean_fall=("fall", "mean"), mean_recovery=("recovery", "mean"),
                                to_IN=("next", lambda s: int((s == "IN").sum())),
                                from_IN=("prev", lambda s: int((s == "IN").sum())))
    ty.to_csv(OUT / "spell_types.csv")
    RESULTS["spell_types"] = ty.round(4).reset_index().to_dict(orient="records")
    print("\n== spell types\n" + ty.round(3).to_string())
    nx = sm.groupby("next").agg(spells=("spell", "size"), os_ret=("ret", "mean"),
                                next_ret=("next_ret", "mean"), next_sessions=("next_sessions", "mean"))
    RESULTS["after_exit"] = nx.round(4).reset_index().to_dict(orient="records")
    print("\n== what the parent did in the regime after the OUT-SELL spell\n" + nx.round(3).to_string())

    tot = spl_daily.groupby("book").agg(
        ret=("ret", lambda x: float(np.exp(np.log1p(x).sum()) - 1)),
        fall=("fall", lambda x: float(np.exp(np.log1p(x).sum()) - 1)),
        rec=("recovery", lambda x: float(np.exp(np.log1p(x).sum()) - 1)),
        fall_sess=("fall_sessions", "sum"), rec_sess=("recovery_sessions", "sum"),
        n=("spell", "size"))
    RESULTS["trough_split_by_book"] = tot.round(4).to_dict(orient="index")

    # bucketed OUT-SELL week returns (mean over four books of the summed log return)
    os_w = wk[wk["reg"] == "OUT-SELL"].copy() if "reg" in wk else wk[wk["regime"] == "OUT-SELL"].copy()

    def bucket(col, bins=None, labels=None, fn=None):
        x = os_w.copy()
        if fn is not None:
            x["b"] = fn(x)
        else:
            x["b"] = pd.cut(x[col], bins=bins, labels=labels)
        t = x.groupby(["b", "book"], observed=True).agg(r=("r", "sum"), weeks=("r", "size"),
                                                        up=("r", lambda s: float((s > 0).mean())))
        t = t.groupby("b", observed=True).agg(log_ret=("r", "mean"), weeks=("weeks", "mean"), hit=("up", "mean"))
        t["per_week_pct"] = (np.exp(t["log_ret"] / t["weeks"]) - 1) * 100
        t["share_of_os_logret"] = t["log_ret"] / t["log_ret"].sum()
        return t.round(4)

    B = {}
    B["k"] = bucket("k", fn=lambda x: x["k"].astype(str))
    B["binding_gap"] = bucket("binding_gap", bins=[-1, -0.10, -0.05, -0.02, 0.0],
                              labels=["more than 10% below band", "5-10% below", "2-5% below", "within 2%"])
    B["wk_to_exit"] = bucket("wk_to_exit", fn=lambda x: pd.cut(x["wk_to_exit"], [0, 1, 2, 4, 8, 100],
                                                               labels=["last week", "2nd last", "3rd-4th last", "5th-8th last", "earlier"]).astype(str))
    B["wk_in_spell"] = bucket("wk_in_spell", fn=lambda x: pd.cut(x["wk_in_spell"], [0, 1, 2, 4, 8, 100],
                                                                 labels=["1st week", "2nd", "3rd-4th", "5th-8th", "9th+"]).astype(str))
    B["exit_to"] = bucket("spell_next", fn=lambda x: x["spell_next"].fillna("open").astype(str))
    B["entry_from"] = bucket("spell_prev", fn=lambda x: x["spell_prev"].fillna("start").astype(str))
    B["binding_idx"] = bucket("binding_idx", fn=lambda x: x["binding_idx"].astype(str))
    B["gap_moving"] = bucket("x", fn=lambda x: np.where(
        x["first_week"], "1st week of spell",
        np.where(x["binding_gap"] > x["binding_gap_prev"], "laggard rose toward band last week",
                 "laggard fell further last week")))
    # the same splits, window by window, as a stability check
    os_all = os_w
    for wname, lo, hi in [("W1", "2014-09-01", "2019-01-02"), ("W2", "2019-01-02", "2026-12-31")]:
        os_w = os_all[(os_all["trade_date"] >= lo) & (os_all["trade_date"] < hi)]
        B[f"k_{wname}"] = bucket("k", fn=lambda x: x["k"].astype(str))
        B[f"wk_in_spell_{wname}"] = bucket("wk_in_spell", fn=lambda x: pd.cut(x["wk_in_spell"], [0, 2, 4, 100],
                                                                             labels=["weeks 1-2", "weeks 3-4", "week 5+"]).astype(str))
        B[f"binding_gap_{wname}"] = bucket("binding_gap", bins=[-1, -0.05, -0.02, 0.0],
                                           labels=["more than 5% below band", "2-5% below", "within 2%"])
    os_w = os_all
    for k, v in B.items():
        v.to_csv(OUT / f"bucket_{k}.csv")
    RESULTS["buckets"] = {k: v.reset_index().to_dict(orient="records") for k, v in B.items()}

    (OUT / "summary.json").write_text(json.dumps(RESULTS, indent=1, default=str))
    print(json.dumps({k: RESULTS[k] for k in ["t16", "long"]}, indent=1, default=str)[:20000])
    for k, v in B.items():
        print("\n==", k)
        print(v.to_string())
    print("\n== drawdown by regime (mean of books)")
    print(ddtab.groupby("regime").mean(numeric_only=True).round(4).to_string())
    print("\n== trough split by book")
    print(tot.round(4).to_string())
    print("\n== spells (mean of books)")
    print(sm.round(3).to_string())


if __name__ == "__main__":
    main()
