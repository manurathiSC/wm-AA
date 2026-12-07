# SD PLAN: do the slope, curvature and jerk (D1, D2, D3) of a price series say anything about what comes next, on the three indices we run and on a few Growth-at-a-Fair-Price stocks?

**Written 2026-12-07 by Claude, on Manu's request in chat. Status: DRAFT, awaiting Manu's approval. Nothing here has been run.** No D1, D2 or D3 has been computed, and no price or return has been read for this plan. On approval, §1-§3 of each test are frozen as `tests/SD-T0n/SD-T0n.md` and win over this plan where they differ. A revision goes beside this file as `PLAN_v2.md`; this file is never overwritten.

Read with `../AGENT.md` (the framework), `../AA/CLAUDE.md` and `../AA/data/APPROVED_DATA.md` (the data boundary), and the method note `C:\Users\manur\Repos\wm-research\common\methods\SP500 slope derivatives.md` (the method, called "the note" below).

---

## 0. What Manu asked, in his words

> "lets just first test the methodology on the three indices plus few stocks from the growth at fair price stocks. and lets run a analysis on combination of D1, D2, D3 is giving us. what we can say about these levels across the indices we are running. for this lets create a separate folder inside this repo and perform the test, you can plan the tests, to judge the levels. perform the null test hypothesis also, if its eligible."

Claude's reading:

- **Series:** Nifty 100, Midcap 100, Smallcap 100 (the three indices behind the AA switch), plus a few stocks held by SCMO_0003 (Growth at a Fair Price Model).
- **Question:** what do the *levels and combinations* of D1, D2, D3 tell us, series by series and across the three indices?
- **Null:** run wherever a chance claim is made. Descriptive tables carry no chance claim and get no null (§1).
- **Out of scope:** changing the AA books. This project tests the method on its own. Whether it improves the switch is a later test, and only if this one passes.

## 1. Which parts are eligible for a null

| Part | Question | Claim about chance? | Null |
|---|---|---|---|
| **SD-T01** Levels and states | What values do D1, D2, D3 take, how long do states last, and do the three indices agree? | No, description only | None. Every table is labelled descriptive and generates no finding. |
| **SD-T02** State and what follows | Does the (D1, D2, D3) state carry information about forward return or forward risk? | Yes | Spell-order permutation of the state path (deciding), circular time shift (secondary). |
| **SD-T03** What happened at each level | For every state and level band: what was the forward return, drawdown, volatility and excess over cash, do the levels differ by more than chance, and is the ordering stable? | Yes, for "the levels differ"; the profile itself is descriptive | Spell-order permutation of each partition's label path (deciding), circular time shift (secondary). |
| **SD-T04** Timing rules | Does a rule built from the state choose *when* to be in better than chance, after cost? | Yes | Random timing at matched exposure (N4.9, deciding), free spell lengths (N4.10, beside it), circular shift (secondary). |

Kind of experiment (AGENT.md task 2): SD-T02 and SD-T03 are **cross-sectional-style signals on one series** (the unit is a week; the null keeps the series and breaks alignment). SD-T04 is a **timing rule**.

## 2. Data (approved files only; nothing is fetched or rebuilt)

Paths are relative to `../AA/`. Run `python data/check_approved_data.py` before Step 1 and at the top of every `run.sh`; non-zero exit means stop and ask Manu.

