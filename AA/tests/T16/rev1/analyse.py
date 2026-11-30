"""T16 revision 1 analysis: reads ONLY the shipped evidence in evidence/<run>/{w1,w2}/ and prints section 4 of T16_rev1.md.

    python tests/T16/rev1/analyse.py [--run rev1] [--require-v1]     prints to stdout and writes tests/T16/evidence/<run>/analysis.log
    python tests/T16/rev1/analyse.py --evidence DIR [--out DIR]      DIR holds w1/ and w2/ (e.g. a smoke run); analysis.log goes to --out (default DIR)

Exit code 1 if ANY validity gate failed (the engine's audit.json gates, regression.json, the verifier's verify_t16_rev1.json, the checks derived here) or nothing was
compared; then only the gate block is printed and analysis.log is not written. A missing verify_t16_rev1.json under --require-v1 (or for a run called 'rev1') is a
failed gate V1.

No null and no chance claim (T16's waiver): a pass of P1-P8 (T16_rev1.md 2.3) is a count of books (>= 3 of 4) in which the stated difference has the stated
sign, a description of seen weeks. Imports nothing from the engine; no performance figure is typed here. report.py imports this module so the page and the log
use one set of numbers; check_page.py shares no code with it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass
HERE = Path(__file__).resolve().parent
T16 = HERE.parent
AA = T16.parents[1]
PRIMARY = 20.8
COSTS = (0.0, PRIMARY, 50.0)
PASS_BOOKS = 3
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
RULES = ["50-orig", "50-half", "50-liq", "50-idx", "50-all", "80-orig", "80-half", "80-liq", "80-idx", "80-all", "80-par"]
FOCUS = ["80-par", "80-orig", "80-half", "80-all", "hold_parent"]
EXPECT_END = {"w1": "2019-01-02", "w2": "2026-11-20"}
WIN_TXT = {"w1": "W1 2014-09-01 -> 2019-01-02 (rebuilt parents)", "w2": "W2 2019-01-02 -> 2026-11-20 (published-NAV calendar)"}
# (id, statistic, comparator, words). P2, P4, P6, P8: 'shallower or equal'; the others 'higher'.
COMPS = [("P1", "cagr", "80-orig", "80-par earns more than the original rule (CAGR higher than 80-orig)"),
         ("P2", "max_dd", "80-orig", "80-par's worst fall no deeper than the original's (max drawdown shallower or equal to 80-orig)"),
         ("P3", "cagr", "80-half", "80-par earns more than half parent + half GOLDBEES in the regime (CAGR higher than 80-half)"),
         ("P4", "max_dd", "80-half", "80-par's worst fall no deeper than 80-half's"),
         ("P5", "cagr", "80-all", "80-par earns more than the three indices + cash in the regime (CAGR higher than 80-all)"),
         ("P6", "max_dd", "80-all", "80-par's worst fall no deeper than 80-all's"),
         ("P7", "cagr", "hold_parent", "80-par earns more than holding the parent (CAGR higher than hold_parent)"),
         ("P8", "max_dd", "hold_parent", "80-par's worst fall no deeper than the parent's (max drawdown shallower or equal to hold_parent)")]
TITLES = {"4.0": "4.0 The rules and the runs in words (read this first)",
          "4.0a": "4.0a The worked example: an 80-par entry and exit, an IN -> OUT-SELL week that is not traded, a rebalance inside OUT-SELL, the series",
          "4.0b": "4.0b Gates and counts",
          "4.1": "4.1 Headline: the sixteen comparisons P1-P8 and the verdict table",
          "4.2": "4.2 The descriptive headline: the D-table, trades and cost, sessions in each regime",
          "4.3": "4.3 The regime ledger: OUT-SELL spells (80-par vs 80-orig) and OUT-BUY spells (80-par vs holding the parent)",
          "4.4": "4.4 Robustness R1-R4 (R4: leave one OUT-SELL spell out)",
          "4.5": "4.5 Outcome map (T16_rev1.md 2.5), applied mechanically"}
STATE_WORDS = ("States, read every Friday: IN = the Nifty 100, Midcap 100 and Smallcap 100 weekly supertrend SIGNs are all BUY (the book holds the parent's basket); otherwise the switch is OUT: "
               "OUT-BUY = OUT and the weekly MAUc1 gold SIGN is BUY; OUT-SELL = OUT and MAUc1 is SELL. Base sleeve 80 = 80% GOLDBEES / 20% cash when gold is BUY, 20% / 80% when gold is SELL. "
               "Cash = the LBES liquid-ETF level. The rules differ only in what they hold in OUT-SELL.")
RULE_WORDS = {  # id -> (IN, OUT-BUY, OUT-SELL, role, origin)
    "80-par": ("the parent's own basket", "80% GOLDBEES, 20% cash", "100% the parent's own basket, left to drift and traded only when the parent rebalances; moving between IN and OUT-SELL trades nothing", "NEW", "T16 revision 1 (Manu, 2026-11-30)"),
    "80-orig": ("the parent's own basket", "80% GOLDBEES, 20% cash", "20% GOLDBEES, 80% cash", "comparator", "T08 / T11 Part B"),
    "80-half": ("the parent's own basket", "80% GOLDBEES, 20% cash", "50% the parent's basket, 50% GOLDBEES", "comparator", "T14"),
    "80-all": ("the parent's own basket", "80% GOLDBEES, 20% cash", "25% each of Nifty 100, Midcap 100, Smallcap 100 and the liquid ETF, set on entry, left to drift", "comparator", "T16"),
    "hold_parent": ("the parent's own basket", "the parent's own basket", "the parent's own basket (no timing at all; the parent's rebalances only)", "comparator (benchmark)", "-"),
    "cmix_80-par": ("-", "-", "a constant mix at 80-par's own average shares of parent, GOLDBEES and cash, rebalanced at every weekly decision", "comparator (benchmark)", "T14 E11"),
    "50-orig, 50-half, 50-liq, 50-idx, 50-all, 80-liq, 80-idx": ("as T16", "as T16", "as T16 (see T16's page)", "regression only (they reproduce T16's stored results); not judged", "T06-T16"),
}
RUN_WORDS = [("W1", "2014-09-01 -> 2019-01-02, the parent rebuilt from its baskets and stock prices (no published NAV exists), 228 weekly decisions", "window", "T16's W1 inputs"),
             ("W2", "2019-01-02 (SCMO_0007: 2019-01-04) -> 2026-11-20, the published NAVs' calendar, 413 weekly decisions", "window", "T16's W2 inputs"),
             ("live", "W2's decisions from 2021-11-01 (R3 on W2)", "robustness", "T14"),
             ("R1", "round-trip cost 0 and 50 bps instead of 20.8", "robustness", "T14"),
             ("R2", "LIQUIDCASE as the cash leg (W1 the whole window; W2 from 2024-01-24); every rule and hold_parent re-run", "robustness", "T14"),
             ("R3", "a later start: W1 from 2015-01-02, W2 live from 2021-11-01, each with its own first state (both start in OUT-SELL); every rule and hold_parent re-run", "robustness", "T14"),
             ("R4", "leave one OUT-SELL spell out: 80-par holds 80-orig's 20% GOLDBEES / 80% cash in that spell only, compared with the headline comparators", "robustness", "T14-T16")]


def pct(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x * 100:.{d}f}%"


def pp(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x * 100:+.{d}f}"


def tab(df: pd.DataFrame) -> str:
    return df.to_string(index=False)


class Win:
    """The evidence of one window, loaded once."""

    def __init__(self, evdir: Path, win: str, books=None):
        self.win, self.dir = win, evdir / win
        d = self.dir
        self.audit = json.loads((d / "audit.json").read_text(encoding="utf-8"))
        self.reg = json.loads((d / "regression.json").read_text(encoding="utf-8"))
        vf = d / "verify_t16_rev1.json"
        self.verify = json.loads(vf.read_text(encoding="utf-8")) if vf.exists() else None
        self.stats = pd.read_csv(d / "stats.csv")
        self.rob = pd.read_csv(d / "robustness.csv")
        self.dec = pd.read_csv(d / "decisions.csv")
        self.dec3 = pd.read_csv(d / "decisions_r3.csv")
        self.led = pd.read_csv(d / "regime_ledger.csv")
        self.trades = pd.read_csv(d / "trades.csv", low_memory=False)
        self.cmix = pd.read_csv(d / "constant_mix_params.csv")
        self.books = books or [b for b in BOOKS if b in set(self.dec["book"])]
        self._nav = None

    @property
    def nav(self) -> pd.DataFrame:
        if self._nav is None:
            self._nav = pd.read_csv(self.dir / "daily_nav.csv")
        return self._nav

    def stat(self, variant: str, cost: float, book: str, run: str) -> pd.Series:
        """One statistics row. variant: 'headline' (stats.csv) or a robustness variant (r2_liq, r3, r4_s<n>)."""
        src = self.stats if variant == "headline" else self.rob
        x = src[(src["variant"] == variant) & (src["cost_bps"] == cost) & (src["book"] == book) & (src["run"] == run)]
        assert len(x) == 1, (self.win, variant, cost, book, run, len(x))
        return x.iloc[0]

    def dates(self, book):
        d = self.dec[self.dec["book"] == book]
        n = self.nav[(self.nav["book"] == book) & (self.nav["run"] == "80-par") & (self.nav["cost_bps"] == PRIMARY)]["date"]
        return str(n.iloc[0]), str(n.iloc[-1]), len(d)


def compare(W: Win, variant: str, cost: float, comp_variant: str | None = None) -> list[dict]:
    """P1-P8 for one window at one cost. 80-par's statistics come from `variant`; the comparators from `comp_variant` (default: the same variant; R4 uses the headline)."""
    cv = comp_variant or variant
    out = []
    for cid, st, comp, words in COMPS:
        per = {}
        for b in W.books:
            mine = float(W.stat(variant, cost, b, "80-par")[st])
            other = float(W.stat(cv, cost, b, comp)[st])
            per[b] = {"par": mine, "comp": other, "diff": mine - other}
        n = sum(1 for v in per.values() if v["diff"] > 0) if st == "cagr" else sum(1 for v in per.values() if v["diff"] >= 0)
        out.append({"id": cid, "stat": st, "comparator": comp, "words": words, "books": per, "n_books": n, "pass": bool(n >= PASS_BOOKS)})
    return out


