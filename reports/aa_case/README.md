# AA books recommendation

Meeting page: the case for moving SCMO_0042-0045 to Rule 2 (`80-par`), with the reconstitution fix.

Published artifact: https://claude.ai/artifact/DeNhorhsbrAQDK3XD3PGd2

| Path | What it is |
|---|---|
| `page_template.html` | Page source with a `/*DATA*/null` placeholder. Edit this. |
| `aa_case.html` | Built page (same as the artifact). |
| `build/build_data.py` | Reads T16 rev1 evidence (w1, w2), the switch-lag episodes and the approved published NAVs to 2026-11-25 -> `data/data.json`. Gate G1: recomputed W1/W2 CAGR and worst fall equal `stats.csv` (24 of 24). |
| `build/assemble.py` | Injects `data.json` into the template -> `aa_case.html`. |

Rebuild from the repo root: `python -I reports/aa_case/build/build_data.py` then `python -I reports/aa_case/build/assemble.py`.
No backtest is re-run; every number comes from stored, verified evidence. Window 2014-09-01 -> 2026-11-20, after 20.8 bps, CAGR on 252 sessions a year.
