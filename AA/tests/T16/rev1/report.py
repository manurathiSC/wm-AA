"""T16 revision 1 results page: reads ONLY the evidence (evidence/<run>/{w1,w2}) through rev1/analyse.py and writes evidence/<run>/report.html (AGENT.md R10).

    python tests/T16/rev1/report.py [--run rev1] [--evidence DIR] [--out DIR]

No number on the page is typed: every number is  <span class="v" data-k="KEY" data-v="RAW" data-t="KIND" data-d="DECIMALS">TEXT</span>  and every verdict or label that comes from the
evidence is  <span class="s" data-k="KEY" data-s="STRING">;  check_page.py (which shares no code with this file or analyse.py) recomputes RAW from the raw evidence files and checks TEXT.
Key grammar (fields separated by '|'):
  stat|w|variant|cost|book|run|field          a statistic (stats.csv for variant 'headline', robustness.csv otherwise)
  diff|w|varA|varB|cost|book|runA|runB|field   statA - statB
  nb|w|variant|cost|P                          books (of 4) where comparison P holds (80-par from variant, comparators from the headline when variant starts with r4_)
  verdict|w|variant|cost|P                     PASS / FAIL
  npass|w|variant|cost                         comparisons passing
  led|w|book|level|no|col                      a regime_ledger.csv value (level spell or out_buy_spell; no = spell_no)
  ledf|w|book|level|no|col                     a regime_ledger.csv string (first_decision, entered_from, exited_to, weeks)
  ledsum|w|book|level|col / ledpos|w|book|level|col   sum of a ledger column over the rows of a level / count of rows > 0
  aud|w|book|field                             audit.json books[book][field] (weeks_IN, weeks_OUT_BUY, weeks_OUT_SELL, weeks)
  td|w|book|rule                               audit.json books[book].trades_due_per_rule[rule]
  sess|w|book|state                            audit.json books[book].sessions_by_state[state]
  ex|w|example|field                           audit.json v5.worked_examples[example][field]
  nav|w|book|run|cost|first or last            daily_nav.csv first / last value
  gate|w|name                                  audit.json gates[name] (True / False) ; ver|w|field  verify_t16_rev1.json[field]
  v5|w|field                                   audit.json v5[field] ; reg|w|field  regression.json a_nav_regression[field]
Dates: <span class="dt" data-dates="w|book|window">first -> last</span> (window full or r3), checked against the evidence. Charts embed the arrays that draw them (lines-data).
"""
from __future__ import annotations

import argparse
import html
import json
import math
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
sys.path.insert(0, str(HERE))
import analyse as A  # noqa: E402

E = html.escape
PRIMARY = A.PRIMARY
CURVES = ["hold_parent", "80-orig", "80-half", "80-all", "80-par"]
COL = {"hold_parent": "#8a8f98", "80-orig": "#c9811a", "80-half": "#2a6fdb", "80-all": "#0f9d58", "80-par": "#d6336c"}
LAB = {"hold_parent": "hold the parent", "80-orig": "80-orig", "80-half": "80-half", "80-all": "80-all", "80-par": "80-par (new)"}
DASH = {"80-orig": "4 3", "hold_parent": "2 3"}
THICK = {"80-par": 3.0}
WNAME = {"w1": "W1", "w2": "W2"}
WIN_WORDS = {"w1": "The 2014-2018 window", "w2": "The 2019-2026 window"}
VAR_TXT = {"headline": "headline", "r2_liq": "R2 (LIQUIDCASE)", "r3": "R3 (later start)"}


# ── elements that carry their provenance ─────────────────────────────────────
def V(key: str, raw, kind: str = "x", d: int = 2) -> str:
    raw = float(raw)
    txt = {"pct": f"{100 * raw:.{d}f}%", "pp": f"{100 * raw:+.{d}f}", "int": f"{raw:,.0f}", "sgn": f"{raw:+.{d}f}"}.get(kind, f"{raw:.{d}f}")
    return f'<span class="v" data-k="{E(key)}" data-v="{raw!r}" data-t="{kind}" data-d="{d}">{txt}</span>'


def S(key: str, s) -> str:
    return f'<span class="s" data-k="{E(key)}" data-s="{E(str(s))}">{E(str(s))}</span>'


def DT(w, book, window, a, z) -> str:
    return f'<span class="dt" data-dates="{w}|{book}|{window}">{a} → {z}</span>'


def tbl(headers, rows, cls="", tid=""):
    th = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="{cls}"{f" id={chr(34)}{tid}{chr(34)}" if tid else ""}><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def card(title, body, dates_html="", cls=""):
    return f'<section class="card {cls}"><h3>{title} <span class="mini">{dates_html}</span></h3>{body}</section>'


def verdict_html(key, ok):
    return f'<span class="{"pass" if ok else "fail"}">{S(key, "PASS" if ok else "FAIL")}</span>'


def wdates(W, b, window="full"):
    if window == "full":
        a, z, _ = W.dates(b)
        return a, z
    d = W.dec3[W.dec3["book"] == b]
    return str(d["decision_date"].iloc[0]), str(W.audit["books"][b]["end"])


