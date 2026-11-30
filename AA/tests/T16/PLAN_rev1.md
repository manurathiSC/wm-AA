# T16 revision 1 plan: in the OUT-SELL regime hold **the parent** (`80-par`), on the 80/20 base only, W1 2014-09-01 -> 2019-01-02 and W2 2019-01-02 -> 2026-11-20

**Written 2026-11-30 by Claude, directly (no plan-mode file). Status: DRAFT, awaiting Manu's go-ahead.** This is a **revision beside T16** (Manu, chat 2026-11-30: keep it in T16). T16's own `T16.md` §1-§3 (sha256 `eda7321d…`), its headline run `evidence/headline/`, its engine `analysis/t16_engine.py`, its verifier and its page are **not edited**: a change after the freeze is a revision beside the file, never an edit (T16.md §2). The revision gets its own frozen pre-registration `T16_rev1.md` §1-§3, its own run directory `evidence/rev1/` and its own page. Nothing in this plan has been run. Counts below are T16's Step 1 counts (`logs/step_1_spell_counts.json`; signals, calendars and basket dates only); Step 1 of this revision recomputes the ones it needs. Read with `T16.md`, `AA/CLAUDE.md` (glossary) and `AGENT.md`.

---

## 0. Manu's request, in his words, and what was agreed

> "in T16 for the OUT-SELL regime can you add one more iteration which buys the parent whenever the regime is out-sell, keep the weigth drifting, untill and unless there is a rebalance in the parent."

Claude's reading, confirmed in chat 2026-11-30 ("i agree with all"):

