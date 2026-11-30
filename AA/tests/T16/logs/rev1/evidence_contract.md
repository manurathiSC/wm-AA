# T16 revision 1: evidence contract (differences from `tests/T16/logs/evidence_contract.md`)

Written 2026-11-30 by the Step 2 agent (Claude). Engine `analysis/t16_rev1_engine.py` (fork of `t16_engine.py`); output `tests/T16/evidence/<run>/{w1,w2}/` (headline run name `rev1`). Everything in T16's contract holds unless listed here. The readings E1-E21 are printed in each window's `audit.json` → `readings`.

## Rules

- `RULES` = T16's ten + **`80-par`** (eleven). Its target in T14's (e, gw) form: e = 1 in IN and OUT-SELL; e = 0, gw = 0.8 in OUT-BUY. Columns in `decisions.csv`: `e_80-par`, `gw_80-par` (like the T14 rules; no `gold_/cash_/w_` columns for it).
- Trigger: T14's `trades_due` (e changed, or e < 1 and gw changed). IN ↔ OUT-SELL is not traded.
- Trade kinds for `80-par` (from `simulate` with `reg` passed): `switch_in` / `switch_out` (IN ↔ OUT-BUY), `regime_in` (OUT-BUY → OUT-SELL), `regime_out` (OUT-SELL → OUT-BUY), `basket_change` (a parent rebalance while e = 1, full reset to the listed weights renormalised; `dec_j` empty).
- A basket change on the session of a regime trade is one trade (T16 2.2 item 6).
- Initial position: e = 1 at T0 (IN or OUT-SELL start) = the basket in force at T0, drifted from its availableDate, scaled to NAV 1, free.

## Files (per window) and what changed

| File | Change from T16 |
|---|---|
| `decisions.csv`, `decisions_r3.csv` | + `e_80-par`, `gw_80-par` |
| `stats.csv` | + rows `80-par` (3 costs), `cmix_80-par` (20.8) |
| `trades.csv`, `positions.csv` | + run `80-par` (trades at 3 costs, positions at 20.8) |
| `daily_nav.csv` | + `80-par` (3 costs), `cmix_80-par` |
| `robustness.csv`, `robust_nav.csv` | variants `r2_liq` and `r3`: the eleven rules **and `hold_parent`** (20.8 bps); `r4_s<n>`: **`80-par` only**, holding `80-orig`'s target (e = 0, gw = 0.2) on spell n's decisions; **no `r5_drag`** |
| `regime_ledger.csv` | + columns `ret_80-par`, `ret_hold_parent` (hold-the-parent's 20.8 bps NAV over the span), `par_minus_orig` = ret(80-par) − ret(80-orig), `par_minus_hold` = ret(80-par) − ret_hold_parent; + rows `level = out_buy_spell` (one per maximal OUT-BUY run, `spell_no` counting OUT-BUY spells from 1, `stretch_no` 0, B / k of its first decision) |
| `constant_mix_params.csv` | + rule `80-par` |
| `regression.json` | `a_nav_regression` against **T16's headline** (`tests/T16/evidence/headline/{w1,w2}`), ten T16 rules + `hold_parent`, every session, 3 costs, trades incl. index before/after, decisions incl. regime, B, k; `b_identities`: T16's (`<book>|50`, `<book>|50|all`, ...) + `<book>|80-par_gold_forced_SELL_equals_hold_parent|<cost>`; `c_identities`: T16's + `<book>|80-par_equals_80-orig_before_first_OUT-SELL|<cost>`; `d_shared_code` against `t16_engine.py` |
| `audit.json` | `v5` gains `par_*` worst values and counts and the worked examples `80-par|entry_OUT-BUY_to_OUT-SELL`, `80-par|exit_OUT-SELL_to_OUT-BUY`, `80-par|basket_change_inside_OUT-SELL`, `80-par|IN_to_OUT-SELL_not_traded`; `step1_counts_reproduced` checks both Step 1 files; **`inputs_equal_t16_headline`** (paths and sha256 equal T16's `inputs.csv`); `gates.inputs_equal_t16`; `prereg_sha256` of `T16_rev1.md` |
| `parent_nav_2014-09-01_2019-01-02.*` | not written (T16's W1 copy stands) |
| `inputs.csv`, `inputs_seam.csv`, `regimes.csv` | unchanged in meaning; `inputs.csv` must equal T16's |