# ── chart ─────────────────────────────────────────────────────────────────────
def held_regime(W, b):
    """per session of the book's calendar, the regime whose target is held (decision j from the session after it; decision 0 from T0)."""
    d = W.dec[W.dec["book"] == b]
    di = d["decision_idx"].values
    T = int(W.audit["books"][b]["sessions"])
    out = np.empty(T, dtype=object)
    for j in range(len(di)):
        a = 0 if j == 0 else int(di[j]) + 1
        z = int(di[j + 1]) if j + 1 < len(di) else T - 1
        out[a:z + 1] = d["regime"].iloc[j]
    return out


def svg_chart(W, w, b):
    nv = W.nav[(W.nav["book"] == b) & (W.nav["cost_bps"] == PRIMARY)]
    series = {k: nv[nv["run"] == k]["nav"].values for k in CURVES}
    dates = nv[nv["run"] == "80-par"]["date"].values
    n_all = len(dates)
    idx = np.arange(0, n_all, 5)
    if idx[-1] != n_all - 1:
        idx = np.append(idx, n_all - 1)
    reg = held_regime(W, b)
    wd, h, L, R, T_, B_ = 760, 290, 46, 12, 8, 24
    allv = np.concatenate([series[k][idx] for k in CURVES])
    lo, hi = math.log(allv.min() * 0.97), math.log(allv.max() * 1.03)
    n = len(idx)
    x = lambda j: L + (wd - L - R) * j / (n - 1)
    y = lambda v: T_ + (h - T_ - B_) * (1 - (math.log(v) - lo) / (hi - lo))
    dx = (wd - L - R) / (n - 1)
    key = f"{w}|{b}"
    out = [f'<svg viewBox="0 0 {wd} {h}" class="chart lc" data-key="{key}" role="img" aria-label="growth of 1 for {b} in {WNAME[w]}">']
    cls = {"IN": "bsI", "OUT-BUY": "bsB", "OUT-SELL": "bsS"}
    j = 0
    while j < n:
        r = reg[idx[j]]
        e = j
        while e + 1 < n and reg[idx[e + 1]] == r:
            e += 1
        x0, x1 = max(L, x(j) - dx / 2), min(wd - R, x(e) + dx / 2)
        out.append(f'<rect x="{x0:.1f}" y="{T_}" width="{x1 - x0:.1f}" height="{h - B_ - T_}" class="{cls[r]}"/>')
        j = e + 1
    for t in (0.5, 1, 2, 4, 8, 16):
        if allv.min() * 0.97 <= t <= allv.max() * 1.03:
            out.append(f'<line x1="{L}" x2="{wd - R}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="grid"/><text x="{L - 4}" y="{y(t) + 3:.1f}" text-anchor="end" class="ax">{t:g}×</text>')
    yrs = sorted({str(d)[:4] for d in dates})
    for yr in yrs:
        i = next(k for k, d in enumerate(dates) if str(d)[:4] == yr)
        jx = int(np.argmin(np.abs(idx - i)))
        out.append(f'<text x="{x(jx):.1f}" y="{h - 6}" text-anchor="middle" class="ax">{yr}</text>')
    for k in CURVES:
        pts = " ".join(f"{x(j_):.1f},{y(series[k][i]):.1f}" for j_, i in enumerate(idx))
        dash = f' stroke-dasharray="{DASH[k]}"' if k in DASH else ""
        out.append(f'<polyline points="{pts}" fill="none" stroke="{COL[k]}" stroke-width="{THICK.get(k, 1.6)}"{dash} stroke-linejoin="round"/>')
    out.append(f'<g class="hv" style="display:none" pointer-events="none"><line class="vl" y1="{T_}" y2="{h - B_}" stroke="var(--muted)" stroke-width="1"/>'
               + "".join(f'<circle class="dot" r="3.2" fill="{COL[k]}" stroke="var(--card)" stroke-width="1.5"/>' for k in CURVES) + "</g>")
    out.append(f'<rect class="ov" x="{L}" y="{T_}" width="{wd - L - R}" height="{h - B_ - T_}" fill="transparent" style="cursor:crosshair;touch-action:none"/></svg>')
    data = {"w": wd, "h": h, "L": L, "R": R, "T": T_, "B": B_, "lo": lo, "hi": hi, "n": n, "dates": [str(dates[i]) for i in idx], "state": [str(reg[i]) for i in idx],
            "series": [{"k": k, "label": LAB[k], "col": COL[k], "v": [round(float(series[k][i]), 6) for i in idx]} for k in CURVES], "sampled_every": 5, "cost_bps": PRIMARY}
    return "".join(out), data