| Role | File | Dates | Note |
|---|---|---|---|
| Index prices, early | `Historical Data/extended_2026-11-12/index_daily_pre2019/{Nifty100,MC100,SC100}_daily_ohlcv.csv` (D25) | to 2019-01-04 | **Smallcap 100 rows before 2011-10-03 are never read** (standing rule 7). Warm-up counts as reading. |
| Index prices, late | `Historical Data/extended_2026-11-20/index_daily_2019_2026/{Nifty100,MC100,SC100}_daily_ohlcv.csv` (D25d) | 2019-01-01 to 2026-11-20 | Price indices, no dividends. No bar on 3 Budget Saturdays: carry the last close and count. |
| Stock prices | `Historical Data/extended_2026-11-25/holdings_ohlc/SCMO_0003_ohlc.csv` (D18) | 2014-07-01 to 2026-11-25 | Apply `data/holdings_matrix/price_corrections.csv` (mandatory). |
| Which stocks | `data/holdings_matrix/SCMO_0003_holding_weight_matrix.csv`, `..._columns.csv` (D19) | baskets 2014-03-03 to 2026-09-10 | Used only to pick stocks (§4). |
| Cash for SD-T04 | `Historical Data/LBES_Adjusted_Price_data_extended_2026-11-25.csv` (D11) | to 2026-11-25 | Source caveats in `APPROVED_DATA.md` are disclosed in the write-up. |
| Existing switch, for comparison only | `Historical Data/extended_2026-11-20/Master/Master_{Nifty100,MC100,SC100}.xlsx` (D03) | SC100 usable from 2011-11-25 | Benchmark in SD-T04, never an input to D1-D3. |

A project-level data review (AGENT.md task 0) is written first as `data/DATA_REVIEW.md` using the AA reviews as the pattern. The three indices' D25/D25d splice at 2019-01-01 to 2019-01-04 is checked there (overlap equal).

**Environment:** the system Python has NumPy 2.4.6 and pandas that crash on import warnings. Production pins are pandas 2.2.3 / numpy 1.26.4, so use a venv; the code is plain NumPy either way.

## 3. The calculation, fixed once

Exactly the note's §2, with these choices, all frozen:

| Choice | Fixed value | Why |
|---|---|---|
| Sampling | **Weekly**: the last session of each week, close | The AA switch decides weekly. The note used monthly averages, which it flags as untradable (note §11). |
| Series | ln(close) | As the note: derivatives read as % per week. |
| Smoother | EMA, k = 2/(w+1), seeded at the first value; `ema`, `diff`, `regime` copied from the note's §12 | Reproducible. Causal: the value at week t uses closes up to t only. |
| w (weeks) | grid **{6, 13, 26}**, reference **13** (the middle) | 26 weeks is the note's 6 months. Reference chosen by grid position, never by result. |
| Burn-in | first 104 weeks of each series are never scored | D3 passes four EMAs; at w = 26 its lag is about 50 weeks (note §10). |
| Scored window, indices | **W = 2013-10 to 2026-11-20**, split **W1** (to 2018-12-28) and **W2** (2019-01-04 on) | Burn-in starts 2011-10-03 (Smallcap 100 rule). |
| Scored window, stocks | 2016-07 to 2026-11-25 | Bars start 2014-07-01. |
| Forward horizons | **h = 8 and h = 13 weeks** (primary); h = 4 (descriptive) | 8 weeks added at Manu's request, 2026-12-07 |
| Decision and fill | State known at the close of the last session of week t. Forward outcomes start at the **OHLC4 of the next session**. | No look-ahead: the state cannot see its own entry price. |

**Level language (descriptive and used in tests).** D1, D2, D3 are in different units and the three indices have different volatility, so a raw level cannot be compared across them. Two views are fixed:

- **Sign state:** the 8 combinations of (D1 ≥ 0?, D2 ≥ 0?, D3 ≥ 0?). The four D1/D2 cells are the note's regimes; D3 splits each in two.
- **Level band:** the point-in-time **quintile** of each derivative within the series' own history up to that week (expanding window, at least 104 weeks). Also reported: D2 and D3 divided by the series' trailing 52-week standard deviation of weekly returns, so units are comparable across series.

## 4. Which stocks (the rule is written now, run by a script, output frozen before any return is read)

"A few stocks from the Growth at a Fair Price stocks" is read as **SCMO_0003's holdings**. Rule: from `SCMO_0003_holding_weight_matrix.csv`, rank every stock by the **number of the 52 baskets (2014-03-03 to 2026-09-10) in which it is held**; ties broken by mean weight, then alphabetically. Take the **top 8** that have price bars for the whole stock window. `select_stocks.py` writes `stocks.csv`; it reads no price.

**The rule applied (2026-12-07, weights only, no price or return read).** `SCMO_0003_holding_weight_matrix.csv`, 52 baskets 2014-03-03 to 2026-09-10. Ranked by baskets held, then mean weight over all baskets:

