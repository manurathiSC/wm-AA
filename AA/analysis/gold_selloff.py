"""Ad-hoc study (Manu, chat 2026-11-25): gold's 2026 sell-off while the AA rule is OUT of equity and gold is SELL.

    python analysis/gold_selloff.py          # writes analysis/evidence/gold_selloff/

Version 2 (Manu, chat 2026-11-26): every STATISTIC is computed on MAUc1 DAILY closes. Version 1 (commits d6b3531,
9db6a56) used the Friday close of each week. Only the supertrend SIGN stays weekly (it is a weekly signal).

Questions
  1. How large is the current fall, in % and in sigma units of gold's own volatility?
  2. When did falls like it happen before (2003-2026), and what did gold do next (4, 13, 26, 52 weeks)?
  3. What did the MAUc1 signal and Indian equities do after those falls?

Descriptive only: no null, no pre-registration, thresholds shown as a sweep, overlapping events de-clustered.
Every input is an APPROVED row of data/APPROVED_DATA.md (as of 2026-11-26):
  gold    D24c MAUc1 cleaned daily 2003-11-10 -> 2026-11-20 (MCX gold futures, continuous, Rs/10 g; Manu's export,
          then Postgres ohlcv_eikon_futures from 2026-11-12). Two corrupt bars in that file are left out here, not
          edited in it (see clean_daily). GOLDBEES is used only for the peak-to-last comparison.
  signal  D24c MAUc1 weekly supertrend (SIGN, ST) to 2026-11-20. A daily date takes the latest weekly review on or before it.
  equity  D25 + D25d Nifty 100 / Midcap 100 / Smallcap 100 daily closes; D03 (2026-11-20) weekly SIGNs
          (Smallcap 100 signal used only from 2011-11-25, prices only from 2011-10-03: rule 7)
The last data date is Friday 2026-11-20.

Time is measured in calendar weeks so the daily and weekly versions read alike: a "k-week" move runs from the last
session on or before (t - 7k days) to the session t. MCX also traded Saturdays until about 2013, so a week holds 5-6 sessions.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AA / "analysis"))
from approved_data import require  # noqa: E402

OUT = AA / "analysis" / "evidence" / "gold_selloff"
LAST = pd.Timestamp("2026-11-20")
SC_PRICE_FROM, SC_SIGN_FROM = pd.Timestamp("2011-10-03"), pd.Timestamp("2011-11-25")
HD = AA / "Historical Data"
F = dict(
    mau=HD / "extended_2026-11-20/MAUc1_from_2003/mauc1_daily_clean_extended.csv",
    mau_w=HD / "extended_2026-11-20/MAUc1_from_2003/mauc1_supertrend_weekly_extended.csv",
    gb=AA / "analysis/cache/why_gold_ohlc_eikon_extended_2026-11-23.parquet",
    **{f"px_{n}_old": HD / f"extended_2026-11-12/index_daily_pre2019/{n}_daily_ohlcv.csv" for n in ("Nifty100", "MC100", "SC100")},
    **{f"px_{n}_new": HD / f"extended_2026-11-20/index_daily_2019_2026/{n}_daily_ohlcv.csv" for n in ("Nifty100", "MC100", "SC100")},
    **{f"sig_{n}": HD / f"extended_2026-11-20/Master/Master_{n}.xlsx" for n in ("Nifty100", "MC100", "SC100")},
)
KS = (1, 2, 4, 8, 13, 26)               # window lengths, in weeks
HORIZONS = [4, 13, 26, 52]              # forward horizons, in weeks
COOLDOWN = 26                           # weeks
VOLWIN = 364                            # calendar days of history the volatility is measured over (52 weeks)
D = np.timedelta64(1, "D")


def clean_daily(mau: pd.Series):
    """Leave out bars that are not prices. The approved file is not edited; the two rows are skipped here.
    (a) a close of 0 or less; (b) a close that jumps more than 25% away from the session before and back the session after."""
    drops = []
    bad = mau.index[mau <= 0]
    for d in bad:
        drops.append({"date": str(d.date()), "close": float(mau[d]), "why": "close of 0"})
    m = mau.drop(bad)
    lp = np.log(m)
    jin, jout = lp.diff(), lp.shift(-1) - lp
    junk = m.index[(jin.abs() > 0.25) & (jout.abs() > 0.25) & (np.sign(jin) != np.sign(jout))]
    for d in junk:
        drops.append({"date": str(d.date()), "close": float(m[d]), "why": "jumps more than 25% away from the session before and back the session after"})
    return m.drop(junk), drops


def load():
    for p in F.values():
        require(p)
    raw = pd.read_csv(F["mau"], parse_dates=["date"]).set_index("date")["close"].astype(float)
    mau, drops = clean_daily(raw)
    mau = mau[mau.index <= LAST]
    gb = pd.read_parquet(F["gb"]).assign(date=lambda d: pd.to_datetime(d["date"])).set_index("date")["close"].astype(float)
    sw = pd.read_csv(F["mau_w"], parse_dates=["review"]).set_index("review")["SIGN"]
    eq, sig = {}, {}
    for n in ("Nifty100", "MC100", "SC100"):
        a = pd.read_csv(F[f"px_{n}_old"], parse_dates=["date"]).set_index("date")["close"]
        b = pd.read_csv(F[f"px_{n}_new"], parse_dates=["date"]).set_index("date")["close"]
        s = pd.concat([a[a.index < b.index.min()], b]).astype(float)
        if n == "SC100":
            s = s[s.index >= SC_PRICE_FROM]
        eq[n] = s[s.index <= LAST]
        m = pd.read_excel(F[f"sig_{n}"], parse_dates=["Date"]).set_index("Date")["SIGN"]
        if n == "SC100":
            m = m[m.index >= SC_SIGN_FROM]
        sig[n] = m
    return mau, drops, gb, sw, eq, sig


def asof(s: pd.Series, t):
    x = s[s.index <= t]
    return x.iloc[-1] if len(x) else None


def pos_back(d: np.ndarray, days: int) -> np.ndarray:
    """For every session, the index of the last session on or before (date - days); -1 if there is none."""
    return np.searchsorted(d, d - days * D, side="right") - 1


def zscores(p: pd.Series) -> pd.DataFrame:
    """k-week log move divided by the usual move over the same number of sessions, measured on the 52 weeks BEFORE the move:
    z_k(t) = log(P_t / P_j) / (sigma_d * sqrt(n)), j = last session on or before t - 7k days, n = sessions in (j, t],
    sigma_d = std of daily log returns over the sessions in (t - 7k - 364 days, t - 7k days]."""
    d = p.index.values
    lp = np.log(p.values)
    n = len(p)
    r = np.diff(lp, prepend=np.nan)
    c1, c2 = np.cumsum(np.nan_to_num(r)), np.cumsum(np.nan_to_num(r) ** 2)
    idx = np.arange(n)
    first = d[0]
    out = pd.DataFrame(index=p.index)
    for k in KS:
        j = pos_back(d, 7 * k)
        j2 = pos_back(d, 7 * k + VOLWIN)
        ok = (j >= 0) & (j2 >= 0) & (d - (7 * k + VOLWIN) * D >= first)
        jj, j22 = np.where(ok, j, 0), np.where(ok, j2, 0)
        m = jj - j22
        with np.errstate(invalid="ignore", divide="ignore"):
            s1, s2 = c1[jj] - c1[j22], c2[jj] - c2[j22]
            var = (s2 - s1 * s1 / m) / (m - 1)
            nobs = idx - jj
            z = (lp - lp[jj]) / (np.sqrt(var) * np.sqrt(nobs))
        out[f"z{k}"] = np.where(ok, z, np.nan)
        out[f"ret{k}"] = np.where(j >= 0, p.values / p.values[np.where(j >= 0, j, 0)] - 1, np.nan)
    j3 = pos_back(d, VOLWIN)
    ok3 = (j3 >= 0) & (d - VOLWIN * D >= first)
    jj, m = np.where(ok3, j3, 0), idx - np.where(ok3, j3, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        s1, s2 = c1 - c1[jj], c2 - c2[jj]
        sd = np.sqrt((s2 - s1 * s1 / m) / (m - 1))
    out["vol52_ann"] = np.where(ok3, sd * np.sqrt(m * 365 / VOLWIN), np.nan)     # annualised on the sessions actually traded
    out["dd_ath"] = p / p.cummax() - 1
    out["dd_52w"] = p / p.rolling(f"{VOLWIN}D").max() - 1
    return out


def triggers(cond: pd.Series) -> list[pd.Timestamp]:
    """First qualifying session, then the next one more than COOLDOWN weeks after that trigger."""
    t, last = [], None
    for d, v in cond.items():
        if v and (last is None or (d - last).days > 7 * COOLDOWN):
            t.append(d)
            last = d
    return t


def fwd_ret(p: pd.Series, t, h: int):
    end = t + pd.Timedelta(days=7 * h)
    return float(asof(p, end) / p.loc[t] - 1) if end <= p.index[-1] else None


def forward(p: pd.Series, t) -> dict:
    o = {f"fwd{h}": fwd_ret(p, t, h) for h in HORIZONS}
    nxt = p[(p.index > t) & (p.index <= t + pd.Timedelta(days=7 * 26))]
    o["further_fall_26w"] = float(nxt.min() / p.loc[t] - 1) if len(nxt) else None
    o["low_date"] = str(nxt.idxmin().date()) if len(nxt) else None
    peak = p[(p.index >= t - pd.Timedelta(days=VOLWIN)) & (p.index <= t)].max()
    after = p[p.index > t]
    rec = after[after >= peak]
    o["weeks_to_regain_52w_high"] = round((rec.index[0] - t).days / 7, 1) if len(rec) else None
    return o


def fwd_series(p: pd.Series, h: int) -> pd.Series:
    """Gold's change over the next h weeks from every session (NaN where the horizon runs past the data)."""
    d = p.index.values
    j = np.searchsorted(d, d + 7 * h * D, side="right") - 1
    ok = d + 7 * h * D <= d[-1]
    return pd.Series(np.where(ok, p.values[np.where(ok, j, 0)] / p.values - 1, np.nan), index=p.index)