JS = """(function(){
var all=JSON.parse(document.getElementById('lines-data').textContent);
Array.prototype.forEach.call(document.querySelectorAll('svg.lc'),function(svg){
 var d=all[svg.getAttribute('data-key')],fig=svg.parentNode,tip=fig.querySelector('.tip'),g=svg.querySelector('.hv'),ov=svg.querySelector('.ov'),dots=svg.querySelectorAll('.dot'),vl=svg.querySelector('.vl');
 function X(j){return d.L+(d.w-d.L-d.R)*j/(d.n-1)}
 function Y(v){return d.T+(d.h-d.T-d.B)*(1-(Math.log(v)-d.lo)/(d.hi-d.lo))}
 function move(e){var r=svg.getBoundingClientRect(),vx=(e.clientX-r.left)*d.w/r.width;
  var j=Math.max(0,Math.min(d.n-1,Math.round((vx-d.L)/(d.w-d.L-d.R)*(d.n-1)))),x=X(j);g.style.display='';vl.setAttribute('x1',x);vl.setAttribute('x2',x);
  var s='<b>'+d.dates[j]+'</b><br>regime held: <b>'+d.state[j]+'</b>';
  d.series.forEach(function(q,n){dots[n].setAttribute('cx',x);dots[n].setAttribute('cy',Y(q.v[j]));s+='<br><i style="background:'+q.col+'"></i>'+q.label+': <b>'+q.v[j].toFixed(3)+'\\u00d7</b>'});
  tip.innerHTML=s;tip.hidden=false;var fr=fig.getBoundingClientRect(),px=e.clientX-fr.left+14,py=e.clientY-fr.top+14;
  if(px+tip.offsetWidth>fr.width)px=e.clientX-fr.left-tip.offsetWidth-14;if(py+tip.offsetHeight>fr.height)py=Math.max(0,e.clientY-fr.top-tip.offsetHeight-14);
  tip.style.left=Math.max(0,px)+'px';tip.style.top=py+'px'}
 function out(){g.style.display='none';tip.hidden=true}
 ov.addEventListener('pointermove',move);ov.addEventListener('pointerdown',move);ov.addEventListener('pointerleave',out);
});})();"""

CSS = """
:root{--bg:#fbfbfa;--fg:#1c1f24;--muted:#6b7280;--card:#ffffff;--line:#e3e5e8;--ok:#1b7f4d;--bad:#b3261e;--warn:#a86400}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#14161a;--fg:#e6e8eb;--muted:#9aa1ab;--card:#1b1e23;--line:#2d3138;--ok:#4cc38a;--bad:#ff7b72;--warn:#e0a43a}}
:root[data-theme=dark]{--bg:#14161a;--fg:#e6e8eb;--muted:#9aa1ab;--card:#1b1e23;--line:#2d3138;--ok:#4cc38a;--bad:#ff7b72;--warn:#e0a43a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:1080px;margin:0 auto;padding:24px 16px 64px}h1{font-size:25px;line-height:1.25;margin:.2em 0}h2{margin-top:2.2em;font-size:20px;border-top:1px solid var(--line);padding-top:1em}h3{font-size:16px;margin:0 0 .5em}
.mini,.cap{color:var(--muted);font-size:12.5px}.tw{overflow-x:auto;margin:.6em 0}table{border-collapse:collapse;font-size:12.5px;min-width:100%}th,td{padding:4px 7px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}th{color:var(--muted);font-weight:500}td:first-child,th:first-child{text-align:left}
table.wrap td,table.wrap th{white-space:normal;text-align:left;vertical-align:top}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:10px 0}.chart{width:100%;height:auto}.grid{stroke:var(--line)}.ax{fill:var(--muted);font-size:10px}
.pass{color:var(--ok);font-weight:600}.fail{color:var(--bad);font-weight:600}.pos{color:var(--ok)}.neg{color:var(--bad)}
.bsI{fill:#2e9e63;opacity:.10}.bsB{fill:#3b7be0;opacity:.12}.bsS{fill:#d6336c;opacity:.12}
.formula{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:8px 12px;font:12.5px/1.5 ui-monospace,Consolas,monospace;white-space:pre-wrap;overflow-x:auto;margin:6px 0}
[hidden]{display:none!important}.hvw{position:relative}.tip{position:absolute;z-index:5;pointer-events:none;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:6px 9px;font-size:12px;line-height:1.5;white-space:nowrap;box-shadow:0 2px 8px rgba(0,0,0,.18);font-variant-numeric:tabular-nums}.tip i{display:inline-block;width:10px;height:3px;margin-right:6px;vertical-align:middle}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12.5px;margin:6px 0}.legend i{display:inline-block;width:16px;height:3px;margin-right:6px;vertical-align:middle}.legend b.sw{display:inline-block;width:14px;height:10px;margin-right:6px;vertical-align:middle}
.answer{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--warn);border-radius:6px;padding:12px 16px}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.caveat{border-left:3px solid var(--warn);padding:2px 12px;margin:8px 0;background:var(--card)}
details{margin:.4em 0}summary{cursor:pointer;color:var(--muted)}@media (max-width:700px){.grid2{grid-template-columns:1fr}h1{font-size:21px}}
"""