# ── gates ─────────────────────────────────────────────────────────────────────
def gate_rows(W: Win, need_v1: bool) -> list[tuple[str, bool, str]]:
    a, r = W.audit, W.reg
    g = a["gates"]
    ra = r["a_nav_regression"]
    v5 = a["v5"]
    rows = [("engine gates (audit.json)", bool(g["all"]), " ".join(f"{k} {v}" for k, v in g.items())),
            ("V2 point in time", bool(a["v2"]["pass"]), f"{a['v2']['checks']} checks, {a['v2']['violations']} violations"),
            ("V3 index tie", bool(a["v3"]["pass"]), f"{a['v3']['labels_checked']} labels, {a['v3']['violations']} violations"),
            ("V4(a) the ten T16 rules and hold_parent reproduce T16's headline", bool(ra["pass"]),
             f"nav rows {ra['rows_compared']} (worst {ra['worst_rel_diff']:.1e}), trade rows {ra['trade_rows_compared']} (worst {ra['worst_trade_rel_diff']:.1e})"),
            ("V4(b) 80-par = hold_parent with MAUc1 forced SELL (and T16's)", all(v["pass"] for v in r["b_identities"].values()),
             f"{len(r['b_identities'])} entries, worst {max(v['max_rel_diff'] for v in r['b_identities'].values()):.1e}"),
            ("V4(c) 80-par = 80-orig before the first OUT-SELL trade (and T16's)", all(v["pass"] for v in r["c_identities"].values()),
             f"{len(r['c_identities'])} entries, worst {max(v['max_rel_diff'] for v in r['c_identities'].values()):.1e}"),
            ("V4(d) shared code against t16_engine.py", bool(r["d_shared_code"]["pass"]), f"changed: {', '.join(r['d_shared_code']['changed_functions'])}"),
            ("V4(e) signals equal the Master / weekly files", all(v["pass"] for v in r["e_signals"].values()), f"{sum(v['decisions'] for v in r['e_signals'].values())} decisions"),
            ("V4(f) one-instrument identity, G0 / seam", all(v["pass"] for v in r["f_one_instrument"].values()) and all(v["pass"] for v in (r.get("f_g0") or r.get("f_seam_2019") or {}).values()), ""),
            ("V5 trade identities incl. 80-par", bool(v5["pass"]) and v5["par_trades_checked"] > 0,
             f"{v5['trades_checked']} trades ({v5['par_trades_checked']} 80-par, {v5['par_entries_into_OUT_SELL_checked']} entries into OUT-SELL, {v5['par_basket_changes_checked']} basket changes); "
             f"80-par trades between IN and OUT-SELL {v5['worst']['par_trades_between_IN_and_OUT_SELL']:.0f}; worst {max(v5['worst'].values()):.1e}"),
            ("step 1 counts reproduced (T16's and rev1's)", bool(a["step1_counts_reproduced"]["pass"]), f"{len(a['step1_counts_reproduced']['detail'])} book-windows"),
            ("inputs equal T16's headline inputs", bool(a["inputs_equal_t16_headline"]["pass"]), f"{a['inputs_equal_t16_headline']['files']} files")]
    hdr = (T16 / "T16_rev1.md").read_text(encoding="utf-8").split("§1–§3 sha256:** `")[1].split("`")[0]
    rows.append(("prereg sha256 in audit equals T16_rev1.md header", a["prereg_sha256"] == hdr, hdr[:16]))
    ends = {b: a["books"][b]["end"] for b in W.books}
    rows.append((f"window end equals the pre-registered {EXPECT_END[W.win]}", all(e == EXPECT_END[W.win] for e in ends.values()), ", ".join(f"{b[-4:]} {e}" for b, e in ends.items())))
    bad = 0
    for b in W.books:
        for run in RULES + ["hold_parent"]:
            for cost in COSTS:
                n = W.nav[(W.nav["book"] == b) & (W.nav["run"] == run) & (W.nav["cost_bps"] == cost)]["nav"].values
                bad += abs(n[-1] / float(W.stat("headline", cost, b, run)["end_nav"]) - 1) > 1e-12
    rows.append(("stats.csv end NAV equals daily_nav.csv", bad == 0, f"{len(W.books) * (len(RULES) + 1) * len(COSTS)} runs, {bad} differ"))
    # 80-par holds no GOLDBEES, cash or index in any OUT-SELL week: every 80-par trade into OUT-SELL leaves gold and cash 0
    tp = W.trades[(W.trades["run"] == "80-par")]
    ri = tp[tp["kind"] == "regime_in"]
    rows.append(("80-par regime_in trades leave GOLDBEES and cash at 0", bool(len(ri) > 0 and (ri["gold_after"].abs() + ri["cash_after"].abs()).max() < 1e-9),
                 f"{len(ri)} trades"))
    if W.verify is None:
        rows.append(("V1 independent verifier", not need_v1, "verify_t16_rev1.json missing" + (" (REQUIRED)" if need_v1 else " (not required for this evidence)")))
    else:
        v = W.verify
        st = v.get("selftest")
        good = bool(v.get("exit_ok") and v.get("gate_compared", 0) > 0 and v.get("gate_failures_and_missing", 1) == 0 and ((st is None and not need_v1) or (st is not None and st.get("detected"))))
        rows.append(("V1 independent verifier", good, f"{v.get('gate_compared', 0):,} comparisons, {v.get('gate_failures_and_missing', 'n/a')} failures or missing, "
                     f"corruptions {'all detected' if st and st.get('detected') else ('not run' if st is None else 'NOT all detected')}"))
    return rows


