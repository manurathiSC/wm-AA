> **SUPERSEDED 2026-12-10 by `PLAN_v2.md`** (Manu: curves and percentile values only; no criteria, pre-registration, verifier or page). Kept unedited below for the record.

# T17 plan: where Rule 2 (`80-par`) ranks against chance, on CAGR and worst fall, W1 2014-09-01 -> 2019-01-02 and W2 2019-01-02 -> 2026-11-20

**Written 2026-12-10 by Claude, directly (no plan-mode file). Status: DRAFT, awaiting Manu's go-ahead.** Nothing in this plan has been run. Counts below come from T16 rev1's Step 1 (`tests/T16/logs/rev1/step_1_spell_counts.json`: signals, calendars and basket dates only); Step 1 of T17 recomputes every count it needs. Read with `T16_rev1.md`, `AA/CLAUDE.md` (glossary), `../AGENT.md` (N2, N4.9-N4.11, N6) and `RULES.md` (`analysis/evidence/equity_signal/RULES.md`).

---

## 0. Manu's request and what it is

> "for this [reports/aa_case/aa_case.html] can you build a null to answer whether we can do better ... checking at what percentile we are currently. so basically we have rule 2. this strategy is rule based, can we design a null to check whether whats the percentile we are at both in terms of cagr and dd."

T16 rev1 tested Rule 2 with **no null** (waiver): it beat Rule 1 in every book, but the change was chosen after seeing T16's per-spell ledger, and the meeting page says "there is no random-timing test". T17 is that test. A new test number because it adds nulls and criteria to a rule another test froze (AGENT.md task 3); T16 and T16 rev1 are not edited.

**Rule 2 said plainly.** IN and OUT-SELL both hold the parent, and moving between them trades nothing. So Rule 2 is **one weekly 1/0 series**: 1 = hold the parent's basket (drifting, traded only at parent rebalances), 0 = step aside into 80% GOLDBEES + 20% liquid ETF. It steps aside exactly in the OUT-BUY weeks (three-index switch OUT **and** MAUc1 BUY).

## 1. The question, split by the one-ingredient rule (AGENT.md N2, N4.11)

Rule 2's step-aside is set by **two timings**: the three-index switch and the MAUc1 gold signal. One null that randomises both answers "where does Rule 2 rank?" but not "which signal earns it". So two deciding nulls, each randomising one thing:

