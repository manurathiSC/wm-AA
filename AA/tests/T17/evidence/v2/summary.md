# T17 summary: run `v2`

Rule 2 (`80-par`), cost 20.8 bps round trip, 2,000 draws per null, window and book. Percentile = Rule 2's place among the draws (higher is better on both statistics; worst fall is negative, so a shallower fall is higher).

## Null A: N4.10 on Rule 2's 1/0 series (random step-aside timing)

| Book | W1 CAGR pctile | W1 worst-fall pctile | W2 CAGR pctile | W2 worst-fall pctile |
|---|---|---|---|---|
| SCMO_0003 | **49.5** (Rule 2 21.57%; null median 21.66%) | **98.5** (Rule 2 -18.59%; null median -31.48%) | **98.8** (Rule 2 34.78%; null median 17.31%) | **98.0** (Rule 2 -21.83%; null median -40.16%) |
| SCMO_0007 | **44.5** (Rule 2 11.77%; null median 12.39%) | **31.9** (Rule 2 -17.47%; null median -16.11%) | **97.6** (Rule 2 27.50%; null median 13.58%) | **98.5** (Rule 2 -21.25%; null median -41.27%) |
| SCMO_0010 | **33.0** (Rule 2 13.00%; null median 15.78%) | **86.5** (Rule 2 -21.64%; null median -24.68%) | **99.1** (Rule 2 38.83%; null median 22.54%) | **91.8** (Rule 2 -21.23%; null median -40.60%) |
| SCMO_0029 | **51.2** (Rule 2 17.64%; null median 17.42%) | **91.9** (Rule 2 -21.39%; null median -28.27%) | **98.7** (Rule 2 35.96%; null median 21.74%) | **87.5** (Rule 2 -25.15%; null median -36.22%) |

## Null B: N4.10-g on the MAUc1 gold series (random gold timing, real switch)

| Book | W1 CAGR pctile | W1 worst-fall pctile | W2 CAGR pctile | W2 worst-fall pctile |
|---|---|---|---|---|
| SCMO_0003 | **66.3** (Rule 2 21.57%; null median 18.43%) | **96.1** (Rule 2 -18.59%; null median -29.85%) | **93.8** (Rule 2 34.78%; null median 27.07%) | **85.3** (Rule 2 -21.83%; null median -31.94%) |
| SCMO_0007 | **75.2** (Rule 2 11.77%; null median 8.91%) | **61.5** (Rule 2 -17.47%; null median -18.91%) | **94.0** (Rule 2 27.50%; null median 19.80%) | **91.2** (Rule 2 -21.25%; null median -33.70%) |
| SCMO_0010 | **52.3** (Rule 2 13.00%; null median 12.71%) | **88.1** (Rule 2 -21.64%; null median -26.73%) | **94.5** (Rule 2 38.83%; null median 31.55%) | **75.8** (Rule 2 -21.23%; null median -26.45%) |
| SCMO_0029 | **56.4** (Rule 2 17.64%; null median 16.49%) | **93.6** (Rule 2 -21.39%; null median -30.57%) | **92.8** (Rule 2 35.96%; null median 28.79%) | **63.5** (Rule 2 -25.15%; null median -28.94%) |

Caveats (verbatim from PLAN_v2 §6):
- "Both windows were seen before Rule 2 was chosen (T16 rev1 was designed after T16's ledger). A high percentile here does not establish Rule 2; a low one shows it is not special."
- "Null A randomises the three-index switch and the gold signal together; Null B randomises the gold signal only, with the real switch."
- "9 (W1) and 11 (W2) step-aside spells: few events, so percentiles move a lot with one spell; the worst-fall percentile turns mostly on 2018 and March 2020."
- "Price return, no dividends; 20.8 bps a round trip; W1 parents are rebuilds with no published series to check them against."

Step-aside weeks (null B draws, min / median / max) are in `percentiles.csv` (stat `step_aside_weeks`).
Charts: `charts/<window>_<null>.png`, four in all.