FORMULAS = [
    ("regime", "At each weekly decision (the last session of each ISO week, and T0): the latest Master row of each index and of MAUc1 dated on or before the decision. IN = all three index SIGNs BUY; "
               "OUT-BUY = not IN and MAUc1 BUY; OUT-SELL = not IN and MAUc1 SELL."),
    ("targets", "Target shares (parent / GOLDBEES / cash / each index). IN: parent 1 for every rule. OUT-BUY: GOLDBEES 0.8, cash 0.2 for every 80 rule. OUT-SELL: 80-orig GOLDBEES 0.2, cash 0.8; "
                "80-half parent 0.5, GOLDBEES 0.5; 80-all cash and each index 0.25; 80-par parent 1.\n"
                "80-par in T14's form: e = 1 in IN and OUT-SELL, e = 0 and gw = 0.8 in OUT-BUY. A trade is due on the session after decision j iff e changed (or e < 1 and gw changed), so IN <-> OUT-SELL "
                "never trades; a parent rebalance while e = 1 sells the old basket and buys the new one at its listed weights."),
    ("cost", "At a trade session, at OHLC4 fills: V = value of every line; target value of line i = share_i x V; traded = sum |target - held|; cost = traded x cost_bps / 2 / 10,000; "
             "line i after = share_i x (V - cost)."),
    ("nav", "NAV_t = cash + sum units_i x close_i,t over the stocks, GOLDBEES and the indices; base 1.0 at the first session's close; units constant between trades."),
    ("cagr", "CAGR = NAV_end ^ (252 / (sessions - 1)) - 1;  max drawdown = min_t (NAV_t / max_{s<=t} NAV_s - 1);  Calmar = CAGR / |max drawdown|;  volatility = SD of daily returns x sqrt(252)."),
    ("cmp", "P1 CAGR(80-par) > CAGR(80-orig); P2 maxDD(80-par) >= maxDD(80-orig); P3, P4 the same against 80-half; P5, P6 against 80-all; P7, P8 against holding the parent. Unrounded, per book, "
            "after 20.8 bps over the whole window. PASS iff the condition holds in >= 3 of 4 books. No null, no p-value: a description of seen weeks."),
    ("ledger", "Ledger return over a span = value at the close of the session on which the span's last decision's successor is traded / value at the close of the session on which its first decision is traded - 1 "
               "(T0 for decision 0; the last session at the window end). A spell = a run of consecutive OUT-SELL (or OUT-BUY) decisions. par - orig and par - hold are differences of those returns; the "
               "sums are plain sums, not compounded."),
    ("r4", "R4: for OUT-SELL spell s, 80-par holds 80-orig's 20% GOLDBEES / 80% cash on spell s's decisions only; P1-P8 recomputed against the headline comparators. R2: LIQUIDCASE as the cash leg "
           "(W1 whole window, W2 from 2024-01-24), every rule re-run. R3: W1 from 2015-01-02, W2 from 2021-11-01, each from its own first state (both start in OUT-SELL)."),
]


def rules_table():
    rows = []
    for k, v in A.RULE_WORDS.items():
        rows.append([f"<b>{E(k)}</b>", E(v[0]), E(v[1]), E(v[2]), E(v[3]), E(v[4])])
    t1 = tbl(["rule", "IN", "OUT-BUY", "OUT-SELL", "role", "origin"], rows, "wrap", "rules-runs")
    t2 = tbl(["run", "what it is", "role", "origin"], [[f"<b>{E(a)}</b>", E(b), E(c), E(d)] for a, b, c, d in A.RUN_WORDS], "wrap")
    t3 = tbl(["comparison", "statement about 80-par (pass = in at least 3 of the 4 books)"], [[f"<b>{c}</b>", E(words)] for c, _s, _k, words in A.COMPS], "wrap")
    return f"<p>{E(A.STATE_WORDS)}</p>{t1}{t2}{t3}"


def p_table(W, w, variant, cost, comp_variant=None):
    cs = A.compare(W, variant, cost, comp_variant)
    rows = []
    for c in cs:
        cells = []
        comp, stat = c["comparator"], c["stat"]
        for b in W.books:
            v = c["books"][b]["diff"]
            ok = v > 0 if stat == "cagr" else v >= 0
            key = f"diff|{w}|{variant}|{comp_variant or variant}|{cost}|{b}|80-par|{comp}|{stat}"
            cls = "pos" if ok else "neg"
            cells.append(f'<span class="{cls}">{V(key, v, "pp")}</span>')
        rows.append([f"<b>{c['id']}</b>", E(c["comparator"]), "CAGR" if c["stat"] == "cagr" else "max drawdown", *cells, V(f"nb|{w}|{variant}|{cost}|{c['id']}", c["n_books"], "int") + " / 4",
                     verdict_html(f"verdict|{w}|{variant}|{cost}|{c['id']}", c["pass"])])
    return tbl(["", "vs", "statistic", *[b[-4:] for b in W.books], "books", "verdict"], rows), cs


