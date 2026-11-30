"""Ad-hoc study (Manu, chat 2026-11-30): in the MAUc1 gold SELL regimes, how does gold relate to USD/INR and DXY?

    python analysis/gold_fx.py          # writes analysis/evidence/gold_fx/

Questions
  1. In SELL weeks (and BUY weeks beside them), how do MCX gold (Rs), USD/INR and DXY move together?
  2. In each SELL spell, how much of gold's rupee move was the dollar gold price and how much the rupee?
  3. Did the FX trend when a SELL week or spell began line up with what gold did next? (a sweep, descriptive only)

Descriptive only: no null, no pre-registration, no claim of a tradable edge. Every split in Q3 is post hoc.

Inputs
  gold    D24c MAUc1 weekly supertrend table (review, close, SIGN) to 2026-11-20 - APPROVED.
  USDINR  Manu's file USDINR_daily.csv (Downloads, given in chat 2026-11-30), daily OHLC 2010-01-01 -> 2026-11-30.
  DXY     Manu's file DXY_daily.csv (Downloads, given in chat 2026-11-30), daily OHLC 2010-01-04 -> 2026-11-30.
  The two FX files are NOT approved data (not in data/APPROVED_DATA.md; source and fetch time unrecorded). Manu
  handed them over for this ad-hoc question; copies with sha256 are kept in evidence/gold_fx/inputs/. Only CLOSE is read.

Method
  Weekly grid = MAUc1 review dates (Fridays, or the last session of the week) from 2010-01-08 to 2026-11-20.
  FX on a review date = the last FX close on or before it. Weekly log returns over review t -> t+1:
     g  = MAUc1 (Rs gold),  u = USD/INR,  x = DXY,  d = g - u  ("implied dollar gold", MCX / USDINR).
  g = d + u exactly. d is not the spot dollar price: it also carries India's import duty and the local premium,
  so a duty change (e.g. the 2024-07-23 cut, 15% -> 6%) lands in d.
  Regime of the week t -> t+1 = SIGN at review t (the regime the book held through that week).
  A SELL spell runs from its first SELL review to the first BUY review after it (the review the book would act on).
  MCX closes about 23:30 IST, DXY at the New York close, USD/INR at an unrecorded time: weekly returns soften the mismatch.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AA / "analysis"))
from approved_data import require  # noqa: E402

OUT = AA / "analysis" / "evidence" / "gold_fx"
INP = OUT / "inputs"
MAU_W = AA / "Historical Data/extended_2026-11-20/MAUc1_from_2003/mauc1_supertrend_weekly_extended.csv"
FX_SRC = {"usdinr": Path.home() / "Downloads/USDINR_daily.csv", "dxy": Path.home() / "Downloads/DXY_daily.csv"}
FX_SHA = {"usdinr": "3688b2a3f5847dcdd6dad1ce5b51e3ec8a49b8ac4ea0f919679542558825ab76",
          "dxy": "8381e848099d2e8c716410167a3e21af8616e462fb185749a1d923e737e7c7e9"}
FIRST, LAST = pd.Timestamp("2010-01-08"), pd.Timestamp("2026-11-20")
TREND_WEEKS = (4, 13, 26)        # look-back of the FX trend splits in Q3
FWD = (1, 4, 13)                 # forward gold horizons in Q3, weeks


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_fx(name: str) -> pd.Series:
    """Copy the file into inputs/ once (sha-checked) and read its closes from the copy."""
    INP.mkdir(parents=True, exist_ok=True)
    dst = INP / FX_SRC[name].name
    if not dst.exists():
        shutil.copyfile(FX_SRC[name], dst)
    if sha(dst) != FX_SHA[name]:
        raise SystemExit(f"{dst} sha256 differs from the file Manu gave on 2026-11-30")
    d = pd.read_csv(dst, parse_dates=["Date"]).set_index("Date")["CLOSE"].astype(float)
    assert d.index.is_monotonic_increasing and not d.index.duplicated().any() and d.notna().all() and (d > 0).all()
    return d


def weekly() -> pd.DataFrame:
    require(MAU_W)
    w = pd.read_csv(MAU_W, parse_dates=["review"]).set_index("review")[["close", "SIGN"]]
    w = w[(w.index >= FIRST) & (w.index <= LAST)].copy()
    assert w["SIGN"].isin(["BUY", "SELL"]).all()
    for n in FX_SRC:
        fx = load_fx(n)
        w[n] = fx.reindex(fx.index.union(w.index)).ffill().reindex(w.index)
        lag = pd.Series(w.index, index=w.index) - pd.Series(fx.index, index=fx.index).reindex(fx.index.union(w.index)).ffill().reindex(w.index)
        assert lag.max() <= pd.Timedelta(days=4), f"{n}: stale FX close on a review date"
    w["usd_gold"] = w["close"] / w["usdinr"]
    lv = np.log(w[["close", "usdinr", "dxy", "usd_gold"]])
    r = lv.shift(-1) - lv                                   # return over review t -> t+1, held under SIGN[t]
    w[["g", "u", "x", "d"]] = r.values
    return w


def regime_stats(w: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for reg, s in [("BUY", w[w.SIGN == "BUY"]), ("SELL", w[w.SIGN == "SELL"]), ("all", w)]:
        s = s.dropna(subset=["g"])
        c = s[["g", "u", "x", "d"]]
        vg = c["g"].var()
        rows.append({
            "regime": reg, "weeks": len(s), "first": str(s.index.min().date()), "last_start": str(s.index.max().date()),
            "gold_rs_pct_yr": 52 * c["g"].mean() * 100, "usd_gold_pct_yr": 52 * c["d"].mean() * 100,
            "usdinr_pct_yr": 52 * c["u"].mean() * 100, "dxy_pct_yr": 52 * c["x"].mean() * 100,
            "gold_rs_vol": np.sqrt(52) * c["g"].std() * 100, "usd_gold_vol": np.sqrt(52) * c["d"].std() * 100,
            "usdinr_vol": np.sqrt(52) * c["u"].std() * 100, "dxy_vol": np.sqrt(52) * c["x"].std() * 100,
            "corr_gold_rs_usdinr": c["g"].corr(c["u"]), "corr_gold_rs_dxy": c["g"].corr(c["x"]),
            "corr_usd_gold_dxy": c["d"].corr(c["x"]), "corr_usd_gold_usdinr": c["d"].corr(c["u"]),
            "corr_usdinr_dxy": c["u"].corr(c["x"]),
            "beta_gold_rs_on_dxy": c["g"].cov(c["x"]) / c["x"].var(), "beta_usd_gold_on_dxy": c["d"].cov(c["x"]) / c["x"].var(),
            "beta_gold_rs_on_usdinr": c["g"].cov(c["u"]) / c["u"].var(),
            # share of the weekly variance of Rs gold that the rupee leg carries: (var u + cov(d,u)) / var g
            "rupee_share_of_var": (c["u"].var() + c["d"].cov(c["u"])) / vg,
            "sum_gold_rs_log": c["g"].sum(), "sum_usd_gold_log": c["d"].sum(), "sum_usdinr_log": c["u"].sum(),
            "sum_dxy_log": c["x"].sum(),
            "pct_weeks_gold_down": (c["g"] < 0).mean() * 100, "pct_weeks_usdinr_up": (c["u"] > 0).mean() * 100,
            "pct_weeks_dxy_up": (c["x"] > 0).mean() * 100,
            "pct_gold_down_weeks_with_rupee_cushion": ((c["g"] < 0) & (c["u"] > 0)).sum() / max((c["g"] < 0).sum(), 1) * 100,
        })
    return pd.DataFrame(rows)


def spells(w: pd.DataFrame) -> pd.DataFrame:
    sid = (w["SIGN"] != w["SIGN"].shift()).cumsum()
    rows = []
    idx = list(w.index)
    for k, s in w.groupby(sid):
        start, sign = s.index[0], s["SIGN"].iloc[0]
        if start == idx[0] and sign == w["SIGN"].iloc[0]:
            # the first spell in the window began before 2010-01-08: keep it, but mark it as cut
            cut = True
        else:
            cut = False
        pos_end = idx.index(s.index[-1]) + 1
        open_ = pos_end >= len(idx)
        end = idx[min(pos_end, len(idx) - 1)]                 # first review of the next spell (or the last review)
        a, b = w.loc[start], w.loc[end]
        lg = np.log(b["close"] / a["close"]); lu = np.log(b["usdinr"] / a["usdinr"]); lx = np.log(b["dxy"] / a["dxy"])
        p = idx.index(start)
        tr = {f"dxy_{n}w_before_pct": (w["dxy"].iloc[p] / w["dxy"].iloc[p - n] - 1) * 100 if p >= n else np.nan for n in (4, 13)}
        tr.update({f"usdinr_{n}w_before_pct": (w["usdinr"].iloc[p] / w["usdinr"].iloc[p - n] - 1) * 100 if p >= n else np.nan for n in (4, 13)})
        rows.append({
            "sign": sign, "start": str(start.date()), "end": str(end.date()), "weeks": len(s) if not open_ else len(s) - 1,
            "open_at_window_end": open_, "began_before_window": cut,
            "gold_rs_pct": (np.exp(lg) - 1) * 100, "usd_gold_pct": (np.exp(lg - lu) - 1) * 100,
            "usdinr_pct": (np.exp(lu) - 1) * 100, "dxy_pct": (np.exp(lx) - 1) * 100,
            "gold_rs_log": lg, "usd_gold_log": lg - lu, "usdinr_log": lu, "dxy_log": lx,
            "rupee_part_of_gold_log": lu / lg if abs(lg) > 1e-12 else np.nan,
            "gold_entry": a["close"], "gold_exit": b["close"], "usdinr_entry": a["usdinr"], "usdinr_exit": b["usdinr"],
            "dxy_entry": a["dxy"], "dxy_exit": b["dxy"], **tr,
        })
    return pd.DataFrame(rows)


def spell_summary(sp: pd.DataFrame) -> list[dict]:
    out = []
    for sign in ("SELL", "BUY"):
        s = sp[(sp.sign == sign) & ~sp.open_at_window_end & ~sp.began_before_window]
        out.append({
            "sign": sign, "spells": len(s), "weeks": int(s.weeks.sum()),
            "gold_rs_down": int((s.gold_rs_pct < 0).sum()), "usd_gold_down": int((s.usd_gold_pct < 0).sum()),
            "usdinr_up": int((s.usdinr_pct > 0).sum()), "dxy_up": int((s.dxy_pct > 0).sum()),
            "dxy_up_and_usd_gold_down": int(((s.dxy_pct > 0) & (s.usd_gold_pct < 0)).sum()),
            "rupee_cushioned": int(((s.usdinr_pct > 0) & (s.usd_gold_pct < 0)).sum()),
            "rupee_cushion_turned_fall_to_gain": int(((s.usd_gold_pct < 0) & (s.gold_rs_pct >= 0)).sum()),
            "median_gold_rs_pct": s.gold_rs_pct.median(), "median_usd_gold_pct": s.usd_gold_pct.median(),
            "median_usdinr_pct": s.usdinr_pct.median(), "median_dxy_pct": s.dxy_pct.median(),
            "sum_gold_rs_log": s.gold_rs_log.sum(), "sum_usd_gold_log": s.usd_gold_log.sum(), "sum_usdinr_log": s.usdinr_log.sum(),
            "corr_spell_usd_gold_dxy": s.usd_gold_log.corr(s.dxy_log), "corr_spell_gold_rs_dxy": s.gold_rs_log.corr(s.dxy_log),
        })
    return out


def fx_trend_sweep(w: pd.DataFrame) -> pd.DataFrame:
    """In SELL weeks (SIGN at t = SELL), split by the FX trend over the n weeks to t, report Rs-gold forward returns.
    Forward return over h weeks = log close[t+h] / close[t], whatever the SIGN does after t (overlapping for h > 1)."""
    rows = []
    lc = np.log(w["close"])
    for fx in ("dxy", "usdinr"):
        lf = np.log(w[fx])
        for n in TREND_WEEKS:
            tr = lf - lf.shift(n)
            for h in FWD:
                fwd = lc.shift(-h) - lc
                for reg in ("SELL", "BUY"):
                    m = (w.SIGN == reg) & tr.notna() & fwd.notna()
                    for side, mm in (("FX up", m & (tr > 0)), ("FX down", m & (tr <= 0))):
                        f = fwd[mm]
                        rows.append({"fx": fx, "trend_weeks": n, "horizon_weeks": h, "regime": reg, "side": side,
                                     "weeks": int(mm.sum()), "mean_gold_rs_pct": (np.exp(f.mean()) - 1) * 100 if len(f) else np.nan,
                                     "median_gold_rs_pct": (np.exp(f.median()) - 1) * 100 if len(f) else np.nan,
                                     "pct_gold_up": (f > 0).mean() * 100 if len(f) else np.nan})
    return pd.DataFrame(rows)


def same_week_split(w: pd.DataFrame) -> pd.DataFrame:
    """Same-week view: in SELL / BUY weeks, Rs gold's return in the weeks DXY (or USD/INR) rose vs fell."""
    rows = []
    for fx, col in (("dxy", "x"), ("usdinr", "u")):
        for reg in ("SELL", "BUY"):
            s = w[(w.SIGN == reg)].dropna(subset=["g"])
            for side, m in (("FX up", s[col] > 0), ("FX down", s[col] <= 0)):
                rows.append({"fx": fx, "regime": reg, "side": side, "weeks": int(m.sum()),
                             "mean_gold_rs_pct": s.loc[m, "g"].mean() * 100, "mean_usd_gold_pct": s.loc[m, "d"].mean() * 100,
                             "mean_fx_pct": s.loc[m, col].mean() * 100, "pct_gold_up": (s.loc[m, "g"] > 0).mean() * 100})
    return pd.DataFrame(rows)


