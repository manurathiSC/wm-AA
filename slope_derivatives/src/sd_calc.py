# -*- coding: utf-8 -*-
"""SD pipeline, implementation 1: the note's section 12 code, kept as written (pure Python lists).

The independent check (sd_verify.py) re-implements the same maths without importing this file.
"""
from __future__ import annotations

import math

import numpy as np


def ema(a, w):
    k = 2 / (w + 1)
    out, s = [], a[0]
    for i, v in enumerate(a):
        s = a[0] if i == 0 else s + k * (v - s)
        out.append(s)
    return out


def diff(a):
    d = [0] + [a[i] - a[i - 1] for i in range(1, len(a))]
    d[0] = d[1]
    return d


def regime(d1, d2):
    if d1 >= 0:
        return "Rising, speeding up" if d2 >= 0 else "Rising, slowing"
    return "Falling, speeding up" if d2 < 0 else "Falling, slowing"


def derivs(prices, w):
    """prices (oldest first) -> S, D1, D2, D3 as numpy arrays (D in log units per period)."""
    x = [math.log(p) for p in prices]
    S = ema(x, w)
    D1 = ema(diff(S), w)
    D2 = ema(diff(D1), w)
    D3 = ema(diff(D2), w)
    return np.array(S), np.array(D1), np.array(D2), np.array(D3)


def state8(D1, D2, D3):
    """label 0..7 = 4*(D1>=0) + 2*(D2>=0) + (D3>=0). P4 = label >> 1."""
    return 4 * (D1 >= 0).astype(int) + 2 * (D2 >= 0).astype(int) + (D3 >= 0).astype(int)


STATE_NAMES = {
    7: "D1+ D2+ D3+", 6: "D1+ D2+ D3-", 5: "D1+ D2- D3+", 4: "D1+ D2- D3-",
    3: "D1- D2+ D3+", 2: "D1- D2+ D3-", 1: "D1- D2- D3+", 0: "D1- D2- D3-",
}
P4_NAMES = {3: "Rising, speeding up", 2: "Rising, slowing", 1: "Falling, slowing", 0: "Falling, speeding up"}


def expanding_band(d, start, min_hist, nb=5):
    """Point-in-time band 0..nb-1 of d[t] among d[start..t]; -1 where fewer than min_hist observations."""
    n = len(d)
    out = -np.ones(n, dtype=int)
    for t in range(start + min_hist - 1, n):
        h = d[start:t + 1]
        pct = ((h < d[t]).sum() + 0.5 * (h == d[t]).sum()) / len(h)
        out[t] = min(int(pct * nb), nb - 1)
    return out