| # | Stock | Baskets held (of 52) | Held between | Mean weight when held |
|---|---|---|---|---|
| 1 | GHCL | 13 | 2015-09 to 2023-09 | 9.5% |
| 2 | K.P.R. Mill | 9 | 2015-06 to 2018-02 | 8.0% |
| 3 | Bharat Electronics | 8 | 2019-12 to 2026-03 | 12.5% |
| 4 | UPL | 8 | 2014-03 to 2023-03 | 10.1% |
| 5 | Siyaram Silk Mills | 8 | 2015-06 to 2022-12 | 9.3% |
| 6 | KNR Constructions | 7 | 2019-12 to 2021-06 | 17.2% |
| 7 | JSW Steel | 7 | 2018-05 to 2019-12 | 12.8% |
| 8 | DCM Shriram | 7 | 2014-03 to 2019-09 | 10.3% |

Next in line: Kirloskar Oil Engines, Garware Technical Fibres, Granules India, Welspun Corp (7 each). All eight have price bars from 2014-07-01 to 2026-11-25 (3,058 to 3,066 sessions; Siyaram and DCM Shriram miss 8 special sessions, which weekly closes do not need). The frozen window requirement is "bars on at least 99.5% of sessions". **The price panel covers the whole window whether or not the stock was held**, so the tests never depend on when the model held it. 7 of the 197 stocks in the file stop before 2026-11-25 and are not eligible for this rule.

**Contaminant, written now:** stocks that the model held many times were chosen *because* they did well, so their raw returns are biased up. The tests compare a stock's states with the same stock's other states, which cancels the level of the bias but not its timing. The stock results are labelled secondary for this reason.

## 5. SD-T01: levels and states (descriptive, no null, no claims)

Outputs, per series and window (W, W1, W2), for the reference w = 13 and again for 6 and 26:

