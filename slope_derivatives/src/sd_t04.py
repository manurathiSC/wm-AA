# -*- coding: utf-8 -*-
"""SD-T04 engine: weekly timing rules on one series, nulls N4.9 / N4.10 / circular shift.

Convention (PLAN section 7): the state at the close of the last session of week t sets the exposure for period t, which runs from the
OHLC4 of the next session after week t to the OHLC4 of the next session after week t+1. Cost: COST_SIDE x |change of exposure| per
period (10.4 bps a side = 20.8 bps for a full in-and-out). Cash earns the LBES return over the same sessions. The first period's
exposure is free (identical for the rule and every draw).
"""
from __future__ import annotations

import numpy as np

import sd_data as D

COST_SIDE = {"0bps": 0.0, "20.8bps": 0.00104, "50bps": 0.0025}


class Inputs:
    """Per-period asset and cash returns for one series."""

    def __init__(self, s: D.Series, t0: int):
        ep, ec = s.entry_prices(), s.entry_cash()
        r = ep[1:] / ep[:-1] - 1.0            # period t = entry t -> entry t+1
        c = ec[1:] / ec[:-1] - 1.0
        T = int(np.flatnonzero(np.isfinite(r))[-1]) + 1     # periods t0 .. T-1
        self.t0, self.T = t0, T
        self.r, self.c = r[t0:T], c[t0:T]
        self.dates = s.wdates[t0:T]                        # decision week of each period
        self.n = T - t0
        self.is_w1 = self.dates <= np.datetime64(D.W1_END)


def net_returns(E, inp: Inputs, cost):
    """E: (..., P) exposures -> net weekly returns, same shape."""
    E = np.atleast_2d(E)
    dE = np.abs(np.diff(E, axis=1, prepend=E[:, :1]))
    return E * inp.r + (1.0 - E) * inp.c - cost * dE


def total_return(net, mask=None):
    n = net if mask is None else net[:, mask]
    return np.exp(np.log1p(n).sum(1)) - 1.0


def max_dd(net):
    eq = np.exp(np.cumsum(np.log1p(net), axis=1))
    return (eq / np.maximum.accumulate(np.maximum(eq, 1.0), axis=1) - 1.0).min(1)


def stats_path(E, inp, cost, mask=None):
    net = net_returns(E, inp, cost)
    if mask is not None:
        net = net[:, mask]
    nw = net.shape[1]
    tr = np.exp(np.log1p(net).sum(1)) - 1.0
    yrs = nw / 52.0
    cagr = (1 + tr) ** (1 / yrs) - 1
    return tr, cagr, max_dd(net)


# ---------------------------------------------------------------------------------------------------------------- rules
def rule_paths(p):
    """exposure per period (decided at week t0..T-1) from a Panel."""
    d1, d2 = p.D1, p.D2
    A = (d1 >= 0).astype(float)
    B = ((d1 >= 0) & (d2 >= 0)).astype(float)
    Cc = np.where((d1 >= 0) & (d2 >= 0), 1.0, np.where(d1 >= 0, 0.5, 0.0))
    return {"A": A, "B": B, "C": Cc}


def spells_levels(E):
    ch = np.flatnonzero(np.r_[True, E[1:] != E[:-1]])
    return E[ch], np.diff(np.r_[ch, len(E)])


def round_trips(E):
    """entries into exposure > 0 (a path that starts invested counts its first spell)."""
    lv, ln = spells_levels(E)
    on = lv > 0
    return int(on[0]) + int(((~on[:-1]) & on[1:]).sum())


def draw_N49(E, rng, nd):
    """shuffle the lengths of the spells within each exposure level, keep the sequence of levels."""
    lv, ln = spells_levels(E)
    out = np.empty((nd, len(E)))
    levels = np.unique(lv)
    slots = {L: np.flatnonzero(lv == L) for L in levels}
    for d in range(nd):
        ln2 = ln.copy()
        for L, sl in slots.items():
            ln2[sl] = ln[sl][rng.permutation(len(sl))]
        out[d] = np.repeat(lv, ln2)
    return out


def _count_table(m, S, lo, hi):
    """c[k][t] = ways to write t as k integers in [lo, hi] (float, scaled by nothing; fine for the sizes here)."""
    c = np.zeros((m + 1, S + 1))
    c[0, 0] = 1.0
    for k in range(1, m + 1):
        cs = np.cumsum(c[k - 1])
        for t in range(S + 1):
            a = t - lo
            b = t - hi - 1
            v = 0.0
            if a >= 0:
                v += cs[a]
            if b >= 0:
                v -= cs[b]
            c[k, t] = v if v > 0 else 0.0
    return c


class Sampler410:
    def __init__(self, k, S, lo, hi):
        self.k, self.S, self.lo, self.hi = k, S, lo, hi
        self.c = _count_table(k, S, lo, hi)

    def draw(self, rng):
        parts, t = [], self.S
        for m in range(self.k, 0, -1):
            xs = np.arange(self.lo, self.hi + 1)
            xs = xs[(t - xs) >= 0]
            w = self.c[m - 1][t - xs]
            cw = np.cumsum(w)
            u = rng.random() * cw[-1]
            x = int(xs[min(np.searchsorted(cw, u, side="right"), len(xs) - 1)])
            parts.append(x)
            t -= x
        return parts


def draw_N410(E, rng, nd):
    """binary rules only. in-spell and out-spell lengths free in [lo, longest of that state]."""
    lv, ln = spells_levels(E)
    first_in = lv[0] > 0
    on = lv > 0
    k_in, k_out = int(on.sum()), int((~on).sum())
    S_in, S_out = int(ln[on].sum()), int(ln[~on].sum())
    lo_in, lo_out = min(2, int(ln[on].min())), (min(2, int(ln[~on].min())) if k_out else 1)
    hi_in, hi_out = int(ln[on].max()), (int(ln[~on].max()) if k_out else 1)
    s_in = Sampler410(k_in, S_in, lo_in, hi_in)
    s_out = Sampler410(k_out, S_out, lo_out, hi_out) if k_out else None
    out = np.empty((nd, len(E)))
    for d in range(nd):
        pin = s_in.draw(rng)
        pout = s_out.draw(rng) if s_out else []
        seq, i, j, cur = [], 0, 0, first_in
        while i < len(pin) or j < len(pout):
            if cur and i < len(pin):
                seq.append((1.0, pin[i])); i += 1
            elif (not cur) and j < len(pout):
                seq.append((0.0, pout[j])); j += 1
            cur = not cur
        out[d] = np.concatenate([np.full(l, v) for v, l in seq])
    bounds = {"k_in": k_in, "k_out": k_out, "S_in": S_in, "S_out": S_out, "lo_in": lo_in, "hi_in": hi_in, "lo_out": lo_out, "hi_out": hi_out}
    return out, bounds


def draw_shift(E, kmin):
    P = len(E)
    ks = np.arange(kmin, P - kmin + 1)
    return np.stack([np.roll(E, int(k)) for k in ks]), ks