# ── sections ──────────────────────────────────────────────────────────────────
def sec_words(Ws) -> list[str]:
    L = [STATE_WORDS, ""]
    rw = pd.DataFrame([{"rule": k, "IN": v[0], "OUT-BUY": v[1], "OUT-SELL": v[2], "role": v[3], "origin": v[4]} for k, v in RULE_WORDS.items()])
    for _, r in rw.iterrows():
        L.append(f"  {r['rule']} [{r['role']}; {r['origin']}]: IN {r['IN']}; OUT-BUY {r['OUT-BUY']}; OUT-SELL {r['OUT-SELL']}")
    L.append("")
    for lab, words, role, origin in RUN_WORDS:
        L.append(f"  {lab} [{role}; {origin}]: {words}")
    L.append("")
    L.append("The comparisons (T16_rev1.md 2.3), each judged per window after 20.8 bps, pass = the stated sign in >= 3 of 4 books (a description, no chance claim):")
    for cid, _s, _c, words in COMPS:
        L.append(f"  {cid}: {words}")
    return L


def sec_example(Ws) -> list[str]:
    L = []
    for w, W in Ws.items():
        ex = W.audit["v5"]["worked_examples"]
        b0 = W.books[0]
        L.append(f"-- {WIN_TXT[w]}, book {b0}, 20.8 bps (audit.json v5.worked_examples):")
        for key in ("80-par|entry_OUT-BUY_to_OUT-SELL", "80-par|exit_OUT-SELL_to_OUT-BUY", "80-par|basket_change_inside_OUT-SELL"):
            if key not in ex:
                L.append(f"  {key}: none in this window")
                continue
            e = ex[key]
            ow = PRIMARY / 2e4
            L.append(f"  {key} ({e['what']}): decision {e['decision_date']}, trade {e['trade_date']} at OHLC4; V = {e['V']:.6f} (stocks {e['stock_before']:.6f} + GOLDBEES {e['gold_before']:.6f} + cash {e['cash_before']:.6f})")
            L.append(f"      traded = sum|target - held| = {e['traded']:.6f}; cost = traded x {PRIMARY} / 2 / 1e4 = {e['traded'] * ow:.8f} (recorded {e['cost']:.8f}); "
                     f"after: stocks {e['stock_after']:.6f}, GOLDBEES {e['gold_after']:.6f}, cash {e['cash_after']:.6f}, V_after {e['V_after']:.6f} = V - cost {e['V'] - e['cost']:.6f}; "
                     f"largest gap of a stock's weight to the listed basket {e['weight_gap']:.1e}; basket in force {e['basket_eff']}")
        k = "80-par|IN_to_OUT-SELL_not_traded"
        if k in ex:
            e = ex[k]
            L.append(f"  {k}: the decision of {e['decision_date']} moves the book from IN (decision {e['previous_decision']}) to OUT-SELL; on the next session {e['next_session']} "
                     f"80-par trades {e['80-par_trades_on_that_session']} times (the units are carried) while 80-orig trades {e['80-orig_trades_on_that_session']} time(s) (into its 20/80 sleeve)")
            d = W.dec[(W.dec["book"] == b0) & (W.dec["decision_date"] == e["decision_date"])].iloc[0]
            L.append(f"      that decision row: Nifty 100 {d['sign_Nifty100']} (label {d['label_Nifty100']}), Midcap 100 {d['sign_MC100']} (label {d['label_MC100']}), Smallcap 100 {d['sign_SC100']} "
                     f"(label {d['label_SC100']}), MAUc1 {d['sign_MAUc1']} (label {d['label_MAUc1']}) -> regime {d['regime']}; e_80-par {d['e_80-par']}, e_80-orig {d['e_80-orig']}, gw_80-orig {d['gw_80-orig']}")
        nv = W.nav[(W.nav["book"] == b0) & (W.nav["cost_bps"] == PRIMARY)]
        for run in ("80-par", "80-orig", "hold_parent"):
            x = nv[nv["run"] == run]
            L.append(f"  series {run}: {x['date'].iloc[0]} {x['nav'].iloc[0]:.6f} -> {x['date'].iloc[-1]} {x['nav'].iloc[-1]:.6f} ({len(x)} sessions)")
        s = W.stat("headline", PRIMARY, b0, "80-par")
        yrs = (int(s["sessions"]) - 1) / 252
        L.append(f"  80-par statistics: end NAV {s['end_nav']:.6f}, years = ({int(s['sessions'])} - 1) / 252 = {yrs:.4f}, CAGR = {s['end_nav']:.6f}^(1/{yrs:.4f}) - 1 = {pct(s['cagr'])}; "
                 f"max drawdown {pct(s['max_dd'])}; Calmar {s['calmar']:.3f}")
        L.append("")
    return L