def baseline(p: pd.Series) -> dict:
    out = {}
    for h in HORIZONS:
        f = fwd_series(p, h).dropna()
        out[f"fwd{h}"] = {"mean": float(f.mean()), "median": float(f.median()), "share_up": float((f > 0).mean()), "n": int(len(f))}
    return out


def main() -> int:
    gold, drops, gb, sw, eq, sig = load()
    Z = zscores(gold)
    cur = Z.iloc[-1]
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. current event
    peak_d = gold.idxmax()
    cur_level = float(gold.iloc[-1])
    wk_close = gold[gold.index.day_of_week == 4].resample("W-FRI").last().dropna()          # for comparison with version 1 only
    current = {
        "date": str(gold.index[-1].date()), "gold_level": cur_level,
        "record_close": {"date": str(peak_d.date()), "level": float(gold.max())},
        "fall_from_record": float(cur_level / gold.max() - 1),
        "weekly_close_peak_v1": {"date": str(wk_close.idxmax().date()), "level": float(wk_close.max())},
        **{c: float(cur[c]) for c in Z.columns},
        "pct_rank_of_z": {k: float((Z[k].dropna() <= cur[k]).mean()) for k in (f"z{x}" for x in KS)},
        "days_with_dd_ath_at_least_current": int((Z["dd_ath"] <= cur["dd_ath"]).sum()),
        "worst_dd_ath": {"value": float(Z["dd_ath"].min()), "date": str(Z["dd_ath"].idxmin().date())},
        "vol52_ann_pct_rank": float((Z["vol52_ann"].dropna() <= cur["vol52_ann"]).mean()),
        "mauc1_sign_last": {"week": str(sw.index[-1].date()), "sign": sw.iloc[-1]},
        "goldbees": {"peak_date": str(gb.idxmax().date()), "peak": float(gb.max()), "last_date": str(gb.index[-1].date()), "last": float(gb.iloc[-1]),
                     "fall": float(gb.iloc[-1] / gb.max() - 1)},
        "equity_signs_last": {n: {"week": str(s.index[-1].date()), "sign": s.iloc[-1]} for n, s in sig.items()},
    }

    # 2. events: sweeps of two definitions, on daily closes
    defs = {}
    for thr in (-1.5, -1.75, -2.0, -2.5):
        defs[f"z8<={thr}"] = Z["z8"] <= thr
    for thr in (-0.12, -0.15, -0.20):
        defs[f"dd52w<={int(thr*100)}%"] = Z["dd_52w"] <= thr
    base = baseline(gold)
    wt = pd.read_csv(F["mau_w"], parse_dates=["review"]).set_index("review")
    # weekly three-index switch: IN when all three SIGNs are BUY (Smallcap 100 signal only from 2011-11-25)
    swt = pd.DataFrame(sig).dropna()
    swt = swt[swt.index >= SC_SIGN_FROM]
    is_in = (swt == "BUY").all(axis=1)

    def weeks_to_in(t):
        if t < SC_SIGN_FROM:
            return None
        if bool(asof(is_in, t)):
            return 0.0
        nxt = is_in[(is_in.index > t) & is_in]
        return round((nxt.index[0] - t).days / 7, 1) if len(nxt) else None

    def event_row(t, name):
        i = gold.index.get_loc(t)
        sign = asof(sw, t)
        r = {"definition": name, "trigger_date": str(t.date()), "gold": float(gold.iloc[i]),
             "ret8_into": float(Z["ret8"].iloc[i]), "z2": float(Z["z2"].iloc[i]), "z8": float(Z["z8"].iloc[i]), "z13": float(Z["z13"].iloc[i]), "dd_52w": float(Z["dd_52w"].iloc[i]),
             "vol52_ann": float(Z["vol52_ann"].iloc[i]), "mauc1_sign": sign}
        r.update(forward(gold, t))
        rv = wt[wt.index <= t].iloc[-1]
        r["band_gap"] = float(rv["ST"] / gold.iloc[i] - 1) if sign == "SELL" else None          # rise from the event close to the band
        later = sw[sw.index > t]
        flip = later[later == "BUY"] if sign == "SELL" else later[:0]      # "turned BUY again" only means something from SELL
        r["weeks_to_mauc1_buy"] = round((flip.index[0] - t).days / 7, 1) if len(flip) else None
        r["gold_until_mauc1_buy"] = float(asof(gold, flip.index[0]) / gold.iloc[i] - 1) if len(flip) else None
        ins = {n: asof(s, t) for n, s in sig.items()}
        r["equity_signs"] = ins
        r["switch"] = ("IN" if all(v == "BUY" for v in ins.values()) else "OUT") if all(v is not None for v in ins.values()) else "n/a (pre-2011)"
        r["weeks_to_switch_in"] = weeks_to_in(t)
        for n, s in eq.items():
            for h in (13, 26):
                end = t + pd.Timedelta(days=7 * h)
                r[f"{n}_fwd{h}"] = float(asof(s, end) / asof(s, t) - 1) if s.index[0] <= t and end <= s.index[-1] else None
        return r

    ev_rows, sweep, current_trigger = [], [], {}
    for name, cond in defs.items():
        cond = cond.fillna(False)
        ts = triggers(cond)
        # the last trigger belongs to the CURRENT fall when the condition holds today and it fired within the last 4 weeks
        if ts and bool(cond.iloc[-1]) and (gold.index[-1] - ts[-1]).days <= 28:
            current_trigger[name] = str(ts[-1].date())
            ts = ts[:-1]
        rows = [event_row(t, name) for t in ts]
        ev_rows += rows
        agg = {"definition": name, "n_events": len(rows)}
        for h in HORIZONS:
            v = [x[f"fwd{h}"] for x in rows if x[f"fwd{h}"] is not None]
            agg[f"fwd{h}_median"] = float(np.median(v)) if v else None
            agg[f"fwd{h}_mean"] = float(np.mean(v)) if v else None
            agg[f"fwd{h}_share_up"] = float(np.mean([x > 0 for x in v])) if v else None
            agg[f"fwd{h}_n"] = len(v)
        v = [x["further_fall_26w"] for x in rows if x["further_fall_26w"] is not None]
        agg["further_fall_26w_median"] = float(np.median(v)) if v else None
        agg["further_fall_26w_worst"] = float(np.min(v)) if v else None
        w = [x["weeks_to_regain_52w_high"] for x in rows]
        agg["regained_52w_high_within_52w"] = sum(1 for x in w if x is not None and x <= 52)
        agg["weeks_to_regain_median"] = float(np.median([x for x in w if x is not None])) if any(x is not None for x in w) else None
        sweep.append(agg)
    current["current_trigger"] = current_trigger

    # 2a. ANALOGS (version 3, rule fixed in METHODS.md before outcomes were computed): the past sessions most like today
    FEATS = ["z2", "z8", "z13", "dd_52w"]
    FALL_START = pd.Timestamp(current["record_close"]["date"])          # the record close that starts the current fall
    X = Z[FEATS].dropna()
    SD = X.std()
    cand = X[X.index < FALL_START]

    def dist_to_today(feats):
        return np.sqrt((((cand[feats] - X[feats].iloc[-1]) / SD[feats]) ** 2).sum(axis=1))

    def analog_set(feats, k):
        """3a (amended): the smallest radius R such that k past episodes come within R of today; each analog is the FIRST
        session of its episode inside R (an episode = later sessions inside R within 26 weeks of that first one, as in triggers())."""
        d = dist_to_today(feats)
        ds = np.sort(d.values)
        lo, hi = 0, len(ds) - 1
        while lo < hi:
            m = (lo + hi) // 2
            if len(triggers(d <= ds[m])) >= k:
                hi = m
            else:
                lo = m + 1
        return [(t, float(d[t])) for t in triggers(d <= ds[lo])[:k]], float(ds[lo])

    def nearest_day_set(feats, k):
        """3 (as first fixed, biased): the single nearest session of each episode; it is the episode's deepest day, often its trough."""
        d = dist_to_today(feats).sort_values()
        out = []
        for t, v in d.items():
            if all(abs((t - c).days) > 7 * COOLDOWN for c, _ in out):
                out.append((t, float(v)))
                if len(out) == k:
                    break
        return sorted(out)

    main_set, RADIUS = analog_set(FEATS, 8)
    an_rows = []
    for rank, (t, dist) in enumerate(main_set, 1):
        r = event_row(t, "analog")
        r.update({"rank": rank, "distance": dist})
        an_rows.append(r)
    # how close is close: every candidate's nearest other candidate more than 26 weeks away
    A = ((cand[FEATS] / SD[FEATS]).values)
    tt = cand.index.values
    nn = np.empty(len(A))
    for a0 in range(0, len(A), 400):
        blk = A[a0:a0 + 400]
        dd = np.sqrt(((blk[:, None, :] - A[None, :, :]) ** 2).sum(axis=2))
        far = np.abs(tt[a0:a0 + 400][:, None] - tt[None, :]) > np.timedelta64(7 * COOLDOWN, "D")
        nn[a0:a0 + 400] = np.where(far, dd, np.inf).min(axis=1)
    today_nn = float(dist_to_today(FEATS).min())
    closeness = {"today_nearest": today_nn, "median_nearest_all_days": float(np.median(nn)),
                 "p90_nearest_all_days": float(np.quantile(nn, 0.9)), "share_days_with_nearer_twin": float((nn < today_nn).mean())}

    def outcome_summary(rows):
        med = lambda key, f=lambda x: True: (lambda v: float(np.median(v)) if v else None)([x[key] for x in rows if x.get(key) is not None and f(x)])
        return {"n": len(rows), **{f"fwd{h}_median": med(f"fwd{h}") for h in HORIZONS},
                "fwd13_up": sum(1 for x in rows if x["fwd13"] is not None and x["fwd13"] > 0), "fwd13_n": sum(1 for x in rows if x["fwd13"] is not None),
                "fwd52_up": sum(1 for x in rows if x["fwd52"] is not None and x["fwd52"] > 0), "fwd52_n": sum(1 for x in rows if x["fwd52"] is not None),
                "further_fall_26w_median": med("further_fall_26w"), "further_fall_26w_worst": min([x["further_fall_26w"] for x in rows if x["further_fall_26w"] is not None], default=None),
                "n_sell": sum(1 for x in rows if x["mauc1_sign"] == "SELL"), "weeks_to_buy_median": med("weeks_to_mauc1_buy"), "gold_until_buy_median": med("gold_until_mauc1_buy"),
                "n_switch_known": sum(1 for x in rows if x["weeks_to_switch_in"] is not None), "weeks_to_in_median": med("weeks_to_switch_in"),
                **{f"{n}_fwd{h}_median": med(f"{n}_fwd{h}") for n in eq for h in (13, 26)},
                **{f"{n}_fwd26_n": sum(1 for x in rows if x[f"{n}_fwd26"] is not None) for n in eq}}

    robust = []
    main_dates = {t for t, _ in main_set}
    same_episodes = lambda st: sum(1 for m in main_dates if any(abs((m - t).days) <= 7 * COOLDOWN for t, _ in st))   # main analogs whose episode the variant also picks
    variants = [("main: all four, K = 8", FEATS, 8), ("K = 5", FEATS, 5), ("K = 12", FEATS, 12)] +                [(f"without {f}", [x for x in FEATS if x != f], 8) for f in FEATS]
    for lab, feats, k in variants:
        st = analog_set(feats, k)[0]
        rows_v = [event_row(t, "analog") for t, _ in st]
        robust.append({"variant": lab, "dates": [str(t.date()) for t, _ in st], "shared_with_main": same_episodes(st), **outcome_summary(rows_v)})
    st = nearest_day_set(FEATS, 8)
    robust.append({"variant": "nearest day of each episode (first rule, biased)", "dates": [str(t.date()) for t, _ in st], "shared_with_main": same_episodes(st),
                   **outcome_summary([event_row(t, "analog") for t, _ in st])})
    # base rates for the analog outcomes
    eq_base = {n: {f"fwd{h}_median": float(fwd_series(s, h).dropna().median()) for h in (13, 26)} for n, s in eq.items()}
    in_out = is_in[is_in.index < is_in.index[-1]]
    out_weeks = [weeks_to_in(t) for t in in_out.index[~in_out.values]]
    open_out = is_in.index[(~is_in) & (is_in.index > is_in[is_in].index[-1])]       # the current OUT spell has no outcome yet
    out_weeks = [w for t, w in zip(in_out.index[~in_out.values], out_weeks) if w is not None and t not in set(open_out)]
    analogs = {"features": FEATS, "today": {f: float(X[f].iloc[-1]) for f in FEATS}, "sd": {f: float(SD[f]) for f in FEATS},
               "fall_start": str(FALL_START.date()), "k": 8, "radius": RADIUS, "rows": [{k2: v for k2, v in r.items() if k2 != "equity_signs"} | {"signs": r["equity_signs"]} for r in an_rows],
               "closeness": closeness, "summary": outcome_summary(an_rows), "robust": robust,
               "base": {"gold": base, "equity": eq_base, "weeks_to_in_all_out_weeks_median": float(np.median(out_weeks)), "n_out_weeks": len(out_weeks)}}
    MAIN_ROWS = an_rows

    # 2e. HORIZON BY HORIZON (version 4, rule fixed in METHODS.md before outcomes): each k-week z judged on its own.
    #     Cut-off = today's z_k if that gives >= 8 past episodes, else loosened to the strictest level giving 8.
    horizons = []
    for k in KS:
        c = f"z{k}"
        today_z = float(Z[c].iloc[-1])
        zc = Z[c][Z.index < FALL_START].dropna()
        vals = np.sort(zc.values)
        lo, hi = 0, len(vals) - 1
        while lo < hi:
            m = (lo + hi) // 2
            if len(triggers(zc <= vals[m])) >= 8:
                hi = m
            else:
                lo = m + 1
        cut = max(today_z, float(vals[lo]))
        ts = triggers(zc <= cut)
        rows_h = []
        for t in ts:
            r = event_row(t, f"z{k}")
            r.update({"z_at_trigger": float(Z[c].loc[t]), "ret_k_into": float(Z[f"ret{k}"].loc[t]), "at_or_below_today": bool(Z[c].loc[t] <= today_z)})
            rows_h.append(r)
        n_today = len(triggers(zc <= today_z))
        horizons.append({"k": k, "today_z": today_z, "today_ret": float(Z[f"ret{k}"].iloc[-1]), "pct_rank": float((Z[c].dropna() <= today_z).mean()),
                         "cut": cut, "loosened": cut > today_z, "n_at_today": n_today, "summary": outcome_summary(rows_h),
                         "summary_at_today": outcome_summary([r for r in rows_h if r["at_or_below_today"]]),
                         "rows": [{k2: v for k2, v in r.items() if k2 != "equity_signs"} | {"signs": r["equity_signs"]} for r in rows_h]})
    # which past episodes recur across horizons: group all trigger dates into clusters (a gap of more than 26 weeks starts a new one)
    allt = sorted({pd.Timestamp(r["trigger_date"]) for h in horizons for r in h["rows"]})
    clusters, cur_c = [], []
    for t in allt:
        if cur_c and (t - cur_c[-1]).days > 7 * COOLDOWN:
            clusters.append(cur_c); cur_c = []
        cur_c.append(t)
    clusters.append(cur_c)
    overlap = []
    for cl in clusters:
        lo_t, hi_t = cl[0], cl[-1]
        overlap.append({"from": str(lo_t.date()), "to": str(hi_t.date()),
                        "horizons": {str(h["k"]): next((r["trigger_date"] for r in h["rows"] if lo_t <= pd.Timestamp(r["trigger_date"]) <= hi_t), None) for h in horizons}})
    by_horizon = {"horizons": horizons, "overlap": overlap, "base": base}

    # 2b. all sessions, bucketed by the 8-week z (overlapping windows: descriptive only)
    fw = pd.DataFrame({f"fwd{h}": fwd_series(gold, h) for h in HORIZONS})
    edges = [-np.inf, -2, -1.5, -1, 0, 1, 2, np.inf]
    labels = ["<= -2", "-2 to -1.5", "-1.5 to -1", "-1 to 0", "0 to 1", "1 to 2", "> 2"]
    bkt = pd.cut(Z["z8"], edges, labels=labels)
    buckets = []
    for lab in labels:
        sel = fw[bkt == lab]
        row = {"z8_bucket": lab, "days": int((bkt == lab).sum())}
        for h in HORIZONS:
            v = sel[f"fwd{h}"].dropna()
            row[f"fwd{h}_mean"] = float(v.mean()) if len(v) else None
            row[f"fwd{h}_share_up"] = float((v > 0).mean()) if len(v) else None
            row[f"fwd{h}_n"] = int(len(v))
        # how many separate stretches the qualifying days fall into (a gap of more than 4 weeks starts a new one)
        dts = Z.index[bkt == lab]
        row["stretches"] = int(1 + (np.diff(dts.values) > 28 * D).sum()) if len(dts) else 0
        buckets.append(row)

    # 2c. every drawdown from an all-time high of 10% or more (daily closes)
    dd = Z["dd_ath"]
    episodes, i, n = [], 0, len(gold)
    while i < n:
        if dd.iloc[i] < 0:
            j = i
            while j < n and dd.iloc[j] < 0:
                j += 1
            seg = dd.iloc[i:j]
            if seg.min() <= -0.10:
                tr = seg.idxmin()
                pk = gold.index[i - 1]
                wk = lambda a, b: round((b - a).days / 7, 1)
                f15 = seg[seg <= -0.15]
                episodes.append({"peak_date": str(pk.date()), "peak": float(gold.iloc[i - 1]),
                                 "trough_date": str(tr.date()), "trough": float(gold.loc[tr]), "depth": float(seg.min()),
                                 "weeks_peak_to_trough": wk(pk, tr),
                                 "recovered_date": str(gold.index[j].date()) if j < n else None,
                                 "weeks_trough_to_recovery": wk(tr, gold.index[j]) if j < n else None,
                                 "first_date_down_15": str(f15.index[0].date()) if len(f15) else None,
                                 "after_first_15_fall_further": float(seg.min() - f15.iloc[0]) if len(f15) else None,
                                 "ongoing": j >= n})
            i = j
        else:
            i += 1

    # 2d. what the MAUc1 SELL did in this episode (weekly signal, read at the Friday review)
    flip = sw[(sw == "SELL") & (sw.shift() == "BUY")].index[-1]
    g_flip = float(asof(gold, flip))
    last_w = wt.iloc[-1]
    current["mauc1_sell_since"] = {"week": str(flip.date()), "gold_at_flip": g_flip, "gold_change_since": float(gold.iloc[-1] / g_flip - 1),
                                   "st_band_last": float(last_w["ST"])}
    current["mauc1_band"] = {"week": str(wt.index[-1].date()), "close": float(last_w["close"]), "FUB": float(last_w["FUB"]), "ST": float(last_w["ST"]),
                             "rise_needed_to_flip_buy": float(last_w["ST"] / last_w["close"] - 1)}
    sc = pd.read_excel(F["sig_SC100"], parse_dates=["Date"]).set_index("Date")
    current["sc100_band"] = {"week": str(sc.index[-1].date()), "close": float(sc["Index"].iloc[-1]), "ST": float(sc["ST"].iloc[-1]),
                             "rise_needed_to_flip_buy": float(sc["ST"].iloc[-1] / sc["Index"].iloc[-1] - 1)}
    current["index_moves_since_sell"] = {n: float(s.iloc[-1] / asof(s, flip) - 1) for n, s in eq.items()}
    current["band_gaps_past"] = [x["band_gap"] for x in MAIN_ROWS if x["band_gap"] is not None]

    # 3. analog paths (main definition) indexed to trigger = 100, 26 weeks before to 52 weeks after, one point per session
    MAIN = "z8<=-1.75"

    def path(t, until):
        seg = gold[(gold.index >= t - pd.Timedelta(days=7 * 26)) & (gold.index <= until)]
        return {"k": [round((d - t).days / 7, 2) for d in seg.index], "v": [round(float(x / gold.loc[t] * 100), 2) for x in seg.values]}

    paths = {}
    for r in MAIN_ROWS:
        t = pd.Timestamp(r["trigger_date"])
        paths[r["trigger_date"]] = path(t, t + pd.Timedelta(days=7 * 52))
    paths["current"] = path(gold.index[-1], gold.index[-1])

    # 4. is the signal slow to catch a rebound? (a) one panel per past event that began in SELL: gold and the weekly band to the BUY review;
    #    (b) every resolved SELL week since 2004: band gap against weeks to BUY; (c) gold's rise before BUY, from the event and from its low
    P0 = lambda t: float(gold.loc[t])
    panels = []
    for r in [x for x in MAIN_ROWS if x["mauc1_sign"] == "SELL"]:
        t = pd.Timestamp(r["trigger_date"])
        fl = sw[(sw.index > t) & (sw == "BUY")].index[0]
        g = gold[(gold.index >= t - pd.Timedelta(days=28)) & (gold.index <= fl + pd.Timedelta(days=28))]
        revs = wt[(wt.index >= t - pd.Timedelta(days=35)) & (wt.index <= fl + pd.Timedelta(days=28)) & wt["ST"].notna()]
        k = lambda d: round((d - t).days / 7, 2)
        steps = [[k(d), k(revs.index[j + 1]) if j + 1 < len(revs) else k(d) + 1, round(float(revs["ST"].iloc[j]) / P0(t) * 100, 2)] for j, d in enumerate(revs.index)]
        seg = gold[(gold.index >= t) & (gold.index <= fl)]
        lo_d = seg.idxmin()
        panels.append({"event": str(t.date()), "flip": str(fl.date()), "flip_k": k(fl), "flip_v": round(float(asof(gold, fl)) / P0(t) * 100, 2),
                       "low_k": k(lo_d), "low_v": round(float(seg.min()) / P0(t) * 100, 2), "gold": {"k": [k(d) for d in g.index], "v": [round(float(x) / P0(t) * 100, 2) for x in g.values]},
                       "band": steps, "gap": r["band_gap"], "weeks": r["weeks_to_mauc1_buy"], "gain_event_to_buy": r["gold_until_mauc1_buy"],
                       "further_fall_to_buy": float(seg.min() / P0(t) - 1), "gain_low_to_buy": float(asof(gold, fl) / seg.min() - 1)})
    t = gold.index[-1]
    g = gold[gold.index >= t - pd.Timedelta(days=56)]
    revs = wt[(wt.index >= t - pd.Timedelta(days=63)) & wt["ST"].notna()]
    k = lambda d: round((d - t).days / 7, 2)
    cur_panel = {"event": str(t.date()), "gold": {"k": [k(d) for d in g.index], "v": [round(float(x) / P0(t) * 100, 2) for x in g.values]},
                 "band": [[k(d), k(revs.index[j + 1]) if j + 1 < len(revs) else 8, round(float(revs["ST"].iloc[j]) / P0(t) * 100, 2)] for j, d in enumerate(revs.index)],
                 "gap": current["mauc1_band"]["rise_needed_to_flip_buy"]}
    wk = wt.dropna(subset=["SIGN"])
    buys = wk.index[wk["SIGN"] == "BUY"]
    spell_id = (wk["SIGN"] != wk["SIGN"].shift()).cumsum()
    pts = []
    for d in wk.index[wk["SIGN"] == "SELL"]:
        nb = buys[buys > d]
        if not len(nb):
            continue                                                       # the current SELL spell has not ended
        pts.append({"d": str(d.date()), "gap": round(float(wk["ST"][d] / wk["close"][d] - 1), 4), "wk": round((nb[0] - d).days / 7, 1),
                    "gain": round(float(wk["close"][nb[0]] / wk["close"][d] - 1), 4), "spell": int(spell_id[d])})
    bins = []
    for lo, hi in [(0, .05), (.05, .10), (.10, .15), (.15, .20), (.20, 1)]:
        sel = [x for x in pts if lo <= x["gap"] < hi]
        bins.append({"lo": lo, "hi": hi, "weeks": len(sel), "spells": len({x["spell"] for x in sel}),
                     "median_weeks": float(np.median([x["wk"] for x in sel])) if sel else None, "max_weeks": max([x["wk"] for x in sel]) if sel else None,
                     "median_gain": float(np.median([x["gain"] for x in sel])) if sel else None})
    lag = {"panels": panels, "current": cur_panel, "points": pts, "bins": bins, "max_gap_past": max(x["gap"] for x in pts), "n_spells": len({x["spell"] for x in pts})}

    # 4b. the same panels for the horizon sets of 1, 2, 4 and 8 weeks (Manu 2026-11-27). Episodes that began on SELL: to the first BUY
    #     review + 4 weeks, as above. Episodes that began on BUY: did the shock turn the signal SELL? To the first SELL review + 4 weeks if
    #     that came within 13 weeks, else to 13 weeks; the red dot is the lowest close up to that SELL review (or in the 13 weeks).
    def any_panel(r):
        t = pd.Timestamp(r["trigger_date"])
        k = lambda d: round((d - t).days / 7, 2)
        start = r["mauc1_sign"]
        later = sw[sw.index > t]
        opp = later[later != start]
        flip = opp.index[0] if len(opp) else None
        if start == "SELL":
            end_mark = flip
        else:
            end_mark = flip if flip is not None and flip <= t + pd.Timedelta(days=7 * 13) else None
        rebuy = None
        if start == "BUY" and end_mark is not None:                       # shock turned it SELL: follow on to the next BUY review
            rb = later[(later.index > end_mark) & (later == "BUY")]
            rebuy = rb.index[0] if len(rb) else None
        end = (rebuy if rebuy is not None else end_mark if end_mark is not None else t + pd.Timedelta(days=7 * 13)) + pd.Timedelta(days=28)
        g = gold[(gold.index >= t - pd.Timedelta(days=28)) & (gold.index <= end)]
        revs = wt[(wt.index >= t - pd.Timedelta(days=35)) & (wt.index <= end) & wt["ST"].notna()]
        steps = [[k(d), k(revs.index[j + 1]) if j + 1 < len(revs) else k(d) + 1, round(float(revs["ST"].iloc[j]) / P0(t) * 100, 2)] for j, d in enumerate(revs.index)]
        seg = gold[(gold.index >= t) & (gold.index <= (end_mark if end_mark is not None else end - pd.Timedelta(days=28)))]
        o = {"event": str(t.date()), "start": start, "end_k": k(end), "gold": {"k": [k(d) for d in g.index], "v": [round(float(x) / P0(t) * 100, 2) for x in g.values]},
             "band": steps, "low_k": k(seg.idxmin()), "low_v": round(float(seg.min()) / P0(t) * 100, 2), "further_fall": float(seg.min() / P0(t) - 1),
             "z": r["z_at_trigger"], "ret_into": r["ret_k_into"], "at_today": r["at_or_below_today"]}
        if end_mark is not None:
            o.update({"flip": str(end_mark.date()), "flip_k": k(end_mark), "flip_v": round(float(asof(gold, end_mark)) / P0(t) * 100, 2),
                      "weeks": round((end_mark - t).days / 7, 1), "gain_to_flip": float(asof(gold, end_mark) / P0(t) - 1),
                      "gain_low_to_flip": float(asof(gold, end_mark) / seg.min() - 1)})
        elif start == "BUY":
            o["weeks_buy_held"] = round((flip - t).days / 7, 1) if flip is not None else None      # how long BUY lasted (> 13 weeks)
        if rebuy is not None:
            o.update({"rebuy": str(rebuy.date()), "rebuy_k": k(rebuy), "rebuy_v": round(float(asof(gold, rebuy)) / P0(t) * 100, 2),
                      "weeks_on_sell": round((rebuy - end_mark).days / 7, 1), "gold_sell_to_rebuy": float(asof(gold, rebuy) / asof(gold, end_mark) - 1)})
        return o
    by_horizon["panels"] = {str(h["k"]): [any_panel(r) for r in h["rows"]] for h in horizons if h["k"] in (1, 2, 4, 8)}

    # daily series for charts and the csv
    daily = pd.DataFrame({"gold": gold}).join(Z)
    daily["mauc1_sign"] = [asof(sw, t) for t in daily.index]
    daily.to_csv(OUT / "daily.csv", index_label="date")
    pd.DataFrame(ev_rows).to_csv(OUT / "events.csv", index=False)
    pd.DataFrame(an_rows).to_csv(OUT / "analogs.csv", index=False)
    summary = {"as_of": str(LAST.date()), "inputs": {k: str(v.relative_to(AA)) for k, v in F.items()}, "bars_left_out": drops, "sessions": int(len(gold)),
               "current": current, "baseline_all_days": base, "sweep": sweep, "z8_buckets": buckets, "drawdown_episodes": episodes,
               "main_definition": MAIN, "cooldown_weeks": COOLDOWN, "paths": paths, "lag": lag, "analogs": analogs, "by_horizon": by_horizon}
    pd.DataFrame([r for h in horizons for r in h["rows"]]).drop(columns=["signs"]).to_csv(OUT / "by_horizon.csv", index=False)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print("bars left out:", drops, "| sessions:", len(gold))
    print(json.dumps(current, indent=1, default=str))
    print(pd.DataFrame(sweep).T.to_string())
    print(json.dumps(base, indent=0))
    print(pd.DataFrame(buckets).to_string())
    print(pd.DataFrame(episodes).to_string())
    print(pd.DataFrame(an_rows).drop(columns=["equity_signs"]).T.to_string()); print(json.dumps(closeness)); print(pd.DataFrame(robust).drop(columns=["dates"]).T.to_string()); print(analogs["base"]["equity"], analogs["base"]["weeks_to_in_all_out_weeks_median"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
