# T16 revision 1, Step 4: test scripts (Claude, 2026-11-30)

Written while the independent verifier (Step 3) was being written by a separate agent; tested on the scratch smoke evidence (`<scratchpad>/smoke_rev1`, all four books, both windows).

| Script | What it does | Test on the smoke evidence |
|---|---|---|
| `rev1/analyse.py` | reads only the evidence; gate block (engine gates, V2-V5, V4(a) against T16, inputs = T16's, prereg hash, end dates, stats = daily NAV, 80-par entries hold no gold or cash, V1 when required); P1-P8 per window; D-table at 0 / 20.8 / 50 bps; ledger (OUT-SELL and OUT-BUY spells, sums); R1-R4 with flips; outcome map; writes `analysis.log` | exit 0, 34 gate rows PASS (V1 not required on scratch evidence) |
| `rev1/fill_writeup.py` | §4 of `T16_rev1.md` between its markers from `analysis.log`; refuses unless the frozen hash, the bytes before §4 and §5-§8 are unchanged | run twice on a copy: exit 0 both times, 8 blocks, frozen hash `bbda5b86…` unchanged; the real file untouched |
| `rev1/report.py` | `report.html`: answer first (in words, no rule id or run label before the rules-and-runs table), rules and runs, P1-P8, growth charts with regime shading and hover, D-table, ledger, R1-R4, worked example, outcome map, gates, caveats; every number a `data-k` span | 0.78 MB |
| `rev1/check_page.py` | shares no code with the two above; recomputes every number, string, date range and chart array from the raw evidence; checks the first table and that no id precedes it; `--selftest` tampers six copies | 2,975 checks (2,224 numbers, 619 strings, 40 date ranges, 40 chart series), 0 failures; all six tampered copies caught |
| `run_rev1.sh` | the whole chain, `set -e`; V1 required | run in Step 5 |
