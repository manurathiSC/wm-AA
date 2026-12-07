# -*- coding: utf-8 -*-
"""SD-T04 independent check (V5/V6): a plain-Python loop engine written from the PLAN definitions, sharing no code with sd_t04.py.

(a) loop engine == vectorised engine for every rule on every series and 50 random exposure paths each;
(b) N4.10 exact sampler: counts equal inclusion-exclusion; sampler frequencies match full enumeration on a small case;
(c) planted corruptions of the engine are caught.
"""
import itertools
import json
import math
import sys
sys.modules["numexpr"] = None
import numpy as np

import sd_core as K
import sd_data as D
import sd_t04 as T


def loop_total(E, ep, ec, cost, t0, Tn):
    """ep, ec: entry prices / cash levels per week (index = week). Periods t0..Tn-1."""
    eq, prev = 1.0, None
    path = []
    for t in range(t0, Tn):
        r = ep[t + 1] / ep[t] - 1.0
        c = ec[t + 1] / ec[t] - 1.0
        w = E[t - t0]
        ch = 0.0 if prev is None else abs(w - prev)
        eq *= 1.0 + w * r + (1.0 - w) * c - cost * ch
        path.append(eq)
        prev = w
    return eq - 1.0, path


def incl_excl(m, t, lo, hi):
    """number of m-tuples in [lo, hi] summing to t, by inclusion-exclusion on the upper bound."""
    n = hi - lo + 1
    tt = t - m * lo
    tot = 0
    for j in range(m + 1):
        r = tt - j * n
        if r < 0:
            break
        tot += (-1) ** j * math.comb(m, j) * math.comb(r + m - 1, m - 1)
    return tot


out = {}
idx, _ = D.load_indices()
st = D.stock_lists()
stk = D.load_stocks(st["stock"].tolist())
rng = np.random.default_rng(777)
worst, comps = 0.0, 0
for name, s in {**idx, **stk}.items():
    p = K.Panel(s, 13, fw={h: (np.full(s.nw, np.nan),) * 4 for h in (4, 8, 13)})
    inp = T.Inputs(s, p.t0)
    ep, ec = s.entry_prices(), s.entry_cash()
    rules = T.rule_paths(p)
    paths = [rules[k][p.t0:p.t0 + inp.n] for k in "ABC"]
    paths += [np.repeat(rng.choice([0.0, 1.0, 0.5], size=40), rng.multinomial(inp.n - 40, np.ones(40) / 40) + 1)[:inp.n] for _ in range(50)]
    for E in paths:
        if len(E) != inp.n:
            continue
        for cname, cost in T.COST_SIDE.items():
            a = T.total_return(T.net_returns(E, inp, cost))[0]
            b, _ = loop_total(E, ep, ec, cost, p.t0, inp.T)
            worst = max(worst, abs(a - b))
            comps += 1
out["engine_vs_loop"] = {"comparisons": comps, "max_abs_diff": worst, "pass": worst < 1e-12}

# sampler
bad = 0
checks = 0
for (m, t, lo, hi) in [(3, 12, 2, 6), (4, 15, 1, 7), (5, 20, 2, 9), (2, 9, 1, 8), (6, 30, 2, 8)]:
    c = T._count_table(m, t, lo, hi)
    checks += 1
    if abs(c[m, t] - incl_excl(m, t, lo, hi)) > 1e-6 * max(1, c[m, t]):
        bad += 1
m, t, lo, hi = 3, 12, 2, 6
tuples = [x for x in itertools.product(range(lo, hi + 1), repeat=m) if sum(x) == t]
smp = T.Sampler410(m, t, lo, hi)
r2 = np.random.default_rng(5)
cnt = {x: 0 for x in tuples}
N = 40000
for _ in range(N):
    cnt[tuple(smp.draw(r2))] += 1
exp = N / len(tuples)
chi2 = sum((v - exp) ** 2 / exp for v in cnt.values())
dof = len(tuples) - 1
out["sampler"] = {"count_checks": checks, "count_bad": bad, "enumerated_tuples": len(tuples), "chi2": chi2, "dof": dof,
                  "pass": bool(bad == 0 and chi2 < dof + 4 * math.sqrt(2 * dof))}

# planted corruptions of the engine
s = idx["N100"]
p = K.Panel(s, 13, fw={h: (np.full(s.nw, np.nan),) * 4 for h in (4, 8, 13)})
inp = T.Inputs(s, p.t0)
ep, ec = s.entry_prices(), s.entry_cash()
E = T.rule_paths(p)["A"][p.t0:p.t0 + inp.n]
truth, _ = loop_total(E, ep, ec, T.COST_SIDE["20.8bps"], p.t0, inp.T)
caught, planted = 0, 0
corr = []
for lag in (1, 2, 3):
    corr.append(T.total_return(T.net_returns(np.roll(E, lag), inp, T.COST_SIDE["20.8bps"]))[0])   # exposure applied late
corr.append(T.total_return(T.net_returns(E, inp, 0.0))[0])                                       # cost dropped
corr.append(T.total_return(T.net_returns(E, inp, 2 * T.COST_SIDE["20.8bps"]))[0])                # cost doubled
corr.append(T.total_return(T.net_returns(1 - E, inp, T.COST_SIDE["20.8bps"]))[0])                # signal inverted
corr.append(T.total_return(T.net_returns(E, inp, T.COST_SIDE["20.8bps"]) * 0 + (E * inp.r)[None, :])[0])  # no cash leg
for k in (1, 2, 3, 5, 8):
    inp2 = T.Inputs(s, p.t0)
    inp2.r = np.roll(inp2.r, k)
    corr.append(T.total_return(T.net_returns(E, inp2, T.COST_SIDE["20.8bps"]))[0])               # returns shifted
for k in range(10):
    E2 = E.copy()
    j = 50 + 40 * k
    E2[j] = 1 - E2[j]                                                                            # one flipped decision
    corr.append(T.total_return(T.net_returns(E2, inp, T.COST_SIDE["20.8bps"]))[0])
for c in corr:
    planted += 1
    caught += int(abs(c - truth) > 1e-9)
out["planted_corruptions"] = {"planted": planted, "caught": caught, "pass": bool(planted >= 20 and caught == planted)}
out["all_pass"] = bool(out["engine_vs_loop"]["pass"] and out["sampler"]["pass"] and out["planted_corruptions"]["pass"])
(D.ROOT / "tests" / "SD-T04" / "evidence" / "gates_t04.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
print(json.dumps(out, indent=1, default=float))
sys.exit(0 if out["all_pass"] else 1)
