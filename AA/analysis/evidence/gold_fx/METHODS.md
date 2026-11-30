# Gold vs USD/INR and DXY in the MAUc1 SELL regimes (ad-hoc, 2026-11-30)

Asked by Manu in chat 2026-11-30: "for gold sell regimes check the gold vs USD/INR and DXY relationship".
Regenerate: `python analysis/gold_fx.py` (writes every file in this folder; numbers are in `summary.json` and the CSVs).

**Descriptive only.** No null, no pre-registration, no finding ID, no claim of a tradable edge. Every FX-trend split
is post hoc and the weekly forward returns overlap.

## Inputs

| role | file | status |
|---|---|---|
| Rs gold + signal | `Historical Data/extended_2026-11-20/MAUc1_from_2003/mauc1_supertrend_weekly_extended.csv` (D24c: review, close, SIGN) | APPROVED |
| USD/INR | `inputs/USDINR_daily.csv`, sha256 `3688b2a3…`, daily 2010-01-01 → 2026-11-30 | **NOT APPROVED** - Manu's file from Downloads, source and fetch time unrecorded |
| DXY | `inputs/DXY_daily.csv`, sha256 `8381e848…`, daily 2010-01-04 → 2026-11-30 | **NOT APPROVED** - same |

Checks run on the two FX files before use (closes only are read): no duplicate or out-of-order dates, no gap over
4 days, no blank or non-positive close. Every weekday is present (a global FX calendar, not NSE). USD/INR has 18 rows
with blank open/high/low (Indian holidays, close carried); 3 USD/INR and 31 DXY bars have an open outside high-low
(not read). Largest daily moves are real (2013 taper tantrum, USD/INR +3.7% on 2013-08-28).

## Method

- Weekly grid: MAUc1 review dates 2010-01-08 → 2026-11-20 (880 weekly returns). FX on a review date = the last FX
  close on or before it (never more than 4 days old).
- Weekly log returns over review t → t+1: `g` MAUc1 (Rs gold), `u` USD/INR, `x` DXY, `d = g − u`
  ("implied dollar gold" = MCX ÷ USD/INR). `g = d + u` exactly.
- `d` is not spot XAU/USD: it also carries India's import duty and the local premium, so a duty change lands in `d`
  (the 2024-07-23 cut from 15% to 6% fell in the week before the 2024-07-26 SELL flip).
- The week t → t+1 belongs to the regime of SIGN[t] (the regime held through that week).
- A SELL spell runs from its first SELL review to the first BUY review after it. The spell open at 2026-11-20 is
  reported separately and left out of the spell counts. The first BUY spell began before 2010-01-08 and is left out of the BUY counts; the first SELL spell starts 2010-01-22.
- Rupee share of variance = (var u + cov(d, u)) / var g.
- FX-trend sweep: in SELL weeks, split by the FX change over the 4, 13 or 26 weeks to t; report Rs gold over the next
  1, 4 or 13 weeks (whatever the SIGN does after t). Spell-level check: FX trend at each spell's first review vs the
  spell's Rs gold return.
- Timing mismatch: MCX closes about 23:30 IST, DXY at the New York close, USD/INR at an unrecorded time. Weekly
  returns soften it.

## Files

`weekly.csv` (the panel), `regime_stats.csv` (BUY vs SELL weeks), `spells.csv` (every BUY and SELL spell with the
Rs-gold / dollar-gold / rupee split and FX trend at entry), `same_week_split.csv`, `fx_trend_sweep.csv`,
`rolling_corr_52w.csv`, `summary.json`.