- **One new rule, `80-par`:** IN parent; OUT-BUY the base sleeve (80% GOLDBEES / 20% cash; gold is BUY by definition in OUT-BUY); **OUT-SELL 100% the parent's basket** (no GOLDBEES, no cash, no index).
- **Inside OUT-SELL** the basket drifts with prices; the only trade is a **parent rebalance** (the old basket sold and the new one bought at the availableDate's OHLC4, exactly as while IN). An index SIGN change inside the regime trades nothing.
- **IN <-> OUT-SELL never trades** ("i agree with the point where IN to OUT-SELL or vice versa wont trigger anything"): both hold the parent, so the book keeps its units.
- **OUT-BUY <-> OUT-SELL trades** (sleeve to parent basket at listed weights, or back).
- **80/20 base only** ("in case of OUT-BUY just test the version with 80 / 20 gold / cash no need for 50/50"). No `50-par`.
- **Kept in T16** as a revision ("just confirming for 1 to keep in T16 only").
- No null, no chance claim (T16's waiver carries over).

**What `80-par` is, said plainly:** it holds the parent in every week except the OUT-BUY weeks (switch OUT and gold BUY), when it holds 80% GOLDBEES / 20% cash. So it is "hold the parent, step aside into gold only when the equity switch is OUT and gold is BUY". It is the 100%-parent version of T14's `80-half` (50% parent + 50% GOLDBEES in OUT-SELL).

## 1. The rules (T16's ten unchanged + one new)

| Rule id | Base | IN | OUT-BUY | **OUT-SELL** | Role |
|---|---|---|---|---|---|
| `80-orig` | 80/20 | parent 1 | GOLDBEES 0.8, cash 0.2 | GOLDBEES 0.2, cash 0.8 | comparator (T08/T11 B) |
| `80-half` | 80/20 | parent 1 | GOLDBEES 0.8, cash 0.2 | parent 0.5, GOLDBEES 0.5 | comparator (T14) |
| `80-all` | 80/20 | parent 1 | GOLDBEES 0.8, cash 0.2 | cash, Nifty 100, Midcap 100, Smallcap 100, 0.25 each, drift | comparator (T16) |
| **`80-par`** | 80/20 | parent 1 | GOLDBEES 0.8, cash 0.2 | **parent 1, drift, traded only at parent rebalances** | **new (T16 rev1)** |
| hold the parent | — | parent 1 | parent 1 | parent 1 | comparator (benchmark) |

The other seven T16 rules (`50-*`, `80-liq`, `80-idx`) are re-run by the same engine only as the regression gate and are printed in the appendix tables; they are not judged.

### 1.1 Execution

Everything not listed is T16 §2.2 unchanged (decide on the last session of each ISO week and T0; latest D03 and MAUc1 rows dated on or before the decision; trade on the next session at OHLC4; 10.4 bps a side, 20.8 round trip primary, 0 and 50 as robustness; initial position free at T0's close; last decision made, not traded).

1. **Target.** T14's `(e, gw)` form: `80-par` returns `e = 1` in IN and in OUT-SELL, `e = 0, gw = 0.8` in OUT-BUY.
2. **When a trade happens.** T14's trigger unchanged: a trade on the session after decision j iff `e` changed (or `e < 1` and `gw` changed). So **only OUT-BUY <-> (IN or OUT-SELL) trades**; IN <-> OUT-SELL does not (e stays 1).
3. **Parent rebalances while `e = 1`** (IN or OUT-SELL): the full reset trade to the new basket at its listed weights renormalised to 1 (T14 E8), costed as usual.
4. **Entry from OUT-BUY into OUT-SELL:** the sleeve is sold and the basket in force bought at its listed weights (as a switch_in today).
5. **Initial position:** an OUT-SELL start (both R3 windows) holds the basket in force at T0, drifted since its availableDate, scaled to NAV 1, as an IN start does.

## 2. What is known before freezing (to be quoted in `T16_rev1.md` §2)

- **Both windows are seen, and so are T14's, T15's and T16's results**, including **T16's regime ledger, which already prints the parent's return over every OUT-SELL spell and stretch**, and T14's `-half`, which held half the parent in those weeks and beat `-orig` in every book. So the regime part of `80-par`'s result is largely visible before any run. **Any finding is PROVISIONAL at most**; no hold-out; no chance claim.
- **Regime counts (T16 Step 1, shared by the four books):** W1 228 decisions, IN 93 / OUT-BUY 81 / OUT-SELL 54 weeks; W2 413 decisions, IN 201 / OUT-BUY 163 / OUT-SELL 49. So `80-par` holds the parent in **147 of 228 (W1)** and **250 of 413 (W2)** weekly decisions, against `80-orig`'s 93 and 201. Step 1 recomputes these and adds: the number of `80-par` trades (OUT-BUY entries and exits only), the IN <-> OUT-SELL transitions that are not traded, and the parent rebalances that fall inside OUT-SELL weeks (basket dates only).
- **Expectation, declared, no direction claimed.** `80-par` is closer to "hold the parent" than any earlier rule; it differs from holding the parent only in the OUT-BUY weeks. Its worst fall can only be as shallow as the parent's falls in IN and OUT-SELL weeks allow.

## 3. Comparisons (descriptive; pass mark 3 of 4 books; no null)

For each window w in {W1, W2}, per book after 20.8 bps over the whole window:

| # | Statement about `80-par` | Comparator | Pass |
|---|---|---|---|
| P1 | earns more than the original rule | `80-orig` | CAGR higher in >= 3 of 4 books |
| P2 | its worst fall is no deeper than the original's | `80-orig` | max drawdown shallower or equal in >= 3 of 4 |
| P3 | earns more than half parent + half GOLDBEES in the regime | `80-half` | CAGR higher in >= 3 of 4 |
| P4 | its worst fall is no deeper than `80-half`'s | `80-half` | max drawdown shallower or equal in >= 3 of 4 |
| P5 | earns more than the three indices + cash in the regime | `80-all` | CAGR higher in >= 3 of 4 |
| P6 | its worst fall is no deeper than `80-all`'s | `80-all` | max drawdown shallower or equal in >= 3 of 4 |
| P7 | earns more than holding the parent | hold the parent | CAGR higher in >= 3 of 4 |
| P8 | its worst fall is no deeper than the parent's | hold the parent | max drawdown shallower or equal in >= 3 of 4 |

**16 comparisons** (8 × 2 windows). Unrounded statistics. Printed beside each: the difference in pp per book, Calmar, volatility, trades, cost paid. The four books are one market seen four times; a pass describes seen weeks, never chance. Choosing the best rule from these tables is a selection on seen data, and the write-up says so.

### 3.1 Headline tables

- **Rules and runs table** first (AGENT.md R10 item 1), with `80-par` added to the glossary in `AA/CLAUDE.md`.
- **D-table:** per window and book: CAGR, max drawdown, Calmar, volatility, trades and cost of `80-par`, `80-orig`, `80-half`, `80-all`, hold the parent; the differences `80-par` − each; start and end dates; weeks and sessions per regime.
- **Regime ledger:** per OUT-SELL spell: dates, weeks, the parent's return, GOLDBEES, cash, and `80-par`'s, `80-orig`'s, `80-half`'s and `80-all`'s returns over the spell; plus **per OUT-BUY spell** the same against hold-the-parent (that is where `80-par` differs from holding the parent).
- **Comparators:** hold the parent; the constant mix at `80-par`'s own average shares (parent, GOLDBEES, cash), rebalanced at every decision.

## 4. Robustness (reported; they set a finding's status, not the comparisons)

- **R1:** P1-P8 at 0 and 50 bps.
- **R2:** LIQUIDCASE as the cash leg (W1 whole window; W2 from 2024-01-24). Cash is 20% of the OUT-BUY sleeve.
- **R3:** W1 from 2015-01-02, W2 live from 2021-11-01 (both start in OUT-SELL: `80-par` starts holding the parent).
- **R4: leave one OUT-SELL spell out.** For each OUT-SELL spell s, `80-par` holds `80-orig`'s target (20% GOLDBEES / 80% cash) during s only; P1-P8 recomputed. Shows whether one spell carries the verdict.
- **R5 is not run:** `80-par` holds no index.

## 5. Outcome map (to be frozen)

| Pattern (per window) | Conclusion |
|---|---|
| P1 passes | holding the parent in the regime earned more than the original sleeve on this window; PROVISIONAL |
| P3 passes / fails | the second half of the parent earned more / less than the GOLDBEES half of `-half` |
| P5 passes / fails | the parent did better / worse than the three indices + cash in the regime |
| P7 fails and P8 passes | stepping aside in OUT-BUY weeks cost return but cut the worst fall |
| P7 and P8 both fail | the OUT-BUY step-aside did not pay on this window |
| R4 flips a passing comparison | the result rests on that spell; say which |
| the two windows disagree | report both; 2019-2026 is the window the live product traded |
| R3 (live) disagrees with the full window | reported in the verdict |
| a V gate fails | nothing is read; fix; new run directory |

## 6. Validity gates

| # | Gate | Pass condition |
|---|---|---|
| V1 | Independent verifier `analysis/verify_t16_rev1.py`, a fork of `verify_t16.py` by a **different agent**, from `logs/rev1/verifier_spec.md`, never opening the engine | Re-derives `80-par`'s decisions, trades and NAVs at every cost and R1-R4 variant, and every other rule as `verify_t16.py` does; end and daily NAV within 1e-9; exits 0 only if rows were compared and none failed; planted corruptions caught: an IN <-> OUT-SELL transition traded, GOLDBEES or cash held in an `80-par` OUT-SELL week, a parent rebalance inside OUT-SELL not traded, a NAV scaled, a trade removed |
| V2 | Point in time | as T16 |
| V3 | Index data tie | as T16 (the other rules hold indices) |
| V4 | Regression and identities | (a) **the ten T16 rules and hold-the-parent reproduce T16's stored `evidence/headline/{w1,w2}/daily_nav.csv` and `trades.csv` exactly** (every session, book, cost, rule); (b) with the MAUc1 SIGN forced to SELL on every decision, `80-par` equals hold-the-parent to 1e-12 at every cost (no trades except rebalances); (c) `80-par` equals `80-orig` on every session up to the first decision where they differ (the first OUT-SELL week); (d) automated diff of shared functions against `t16_engine.py` lists only the expected changes; (e) the signals equal T16's stored `decisions.csv` |
| V5 | Trade identities | no `80-par` trade on any decision whose previous decision is IN or OUT-SELL and own is IN or OUT-SELL, except the basket-change trades; after every OUT-BUY -> OUT-SELL entry GOLDBEES and cash = 0 and stocks at the listed weights to 1e-12 of NAV; cost = traded × cost_bps ÷ 2 ÷ 1e4; one entry, one untraded IN -> OUT-SELL transition and one rebalance inside OUT-SELL worked by hand in §4.0a |

## 7. Data

Exactly T16's inputs (W1 = T15's W1 `inputs.csv`; W2 = T16 §3's files to 2026-11-20); `rev1/inputs.csv` must equal T16's headline `inputs.csv` (paths and sha256). Run `python data/check_approved_data.py` first and at the top of `run_rev1.sh`; non-zero exit = stop and ask Manu. Nothing is extended or re-fetched. T16's contaminants list applies unchanged (the index-leg caveats matter only to the comparator `80-all`).

## 8. What changes in code (T16's files are not edited)

1. **Engine** `analysis/t16_rev1_engine.py`, a fork of `t16_engine.py` (copy, do not import): `RULES` gains `80-par`; `targets()` / `rule_targets()` return `e = 1` for `-par` in OUT-SELL; the trigger is T14's (`trades_due`); ledger gains the OUT-BUY rows; R4 for `-par` uses `80-orig`'s target; R5 skipped for `-par`; V4(a) reads T16's stored headline. Output `evidence/rev1/{w1,w2}/` with T16's file layout.
2. **Verifier** `analysis/verify_t16_rev1.py` (separate agent, from `logs/rev1/verifier_spec.md`).
3. **Scripts** `tests/T16/rev1/{spell_counts,check_prereg,analyse,fill_writeup,report,check_page}.py` and `tests/T16/run_rev1.sh`, forked from T16's.
4. **Page** `evidence/rev1/report.html`, `evidence/rev1/METHODS.md`. T16's `evidence/report.html` gets no edit.

## 9. Steps (tracker: a "Revision 1" table appended to `tests/T16/TRACKER.md`)

0. **This plan.** Wait for Manu's go-ahead.
1. **Pre-registration.** `rev1/spell_counts.py` -> `logs/rev1/step_1_spell_counts.json`; `T16_rev1.md` §1-§3 frozen (`rev1/check_prereg.py --freeze`, sha256 in its header); glossary line for `80-par` in `AA/CLAUDE.md`. **Commit** (`T16: rev1 pre-registration frozen ...`).
2. **Engine** smoke run (four books, both windows): V2-V5 pass, **V4(a) exact** against T16's headline. Commit.
3. **Independent verifier** (separate agent). Commit.
4. **Scripts** (may run with 3). Commit.
5. **Run** `bash tests/T16/run_rev1.sh` -> `evidence/rev1/`. Commit.
6. **Write-up** `T16_rev1.md` §4-§8, page, METHODS, `AA/CLAUDE.md` T16 bullet gains one line on rev1; finding IDs pending. Commit.

## 10. Key edge cases

1. A decision that goes IN -> OUT-SELL or OUT-SELL -> IN: no trade; units carried (V5).
2. A parent rebalance inside an OUT-SELL spell: full reset trade, costed (count reported at Step 1).
3. A basket change on the session of an OUT-BUY -> OUT-SELL entry: one trade to the new basket (T16 §2.2 item 6).
4. W2's last OUT-SELL spell (2026-10-23 -> 2026-11-20) ends at the window end: open position marked at the 2026-11-20 closes.
5. Both R3 windows start in OUT-SELL: `80-par` starts holding the drifted basket, free.
6. SCMO_0007's W2 starts 2019-01-04.