def sec_gates(Ws, need_v1) -> tuple[list[str], bool]:
    L, ok = [], True
    for w, W in Ws.items():
        L.append(f"-- {WIN_TXT[w]}")
        for name, good, note in gate_rows(W, need_v1):
            L.append(f"  [{'PASS' if good else 'FAIL'}] {name}: {note}")
            ok &= bool(good)
        L.append("")
    if ok:
        for w, W in Ws.items():
            c = W.audit["books"]
            for b in W.books:
                x = c[b]
                L.append(f"  {w} {b}: {x['start']} -> {x['end']}, {x['weeks']} decisions, IN {x['weeks_IN']} / OUT-BUY {x['weeks_OUT_BUY']} / OUT-SELL {x['weeks_OUT_SELL']} weeks; "
                         f"80-par trades due {x['trades_due_per_rule']['80-par']} (80-orig {x['trades_due_per_rule']['80-orig']}); basket changes {x['baskets']['basket_changes']}")
    return L, ok


def sec_headline(Ws) -> tuple[list[str], dict]:
    L, res = [], {}
    for w, W in Ws.items():
        cs = compare(W, "headline", PRIMARY)
        res[w] = cs
        L.append(f"-- {WIN_TXT[w]}, 20.8 bps; difference = 80-par minus the comparator, pp (CAGR) or pp of drawdown (positive = 80-par's fall is shallower)")
        rows = []
        for c in cs:
            rows.append({"id": c["id"], "vs": c["comparator"], "stat": c["stat"], **{b[-4:]: pp(v["diff"]) for b, v in c["books"].items()}, "books": f"{c['n_books']}/4",
                         "verdict": "PASS" if c["pass"] else "FAIL"})
        L.append(tab(pd.DataFrame(rows)))
        L.append("")
    L.append(f"Verdict: {sum(c['pass'] for cs in res.values() for c in cs)} of {sum(len(cs) for cs in res.values())} comparisons pass. "
             + "; ".join(f"{w.upper()}: " + " ".join(f"{c['id']} {'PASS' if c['pass'] else 'FAIL'}" for c in cs) for w, cs in res.items()))
    return L, res