def section_answer(Ws, head):
    parts = []
    for w, W in Ws.items():
        cs = head[w]
        npass = sum(c["pass"] for c in cs)
        b0 = W.books[0]
        a, z = wdates(W, b0)
        cagr_rng = {}
        for c in cs:
            if c["stat"] == "cagr":
                ds = [v["diff"] for v in c["books"].values()]
                lo_b = min(c["books"], key=lambda b: c["books"][b]["diff"])
                hi_b = max(c["books"], key=lambda b: c["books"][b]["diff"])
                cagr_rng[c["comparator"]] = (lo_b, hi_b)
        def rng(comp):
            lo_b, hi_b = cagr_rng[comp]
            return (V(f"diff|{w}|headline|headline|{PRIMARY}|{lo_b}|80-par|{comp}|cagr", W.stat("headline", PRIMARY, lo_b, "80-par")["cagr"] - W.stat("headline", PRIMARY, lo_b, comp)["cagr"], "pp")
                    + " to " + V(f"diff|{w}|headline|headline|{PRIMARY}|{hi_b}|80-par|{comp}|cagr", W.stat("headline", PRIMARY, hi_b, "80-par")["cagr"] - W.stat("headline", PRIMARY, hi_b, comp)["cagr"], "pp"))
        p = {c["id"]: c for c in cs}
        parts.append(f'<div class="card"><h3>{WIN_WORDS[w]}, {DT(w, b0, "full", a, z)}: {V(f"npass|{w}|headline|{PRIMARY}", npass, "int")} of 8 comparisons pass</h3><ul>'
                     f'<li>Holding the parent in the OUT-SELL weeks, minus the original 20% gold / 80% cash sleeve: {rng("80-orig")} pp a year of CAGR across the four books (after 20.8 bps); '
                     f'its worst fall was no deeper in {V(f"nb|{w}|headline|{PRIMARY}|P2", p["P2"]["n_books"], "int")} of 4 books.</li>'
                     f'<li>Minus half parent + half gold: {rng("80-half")} pp a year; worst fall no deeper in {V(f"nb|{w}|headline|{PRIMARY}|P4", p["P4"]["n_books"], "int")} of 4.</li>'
                     f'<li>Minus the three indices + cash (T16): {rng("80-all")} pp a year; worst fall no deeper in {V(f"nb|{w}|headline|{PRIMARY}|P6", p["P6"]["n_books"], "int")} of 4.</li>'
                     f'<li>Minus holding the parent all the time: {rng("hold_parent")} pp a year; worst fall no deeper in {V(f"nb|{w}|headline|{PRIMARY}|P8", p["P8"]["n_books"], "int")} of 4.</li></ul></div>')
    words = {"80-orig": "the original 20% gold / 80% cash sleeve", "80-half": "half parent + half gold", "80-all": "the three indices + cash", "hold_parent": "holding the parent all the time"}
    sent = []
    for cid_c, cid_d in (("P1", "P2"), ("P3", "P4"), ("P5", "P6"), ("P7", "P8")):
        comp = next(c["comparator"] for c in head["w1"] if c["id"] == cid_c)
        nc = [next(c["n_books"] for c in head[w] if c["id"] == cid_c) for w in head]
        nd = [next(c["n_books"] for c in head[w] if c["id"] == cid_d) for w in head]
        if min(nc) == 4:
            s = f"it earned more than {words[comp]} in every book of both windows"
        elif all(n >= 3 for n in nc):
            s = f"it earned more than {words[comp]} in at least 3 of 4 books in both windows"
        elif all(n <= 1 for n in nc):
            s = f"it earned less than {words[comp]} in at least 3 of 4 books in both windows"
        else:
            s = f"against {words[comp]} the two windows disagree on return ({nc[0]} and {nc[1]} of 4 books ahead)"
        s += f"; its worst fall was no deeper in {nd[0]} (2014-2018) and {nd[1]} (2019-2026) of 4 books"
        sent.append(s)
    return ('<div class="answer"><p><b>The question.</b> When the three-index switch is OUT and the gold signal is SELL, what if the book simply kept holding its parent (drifting, rebalanced only when the '
            'parent rebalances) instead of the original 20% gold / 80% cash sleeve? Gold-BUY weeks keep the 80% gold / 20% cash sleeve.</p>'
            '<p><b>The short answer</b> (after 20.8 bps, four books, both windows): ' + E("; ".join(sent)) + '.</p>'
            '<p>Everything here describes weeks that had already been seen, including the parent\'s return in every one of these spells (printed by T16), so it is at most PROVISIONAL; '
            'no chance claim is made.</p></div>' + "".join(parts))


def section_comparisons(Ws, head):
    out = []
    for w, W in Ws.items():
        b0 = W.books[0]
        t, _ = p_table(W, w, "headline", PRIMARY)
        out.append(card(f"{WNAME[w]}: P1-P8 after 20.8 bps (80-par minus the comparator; CAGR in pp a year, max drawdown in pp, positive = shallower)", t, DT(w, b0, "full", *wdates(W, b0))))
    return "".join(out)


def section_curves(Ws, data):
    out = ['<div class="legend">' + "".join(f'<span><i style="background:{COL[k]}"></i>{E(LAB[k])}</span>' for k in CURVES)
           + '<span><b class="sw" style="background:#2e9e63;opacity:.35"></b>IN</span><span><b class="sw" style="background:#3b7be0;opacity:.4"></b>OUT-BUY</span>'
           '<span><b class="sw" style="background:#d6336c;opacity:.4"></b>OUT-SELL</span></div>']
    for w, W in Ws.items():
        cards = []
        for b in W.books:
            svg, d = svg_chart(W, w, b)
            data[f"{w}|{b}"] = d
            last = {k: float(W.nav[(W.nav["book"] == b) & (W.nav["cost_bps"] == PRIMARY) & (W.nav["run"] == k)]["nav"].iloc[-1]) for k in CURVES}
            cap = "; ".join(f"{E(LAB[k])} {V(f'nav|{w}|{b}|{k}|{PRIMARY}|last', last[k], 'x', 3)}×" for k in CURVES)
            cards.append(card(f"{b}, growth of 1 after 20.8 bps (log scale)", f'<div class="hvw">{svg}<div class="tip" hidden></div></div><p class="mini">End values: {cap}</p>',
                              DT(w, b, "full", *wdates(W, b))))
        out.append(f"<h3>{WNAME[w]}</h3><div class='grid2'>{''.join(cards)}</div>")
    return "".join(out)


