# AA books recommendation

Meeting page: the case for moving SCMO_0042-0045 to Rule 2 (`80-par`), with the reconstitution fix.

Published artifact: https://claude.ai/artifact/DeNhorhsbrAQDK3XD3PGd2

| Path | What it is |
|---|---|
| `page_template.html` | Page source with a `/*DATA*/null` placeholder. Edit this. |
| `aa_case.html` | Built page (same as the artifact). |
| `build/build_data.py` | Reads T16 rev1 evidence (w1, w2), the switch-lag episodes and the approved published NAVs to 2026-11-25 -> `data/data.json`. Gate G1: recomputed W1/W2 CAGR and worst fall equal `stats.csv` (24 of 24). |
| `build/assemble.py` | Injects `data.json` into the template -> `aa_case.html`. |
| `build/split_weeks.py` | Side analysis, not on the page: weeks when the three indices disagree (1-2 BUY), split by the MAUc1 gold signal, parent vs GOLDBEES compounded; and how each split run ended (all 3 BUY or all 3 SELL). Reads T16 rev1 decisions and `hold_parent` NAVs plus T16 headline GOLDBEES levels. Output in `data/split_weeks.txt`. Descriptive, on the window the rule was chosen on. |
| `build/outsell_split.py` -> `data/outsell_split.txt` | Side analysis, not on the page: OUT-SELL weeks split into "split" (1-2 indices BUY, 56 weeks) and "all 3 SELL" (45 weeks); parent, GOLDBEES, cash, Rule 1 and Rule 2 per book, by index combination and by year. Split OUT-SELL: parent +8% avg (gold +4%, cash +5%, Rule 1 +2%, Rule 2 +10%). All-3-SELL OUT-SELL: parent +91% (gold +24%). Run: `python -I reports/aa_case/build/outsell_split.py AA/tests/T16/evidence`. |
| `build/outsell_supertrend.py` -> `data/outsell_supertrend.txt` | Side analysis, not on the page: (A) parent return in OUT weeks split at each OUT episode's low (hindsight), by regime and index agreement; (B) every index SELL spell ending in BUY, 2014-09 to 2026-11, from the approved D03 Master files: rise from the low to the flip week, weeks, ST gap at the low, share of the rally before the flip. Run: `python -I reports/aa_case/build/outsell_supertrend.py <repo root>`. |
| `build/phase_incidents.py` -> `data/phase_incidents.txt`, `data/phase_incidents.csv` | Every incident behind the page's "before and after the low" panel. TXT: per book, one row per OUT episode (exit, low, re-entry) with weeks and compounded parent return before/after the low for each of the four kinds, a total row equal to the panel, and the OUT spans outside any episode. CSV: one row per OUT decision span per book (dates, regime, indices on BUY, gold signal, episode, phase, log and simple returns). Totals asserted against `inside_data.compute()`. Run: `python -I reports/aa_case/build/phase_incidents.py <repo root>`. |
| `data/split_weeks.txt` | Output of `split_weeks.py`: splits with gold falling 56 weeks, parent +8% vs gold +4%; with gold rising 90 weeks, parent -23% vs gold +37%; 28 split runs, 13 ended all BUY and 14 all SELL. |

Rebuild from the repo root: `python -I reports/aa_case/build/build_data.py` then `python -I reports/aa_case/build/assemble.py`.
Split analysis: `python -I reports/aa_case/build/split_weeks.py AA/tests/T16/evidence > reports/aa_case/data/split_weeks.txt`.
No backtest is re-run; every number comes from stored, verified evidence. Window 2014-09-01 -> 2026-11-20, after 20.8 bps, CAGR on 252 sessions a year.