def sec_dtable(Ws) -> list[str]:
    L = []
    for w, W in Ws.items():
        for cost in COSTS:
            rows = []
            for b in W.books:
                for run in FOCUS + ["cmix_80-par"]:
                    if run == "cmix_80-par" and cost != PRIMARY:
                        continue
                    s = W.stat("headline", cost, b, run)
                    rows.append({"book": b, "run": run, "CAGR": pct(s["cagr"]), "max DD": pct(s["max_dd"]), "Calmar": f"{s['calmar']:.3f}", "vol": pct(s["vol"]),
                                 "trades": int(s["trades"]), "cost paid": f"{s['cost_paid'] * 100:.3f}%"})
            L.append(f"-- {WIN_TXT[w]}, {cost} bps")
            L.append(tab(pd.DataFrame(rows)))
            L.append("")
        rows = []
        for b in W.books:
            p = W.stat("headline", PRIMARY, b, "80-par")
            rows.append({"book": b, **{f"vs {r}": pp(p["cagr"] - W.stat("headline", PRIMARY, b, r)["cagr"]) for r in FOCUS[1:]},
                         **{f"DD vs {r}": pp(p["max_dd"] - W.stat("headline", PRIMARY, b, r)["max_dd"]) for r in FOCUS[1:]}})
        L.append(f"-- {w.upper()} 20.8 bps: 80-par minus each comparator (CAGR pp; DD pp, positive = shallower)")
        L.append(tab(pd.DataFrame(rows)))
        rows = []
        for b in W.books:
            ss = W.audit["books"][b]["sessions_by_state"]
            d0, d1, n = W.dates(b)
            rows.append({"book": b, "first": d0, "last": d1, "decisions": n, "sessions IN": ss["IN"], "OUT-BUY": ss["OUT-BUY"], "OUT-SELL": ss["OUT-SELL"]})
        L.append(tab(pd.DataFrame(rows)))
        rows = []
        for b in W.books:
            rows.append({"book": b, **{r: f"{pct(W.stat('headline', PRIMARY, b, r)['cagr'])} / {pct(W.stat('headline', PRIMARY, b, r)['max_dd'])}" for r in RULES if r not in FOCUS}})
        L.append(f"-- {w.upper()} appendix (regression rules, not judged): CAGR / max DD at 20.8 bps")
        L.append(tab(pd.DataFrame(rows)))
        L.append("")
    return L