def section_dtable(Ws):
    out = []
    for w, W in Ws.items():
        b0 = W.books[0]
        for cost in A.COSTS:
            rows = []
            for b in W.books:
                for run in A.FOCUS + (["cmix_80-par"] if cost == PRIMARY else []):
                    s = W.stat("headline", cost, b, run)
                    k = f"stat|{w}|headline|{cost}|{b}|{run}|"
                    rows.append([b[-4:], f"<b>{E(run)}</b>" if run == "80-par" else E(run), V(k + "cagr", s["cagr"], "pct"), V(k + "max_dd", s["max_dd"], "pct"), V(k + "calmar", s["calmar"], "x", 3),
                                 V(k + "vol", s["vol"], "pct"), V(k + "trades", s["trades"], "int"), V(k + "cost_paid", s["cost_paid"], "pct", 3)])
            t = tbl(["book", "run", "CAGR", "max drawdown", "Calmar", "volatility", "trades", "cost paid"], rows)
            body = t if cost == PRIMARY else f"<details><summary>show the {cost:g} bps table (R1)</summary>{t}</details>"
            out.append(card(f"{WNAME[w]}: the D-table at {cost:g} bps", body, DT(w, b0, "full", *wdates(W, b0))))
        rows = []
        for b in W.books:
            ss = W.audit["books"][b]["sessions_by_state"]
            rows.append([b[-4:], DT(w, b, "full", *wdates(W, b)), V(f"aud|{w}|{b}|weeks", W.audit["books"][b]["weeks"], "int"), V(f"aud|{w}|{b}|weeks_IN", W.audit["books"][b]["weeks_IN"], "int"),
                         V(f"aud|{w}|{b}|weeks_OUT_BUY", W.audit["books"][b]["weeks_OUT_BUY"], "int"), V(f"aud|{w}|{b}|weeks_OUT_SELL", W.audit["books"][b]["weeks_OUT_SELL"], "int"),
                         V(f"sess|{w}|{b}|IN", ss["IN"], "int"), V(f"sess|{w}|{b}|OUT-BUY", ss["OUT-BUY"], "int"), V(f"sess|{w}|{b}|OUT-SELL", ss["OUT-SELL"], "int"),
                         V(f"td|{w}|{b}|80-par", W.audit["books"][b]["trades_due_per_rule"]["80-par"], "int"), V(f"td|{w}|{b}|80-orig", W.audit["books"][b]["trades_due_per_rule"]["80-orig"], "int")])
        out.append(card(f"{WNAME[w]}: weeks and sessions in each regime; regime trades", tbl(["book", "window", "decisions", "IN wk", "OUT-BUY wk", "OUT-SELL wk", "IN sessions", "OUT-BUY sessions",
                                                                                                  "OUT-SELL sessions", "80-par regime trades", "80-orig regime trades"], rows)))
        rows = []
        for b in W.books:
            cells = [b[-4:]]
            for r in A.RULES:
                if r in A.FOCUS:
                    continue
                s = W.stat("headline", PRIMARY, b, r)
                cells.append(V(f"stat|{w}|headline|{PRIMARY}|{b}|{r}|cagr", s["cagr"], "pct") + " / " + V(f"stat|{w}|headline|{PRIMARY}|{b}|{r}|max_dd", s["max_dd"], "pct"))
            rows.append(cells)
        out.append(f"<details><summary>{WNAME[w]} appendix: the seven T16 rules run only as the regression gate (CAGR / max drawdown, 20.8 bps; not judged)</summary>"
                   + tbl(["book"] + [r for r in A.RULES if r not in A.FOCUS], rows) + "</details>")
    return "".join(out)


def section_ledger(Ws):
    out = []
    for w, W in Ws.items():
        for bi, b in enumerate(W.books):
            x = W.led[W.led["book"] == b]
            os_ = x[x["level"] == "spell"]
            ob = x[x["level"] == "out_buy_spell"]

            def L(level, r, col, kind="pct"):
                return V(f"led|{w}|{b}|{level}|{int(r.spell_no)}|{col}", x.loc[r.Index, col], kind)

            def F(level, r, col):
                return S(f"ledf|{w}|{b}|{level}|{int(r.spell_no)}|{col}", x.loc[r.Index, col])
            rows = [[str(int(r.spell_no)), F("spell", r, "first_decision"), F("spell", r, "weeks"), F("spell", r, "entered_from"), F("spell", r, "exited_to"), L("spell", r, "parent_return"),
                     L("spell", r, "goldbees_return"), L("spell", r, "cash_return"), L("spell", r, "ret_80-par"), L("spell", r, "ret_80-orig"), L("spell", r, "ret_80-half"), L("spell", r, "ret_80-all"),
                     L("spell", r, "par_minus_orig", "pp")] for r in os_.itertuples()]
            t1 = tbl(["#", "first decision", "weeks", "from", "to", "parent", "GOLDBEES", "cash", "80-par", "80-orig", "80-half", "80-all", "par − orig (pp)"], rows)
            rows = [[str(int(r.spell_no)), F("out_buy_spell", r, "first_decision"), F("out_buy_spell", r, "weeks"), F("out_buy_spell", r, "entered_from"), F("out_buy_spell", r, "exited_to"),
                     L("out_buy_spell", r, "ret_hold_parent"), L("out_buy_spell", r, "goldbees_return"), L("out_buy_spell", r, "ret_80-par"), L("out_buy_spell", r, "par_minus_hold", "pp")] for r in ob.itertuples()]
            t2 = tbl(["#", "first decision", "weeks", "from", "to", "hold the parent", "GOLDBEES", "80-par", "par − hold (pp)"], rows)
            sums = (f"Sum over the OUT-SELL spells of 80-par − 80-orig: {V(f'ledsum|{w}|{b}|spell|par_minus_orig', os_['par_minus_orig'].sum(), 'pp')} pp "
                    f"({V(f'ledpos|{w}|{b}|spell|par_minus_orig', (os_['par_minus_orig'] > 0).sum(), 'int')} of {len(os_)} spells positive). "
                    f"Sum over the OUT-BUY spells of 80-par − hold the parent: {V(f'ledsum|{w}|{b}|out_buy_spell|par_minus_hold', ob['par_minus_hold'].sum(), 'pp')} pp "
                    f"({V(f'ledpos|{w}|{b}|out_buy_spell|par_minus_hold', (ob['par_minus_hold'] > 0).sum(), 'int')} of {len(ob)} positive). Plain sums of span returns, not compounded.")
            body = (f"<p class='mini'>OUT-SELL spells: where 80-par differs from 80-orig (rule returns after 20.8 bps; parent = hold the parent at 0 bps).</p>{t1}"
                    f"<p class='mini'>OUT-BUY spells: the only weeks where 80-par differs from holding the parent (both after 20.8 bps).</p>{t2}<p>{sums}</p>")
            inner = card(f"{WNAME[w]} {b}: the regime ledger", body, DT(w, b, "full", *wdates(W, b)))
            out.append(inner if bi == 0 else f"<details><summary>{WNAME[w]} {b}: the regime ledger</summary>{inner}</details>")
    return "".join(out)