1. **Distribution of each derivative:** percentiles 5/25/50/75/95 in raw units and in volatility units; the share of weeks with D1 ≥ 0, D2 ≥ 0, D3 ≥ 0.
2. **The 8-state table:** weeks in each state, share of time, number of spells, median and maximum spell length.
3. **Transition matrix** between the 8 states, week to week.
4. **Level bands:** for D1 quintile × D2 quintile, the number of weeks (where do the three indices actually sit?).
5. **Cross-index agreement:** share of weeks all three indices share the same D1/D2 regime; pairwise state agreement; the same for "all three D1 ≥ 0", set beside the AA switch's IN state (all three supertrends BUY) to show how the two tell the same story or not.
6. **Order of turns (the note's lead-lag claim):** for each D1 zero-crossing (peak or trough), the weeks since D2's and D3's latest zero-crossing in the same direction. Reported as a distribution. **Reported beside a mechanical baseline**: the same table on 1,000 return-shuffled paths of the same series (returns drawn with replacement, same length). A smoothed derivative always leads its integral, so the lead only means something against what random returns produce. This baseline is a description of mechanics, not a test, and no pass mark attaches to it.
7. **Agreement with the supertrend:** for each index, the share of weeks D1 ≥ 0 agrees with the weekly SIGN (BUY) from 2011-11-25, and the weeks the two disagree.
8. **What followed each state:** moved to **SD-T03**, which carries the full profile and the test of whether the levels differ. SD-T01 stays about what the levels *are*, not what followed them.
9. **Stocks:** the same tables, one per stock.

**Gates before anything is read (also the validity gates for SD-T02, SD-T03 and SD-T04):**

| Gate | Check |
|---|---|
| **V1 reproduces the note** | From the note's own printed inputs (Oct 2026: S = 8.92502, D1 = 0.014179, D2 = −0.000273, D3 = −0.000155; Nov log price 8.93845), the code returns the note's Nov values (S 8.92886, D1 +1.122%, D2 −0.104 pp, D3 −0.033 pp) to the printed digits. Also the raw-difference example (w = 1). Needs no outside data. |
| **V2 no look-ahead** | Truncating the series at any week T and recomputing gives the same D1, D2, D3 and state for all weeks ≤ T. Run on every series at 20 random T. |
| **V3 independent check** | A second implementation written from the note's formulas only, sharing no code with the first (AGENT.md task 7), agrees on every state of every series; and 20+ planted corruptions (a shifted week, a wrong w, a dropped bar) are caught. |
| **V4 calendar** | Weekly series built from the daily files: no week lost, Budget Saturdays carried and counted, D25/D25d overlap equal. |

## 6. SD-T02: does the state carry information about what follows (null eligible)

**Hypotheses (written so they can fail).** For each series, reference w = 13, and **two forward horizons, h = 8 and h = 13 weeks, both primary** (added at Manu's request, 2026-12-07; each hypothesis is stated and tested at each horizon). Forward outcomes are measured from the next session's OHLC4 to the OHLC4 of the last session of week t + h:

| ID | Statement | Statistic (deciding, direction) |
|---|---|---|
| **H1 risk** | After "falling, speeding up" (D1 < 0 and D2 < 0, call it S1), the next h weeks are *worse in the worst case* than after other weeks | Mean of the worst close-to-entry fall over the next h weeks, S1 weeks minus other weeks; **lower is the hypothesis** |
| **H2 return** | After "rising, speeding up" (D1 ≥ 0 and D2 ≥ 0, S2), the next h-week return is higher than after other weeks | Mean h-week log return, S2 minus other weeks; higher |
| **H3 jerk** | Inside "rising, slowing" (D1 ≥ 0, D2 < 0), a negative D3 is followed by *worse* outcomes than a positive D3 | Mean worst close-to-entry fall over h weeks, D3 < 0 minus D3 ≥ 0 within the cell; lower |

H1 is the note's strongest finding (note §7); H2 its return finding; H3 is the question D3 adds anything beyond D1 and D2, which the note never tested.

**Volatility is the obvious confound.** Falling markets are volatile markets, and volatility clusters, so H1 could be only that. Every statistic above is therefore computed **within trailing-volatility terciles** (the point-in-time tercile of the 13-week realised volatility of weekly returns, expanding rank) and averaged with the state's own tercile weights: "S1 against other weeks *of the same recent volatility*". The unstratified number is reported beside it.

**Null (deciding): spell-order permutation (N4.4-style, persistence kept).**
- *Cut* the series' 8-state path (scored window) into maximal spells.
- *A draw:* shuffle the order of all spells, keep each spell's label and length, and re-lay them over the real forward-outcome series. 2,000 draws, fixed seeds, no draw excluded.
- *Held identical:* the series, the calendar, the share of weeks in every state, every spell length, the state persistence. *Broken:* when each spell falls relative to the market.
- A permuted state path has the same overlap structure as the real one, so overlapping h-week outcomes are handled by the null itself, not by an assumed sample size.
- **p = (1 + #{null at least as good}) / (D + 1)**, with ties counted against the result (N6.1).

**Secondary null: circular time shift (N4.4).** Shifts k of at least 52 weeks and at most N − 52 (outside the state's memory and the horizon), one draw per k, no seed, quoted as "beats j of K shifts" (not a percentile finer than 100 / K). Print the state autocorrelation at every excluded lag.

**If the two disagree:** the deciding null (spell permutation) decides, both are reported, and a disagreement is pre-registered as **inconclusive**, not a pass.

**Pass criteria (one table per series group).**

| Criterion | Rule |
|---|---|
| P-index | For each of H1, H2, H3 at each horizon h ∈ {8, 13}, an index passes if p ≤ 0.05 on the deciding null, **Holm-adjusted over the family of 18 (3 hypotheses × 2 horizons × 3 indices)**, **and** the effect has the hoped sign in both W1 and W2 |
| Hypothesis verdict, per horizon | A hypothesis passes at a horizon if **at least 2 of the 3 indices** pass at that horizon |
| Hypothesis verdict, overall | A hypothesis is **supported** only if it passes at **both** h = 8 and h = 13. Passing at one horizon only is reported as **horizon-specific, not supported**. Written now so a horizon is not chosen after the results. The two horizons overlap heavily (the 8 weeks are inside the 13), so they are one test seen twice, not two confirmations |
| Honest count | The three indices are one market seen three ways (their weekly returns are highly correlated). Print the correlation; read "2 of 3" as closer to 1.5 independent looks |
| Stocks (secondary) | Same rule, Holm over 48 (3 hypotheses × 2 horizons × 8 stocks), reported as "k of 8 stocks pass"; a hypothesis is supported on stocks if ≥ 6 of 8 sign-agree and ≥ 3 of 8 pass |
| Draws and multiplicity | D = 2,000: 2,001 ≥ m / α = 48 / 0.05 = 960 (largest family), so the smallest p (1/2,001) can clear every Holm threshold |

**Descriptive only, no claim:** the other 7 sign states, the 25 level-band cells, h = 4, and w = 6 and 26 (h = 8 and 13 are primary, not descriptive) (a robustness block: does the verdict move with w; a best-of-sweep adjusted p per N6.8 with shared randomness is printed beside it).

**Evidence and power.** Count independent observations, not weeks: forward windows overlap, so a series of about 690 weeks holds about 86 non-overlapping 8-week windows and about 53 non-overlapping 13-week ones. Print the HAC-corrected (Newey–West, at least h − 1 lags: 7 for h = 8, 12 for h = 13) standard error beside every null result. **MDE** = 2.5 × the null's standard deviation of the statistic (95th percentile at 80% power, N6.6/task 9), computed from the null draws *before* the real statistic is read and written into §3, in the statistic's own units, printed beside every FAIL as "undetectable below X".

**Controls (N6.7), run first:**
- **Negative control:** the same pipeline on return-shuffled series (no structure by construction). The share of hypotheses that "pass" must be near 5% before any real result is read.
- **Positive control:** plant a known effect (add 0.6 pp to the 8-week and 1 pp to the 13-week return after every S2 week, in proportion to the horizon) into a copy of the real returns; the pipeline must detect it. If it cannot, the test could not have seen a real effect of that size and the write-up says so.

## 7. SD-T03: what happened at each level, and do the levels differ (for allocation; null eligible for the "differ" claim)

**Why this test exists (Manu, 2026-12-07):** "what happened in each of these levels. this will help us in doing asset allocation if the levels are differentiated by different stats for eg. return or drawdown. i think the original md also had this kind of analysis." It did: note §7 tabulates four regimes by average 12-month return, share lower a year later, share with a 10%+ drop, and monthly volatility. SD-T03 does that for **every level and combination** on the Indian indices and stocks, and then asks whether the differences are bigger than chance and **stable**, because a differentiation that is noise or flips between sub-periods is no use for allocation.

**Cells (partitions of the scored weeks).** Each partition is a label path, one label per week:

| Partition | Cells | Role |
|---|---|---|
| **P4** the four D1/D2 regimes (the note's) | rising-speeding up, rising-slowing, falling-speeding up, falling-slowing | primary |
| **P8** the eight (D1, D2, D3) sign states | P4 split by the sign of D3 | primary |
| **QD1, QD2, QD3** the point-in-time quintile of each derivative | 5 each, from lowest to highest | secondary |
| **Q-grid** D1 quintile × D2 quintile | 25 | descriptive only, many cells will be thin |

**The profile (one table per series, partition, window and horizon h ∈ {8, 13}; h = 4 descriptive).** The note's columns, plus drawdown and cash:

| Column | Definition |
|---|---|
| Weeks, spells, share of time | spells (maximal runs in the cell) are the independent unit; weeks overlap |
| Forward return | mean and median over the next h weeks, from the next session's OHLC4 |
| Share lower | share of weeks with a negative forward return (the note's "lower a year later") |
| Worst fall | mean and median of the worst close-to-entry fall over the next h weeks |
| Share with a deep fall | share of weeks whose worst fall is at least T; **T = 10% for the indices (the note's), 20% for the stocks**, fixed now |
| Forward volatility | standard deviation of weekly returns over the next h weeks, annualised |
| Return per unit of worst fall | mean forward return ÷ mean worst fall |
| Excess over cash | mean forward return minus the LBES cash return over the same weeks |

A cell with fewer than **10 spells** is printed and marked **thin**; it is never tested or used in a verdict.

**Across the three indices.** (a) The same profile for each index side by side. (b) Cells defined on the **Nifty 100** state, with the outcome the forward return of **Midcap 100 minus Nifty 100** and **Smallcap 100 minus Nifty 100**: does the large-cap level say anything about small caps against large? Descriptive. (c) The agreement of the cells' ordering across indices (below).

**Hypotheses.** For each partition, series and horizon h:

| ID | Statement | Deciding statistic |
|---|---|---|
| **L1** | The cells differ in their mean forward return | **S_between** = Σ over non-thin cells of (n_c / N)(m_c − m)², m_c the cell's mean, m the all-weeks mean, n_c weeks |
| **L2** | The cells differ in their mean worst fall | S_between on the worst fall |

S_between is the statistic because it does not choose a best or worst cell after seeing the numbers (N6.3). It is one-sided by construction (larger is more differentiated). **Secondary, same null, reported beside it:** the spread (best cell mean minus worst, in pp); for QD1-QD3 the absolute Spearman correlation between band (1 to 5) and the outcome, with its sign (the direction is reported, not assumed: a negative slope, as in mean reversion, is as useful for allocation as a positive one).

**Null (deciding): spell-order permutation of that partition's own label path (N4.4-style, as SD-T02).** Cut the partition's label path into maximal spells, shuffle the spell order, re-lay them over the real forward-outcome series, and recompute the statistic. 5,000 draws, fixed seeds. Cell sizes, spell counts, spell lengths and persistence are held exactly, so the thin-cell rule is identical in every draw and the overlap of the forward windows is inside the null. **Secondary:** circular shift (N4.4) as in SD-T02. If they disagree: the spell permutation decides, and the disagreement is **inconclusive**.

**Beyond volatility.** The worst fall differs across cells largely because falling markets are volatile and volatility clusters. Two readings are fixed now: **raw** differentiation (the deciding one, because for allocation it does not matter why the cells differ) and **within trailing-volatility terciles** (as SD-T02; the "beyond recent volatility" reading). The verdict says which of the two holds.

**Stable.** A partition's ordering is **stable** if the Spearman correlation between the cells' mean outcomes in **W1 and W2** is at least **0.6**, and the cells' ordering agrees across indices (mean pairwise Spearman across the three indices ≥ 0.5). Written now: a differentiation that passes the null but fails stability is reported as **differs, not stable**, and is not carried into an allocation reading.

**Pass criteria.**

| Criterion | Rule |
|---|---|
| Differs | For a partition, outcome and horizon: Holm-adjusted p ≤ 0.05 on the deciding null for an index; **at least 2 of the 3 indices** (the same "closer to 1.5 independent looks" caution as SD-T02) |
| Families (Holm, within each) | **Primary:** P4 and P8 × 2 outcomes × 2 horizons × 3 indices = 24 (stocks: × 8 stocks = 64). **Secondary:** QD1, QD2, QD3 × 2 × 2 × 3 = 36 (stocks 96) |
| Draws | D = 5,000: 5,001 ≥ m / α = 96 / 0.05 = 1,920 (largest family) |
| Usable for allocation | Differs **and** stable **and** at both horizons h = 8 and 13 (as SD-T02's both-horizons rule). Anything less is reported as exactly what it is: differs / differs, not stable / horizon-specific / not detected |
| Stocks (secondary) | Same rule; supported on stocks if at least 3 of 8 pass and at least 6 of 8 agree in the sign of the best-minus-worst ordering |

**Controls (N6.7), as SD-T02:** the negative control on return-shuffled series must pass near 5% of the primary family; the positive control plants a known difference between two P4 cells (+1 pp over 13 weeks in the "rising, speeding up" weeks) and the pipeline must detect it. **MDE** = 2.5 × the null's standard deviation of S_between, computed from the null draws before the real statistic is read and printed beside every FAIL as "undetectable below X", in the statistic's units and as the implied best-minus-worst spread in pp.

**The allocation sheet (descriptive, no claim, no weights).** One table per index from the profile: for each P4 and P8 cell, its share of time, expected h-week return, excess over cash, worst fall, return per unit of worst fall, the stability flag and the SD-T03 verdict. **No allocation rule or weight is derived in this test.** Turning a differentiation into an allocation is a later test, run against its own null and costs. A level that is stable but whose differences are smaller than a round trip costs (20.8 bps) is marked **not tradable at this size**.

## 8. SD-T04: do rules built from the state choose *when* better than chance (null eligible)

SD-T04 asks the project-relevant question: does using D1/D2/D3 as a timing rule beat chance, and how does it compare with the supertrend the AA switch already uses.

**Rules** (each decided weekly on the reference w = 13; trade at the next session's OHLC4; **20.8 bps round trip**, the AA convention; cash earns the LBES return):

| Rule | In the index when | Idea (from the note's §8) |
|---|---|---|
| **A slope** | D1 ≥ 0 | the note's best rule |
| **B speeding up** | D1 ≥ 0 and D2 ≥ 0 | the note's rule that did worse |
| **C dial** | 100% if D1 ≥ 0 and D2 ≥ 0; 50% if D1 ≥ 0 and D2 < 0; 0% if D1 < 0 | the note's "risk dial" |

Rule C's exposure steps use the same N4.9 spell logic with three levels.

**Statistic (deciding):** after-cost total return over the scored window; secondary: maximum drawdown, Sharpe, time invested, number of round trips. **Benchmarks beside the null, not nulls:** buy-and-hold; the constant mix at each rule's average exposure (so lower drawdown from lower exposure is visible, note N4.9); the **existing weekly supertrend SIGN** on the same index from 2011-11-25, run through the same engine and cost.

**Null (deciding): random timing at matched exposure (N4.9).** Cut the rule's in/out (or exposure-level) path into spells; shuffle the in-spells and the out-spells separately; re-interleave from the rule's first state; run each draw through the same engine. 1,000 draws. **Beside it, N4.10** (free spell lengths, exact sampler, bounds fixed from the rule's own shortest and longest spells before any return is read). **Secondary:** circular shift at shifts beyond the longest lookback and longest spell.

**Pass criteria:**

| Criterion | Rule |
|---|---|
| Index-rule | p ≤ 0.05 on N4.9 (after cost), Holm over the family of 9 (3 rules × 3 indices; SD-T04 decides weekly and has no forward horizon), **and** a positive edge over the null median in both W1 and W2 |
| Rule verdict | At least 2 of 3 indices pass |
| Against the supertrend | Descriptive: the rule's after-cost total return and drawdown beside the SIGN's on the same index and window. No pass mark (the supertrend is a comparator, not a chance null) |
| Reportability | A rule with fewer than 8 round trips in a window is **NOT REPORTABLE** for that window (the null has too few spells to differ from the rule); the MDE is computed from the round-trip count |

**Stocks (secondary):** the same rules on the 8 stocks, Holm over 24; also run at 50 bps round trip (R1).

**Robustness (pre-registered):** costs 0 and 50 bps; leave one spell out (the longest), as T14-T16 did; w = 6 and 26 with a best-of-sweep null across the 3 rules × 3 w settings, sharing the draws.

## 9. Worked example, written into each test's §3 now and filled by `analyse.py`

One real decision (a date, the closes, S, D1, D2, D3, the state, the entry price), one path (units, value, statistic), one null draw (its seed, 20 weeks of real versus permuted state side by side, its statistic), one ranking (counts below, equal and above, percentile, p, null median, edge), and each comparator's number on the same realisation. A reader must be able to redo them by hand.

## 10. Folder layout

```
slope_derivatives/
  PLAN.md                  this file
  data/                    DATA_REVIEW.md, stocks.csv (selection output), inputs manifest, weekly series cache
  src/                     sd_calc.py (the pipeline), verifier/ (independent implementation), engine (R1 convention)
  tests/
    SD-T01/                levels and states: write-up, scripts, evidence
    SD-T02/                state and what follows: write-up, null scripts, evidence
    SD-T03/                what happened at each level: profile tables, null scripts, allocation sheet, evidence
    SD-T04/                timing rules: write-up, null scripts, evidence
  findings/                one entry per claim, with ID, status, evidence, reproduce command
```

## 11. Order of work (each step ends on a gate)

| Step | Work | Done when |
|---|---|---|
| 0 | Data review; `select_stocks.py`; `check_approved_data.py` exit 0 | `DATA_REVIEW.md` has a verdict for every input; `stocks.csv` frozen |
| 1 | Freeze §1-§3 of SD-T01, SD-T02, SD-T03, SD-T04 (this plan becomes their text; MDEs computed from null draws only) | Manu approves the frozen designs |
| 2 | `sd_calc.py`, independent verifier, engine; gates V1-V4 | all gates pass; 20+ corruptions caught |
| 3 | Controls: negative and positive, on the real calendars | negative control near 5%, positive control detected |
| 4 | Run SD-T01, then SD-T02, SD-T03, SD-T04, in that order; **no design change after SD-T01's outputs are read** | `analyse.py` prints every table |
| 5 | Findings, verdict tables, results page (AGENT.md R10) | each criterion PASS or FAIL with MDE beside each FAIL |

## 12. What this test is not asking

- Whether D1-D3 *should replace* the AA supertrend switch. SD-T04 only places the rules beside it.
- Building an **allocation rule or weights** from the level profile. SD-T03 only says whether levels differ and are stable; an allocation rule is a later test with its own null and costs.
- Whether the note's S&P 500 statistics hold. SD-T01 gate V1 reproduces the note's arithmetic; the S&P data itself is outside the approved list and is not read.
- Anything about the books' gold sleeve or the MAUc1 signal.
- Anything about stock *selection*. The stocks are a sample of series to test the method on.

## 13. Known limits, stated before the run

- **About 13 years and 3 correlated indices.** The note itself found its effect significant over 155 years but not in 27 (t = 1.02 for 2000-2026). With about 690 weeks and 86 non-overlapping 8-week and 53 non-overlapping 13-week windows per index, a modest effect may be undetectable; the MDEs say how large. A "FAIL" will mean "not detected at this size", never "no effect".
- **Weekly closes are not the note's monthly averages.** The note flags that its averaging creates a spurious link between months and needed a one-month gap. Weekly closes avoid that artefact; the next-session fill is the equivalent gap.
- **Smoothing lag.** At w = 13 the cascade delays D3 by about 24 weeks (2(w − 1)). The switch decisions the AA books make are faster; a slow signal may lose to the supertrend simply by being late (note §10).
- **Price indices, no dividends**; stock prices are price return.
- **Thin cells.** With about 690 weeks and spells that last weeks to months, the 8 sign states and the 25-cell grid will have few independent spells each. The cells that matter for allocation (P4) have the most; thin cells are printed, never tested.
- **Index tests are one market.** The note's "2 of 3 indices" is corroboration, not three independent confirmations.

## 14. Decisions for Manu before this becomes frozen

| # | Decision | Claude's default |
|---|---|---|
| 1 | Folder name and numbering | `slope_derivatives/`, tests `SD-T01` to `SD-T04` |
| 2 | Stocks: how many, and the rule | top 8 by baskets held of 52 in SCMO_0003 |
| 3 | Sampling, w grid and forward horizons | weekly, w ∈ {6, 13, 26}, reference 13; **h = 8 and 13 weeks both primary** (h = 4 descriptive); supported only if it passes at both |
| 4 | Include SD-T04 (timing rules) now or stop after SD-T01 to SD-T03 | include, since it is the question that bears on the switch |
| 7 | Add a **control group of 8 stocks drawn at random** (fixed seed) from the stocks with full price history, beside the 8 most-held? Comparing the two shows how much of the stock results is selection bias | yes, as a second stock group (family sizes: stocks 2×) |
| 6 | SD-T03 thresholds: thin cell below 10 spells; deep fall T = 10% (indices) and 20% (stocks); stable = W1/W2 rank correlation ≥ 0.6 and cross-index ≥ 0.5; 5,000 draws | as written in §7 |
| 5 | Cost for stocks | 20.8 bps (AA convention), 50 bps as a robustness run |