def ledger_sums(W: Win) -> dict:
    x = W.led
    out = {}
    for b in W.books:
        s = x[(x["book"] == b) & (x["level"] == "spell")]
        o = x[(x["book"] == b) & (x["level"] == "out_buy_spell")]
        out[b] = {"os_spells": len(s), "os_par_minus_orig_sum": float(s["par_minus_orig"].sum()), "os_par_beats_orig": int((s["par_minus_orig"] > 0).sum()),
                  "ob_spells": len(o), "ob_par_minus_hold_sum": float(o["par_minus_hold"].sum()), "ob_par_beats_hold": int((o["par_minus_hold"] > 0).sum())}
    return out


def sec_ledger(Ws) -> list[str]:
    L = []
    for w, W in Ws.items():
        x = W.led
        b0 = W.books[0]
        s = x[(x["book"] == b0) & (x["level"] == "spell")]
        L.append(f"-- {WIN_TXT[w]}: OUT-SELL spells, book {b0} (first fill to last fill; 20.8 bps rule returns; parent = hold-the-parent at 0 bps)")
        L.append(tab(pd.DataFrame([{"#": int(r.spell_no), "first": r.first_decision, "weeks": int(r.weeks), "from": r.entered_from, "to": r.exited_to, "parent": pct(r.parent_return),
                                     "GOLDBEES": pct(r.goldbees_return), "cash": pct(r.cash_return), "80-par": pct(x.loc[r.Index, "ret_80-par"]),
                                     "80-orig": pct(x.loc[r.Index, "ret_80-orig"]), "80-half": pct(x.loc[r.Index, "ret_80-half"]), "80-all": pct(x.loc[r.Index, "ret_80-all"]),
                                     "par-orig": pp(r.par_minus_orig)} for r in s.itertuples()])))
        o = x[(x["book"] == b0) & (x["level"] == "out_buy_spell")]
        L.append(f"-- {WIN_TXT[w]}: OUT-BUY spells, book {b0} (the only weeks where 80-par differs from holding the parent)")
        L.append(tab(pd.DataFrame([{"#": int(r.spell_no), "first": r.first_decision, "weeks": int(r.weeks), "from": r.entered_from, "to": r.exited_to, "parent": pct(r.ret_hold_parent),
                                     "GOLDBEES": pct(r.goldbees_return), "80-par": pct(x.loc[r.Index, "ret_80-par"]), "par-hold": pp(r.par_minus_hold)} for r in o.itertuples()])))
        sums = ledger_sums(W)
        L.append(f"-- {w.upper()} sums per book (pp, simple sums of span returns): over the OUT-SELL spells 80-par minus 80-orig; over the OUT-BUY spells 80-par minus hold_parent")
        L.append(tab(pd.DataFrame([{"book": b, "OUT-SELL spells": v["os_spells"], "sum par-orig": pp(v["os_par_minus_orig_sum"]), "spells par > orig": v["os_par_beats_orig"],
                                     "OUT-BUY spells": v["ob_spells"], "sum par-hold": pp(v["ob_par_minus_hold_sum"]), "spells par > hold": v["ob_par_beats_hold"]} for b, v in sums.items()])))
        L.append("")
    return L


