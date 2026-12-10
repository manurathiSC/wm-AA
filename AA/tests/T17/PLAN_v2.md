# T17 plan v2: Rule 2 (`80-par`) against random timing — curves and percentiles only

**Written 2026-12-10 by Claude. Status: DRAFT, awaiting Manu's go-ahead.** Supersedes `PLAN.md` (same folder), which had criteria, a pre-registration, an independent verifier and a page. Manu (chat 2026-12-10): "restrict the plan just to give curves and percentiles values. dont need anything else." So this is a **reduced test**: no pre-registration, no pass marks, no outcome map, no verifier agent, no results page, no finding IDs. It produces numbers and charts; it does not issue a verdict. Nothing in it has been run.

This plan is written so another agent can carry it out from a cold start. Follow §1 to §7 in order.

**Already confirmed while writing this plan (2026-12-10, SCMO_0003, scratch run, nothing saved):** the §4.2 function reproduces T16 rev1's stored Rule 2 NAV to 4.4e-16 (W1) and 8.9e-16 (W2) relative, so check K1 will pass. The first 20 Null B draws in W1 with seed `(14, 11, 6)` equal T14's stored draw states exactly (K4). One draw takes 2-3 ms.

---

## 1. Start here (read these first, about 15 minutes)

1. `AA/CLAUDE.md`: the **data boundary** (only `APPROVED` files; on any doubt stop and ask Manu) and the glossary (IN, OUT-SELL, OUT-BUY, `80-par`, W1, W2).
2. `AA/analysis/evidence/equity_signal/RULES.md`: Rule 1 and Rule 2 in one page.
3. `AGENT.md` (repo root) sections **N4.10** (random timing with free spell lengths), **N4.11** (random timing of a second signal) and **N6.1** (percentile and p-value formulas).
4. `AA/analysis/t16_rev1_engine.py`: the engine that produced Rule 2's stored results. You **import** from it; you never edit it.
5. `AA/analysis/t14_engine.py`, lines 517-627: the samplers (`spells`, `series_bounds`, `count_table`, `draw_lengths`, `free_length_draw`). You **import** them; you never edit them.

**Do not:** edit any file under `tests/T14/`, `tests/T16/` or `analysis/t1[0-6]*`; write into any other test's `evidence/`; extend, refresh or re-fetch any data file.

**Environment:** run from `AA/` with the system Python, which is the one T16 rev1 and T14 ran on (Python 3.11.2, numpy 2.4.6, pandas 3.1.1; see `tests/T16/evidence/rev1/w1/audit.json` → `run`). A numexpr warning about NumPy 2 printed on `import pandas` is harmless. First command, every time: `python data/check_approved_data.py`. A non-zero exit means stop and ask Manu.

## 2. What is being measured

**Rule 2 is one weekly 1/0 series.** In IN and OUT-SELL weeks it holds the parent's basket (left to drift, traded only at parent rebalances), and moving between those two states trades nothing. In OUT-BUY weeks (three-index switch OUT **and** MAUc1 gold BUY) it holds 80% GOLDBEES + 20% liquid ETF. Call this series `e`: 1 = parent, 0 = stepped aside.

Two random-timing nulls. Each changes one thing and keeps everything else exactly as Rule 2 has it.

| Null | Question it answers | What is random | What stays real |
|---|---|---|---|
| **A** (N4.10 on `e`) | **At what percentile is Rule 2?** Against rules that step aside just as often and for just as long, at random times. | when each step-aside spell starts and how long it is | parent basket and rebalances, the 80/20 sleeve, costs, calendar, first state, number of step-aside spells, total weeks stepped aside |
| **B** (N4.10-g on MAUc1, switch real) | **Is "stay in the parent while gold is falling" better than chance?** With the real three-index switch, does the gold signal pick the right OUT weeks? | the MAUc1 BUY/SELL spells | the three-index switch and everything in A's right-hand column except the number of step-aside weeks (that varies per draw and is reported) |

**Output per window, book and null:** Rule 2's CAGR and worst fall, the distribution of the same two numbers over 2,000 random draws, Rule 2's **percentile** on each, and **curves** (growth of 100 and fall from the previous high, as a fan of the draws with Rule 2 drawn over it).