def section_robust(Ws, head):
    out = []
    for w, W in Ws.items():
        b0 = W.books[0]
        runs = [("headline", 0.0, None, "R1: 0 bps"), ("headline", 50.0, None, "R1: 50 bps"), ("r2_liq", PRIMARY, None, "R2: LIQUIDCASE cash leg"), ("r3", PRIMARY, None, "R3: later start")]
        for v in sorted({x for x in W.rob["variant"].unique() if x.startswith("r4_s")}, key=lambda s: int(s[4:])):
            sp = W.led[(W.led["book"] == b0) & (W.led["level"] == "spell") & (W.led["spell_no"] == int(v[4:]))].iloc[0]
            runs.append((v, PRIMARY, "headline", f"R4: without spell {v[4:]} ({sp['first_decision']}, {int(sp['weeks'])} wk)"))
        rows = []
        for var, cost, cv, lab in runs:
            cs = A.compare(W, var, cost, cv)
            flips = [c["id"] for c, h in zip(cs, head[w]) if c["pass"] != h["pass"]]
            cells = []
            for c in cs:
                cls, cid = ("pass" if c["pass"] else "fail"), c["id"]
                cells.append(f'<span class="{cls}">{V(f"nb|{w}|{var}|{cost}|{cid}", c["n_books"], "int")}</span>')
            rows.append([E(lab), *cells, E(", ".join(flips) or "–")])
        out.append(card(f"{WNAME[w]}: books (of 4) with the stated sign in each robustness run (green = pass, at least 3)", tbl(["run", *[c[0] for c in A.COMPS], "flips vs headline"], rows),
                        DT(w, b0, "full", *wdates(W, b0))))
        b3 = W.books[0]
        out.append(f'<p class="mini">{WNAME[w]} R3 window ({b3}): {DT(w, b3, "r3", *wdates(W, b3, "r3"))}.</p>')
    return "".join(out)


def section_example(Ws):
    out = []
    for w, W in Ws.items():
        ex = W.audit["v5"]["worked_examples"]
        b0 = W.books[0]
        items = []
        for key, title in (("80-par|entry_OUT-BUY_to_OUT-SELL", "Entry: gold turns SELL while the switch is OUT"), ("80-par|exit_OUT-SELL_to_OUT-BUY", "Exit: gold turns BUY while the switch is OUT"),
                           ("80-par|basket_change_inside_OUT-SELL", "A parent rebalance inside an OUT-SELL spell")):
            if key not in ex:
                continue
            e = ex[key]
            k = f"ex|{w}|{key}|"
            items.append(f"<li><b>{title}</b> — {E(e['what'])}. Decision {S(k + 'decision_date', e['decision_date'])}, trade {S(k + 'trade_date', e['trade_date'])} at OHLC4. "
                         f"V = {V(k + 'V', e['V'], 'x', 6)} (stocks {V(k + 'stock_before', e['stock_before'], 'x', 6)}, GOLDBEES {V(k + 'gold_before', e['gold_before'], 'x', 6)}, cash {V(k + 'cash_before', e['cash_before'], 'x', 6)}); "
                         f"traded {V(k + 'traded', e['traded'], 'x', 6)}; cost = traded × 20.8 ÷ 2 ÷ 10,000 = {V(k + 'cost', e['cost'], 'x', 8)}; after: stocks {V(k + 'stock_after', e['stock_after'], 'x', 6)}, "
                         f"GOLDBEES {V(k + 'gold_after', e['gold_after'], 'x', 6)}, cash {V(k + 'cash_after', e['cash_after'], 'x', 6)}; value after {V(k + 'V_after', e['V_after'], 'x', 6)} = V − cost.</li>")
        key = "80-par|IN_to_OUT-SELL_not_traded"
        if key in ex:
            e = ex[key]
            k = f"ex|{w}|{key}|"
            items.append(f"<li><b>IN → OUT-SELL, not traded</b> — the decision of {S(k + 'decision_date', e['decision_date'])} moves the book from IN to OUT-SELL. On the next session "
                         f"{S(k + 'next_session', e['next_session'])} 80-par trades {V(k + '80-par_trades_on_that_session', e['80-par_trades_on_that_session'], 'int')} times (it keeps its units), "
                         f"while 80-orig trades {V(k + '80-orig_trades_on_that_session', e['80-orig_trades_on_that_session'], 'int')} time into its 20/80 sleeve.</li>")
        out.append(card(f"{WNAME[w]}, {b0}, 20.8 bps: one entry, one exit, one rebalance, one untraded week", "<ul>" + "".join(items) + "</ul>", DT(w, b0, "full", *wdates(W, b0))))
    return "".join(out) + "".join(f'<div class="formula" id="f-{i}"><b>{i}</b>: {E(t)}</div>' for i, t in FORMULAS)