def robustness(Ws) -> dict:
    out = {}
    for w, W in Ws.items():
        out[(w, "R1 0 bps")] = compare(W, "headline", 0.0)
        out[(w, "R1 50 bps")] = compare(W, "headline", 50.0)
        out[(w, "R2 LIQUIDCASE")] = compare(W, "r2_liq", PRIMARY)
        out[(w, "R3 later start")] = compare(W, "r3", PRIMARY)
        for v in sorted({x for x in W.rob["variant"].unique() if x.startswith("r4_s")}, key=lambda s: int(s[4:])):
            out[(w, f"R4 without spell {v[4:]}")] = compare(W, v, PRIMARY, comp_variant="headline")
    return out


def sec_robust(Ws, head) -> tuple[list[str], dict]:
    L = []
    rob = robustness(Ws)
    rows = []
    for (w, lab), cs in rob.items():
        rows.append({"window": w, "run": lab, **{c["id"]: f"{c['n_books']}{'P' if c['pass'] else 'f'}" for c in cs},
                     "flips vs headline": ", ".join(c["id"] for c, h in zip(cs, head[w]) if c["pass"] != h["pass"]) or "-"})
    L.append("Books (of 4) with the stated sign; P = pass (>= 3), f = fail")
    L.append(tab(pd.DataFrame(rows)))
    for w, W in Ws.items():
        r3 = W.stat("r3", PRIMARY, W.books[0], "80-par")
        L.append(f"  {w} R3 window for {W.books[0]}: {int(r3['sessions'])} sessions")
        sp = W.led[(W.led["book"] == W.books[0]) & (W.led["level"] == "spell")]
        L.append(f"  {w} R4 spells: " + "; ".join(f"{int(r.spell_no)} = {r.first_decision} ({int(r.weeks)} wk)" for r in sp.itertuples()))
    return L, rob


