# Switch lag breakup (ad-hoc, Manu 2026-12-04; follow-up to outsell_anatomy)

**Questions.**
1. Is the parent's drawdown in OUT-SELL weeks worse than in IN or OUT-BUY weeks? Was the drawdown it carries into an OUT-SELL spell made in the OUT-BUY weeks before it?
2. Does the three-index supertrend switch react late, on exit and on re-entry? How does the parent's return break up around each OUT episode, and which fixes does the data support?

Descriptive, post-hoc, seen data; no null, no chance claim, no finding ID.

**Reproduce.** From `AA/`: `python analysis/outsell_anatomy.py && python analysis/regime_lag.py && python analysis/regime_lag_page.py`. Page: `regime_lag.html` (from `page_template.html`), published at https://claude.ai/artifact/5pESex8idX6G15MT9o9B6U.

**Per-smallcase views (added 2026-12-04).** `summary.json` holds `views` (`mean` plus one per parent: SCMO_0003, 0007, 0010, 0029), each with every page figure computed for that parent alone. The top-level keys are the `mean` view. The page has a picker, and every chart, table and sentence redraws for the chosen view. Per parent, two numbers differ from the mean:
- OUT-BUY weeks' net while OUT: −10 / −26 / +14 / +22 log pts (0003 / 0007 / 0010 / 0029).
- Exit lag: 34-39%.

OUT-SELL weeks' net is +61 to +68 in every parent.

**Gold counted (added 2026-12-04).** Each OUT episode also records, from exit close to re-entry close and split by the regime held each day, the log return of:
- T16 rev1's `80-orig` and `80-par` daily NAVs at 20.8 bps (chained W1 → W2 like the parent);
- GOLDBEES and cash, from T16's `headline/{w1,w2}/regime_basis_levels.csv`.

Totals over the 16 episodes, mean of the four parents (log points):

| Holding | OUT-BUY weeks | OUT-SELL weeks | All OUT weeks |
|---|---|---|---|
| Parent | 0 | +65 | +65 |
| `80-orig` | +64 | +10 | +74 |
| `80-par` | +63 | +66 | +129 |
| GOLDBEES | +76 | +30 | +106 |
| Cash | +18 | +8 | +26 |

The same pattern holds in every parent: in OUT-BUY, `80-orig` earned +63 to +66 against the parent's −26 to +22; in OUT-SELL, gold earned +30 against the parent's +61 to +68.

**Inputs.** As `outsell_anatomy` (T16 rev1 decisions and `hold_parent` daily NAVs; approved D03 / D24c signals to 2026-11-20), plus its `weekly_spans.csv`.

**Method.**
- **Per-regime figures.** Session returns are attributed to the regime held at the previous close (T16 E13). Weekly figures use decision-to-decision spans. "Own curve" chains only that regime's sessions.
- **Carried drawdown.**
  - For each spell, take the last session at the running peak before its first session.
  - Split the parent's log return from that session to entry by the regime held each day. The parts sum to the log drawdown at entry.
- **OUT episodes.** These are maximal runs of non-IN sessions with an IN spell before them and a re-entry inside the window: 16 episodes. Four points are marked on each:
  - **peak:** the parent's highest close in the preceding IN spell, up to the exit;
  - **exit:** the close of the switch's trade session;
  - **low:** the lowest close while OUT;
  - **re-entry:** the close of the re-entry trade session.
- **Episode breakup.** Five log-return pieces:
  - peak → exit;
  - exit → low;
  - low → re-entry, split by regime;
  - re-entry → the highest close of the following IN spell;
  - exit → re-entry net, split by regime.
- **Lag shares.** Exit lag share = Σ(peak → exit) / Σ(peak → low). Re-entry lag share = Σ(low → re-entry) / Σ(low → next IN peak).
- **Event study.** Mean-of-books weekly log path from −20 to +20 decisions around each IN → OUT (14) and OUT → IN (15) event. Events that are not 20 weeks clear of the window edges are dropped.
- **Stop-loss.** The parent is held from each OUT-SELL spell's first session. Once it closes `s` below its entry level, it is flat (0 return) for the rest of the spell. s = 3, 5, 8, 10%.

**Headline (2014-09-01 → 2026-11-20, mean of four parents).**
- **Regime comparison.**
  - OUT-SELL: 46% a year while held; vol 23%; 7.4% of weeks −5% or worse; worst week −12.2%; own-curve worst fall −23%.
  - IN: 34%; vol 21%; 3.4%; −11.8%; −24%.
  - OUT-BUY: −1%; vol 24%; 7.4%; −20.7%; −53%.
  - OUT-SELL repairs 0.54 log pts of drawdown per session against 0.47 created.
- **Carried drawdown.** OUT-SELL spells start about 15 log points below the peak: about 9 made in OUT-BUY, 6 in IN, 0 in OUT-SELL. From OUT-BUY: 18 log points, 62% from OUT-BUY.
- **Lag.** 36% of the peak → low fall came before the exit (median 3 weeks peak → exit). 49% of the low → next-peak rise came before re-entry (median 9 weeks low → re-entry).
- **Parent while OUT.** Net +65 log pts, all in OUT-SELL weeks; OUT-BUY weeks net 0. The missed rally of +254 is 96 in OUT-SELL and 157 in OUT-BUY. The exit avoided 188 of falls and gave up 107 before it.
- **Possible fixes.**
  - OUT-BUY weeks with k = 0: +0.16%/wk, worst week −20.7%. OUT-SELL k = 0: +1.44%/wk, worst week −9.7%.
  - k = 2 weeks: OUT-BUY −0.35%/wk, OUT-SELL +0.02%/wk.
  - Stop-loss inside OUT-SELL: growth over the 16 spells +107% (none) vs +56% / +54% / +71% / +87% (3/5/8/10%). Worst spell fall −20.6% vs −17.2% to −19.1%.

**Files.** `regime_daily_by_book.csv`, `regime_weekly_by_book.csv`, `entry_dd_split(_by_book).csv`, `out_episodes(_by_book).csv`, `out_weeks_by_{k,gapb}.csv`, `outsell_stoploss(_by_book).csv`, `summary.json`.
