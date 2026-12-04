# OUT-SELL anatomy (ad-hoc, Manu 2026-12-04)

**Question.** How often an OUT-SELL spell is followed by IN, which signal ends it, and which part of an OUT-SELL spell carries the parent's return and its drawdown. The aim is to reconcile `reports/parent_out_decision` (the parent did well in OUT-SELL) with `tests/T16/evidence/inference.html` (OUT-SELL drawdown for `80-par`). Descriptive, post-hoc, seen data; no null, no chance claim, no finding ID.

**Reproduce.** From `AA/`: `python analysis/outsell_anatomy.py && python analysis/outsell_anatomy_page.py`. The page is `outsell_anatomy.html`, built from `page_template.html`. Published at https://claude.ai/artifact/CiPmmMSbKF31K8DHr4rd4J.

**Inputs.**
- T16 rev1 evidence (`tests/T16/evidence/rev1/{w1,w2}/decisions.csv`, `daily_nav.csv`: `hold_parent`, `eq3_index_basket`, stored at 20.8 bps; hold runs never trade after the free first fill).
- Approved D03 Master signals to 2026-11-20 (`Historical Data/extended_2026-11-20/Master/`: SIGN, ST, Index).
- D24c MAUc1 weekly to 2026-11-20.
- The data block of `tests/T16/evidence/inference.html` (created / repaired / felt drawdown and `80-par` deepest falls).

**Checks.**
- Regimes and k rebuilt from Master + MAUc1 equal T16's on all 640 decisions (2014-09-01 → 2026-11-20).
- The longer history (Nifty 100 Master weeks from 2011-11-25, the first usable Smallcap 100 signal row) agrees with T16 on all 630 shared weeks.
- Regimes are identical across the four books.

**Conventions.**
- Regimes as T16. Session attribution as T16 `regime_basis` (E13): the return of session i belongs to the regime held at the close of session i-1.
- The parent's W2 path is chained onto W1 at 2019-01-02. SCMO_0007's W2 starts 2019-01-04, so it is scaled to W1's last NAV.
- Gap to band = Index / ST − 1. The laggard is the SELL index with the most negative gap at the decision date.
- Spell trough split (fall to the lowest close in the spell, then the climb to exit) is hindsight, for description only.
- Bucket statistics are the mean over the four books of the summed weekly log return. "Per week" = exp(log / weeks) − 1.

**Headline (2014-09-01 → 2026-11-20).**
- 16 OUT-SELL spells, 103 weeks. Of the 15 completed, 6 ended in IN (last index turned BUY) and 9 in OUT-BUY (gold turned BUY). 2011-26: 8 of 18 ended in IN.
- Median weeks from OUT-SELL entry to IN: 5.5 when direct, 17 via OUT-BUY.
- The parent enters OUT-SELL 13% below its peak on average.
  - In 8 spells the low was the entry week: +9.3% per spell on average.
  - In 8 it fell a further 6.4% first: +0.4% per spell on average.
- OUT-SELL is 16% of sessions and 11% of squared drawdown, and repairs more than it creates.
- 89% of the parent's OUT-SELL log return came in k = 0 weeks. In k = 2 weeks it earned +0.02% a week.
- 88% of the return came while the laggard was more than 5% below its band; within 2% of the band it earned about 0.
- The k and band-gap splits hold in W1 and W2. The week-of-spell split does not.

**Files.**
- `spells_2014_2026.csv`, `spells_2011_2026.csv`: all regime spells with entry / exit flips and k path.
- `outsell_spell_table.csv`: OUT-SELL spells, mean of books.
- `outsell_spells_daily.csv`: per book.
- `weekly_spans.csv`, `bucket_*.csv`, `spell_types.csv`, `drawdown_by_regime.csv`, `summary.json`.