def rolling_corr(w: pd.DataFrame, n: int = 52) -> pd.DataFrame:
    c = w[["g", "u", "x", "d"]].shift(1)                    # the week ending at review t
    return pd.DataFrame({
        "corr_gold_rs_dxy": c["g"].rolling(n).corr(c["x"]), "corr_usd_gold_dxy": c["d"].rolling(n).corr(c["x"]),
        "corr_gold_rs_usdinr": c["g"].rolling(n).corr(c["u"]), "corr_usdinr_dxy": c["u"].rolling(n).corr(c["x"]),
    }, index=w.index)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    w = weekly()
    rs, sp, sw, tw, rc = regime_stats(w), spells(w), same_week_split(w), fx_trend_sweep(w), rolling_corr(w)
    w.to_csv(OUT / "weekly.csv", index_label="review", float_format="%.8g")
    rs.to_csv(OUT / "regime_stats.csv", index=False, float_format="%.6g")
    sp.to_csv(OUT / "spells.csv", index=False, float_format="%.6g")
    sw.to_csv(OUT / "same_week_split.csv", index=False, float_format="%.6g")
    tw.to_csv(OUT / "fx_trend_sweep.csv", index=False, float_format="%.6g")
    rc.to_csv(OUT / "rolling_corr_52w.csv", index_label="review", float_format="%.6g")
    # the current SELL spell, plus FX after the last gold review
    fxd = {n: load_fx(n) for n in FX_SRC}
    cur = sp.iloc[-1].to_dict()
    after = {n: {"from": str(LAST.date()), "to": str(fxd[n].index[-1].date()), "level_from": float(fxd[n][:LAST].iloc[-1]),
                 "level_to": float(fxd[n].iloc[-1]), "pct": float((fxd[n].iloc[-1] / fxd[n][:LAST].iloc[-1] - 1) * 100)} for n in FX_SRC}
    summary = {
        "window": {"first_review": str(w.index[0].date()), "last_review": str(w.index[-1].date()), "weeks_with_return": int(w["g"].notna().sum())},
        "inputs": {"mauc1_weekly": {"path": str(MAU_W.relative_to(AA)), "sha256": sha(MAU_W), "status": "APPROVED D24c"},
                   **{n: {"path": str((INP / FX_SRC[n].name).relative_to(AA)), "sha256": FX_SHA[n], "status": "NOT APPROVED (Manu's file, ad-hoc)"} for n in FX_SRC}},
        "regime_stats": rs.to_dict("records"), "spell_summary": spell_summary(sp),
        "current_spell": cur, "fx_after_last_review": after,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=lambda o: None if o is None or (isinstance(o, float) and np.isnan(o)) else (o.item() if hasattr(o, "item") else str(o))))
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.precision", 3)
    print(rs.T)
    print(sp[sp.sign == "SELL"][["start", "end", "weeks", "open_at_window_end", "began_before_window", "gold_rs_pct", "usd_gold_pct", "usdinr_pct", "dxy_pct", "dxy_13w_before_pct", "usdinr_13w_before_pct"]].to_string())
    print(pd.DataFrame(spell_summary(sp)).T)
    print(sw.to_string())
    print(tw[(tw.trend_weeks == 13)].to_string())
    print(json.dumps(after, indent=1))


if __name__ == "__main__":
    main()