| Question | Null | What is random | What is real |
|---|---|---|---|
| **A. What percentile is Rule 2 at?** Does it step aside at better times than random step-asides of the same size? | **F1** (N4.10 on Rule 2's own 1/0 series); F2 (N4.9 shuffle) beside | when and how long each step-aside spell is | everything else: parent, sleeve, costs, number of step-aside spells, total weeks stepped aside |
| **B. Is "stay in the parent while gold is falling" skill?** Given the real switch, does MAUc1 pick the right OUT weeks to step aside? | **F3** (N4.10-g on the MAUc1 series, switch real; T08's and T14's gold null); F4 (N4.9-g) and F5 (conditional, §3.3) beside | the MAUc1 BUY/SELL spells | the three-index switch |

## 2. The rule (T16 rev1 unchanged)

| Rule id | IN | OUT-SELL | OUT-BUY | Role |
|---|---|---|---|---|
| **`80-par` (Rule 2)** | parent 1 | parent 1, drift, traded only at parent rebalances | GOLDBEES 0.8, cash 0.2 | **tested** |
| `80-orig` (Rule 1) | parent 1 | GOLDBEES 0.2, cash 0.8 | GOLDBEES 0.8, cash 0.2 | paired comparator under F3 (§3.4) |
| `80-half`, `80-liq`, `80-idx`, `80-all` | parent 1 | T14 / T15 / T16 holdings | GOLDBEES 0.8, cash 0.2 | the other OUT-SELL variants tried; used only for the best-of-sweep (R5) |
| hold the parent | parent 1 | parent 1 | parent 1 | benchmark |

Execution is T16 rev1 §2 unchanged: decide on the last session of each ISO week; latest D03 and MAUc1 rows dated on or before the decision; trade on the next session at OHLC4; 10.4 bps a side (20.8 round trip primary; 0 and 50 robustness); trade only when `(e, gw)` changes (T14's `trades_due`) or the parent rebalances while e = 1; initial position free at T0; the last decision made, not traded. **Every null draw runs through this same engine path** (N5: the null is the rule with a random signal).

## 3. The nulls

### 3.1 Rule 2's own series (counts from T16 rev1 Step 1; Step 1 recomputes them)

| Window | Decisions | Weeks in parent (1) | Weeks stepped aside (0) | Step-aside spells | Step-aside lengths | Trades due | First state |
|---|---|---|---|---|---|---|---|
| W1 2014-09-01 -> 2019-01-02 | 228 | 147 | 81 | 9 | 1, 3, 5, 8, 9, 11, 11, 12, 21 | 17 | 1 (IN) |
| W2 2019-01-02 -> 2026-11-20 | 413 (0007: 412) | 250 | 163 (0007: 162) | 11 | 4, 5, 6, 6, 10 (0007: 9), 15, 15, 18, 25, 26, 33 | 21 | 0 (OUT-BUY) |
| W2 live 2021-11-01 -> 2026-11-20 (R3) | 265 | 158 | 107 | 7 | 4, 5, 6, 15, 18, 26, 33 | 14 | from Step 1 |

The four books share one decision series (market-wide signals); SCMO_0007's W2 starts 2019-01-04, so it gets its own tables.

### 3.2 F1 (deciding for A) and F2: random step-asides of the same size

- **F1, N4.10 free spell lengths.** Per window and book: keep the first state, k0 step-aside spells summing to S0 weeks and k1 parent spells summing to S1 weeks. Each draw takes lengths uniformly over all ordered tuples in [lo, hi] per state (T06's exact DP sampler, `rng.random()` plus cumulative-sum search), alternates them from the first state, and runs the result as Rule 2's e series (e = 1 parent, e = 0 the 80/20 sleeve; gw = 0.8 in every step-aside week).
- **Bounds, from the real series before any return is read** (N4.11 convention): lo = min(2, the shortest spell of that state), hi = the longest. From the counts above: W1 step-aside [1, 21], W2 step-aside [2, 33]; parent bounds from Step 1. The live window (R3) uses its own spells and totals with the full window's bounds (T08 E13).
- **F2, N4.9 shuffle** beside: shuffle the order of the step-aside spells and of the parent spells separately, re-interleave.
- **Holds:** parent basket and its rebalance dates, sleeve weights, calendar, cost, cash, first state, number of step-asides (so the number of switch trades), total weeks in the parent. **Breaks:** when the step-asides fall (and, in F1, how long each is). **Reports, does not hold:** sessions in the parent (weeks hold 3-5 sessions, F-AA-M06); parent rebalances that fall in a step-aside week and so are not traded (cost differs a little).
- **Reads as:** "Rule 2 sits at the Xth percentile of rules that step aside just as often and for just as long, at random times." This randomises the switch and the gold signal together, which is the question asked; B splits it.

### 3.3 F3 (deciding for B), F4 and F5: random gold signal, real switch

- **F3, N4.10-g** (T08 C3, T14 G1): cut the window's MAUc1 SIGN series into BUY and SELL spells; draw free lengths as F1, bounds per state from the real gold series. A draw's step-aside weeks = switch OUT **and** drawn gold BUY. Every rule in §2 runs on the same draw (common random numbers).
- **F4, N4.9-g** beside: shuffle the gold spells.
- **F5, conditional on OUT (new, beside):** concatenate only the switch's OUT weeks; on that sequence cut the real OUT-BUY / OUT-SELL labels into spells, draw free lengths (the same sampler and bound rule), map them back to their weeks. **Holds the number of OUT-BUY weeks exactly** (81 W1, 163 W2), which F3 does not. A spell on the concatenated sequence may span an IN stretch; that is reported. If F5 is kept after the run, AGENT.md gains it as N4.11-c in Step 6.
- **Holds (F3/F4):** the switch, calendar, cost, cash, gold's first state, number of gold spells, total gold-BUY weeks over the whole calendar. **Reports, does not hold:** how many step-aside weeks and trades a draw has (a drawn BUY in an IN week does nothing), printed as a distribution beside the real 81 / 163.
- **Seeds and stored draws.** W1 is T11's and T14's window with the same real gold series, so W1's F3/F4 reuse their seeds (`(14, 11, 6)`, `(14, 11, 3)`): the draw states must equal the stored `tests/T14/evidence/headline/w1/draw_states.npz`, and the `80-orig` and `80-half` rows must equal T14's stored `draws.csv` (V4). W2 is extended to 2026-11-20 (T08's and T14's ended 2026-10-30), so its gold totals differ and its draws are new, seed prefix **18**. F1, F2 and F5 are new in both windows, prefix 18. Prefixes 3-17 are taken (Step 1 re-checks with a grep over `analysis/`); the verifier's corruption seed uses 19.

### 3.4 Paired contrast under F3 (descriptive, no pass mark)

On every F3 draw, `80-par` minus `80-orig` (CAGR and worst fall). Under random gold, if Rule 2 still beats Rule 1 by about the real gap, the gain is structural (the parent beats a mostly-cash sleeve in OUT weeks whatever gold does), not gold-timing skill. Reported: the real gap, the draws' median gap and the real gap's percentile among the draws' gaps.

### 3.5 Draws, statistics, percentile

- **2,000 draws** per family, book and window (T06-T14), at 0 / 20.8 / 50 bps on the same states.
- **Statistics:** CAGR (252 sessions a year) and worst fall (max drawdown on daily NAV; a shallower fall ranks higher). Calmar and volatility percentiles are secondary.
- **Percentile and p-value:** AGENT.md N6.1 (ties count half; ε = 1e-12; p one-sided, never 0). Per book; never pooled across books or windows.
- **MDE** = 2.8 × the null's SD, printed beside every FAIL. Effective sample: 9 (W1) and 11 (W2) step-aside spells, so power is low; said beside every verdict.

## 4. Criteria (to be frozen in §2-§3 of `T17.md`)

Per window, on after-cost (20.8 bps) percentiles, **pass mark 90 in at least 3 of 4 books** (T06/T08/T14 continuity; the AGENT.md default of 95 is printed beside each one).

| # | Claim about Rule 2 | Statistic | Deciding null |
|---|---|---|---|
| A1 | steps aside at better times than random step-asides of the same size | CAGR | F1 |
| A2 | ... and its worst fall is shallower than theirs | worst fall | F1 |
| B1 | given the real switch, MAUc1 picks the OUT weeks to step aside better than a random gold signal | CAGR | F3 |
| B2 | ... and cuts the worst fall more | worst fall | F3 |

**Family m = 8** (A1-B2 × W1, W2). Each judged at 90 unadjusted (continuity); Holm-adjusted p printed beside each.
**Headline of the meeting page = A1 and A2 on W2** (the window the live product traded), with W1 beside.

**Benchmarks (not nulls):** hold the parent; the constant mix at Rule 2's average split (W1 147/228 ≈ 64% parent, W2 250/413 ≈ 61%; the rest 80/20 sleeve), rebalanced at every decision. The constant mix shows how much of a shallower fall is just lower exposure.

**D1, the rule family (descriptive, not a criterion): "can we do better with these same signals?"** IN = parent; OUT-SELL and OUT-BUY each choose one of {parent, GOLDBEES 100, 80/20, 50/50, 20/80, cash}: **36 rules**, all through the same engine. Rule 2's rank among them on CAGR and worst fall, per book and window. Every one is picked on seen weeks, so the best of them says how much room there is, not what would last.

## 5. Robustness (reported; sets a finding's status, not the verdicts)

- **R1:** A1-B2 at 0 and 50 bps.
- **R2:** LIQUIDCASE as the cash leg (T16 R2). Cash is 20% of the sleeve.
- **R3:** W1 from 2015-01-02; W2 live from 2021-11-01 (own spells and totals, full-window bounds).
- **R4:** the nulls side by side: F1 vs F2, F3 vs F4 vs F5 percentiles per book, each null's median / SD / 5th / 95th percentile of CAGR and worst fall.
- **R5, best-of-sweep (N6.8), the selection adjustment.** Rule 2 is the best of six OUT-SELL variants tried on these weeks (`-orig`, `-liq`, `-half`, `-idx`, `-all`, `-par`). On each F3 draw, convert each variant's CAGR to its p within its own null and take the smallest; Rule 2's adjusted p = (1 + #draws whose smallest p <= Rule 2's p) / (D + 1). Printed beside B1's unadjusted percentile.
- **Leave-one-spell-out** is not run (T16 rev1 R4 already shows which spells carry the CAGR gap).

## 6. What is known before freezing (to be quoted in `T17.md` §2)

- **Both windows are seen**, and so are T08's, T14's, T16's and T16 rev1's results. Rule 2 was chosen after T16's ledger printed the parent's return over every OUT-SELL spell. **A high percentile on these weeks cannot establish Rule 2; a low one can show it is not special.** Findings PROVISIONAL at most; the only clean test is on weeks after 2026-11-20.
- **Earlier nulls on the same ingredients:** the three-index switch beat random in/out timing at CAGR percentiles 94-97 (T06, T08 C1, W2); MAUc1 timing of Rule 1's sleeve sat at 61-62 against random gold (T08 C3); T14's `80-half` (half parent in OUT-SELL) sat at 90.9-95.5 against random gold on W2 (G1 PASS) and failed on W1. So B1 on W2 may look strong and W1 weak; this is declared before the run, and no direction is claimed.
- **Worst fall** turns on few events (2018 and March 2020 in particular): a draw's percentile on worst fall mostly says whether it was out in those weeks. Declared.

## 7. Outcome map (to be frozen)

| Pattern (per window) | Conclusion |
|---|---|
| A1 PASS, B1 PASS | Rule 2's step-asides beat random ones of the same size, and the gold filter picks the OUT weeks better than random gold (PROVISIONAL: seen window) |
| A1 PASS, B1 FAIL | the rank comes from the three-index switch; MAUc1's choice of which OUT weeks to step aside is not distinguishable from chance. Read §3.4: if random gold also beats Rule 1, Rule 2's gain over Rule 1 is structural, not timing |
| A1 FAIL | Rule 2's step-asides are not distinguishable from random step-asides of the same size: on this window, chance does as well |
| A2 / B2 PASS with A1 / B1 FAIL | the timing cuts the worst fall but does not add return beyond chance |
| R5 adjusted p > 0.10 while B1 passes | B1's pass does not survive the selection among the six variants |
| F1 vs F2 (or F3 vs F4/F5) disagree | the deciding null decides; both reported; status note says so |
| W1 and W2 disagree | both reported; W2 is the window the live product traded |
| R3 (live) disagrees | reported in the verdict |
| a V gate fails | nothing is read; fix; new run directory |

## 8. Validity gates

| # | Gate | Pass condition |
|---|---|---|
| V1 | Independent verifier `analysis/verify_t17.py`, written by a **different agent** from `logs/verifier_spec.md`, never opening the engine | re-derives the real rules and **every stored draw** (states → decisions → trades → NAV) for at least 20 draws per family, book and window plus the best and worst draw of each; NAV within 1e-9; recomputes every percentile and p from `draws.csv`; exits 0 only if rows were compared and none failed; planted corruptions caught (a draw's state flipped, an IN <-> OUT-SELL transition traded, a step-aside not at 80/20, a percentile tie counted wrong, a NAV scaled) |
| V2 | Point in time | as T16 rev1 (every decision reads rows dated on or before it; every trade on a later session) |
| V3 | Nulls hold their tables | per draw: first state, spell counts, totals per state identical to the real series; F1/F3/F5 lengths inside bounds; F2/F4 sorted lengths identical; F5 OUT-BUY weeks = the real count; the real series lies inside each null's support |
| V4 | Regression | (a) the real `80-par`, `80-orig`, `80-half`, `80-liq`, `80-idx`, `80-all` and hold-the-parent reproduce T16 rev1's stored `evidence/rev1/{w1,w2}/daily_nav.csv` and `trades.csv` exactly; (b) a draw set equal to the real series reproduces `80-par` exactly (every family); (c) **W1: F3/F4 draw states equal T14's stored `draw_states.npz`, and the `80-orig` and `80-half` rows of `draws.csv` equal T14's stored `draws.csv`**; (d) automated diff of shared functions against `t16_rev1_engine.py` and `t14_engine.py` lists only the expected changes |
| V5 | Sampler exact | DP count equals inclusion-exclusion for every table; chi-square on a small case; mean spell length per position within 4 SE |
| V6 | Trade identities in draws | no trade on any IN <-> OUT-SELL transition; after every step-aside entry GOLDBEES = 0.8 and cash = 0.2 of NAV to 1e-12; cost = traded × bps ÷ 2 ÷ 1e4; parent rebalances inside a step-aside not traded; one F1 draw and one F3 draw worked by hand in §4.0a |
| — | Reportability | at least 4 step-aside round trips in the realisation (R3 live: 7 spells, passes) |

## 9. Data

Exactly T16 rev1's inputs: `evidence/T17/{w1,w2}/inputs.csv` must equal T16 rev1's (paths and sha256). Run `python data/check_approved_data.py` before Step 1 and at the top of `run.sh`; a non-zero exit means stop and ask Manu. Nothing is extended or re-fetched. Caveats carried: price return, no dividends; W1 parents are rebuilds with no published series to check; MAUc1 rows are a backfill; production switched to Nifty 100 / Midcap 150 / Smallcap 250 on 2026-04-24 and this test uses the 100 / 100 / 100 indices.

## 10. Code (T16 and T14 files are not edited)

1. **Engine** `analysis/t17_engine.py`: a fork of `t16_rev1_engine.py` (copy, no imports) plus the sampler functions copied from `t14_engine.py` (`spells`, `spell_shuffle`, `series_bounds`, `count_table`, `draw_lengths`, `free_length_draw`, `ie_count`, `v3_check`, `sampler_selftest_small`). New: `make_states_rule2` (F1, F2 on the 1/0 series), `make_states_gold` (F3, F4), `make_states_cond` (F5), `rule_family_36` (D1), the best-of-sweep table (R5). Output `tests/T17/evidence/headline/{w1,w2}/`: `draws.csv` (family, draw id, book, cost, rule, CAGR, worst fall, end NAV, step-aside weeks, trades), `draw_states.npz`, NAVs of 20 fixed + 20 random draws per family, `rule_family.csv`, `audit.json`.
2. **Verifier** `analysis/verify_t17.py` (separate agent, from `logs/verifier_spec.md`).
3. **Scripts** `tests/T17/{spell_counts,check_prereg,analyse,fill_writeup,report,check_page,rerun_draw}.py`, `run.sh`, forked from T14 and T16 rev1.
4. **Page** `tests/T17/evidence/report.html` (R10: the rules-and-runs table first; one F1 draw and one F3 draw worked end to end; histograms of each null with Rule 2 marked; the best draw against Rule 2 on the regime chart; the 36-rule scatter of CAGR vs worst fall with Rule 2 marked) and `METHODS.md`.
5. **Meeting page** `reports/aa_case/`: after Manu reads T17, the "How sure" section gains a percentile row (A1/A2/B1/B2 per window). Not before.

## 11. Steps (tracker `tests/T17/TRACKER.md`)

0. **This plan.** Wait for Manu's go-ahead, and for his choice of the deciding nulls (proposed: F1 for A, F3 for B; F5 beside).
1. **Pre-registration.** `spell_counts.py` -> `logs/step_1_spell_counts.json` (counts only: the 1/0 series, gold series and OUT-only series per window and book; bounds; feasibility; seed check). `T17.md` §1-§3 frozen (`check_prereg.py --freeze`, sha256 in its header); glossary lines for F1-F5 in `AA/CLAUDE.md`. **Commit** (`T17: pre-registration frozen ...`).
2. **Engine** smoke run (`--draws 20 --quick`, four books, both windows): V2-V6 pass, V4(a) and V4(c) exact. Commit.
3. **Independent verifier** (separate agent). Commit.
4. **Scripts.** Commit.
5. **Run** `bash tests/T17/run.sh` -> `evidence/headline/`. Size: 5 families × 2,000 draws × 4 books × 2 windows, F3-F5 running the six rules; T14 took about an hour for a similar load, so expect one to two hours (measured at the smoke run). Commit.
6. **Write-up** `T17.md` §4-§8, page, METHODS, `AA/CLAUDE.md` T17 bullet; AGENT.md N4.11-c if F5 is kept; finding IDs from the counter at closing. Commit.

## 12. Key edge cases

1. W2 starts in a step-aside (first state 0): F1/F2 draws start stepped aside; initial position free at T0, as T16 rev1.
2. W1 has a 1-week step-aside spell: lo = 1 for that state; a 1-week draw spell is a full round trip in one week.
3. SCMO_0007's W2 starts 2019-01-04: its own tables (412 weeks, one spell 9 not 10).
4. W2's last OUT-SELL spell is open at 2026-11-20: marked at that day's closes.
5. A parent rebalance inside a drawn step-aside: not traded; the next entry buys the basket in force.
6. A draw can equal the real series: ties count half (N6.1).
7. F3: a drawn gold flip in an IN week trades nothing; counted per draw.
8. Stop and ask Manu if any input is stale, `PENDING` or its sha256 differs.
9. `fill_writeup.py` must leave §1-§3 byte-identical (F-AA-M02); `check_prereg.py` after every write-up script.
