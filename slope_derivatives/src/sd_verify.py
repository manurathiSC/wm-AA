# -*- coding: utf-8 -*-
"""SD independent check (implementation 2). Written from the note's formulas only; it imports nothing from sd_calc.py.

Method differs on purpose: scipy.signal.lfilter with explicit initial state instead of a Python loop,
and bands by searchsorted on a sorted history instead of counting comparisons.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import lfilter


def _ema(a, w):
    a = np.asarray(a, dtype=float)
    k = 2.0 / (w + 1.0)
    y, _ = lfilter([k], [1.0, -(1.0 - k)], a, zi=[(1.0 - k) * a[0]])
    return y


def _d(a):
    a = np.asarray(a, dtype=float)
    d = np.empty_like(a)
    d[1:] = a[1:] - a[:-1]
    d[0] = d[1]
    return d


def derivs2(prices, w):
    x = np.log(np.asarray(prices, dtype=float))
    S = _ema(x, w)
    D1 = _ema(_d(S), w)
    D2 = _ema(_d(D1), w)
    D3 = _ema(_d(D2), w)
    return S, D1, D2, D3


def label2(D1, D2, D3):
    return (np.where(D1 >= 0, 4, 0) + np.where(D2 >= 0, 2, 0) + np.where(D3 >= 0, 1, 0)).astype(int)


def band2(d, start, min_hist, nb=5):
    n = len(d)
    out = np.full(n, -1, dtype=int)
    hist = []
    import bisect
    for t in range(start, n):
        bisect.insort(hist, d[t])
        if len(hist) >= min_hist:
            lo = bisect.bisect_left(hist, d[t])
            hi = bisect.bisect_right(hist, d[t])
            pct = (lo + 0.5 * (hi - lo)) / len(hist)
            out[t] = min(int(pct * nb), nb - 1)
    return out