## 3. Fixed settings (do not change)

| Setting | Value |
|---|---|
| Windows | **W1** 2014-09-01 → 2019-01-02 (228 weekly decisions, D26 calendar); **W2** 2019-01-02 → 2026-11-20 (413 decisions; SCMO_0007 starts 2019-01-04, 412). Exactly T16 rev1's (`E16.WINDOWS`, `E16.end_of`). |
| Books | SCMO_0003, SCMO_0007, SCMO_0010, SCMO_0029 (`E16.PARENTS`), each judged on its own |
| Cost | 20.8 bps round trip only (`E16.PRIMARY`) |
| Cash leg | LBES (the `Book` default, `cash="lbes"`) |
| Draws | 2,000 per null, window and book, draw ids 0-1999 |
| Bounds (both nulls) | per state, from the real series of that window and book: `E14.series_bounds(series)` → lo = min(2, shortest spell of the state), hi = longest spell of the state |
| Seeds | Null A: `(18, 6)` in both windows. Null B: W1 `(14, 11, 6)` (T14's, so W1's draws equal T14's stored draws, check K4); W2 `(18, 11, 6)`. Prefix 18 is unused in `analysis/` (prefixes 3-17 are taken). Pass as `E14.free_length_draw(series, draw_id, bounds, seed=...)`. |
| Statistics | CAGR on 252 sessions a year and worst fall (max drawdown of daily NAV), both from `E16.stats(nav)` (`cagr`, `max_dd`) |

**Expected real counts** (from `tests/T16/logs/rev1/step_1_spell_counts.json`; the script must reproduce them):

| Window | Decisions | Weeks `e = 1` | Weeks `e = 0` | Step-aside spells | Step-aside lengths | First `e` |
|---|---|---|---|---|---|---|
| W1 | 228 | 147 | 81 | 9 | 1, 3, 5, 8, 9, 11, 11, 12, 21 | 1 |
| W2 | 413 (0007: 412) | 250 | 163 (0007: 162) | 11 | 4, 5, 6, 6, 10 (0007: 9), 15, 15, 18, 25, 26, 33 | 0 |

## 4. The script: `AA/analysis/t17_null.py`

One file. Imports, no copies:

```python
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import t16_rev1_engine as E16     # Book, arrays_of, rule_targets, due_list, trades_due, simulate, stats, regime_codes, PARENTS, PRIMARY, USED
import t14_engine as E14          # spells, series_bounds, free_length_draw
```

CLI: `python analysis/t17_null.py --run v2 --window both --draws 2000 --workers 4 [--books ...] [--quick]`. Output: `tests/T17/evidence/<run>/<window>/`. Refuse to write if that folder already has `percentiles.csv` (a rerun gets a new `--run` name). `--quick` = first book and 20 draws, used for the smoke run.

### 4.1 Per (window, book): build the real series

```python
bk  = E16.Book(p, win)                 # loads approved data through E16.ap(); records every file it opens in E16.USED
dec = bk.decisions()                   # one row per weekly decision
idx = dec["decision_idx"].values
s, g, Bm = E16.arrays_of(dec)          # s: 1 = all three indices BUY (IN); g: 1 = MAUc1 BUY; Bm: per-index BUY flags
tg_real = E16.rule_targets("80-par", s, g, Bm)
e_real  = tg_real["e"].astype(int)     # Rule 2's 1/0 series
```

### 4.2 One function runs any 1/0 series as Rule 2

```python
def run_e(bk, idx, e):
    e  = np.asarray(e, float)
    gw = np.full(len(e), 0.8)                                  # stepped aside = 80% GOLDBEES / 20% cash, always
    tg = {"e": e, "gw": gw, "gold": (1 - e) * 0.8, "cash": (1 - e) * 0.2, "iw": np.zeros((len(e), 3))}
    due = E16.trades_due(idx, bk.T, e, gw)                     # trade only when e changes (T14's trigger)
    return E16.simulate(bk, idx, tg, E16.PRIMARY, due)         # daily NAV, length bk.T, starts at 1.0
```

For e in {0, 1}, `reg` only labels trades and never changes the NAV, so it is left as `None`. Check K1 proves this.

### 4.3 Null A draws

For d in 0..1999: `eA = E14.free_length_draw(e_real, d, E14.series_bounds(e_real), seed=(18, 6))`, then `nav = run_e(bk, idx, eA)`.

### 4.4 Null B draws

For d in 0..1999: `gB = E14.free_length_draw(g, d, E14.series_bounds(g), seed=SEED_B[win])`, then `tgB = E16.rule_targets("80-par", s, gB, Bm)` and `nav = run_e(bk, idx, tgB["e"])`. Also record `int((1 - tgB["e"]).sum())`, the draw's step-aside weeks.

### 4.5 Percentile and p-value (AGENT.md N6.1, ε = 1e-12, D = 2,000)

For x = Rule 2's statistic and `null` = the 2,000 draws' values of the same statistic (CAGR, or `max_dd`, which is negative, so a higher value means a shallower fall and is better on both):

```
percentile = 100 * ( #(null < x - ε) + #(null <= x + ε) ) / (2 * D)
p          = (1 + #(null >= x - ε)) / (D + 1)
```

A percentile of 90 means Rule 2 did better than 90% of the random draws on that statistic.

### 4.6 Curves (computed in memory; the full draw NAVs are not saved)

Per window, null and book, on the book's calendar: across the 2,000 draws, the 5th, 25th, 50th, 75th and 95th percentile **per session** of (a) growth of 100 (`100 * nav`) and (b) fall from the previous high (`nav / cummax(nav) - 1`). Beside them, Rule 2's and hold-the-parent's curves (hold-the-parent = `run_e(bk, idx, np.ones(len(idx)))`). Also save the full NAVs of draws 0-19 for a spaghetti overlay.

Per-session bands are a fan, not the path of any one draw. The chart caption must say so.

## 5. Checks (all must pass before any number is read or shown)

Written to `checks.json` per window. On any failure the script exits 1 **before** writing `percentiles.csv`; fix and rerun under a new `--run` name.

| # | Check | Pass |
|---|---|---|
| K1 | `run_e(bk, idx, e_real)` equals the stored Rule 2 NAV in `tests/T16/evidence/rev1/<win>/daily_nav.csv` (`run == "80-par"`, `cost_bps == 20.8`, same book), every session; and `run_e(bk, idx, ones)` equals the stored `hold_parent` at 20.8 | max relative difference < 1e-12 |
| K2 | Null B's path with the **real** g (`rule_targets("80-par", s, g, Bm)["e"]`) equals `e_real` exactly | identical arrays |
| K3 | every draw of both nulls has the real series' length, first state, number of spells per state and total weeks per state, and every spell length inside the bounds | 0 failures over 2,000 × 4 books × 2 nulls |
| K4 | **W1 only:** every Null B draw state (gold series) equals `tests/T14/evidence/headline/w1/draw_states.npz` key `"<book>|full|gold|N4.10-g"` (shape 2000 × 228, uint8) | identical |
| K5 | the real counts reproduce §3's table (weeks per state, step-aside spells and lengths) | identical |
| K6 | the files opened (`E16.USED`, after the run) equal T16 rev1's inputs: same paths and sha256 as `tests/T16/evidence/rev1/<win>/inputs.csv` | identical |

## 6. Outputs (`tests/T17/evidence/<run>/<window>/`)

| File | Columns / content |
|---|---|
| `percentiles.csv` | **the answer.** window, book, null (A, B), stat (cagr, max_dd), rule2, null_p5, null_p25, null_median, null_p75, null_p95, percentile, p_value, draws. Plus null B's step-aside weeks: real vs the draws' min / median / max |
| `draws.csv` | window, book, null, draw_id, cagr, max_dd, end_nav, step_aside_weeks, trades (`len(due)`) |
| `curve_bands.csv` | window, book, null, date, kind (growth, drawdown), p5, p25, p50, p75, p95, rule2, hold_parent |
| `sample_curves.csv` | window, book, null, draw_id (0-19), date, nav |
| `draw_states.npz` | keys `"<book>|A"`, `"<book>|B"`: 2000 × weeks, uint8 (A = the e series, B = the gold series) |
| `checks.json` | K1-K6 with the numbers behind each, plus run time, versions, seeds and the command |

**Charts:** `tests/T17/charts.py --run v2` reads only the CSVs above and writes `tests/T17/evidence/<run>/charts/<window>_<null>.png`, four PNGs in all. Each PNG has one column per book and four rows:
1. Growth of 100 on a log scale: 5-95 band, 25-75 band, median, Rule 2 in bold, hold-the-parent dashed.
2. Fall from the previous high: the same bands.
3. Histogram of the draws' CAGR with Rule 2 marked and its percentile in the title.
4. Histogram of the draws' worst fall, the same way.

Each title names the window, null, cost (20.8 bps) and draws (2,000). If you are a Claude agent, load the `dataviz` skill before writing the chart code.

**Printed summary:** `tests/T17/evidence/<run>/summary.md`, written by `charts.py`. It has one table per null: rows = books, columns = W1 CAGR percentile, W1 worst-fall percentile, W2 CAGR percentile, W2 worst-fall percentile, each with Rule 2's value and the null median. Under the tables go these caveat lines, verbatim:
- "Both windows were seen before Rule 2 was chosen (T16 rev1 was designed after T16's ledger). A high percentile here does not establish Rule 2; a low one shows it is not special."
- "Null A randomises the three-index switch and the gold signal together; Null B randomises the gold signal only, with the real switch."
- "9 (W1) and 11 (W2) step-aside spells: few events, so percentiles move a lot with one spell; the worst-fall percentile turns mostly on 2018 and March 2020."
- "Price return, no dividends; 20.8 bps a round trip; W1 parents are rebuilds with no published series to check them against."

## 7. Steps and when each is done

| Step | Do | Done when |
|---|---|---|
| 1 | `python data/check_approved_data.py` | exit 0 (else stop and ask Manu) |
| 2 | Write `analysis/t17_null.py` (§4, §5) | it runs |
| 3 | Smoke: `python analysis/t17_null.py --run smoke --window both --quick` | K1-K6 pass on SCMO_0003 with 20 draws (K4 compares the first 20 rows); seconds per draw printed |
| 4 | Full: `python analysis/t17_null.py --run v2 --window both --draws 2000 --workers 4` (measured 2026-12-10 while writing this plan: 2-3 ms per draw, so about 2 minutes for all 32,000 draws plus data loading) | K1-K6 pass in both windows; `percentiles.csv` written |
| 5 | Write `tests/T17/charts.py` (§6), run `python tests/T17/charts.py --run v2` | four PNGs and `summary.md` |
| 6 | Commit: `git add AA/analysis/t17_null.py AA/tests/T17` (explicit paths, never `-A`), subject `T17: Rule 2 vs random timing - percentiles and curves (W1, W2)`, body = the summary tables and K1-K6 results | committed; nothing over 100 MB |
| 7 | Hand over: send Manu `summary.md`'s tables and the four PNG paths. Add one line to `AA/CLAUDE.md` naming T17, its waiver and its evidence folder | done |

## 8. Edge cases

1. W2 starts stepped aside (`e[0] = 0`): Null A draws start stepped aside too (the sampler keeps the first state); the initial position is free at T0, as in T16 rev1.
2. W1 has a 1-week step-aside spell, so lo = 1 for that state. A 1-week drawn spell is a round trip within one week.
3. SCMO_0007's W2 has 412 decisions: its own bounds and its own draws. Same seed and draw id, so its draws differ from the other books'.
4. Null B: a drawn gold flip in an IN week trades nothing; the draw's step-aside weeks and trades vary and are recorded.
5. A parent rebalance inside a drawn step-aside is not traded (`simulate` trades basket changes only while e > 0); the next entry buys the basket in force.
6. A draw can equal Rule 2 exactly; ties count half (ε in §4.5).
7. Any input stale, `PENDING` or with a sha256 mismatch: stop and ask Manu; never work around it.
