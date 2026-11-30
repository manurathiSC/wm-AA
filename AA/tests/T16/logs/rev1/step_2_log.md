# T16 revision 1, Step 2: engine (Claude, 2026-11-30)

`analysis/t16_rev1_engine.py`, a copy of `t16_engine.py` with these changes (V4(d) checks that every other function, and the `Book` class, is AST-identical to T16's):

- `RULES` + `80-par`; `T14_RULES` includes it; `targets()` returns (1, gw) for `-par` in OUT-SELL; `rule_targets()` sets e = 1 on OUT-SELL decisions (and, for R4, e = 0 / gw = 0.2 on the masked spell). The trigger (`due_list` → `trades_due`) and `simulate` are T16's, unchanged: IN <-> OUT-SELL keeps the units; a basket change while e = 1 is the full reset.
- `regime_ledger` + `ret_hold_parent`, `par_minus_orig`, `par_minus_hold`, `out_buy_spell` rows.
- `run_book`: R4 runs `80-par` only; R2 / R3 also run `hold_parent`.
- `process_book`: V4(b) MAUc1 forced SELL → `80-par` = `hold_parent` (3 costs); V4(c) `80-par` = `80-orig` before the first OUT-SELL trade session (3 costs); T16's identities kept; no R5.
- `regression_nav` against T16's stored headline, every session, ten rules + `hold_parent`, trades incl. index lines, decisions incl. regime / B / k.
- `v5_check` + `80-par` checks and worked examples; `build_counts` / `window_check` + rev1 Step 1 counts; `run_window` + inputs equal T16's, prereg hash of `T16_rev1.md`, no W1 parent-NAV copy; `main` default run `rev1`, refuses T16's headline folder.

**Smoke run** (four books, both windows, `--outdir <scratchpad>/smoke_rev1`, 34 s): every gate passes.

| | W1 | W2 |
|---|---|---|
| V2 checks / violations | 10,531 / 0 | 14,960 / 0 |
| V3 labels tied | 681 | 1,224 |
| V4(a) T16 NAV rows / worst rel. diff | 132 / 0.0 | 132 / 0.0 |
| V4(a) T16 trade rows / worst | 132 / 0.0 | 132 / 0.0 |
| V4(b), (c), (d) | pass | pass |
| V5 trades / of which `80-par` / worst | 4,449 / 327 / 5.2e-16 | 6,039 / 480 / 5.8e-16 |
| Step 1 counts (T16 and rev1) | reproduced | reproduced |
| inputs = T16's | yes | yes |

`80-par` trades per book and cost = Step 1's regime trades (W1 17, W2 21) + basket trades (W1 10, SCMO_0029 11; W2 18-20). No performance figure was printed or read.
