# -*- coding: utf-8 -*-
"""SD data layer: approved files only, read through AA/analysis/approved_data.py.

Builds, per series, the daily arrays and the weekly frame (last session of each ISO week) and the forward outcomes.
"""
from __future__ import annotations

import json
import sys

sys.modules["numexpr"] = None  # the system numexpr is built for NumPy 1.x; pandas falls back without it
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AA = ROOT.parent / "AA"
sys.path.insert(0, str(AA / "analysis"))
import approved_data as ad  # noqa: E402

IDX_START = "2011-10-03"        # Smallcap 100 real bars start here (rule 7); warm-up counts as reading
END = "2026-11-20"              # last complete week common to indices (D25d) and stocks (D18 runs to 2026-11-25, a partial week)
BURN = 104                      # weeks never scored
LATE_FROM = "2019-01-01"
W1_END = "2018-12-31"           # W1 = scored weeks up to here, W2 after

IDX_FILES = {
    "N100": ("Historical Data/extended_2026-11-12/index_daily_pre2019/Nifty100_daily_ohlcv.csv",
             "Historical Data/extended_2026-11-20/index_daily_2019_2026/Nifty100_daily_ohlcv.csv"),
    "MC100": ("Historical Data/extended_2026-11-12/index_daily_pre2019/MC100_daily_ohlcv.csv",
              "Historical Data/extended_2026-11-20/index_daily_2019_2026/MC100_daily_ohlcv.csv"),
    "SC100": ("Historical Data/extended_2026-11-12/index_daily_pre2019/SC100_daily_ohlcv.csv",
              "Historical Data/extended_2026-11-20/index_daily_2019_2026/SC100_daily_ohlcv.csv"),
}
SIGN_FILES = {
    "N100": "Historical Data/extended_2026-11-20/Master/Master_Nifty100.xlsx",
    "MC100": "Historical Data/extended_2026-11-20/Master/Master_MC100.xlsx",
    "SC100": "Historical Data/extended_2026-11-20/Master/Master_SC100.xlsx",
}
STOCK_FILE = "Historical Data/extended_2026-11-25/holdings_ohlc/SCMO_0003_ohlc.csv"
CASH_FILE = "Historical Data/LBES_Adjusted_Price_data_extended_2026-11-25.csv"
WEIGHTS = "data/holdings_matrix/SCMO_0003_holding_weight_matrix.csv"
COLUMNS = "data/holdings_matrix/SCMO_0003_columns.csv"
STOCK_START = "2014-07-01"


def read_index_daily(name):
    early, late = IDX_FILES[name]
    pe, pl = ad.require(early), ad.require(late)
    ad.guard_window(early, IDX_START)
    e = pd.read_csv(pe, parse_dates=["date"])
    l = pd.read_csv(pl, parse_dates=["date"])
    overlap = e.merge(l, on="date", suffixes=("_e", "_l"))
    overlap = overlap[overlap["date"] >= LATE_FROM]
    ov = {"rows": int(len(overlap)),
          "max_abs_close_diff": float((overlap["close_e"] - overlap["close_l"]).abs().max()) if len(overlap) else None}
    e = e[(e["date"] >= IDX_START) & (e["date"] < LATE_FROM)]
    l = l[(l["date"] >= LATE_FROM) & (l["date"] <= END)]
    d = pd.concat([e, l]).sort_values("date").reset_index(drop=True)
    return d[["date", "open", "high", "low", "close"]], ov


def read_stock_daily_all():
    p = ad.require(STOCK_FILE)
    d = pd.read_csv(p, usecols=["date", "stock", "open", "high", "low", "close"], parse_dates=["date"])
    d = d[(d["date"] >= STOCK_START) & (d["date"] <= END)]
    return d


def read_cash():
    p = ad.require(CASH_FILE)
    c = pd.read_csv(p)
    c["date"] = pd.to_datetime(c["date"], format="%d/%m/%y %H:%M")
    c = c.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    return c


