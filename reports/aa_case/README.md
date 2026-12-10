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
| `data/split_weeks.txt` | Output of `split_weeks.py`: splits with gold falling 56 weeks, parent +8% vs gold +4%; with gold rising 90 weeks, parent -23% vs gold +37%; 28 split runs, 13 ended all BUY and 14 all SELL. |

Rebuild from the repo root: `python -I reports/aa_case/build/build_data.py` then `python -I reports/aa_case/build/assemble.py`.
Split analysis: `python -I reports/aa_case/build/split_weeks.py AA/tests/T16/evidence > reports/aa_case/data/split_weeks.txt`.
No backtest is re-run; every number comes from stored, verified evidence. Window 2014-09-01 -> 2026-11-20, after 20.8 bps, CAGR on 252 sessions a year.