def section_gates(Ws):
    rows = []
    for w, W in Ws.items():
        g = W.audit["gates"]
        ra = W.reg["a_nav_regression"]
        v5 = W.audit["v5"]
        ver = W.verify or {}
        rows.append([WNAME[w], S(f"gate|{w}|all", g["all"]), S(f"gate|{w}|V2", g["V2"]), S(f"gate|{w}|V3", g["V3"]), S(f"gate|{w}|V4", g["V4"]), S(f"gate|{w}|V5", g["V5"]),
                     V(f"reg|{w}|rows_compared", ra["rows_compared"], "int") + " NAV rows, worst " + V(f"reg|{w}|worst_rel_diff", ra["worst_rel_diff"], "x", 1),
                     V(f"v5|{w}|par_trades_checked", v5["par_trades_checked"], "int"),
                     (V(f"ver|{w}|gate_compared", ver.get("gate_compared", 0), "int") + " comparisons, " + V(f"ver|{w}|gate_failures_and_missing", ver.get("gate_failures_and_missing", 0), "int") + " failures")
                     if ver else "not run"])
    return ("<p>Nothing on this page may be read unless every gate passed. V1 is an independent verifier written by a different agent that never opened the engine; V4(a) requires T16's ten rules "
            "to reproduce T16's stored results exactly; V4(b) requires that with the gold signal forced to SELL in every week the new rule equals holding the parent; V5 checks every trade, including "
            "that the new rule never trades when the book moves between IN and OUT-SELL.</p>"
            + tbl(["window", "all engine gates", "V2", "V3", "V4", "V5", "V4(a) T16 reproduced", "80-par trades checked (V5)", "V1 independent verifier"], rows))


def section_outcome(Ws, head, rob):
    lines = A.sec_outcome(head, rob)
    return "<div class='formula'>" + E("\n".join(lines)) + "</div>"


def build(evdir: Path, out: Path):
    Ws = A.load(evdir)
    lines, ok, res = A.build(Ws, need_v1=(evdir.name == "rev1"))
    if not ok:
        print("a gate failed: no page is written"); return 1
    head, rob = res["head"], res["rob"]
    data = {}
    body = [f"<h1>T16 revision 1: holding the parent in the OUT-SELL weeks (80/20 base)</h1>",
            f"<p class='mini'>Pre-registered 2026-11-30 (T16_rev1.md §1-§3, sha256 {S('prereg', Ws['w1'].audit['prereg_sha256'][:16])}…); evidence {E(evdir.name)}; T16's own page is unchanged.</p>",
            "<h2>1. The answer</h2>", section_answer(Ws, head),
            "<h2>2. The rules and the runs in words</h2>", rules_table(),
            "<h2>3. The sixteen pre-registered comparisons</h2>", section_comparisons(Ws, head),
            "<h2>4. Growth of 1, every book</h2>", section_curves(Ws, data),
            "<h2>5. The D-table: what each holding earned</h2>", section_dtable(Ws),
            "<h2>6. The regime ledger: where the difference comes from</h2>", section_ledger(Ws),
            "<h2>7. Robustness R1-R4</h2>", section_robust(Ws, head),
            "<h2>8. One backtest, worked by hand</h2>", section_example(Ws),
            "<h2>9. Outcome map, applied mechanically</h2>", section_outcome(Ws, head, rob),
            "<h2>10. Gates</h2>", section_gates(Ws),
            "<h2>11. Caveats</h2>",
            "<div class='caveat'>Both windows were seen, and so was T16's spell-by-spell ledger, which printed the parent's return in every OUT-SELL spell before this rule was proposed: "
            "every finding is PROVISIONAL at most, with no hold-out and no chance claim. The four books are one market seen four times. The 2014-2018 parent is rebuilt from baskets and Eikon prices "
            "with no published NAV to check it; nine manual Eikon exports supply delisted stocks there, and the new rule holds the parent in 147 of 228 W1 weeks. Price returns only (no dividends). "
            "Choosing the best rule from these tables is a selection on seen data.</div>",
            "<p class='mini'>Methods: evidence/rev1/METHODS.md. Regenerate: bash tests/T16/run_rev1.sh.</p>"]
    page = ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>T16 rev1 parent hold</title>"
            f"<style>{CSS}</style></head><body><main>{''.join(body)}</main>"
            f"<script type='application/json' id='lines-data'>{json.dumps(data)}</script><script>{JS}</script></body></html>")
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(page, encoding="utf-8")
    print(f"wrote {out / 'report.html'} ({len(page) / 1e6:.2f} MB)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="rev1")
    ap.add_argument("--evidence", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    evdir = Path(a.evidence) if a.evidence else HERE.parent / "evidence" / a.run
    return build(evdir, Path(a.out) if a.out else evdir)


if __name__ == "__main__":
    sys.exit(main())