def read_sign(name):
    """Weekly supertrend SIGN of the existing switch (D03). SC100 rows before 2011-11-25 are never read."""
    rel = SIGN_FILES[name]
    p = ad.require(rel)
    x = pd.read_excel(p, usecols=["Date", "SIGN"])
    uf = ad.usable_from(rel)
    if uf:
        x = x[x["Date"] >= uf]
    x = x.rename(columns={"Date": "date"})
    return x.reset_index(drop=True)


class Series:
    """Daily bars -> weekly frame. All arrays are oldest first."""

    def __init__(self, name, daily, cash=None):
        d = daily.sort_values("date").reset_index(drop=True)
        self.name = name
        self.dates = d["date"].values.astype("datetime64[D]")
        self.o, self.h, self.l, self.c = (d[k].values.astype(float) for k in ("open", "high", "low", "close"))
        self.ohlc4 = (self.o + self.h + self.l + self.c) / 4.0
        iso = pd.DatetimeIndex(d["date"]).isocalendar()
        wk = (iso["year"].values.astype(int) * 100 + iso["week"].values.astype(int))
        last = np.r_[wk[1:] != wk[:-1], True]
        self.widx = np.where(last)[0]                 # index of the last session of each week
        self.wdates = self.dates[self.widx]
        self.wclose = self.c[self.widx]
        self.nw = len(self.widx)
        self.wret = np.r_[np.nan, np.diff(np.log(self.wclose))]
        self.cash_c = None
        if cash is not None:
            lv = cash["price"].values.astype(float)
            cd = cash["date"].values.astype("datetime64[D]")
            pos = np.searchsorted(cd, self.dates, side="right") - 1
            pos = np.clip(pos, 0, len(cd) - 1)
            self.cash_level = lv[pos]               # as-of level on every session of this series

    # forward outcomes from the next session's OHLC4 to the OHLC4 of the last session of week t+h
    def forward(self, h):
        n = self.nw
        ret = np.full(n, np.nan)
        worst = np.full(n, np.nan)
        vol = np.full(n, np.nan)
        cash = np.full(n, np.nan)
        for t in range(n - h):
            e = self.widx[t] + 1
            x = self.widx[t + h]
            if e > x or e >= len(self.c):
                continue
            ent = self.ohlc4[e]
            ret[t] = np.log(self.ohlc4[x] / ent)
            worst[t] = min(0.0, self.c[e:x + 1].min() / ent - 1.0)
            vol[t] = np.nanstd(self.wret[t + 1:t + h + 1], ddof=1) * np.sqrt(52)
            if self.cash_c is None:
                pass
            cash[t] = np.log(self.cash_level[x] / self.cash_level[e]) if hasattr(self, "cash_level") else np.nan
        return ret, worst, vol, cash

    def entry_prices(self):
        """OHLC4 of the session after each week's last session (nan for the final week)."""
        e = self.widx + 1
        p = np.full(self.nw, np.nan)
        ok = e < len(self.ohlc4)
        p[ok] = self.ohlc4[e[ok]]
        return p

    def entry_cash(self):
        e = self.widx + 1
        p = np.full(self.nw, np.nan)
        ok = e < len(self.cash_level)
        p[ok] = self.cash_level[e[ok]]
        return p


def load_indices():
    cash = read_cash()
    out, ov = {}, {}
    for n in IDX_FILES:
        d, o = read_index_daily(n)
        out[n] = Series(n, d, cash)
        ov[n] = o
    return out, ov


def stock_lists():
    """The frozen stock groups (data/stocks.csv written by select_stocks.py)."""
    return pd.read_csv(ROOT / "data" / "stocks.csv")


def load_stocks(tickers):
    cash = read_cash()
    allp = read_stock_daily_all()
    out = {}
    for t in tickers:
        d = allp[allp["stock"] == t][["date", "open", "high", "low", "close"]]
        out[t] = Series(t, d, cash)
    return out