def sec_outcome(head, rob) -> list[str]:
    L = []
    for w, cs in head.items():
        p = {c["id"]: c["pass"] for c in cs}
        L.append(f"-- {w.upper()}")
        L.append(f"  P1 {'passes: holding the parent in the regime earned more than the original sleeve on this window; PROVISIONAL (seen, post-hoc, no null)' if p['P1'] else 'fails: holding the parent in the regime did not earn more than the original sleeve on this window'}")
        if not p["P2"]:
            L.append("  P2 fails: holding the parent in the regime deepened the worst fall against the original sleeve")
        else:
            L.append("  P2 passes: the worst fall was no deeper than the original's in >= 3 books")
        L.append(f"  P3 {'passes: the parent earned more than the GOLDBEES half of 80-half in the regime' if p['P3'] else 'fails: the parent earned less than the GOLDBEES half of 80-half in the regime'}")
        L.append(f"  P5 {'passes: the parent did better than the three indices + cash in the regime' if p['P5'] else 'fails: the parent did worse than the three indices + cash in the regime'}")
        if p["P7"]:
            L.append("  P7 passes: the OUT-BUY step-aside earned more than holding the parent on this window")
        elif p["P8"]:
            L.append("  P7 fails and P8 passes: stepping aside into 80/20 in the OUT-BUY weeks cost return but cut the worst fall against holding the parent")
        else:
            L.append("  P7 and P8 both fail: the OUT-BUY step-aside did not pay against holding the parent on this window")
        r4f = sorted({(lab, c["id"]) for (ww, lab), cs2 in rob.items() if ww == w and lab.startswith("R4") for c, h in zip(cs2, cs) if h["pass"] and not c["pass"]})
        L.append("  R4: " + ("; ".join(f"{c} flips to FAIL {lab}" for lab, c in r4f) + " -> the result rests on that spell" if r4f else "no passing comparison flips when one spell is left out"))
        r3 = rob[(w, "R3 later start")]
        dis = [c["id"] for c, h in zip(r3, cs) if c["pass"] != h["pass"]]
        L.append("  R3 (" + ("live" if w == "w2" else "from 2015-01-02") + "): " + (f"disagrees with the full window on {', '.join(dis)}" if dis else "agrees with the full window on every comparison"))
    a, b = [tuple(c["pass"] for c in head[w]) for w in head]
    L.append("-- the two windows " + ("agree on every comparison" if a == b else "disagree on " + ", ".join(c["id"] for c, x, y in zip(head["w1"], a, b) if x != y)
                                      + ": report both; no general statement; 2019-2026 is the window the live product traded"))
    return L


def build(Ws, need_v1):
    """Every section; returns (lines, ok, results)."""
    G, ok = sec_gates(Ws, need_v1)
    if not ok:
        return [TITLES["4.0b"], *G], False, None
    H, head = sec_headline(Ws)
    R, rob = sec_robust(Ws, head)
    blocks = {"4.0": sec_words(Ws), "4.0a": sec_example(Ws), "4.0b": G, "4.1": H, "4.2": sec_dtable(Ws), "4.3": sec_ledger(Ws), "4.4": R, "4.5": sec_outcome(head, rob)}
    lines = [f"T16 revision 1 analysis of {', '.join(str(W.dir) for W in Ws.values())}", ""]
    for k in ["4.0", "4.0a", "4.0b", "4.1", "4.2", "4.3", "4.4", "4.5"]:
        lines += ["=" * 100, TITLES[k], "=" * 100, *blocks[k], ""]
    return lines, True, {"head": head, "rob": rob}


def load(evdir: Path, books=None) -> dict:
    return {w: Win(evdir, w, books) for w in ("w1", "w2") if (evdir / w / "audit.json").exists()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="rev1")
    ap.add_argument("--evidence", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--books", nargs="+", default=None)
    ap.add_argument("--require-v1", action="store_true")
    a = ap.parse_args()
    evdir = Path(a.evidence) if a.evidence else T16 / "evidence" / a.run
    need_v1 = a.require_v1 or (a.evidence is None and a.run == "rev1")
    Ws = load(evdir, a.books)
    if set(Ws) != {"w1", "w2"}:
        print("both windows are needed:", sorted(Ws)); return 1
    lines, ok, _ = build(Ws, need_v1)
    print("\n".join(lines))
    if not ok:
        print("\nA GATE FAILED: nothing about results is printed and analysis.log is not written.")
        return 1
    out = Path(a.out) if a.out else evdir
    (out / "analysis.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nwrote {out / 'analysis.log'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
