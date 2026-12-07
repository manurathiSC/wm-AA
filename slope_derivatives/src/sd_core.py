# -*- coding: utf-8 -*-
"""SD core: weekly panels, cell statistics, spell-order permutation null, circular shift null, Holm."""
from __future__ import annotations

import numpy as np

import sd_calc as C
import sd_data as D

K = 4                    # outcome columns: 0 ret8, 1 ret13, 2 worst8, 3 worst13
OUT_NAMES = ["ret8", "ret13", "wf8", "wf13"]
THIN = 10                # a cell with fewer spells is printed, never tested
EPS = 1e-12


class Panel:
    """Everything one series needs, at weekly resolution, for one smoothing window w."""

    def __init__(self, s: D.Series, w: int = 13, fw=None):
        self.s, self.w = s, w
        n = s.nw
        _, D1, D2, D3 = C.derivs(s.wclose, w)
        self.D1, self.D2, self.D3 = D1, D2, D3
        self.label = C.state8(D1, D2, D3)
        self.t0 = D.BURN
        self.fw = fw if fw is not None else {h: s.forward(h) for h in (4, 8, 13)}
        # outcomes (scored weeks only)
        sl = slice(self.t0, n)
        Y = np.column_stack([self.fw[8][0], self.fw[13][0], self.fw[8][1], self.fw[13][1]])[sl]
        self.Y = Y
        self.M = np.isfinite(Y).astype(float)
        self.Yz = np.where(np.isfinite(Y), Y, 0.0)
        self.dates = s.wdates[sl]
        self.N = n - self.t0
        # trailing 13-week volatility terciles (expanding rank, at least 52 observations)
        tv = np.full(n, np.nan)
        for t in range(13, n):
            tv[t] = np.std(s.wret[t - 12:t + 1], ddof=1)
        self.tv = tv
        terc = np.full(self.N, 3, dtype=int)
        for i in range(self.N):
            t = self.t0 + i
            h = tv[self.t0:t + 1]
            h = h[np.isfinite(h)]
            if len(h) >= 52:
                pct = ((h < tv[t]).sum() + 0.5 * (h == tv[t]).sum()) / len(h)
                terc[i] = min(int(pct * 3), 2)
        self.terc = terc
        # quintile bands of D1, D2, D3
        self.q = [C.expanding_band(d, self.t0, 104)[sl] for d in (D1, D2, D3)]
        self.is_w1 = self.dates <= np.datetime64(D.W1_END)

    def paths(self):
        """name -> (label path over its own valid span, start offset within the scored window, ncell)."""
        out = {"P8": (self.label[self.t0:], 0, 8), "P4": (self.label[self.t0:] >> 1, 0, 4)}
        for k, nm in enumerate(("QD1", "QD2", "QD3")):
            q = self.q[k]
            st = int(np.argmax(q >= 0))
            out[nm] = (q[st:], st, 5)
        return out


def spells(path):
    ch = np.flatnonzero(np.r_[True, path[1:] != path[:-1]])
    return path[ch], np.diff(np.r_[ch, len(path)])


def cellsums(l, ncell, terc, Yz, M):
    idx = l * 4 + terc
    size = ncell * 4
    cnt = np.empty((size, K))
    sm = np.empty((size, K))
    for k in range(K):
        cnt[:, k] = np.bincount(idx, weights=M[:, k], minlength=size)
        sm[:, k] = np.bincount(idx, weights=Yz[:, k], minlength=size)
    return cnt.reshape(ncell, 4, K), sm.reshape(ncell, 4, K)


def _means(c, s):
    return np.where(c > 0, s / np.where(c > 0, c, 1.0), np.nan)


def sbetween(c, s, keep):
    kc = keep[:, None]
    ck, sk = c * kc, s * kc
    N = ck.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = sk.sum(0) / N
        mc = np.where(c > 0, s / np.where(c > 0, c, 1.0), 0.0)
        return (ck / N * (mc - m) ** 2).sum(0)


def sb_strat(cnt, sm, keep):
    num = np.zeros(K)
    den = np.zeros(K)
    for t in range(3):
        c, s = cnt[:, t, :], sm[:, t, :]
        nt = (c * keep[:, None]).sum(0)
        v = sbetween(c, s, keep)
        ok = np.isfinite(v) & (nt > 0)
        num += np.where(ok, nt * np.where(ok, v, 0), 0)
        den += np.where(ok, nt, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, np.nan)


def spread(c, s, keep):
    m = _means(c, s)
    ok = (c > 0) & keep[:, None]
    hi = np.where(ok, m, -np.inf).max(0)
    lo = np.where(ok, m, np.inf).min(0)
    return np.where(ok.sum(0) >= 2, hi - lo, np.nan)


def mono(c, s, keep):
    m = _means(c, s)
    ok = (c > 0) & keep[:, None]
    out = np.full(K, np.nan)
    for k in range(K):
        j = np.flatnonzero(ok[:, k])
        if len(j) >= 3:
            v = m[j, k]
            r = np.argsort(np.argsort(v)).astype(float)
            x = np.arange(len(j), dtype=float)
            if r.std() > 0:
                out[k] = abs(np.corrcoef(x, r)[0, 1])
    return out


def sgn_mono(c, s, keep):
    """signed version (direction), used for reporting only"""
    m = _means(c, s)
    ok = (c > 0) & keep[:, None]
    out = np.full(K, np.nan)
    for k in range(K):
        j = np.flatnonzero(ok[:, k])
        if len(j) >= 3:
            v = m[j, k]
            r = np.argsort(np.argsort(v)).astype(float)
            x = np.arange(len(j), dtype=float)
            if r.std() > 0:
                out[k] = np.corrcoef(x, r)[0, 1]
    return out


def contrast(cnt, sm, A, B):
    """raw and volatility-stratified mean(A) - mean(B); returns (raw (K,), strat (K,))."""
    cA, sA = cnt[A].sum(0), sm[A].sum(0)           # (4, K)
    cB, sB = cnt[B].sum(0), sm[B].sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        raw = sA.sum(0) / cA.sum(0) - sB.sum(0) / cB.sum(0)
        mA = sA[:3] / cA[:3]
        mB = sB[:3] / cB[:3]
        valid = (cA[:3] > 0) & (cB[:3] > 0)
        wgt = np.where(valid, cA[:3], 0.0)
        d = np.where(valid, mA - mB, 0.0)
        st = np.where(wgt.sum(0) > 0, (wgt * d).sum(0) / wgt.sum(0), np.nan)
    return raw, st


STAT_NAMES_P8 = (["SBraw_" + n for n in OUT_NAMES] + ["SBstr_" + n for n in OUT_NAMES] + ["SPR_" + n for n in OUT_NAMES]
                 + ["H1raw_wf8", "H1raw_wf13", "H1str_wf8", "H1str_wf13", "H2raw_ret8", "H2raw_ret13", "H2str_ret8", "H2str_ret13",
                    "H3raw_wf8", "H3raw_wf13", "H3str_wf8", "H3str_wf13"])
STAT_NAMES_Q = (["SBraw_" + n for n in OUT_NAMES] + ["SBstr_" + n for n in OUT_NAMES] + ["SPR_" + n for n in OUT_NAMES]
                + ["MONO_" + n for n in OUT_NAMES])


def stats_vec(cnt, sm, keep, kind):
    c, s = cnt.sum(1), sm.sum(1)
    base = [sbetween(c, s, keep), sb_strat(cnt, sm, keep), spread(c, s, keep)]
    if kind == "P8":
        h1 = contrast(cnt, sm, [0, 1], [2, 3, 4, 5, 6, 7])
        h2 = contrast(cnt, sm, [6, 7], [0, 1, 2, 3, 4, 5])
        h3 = contrast(cnt, sm, [4], [5])
        base += [h1[0][2:4], h1[1][2:4], h2[0][0:2], h2[1][0:2], h3[0][2:4], h3[1][2:4]]
    elif kind == "Q":
        base += [mono(c, s, keep)]
    return np.concatenate(base)


# direction of "better" for the p-value of each statistic: +1 larger is the hypothesis, -1 smaller
def direction(name):
    if name.startswith(("H1", "H3")):
        return -1
    return 1


def pval(real, null, sign):
    """one-sided p = (1 + #{null at least as extreme}) / (D + 1); ties count against the result."""
    null = null[np.isfinite(null)]
    if not np.isfinite(real) or len(null) == 0:
        return np.nan
    if sign > 0:
        return (1 + np.sum(null >= real - EPS)) / (len(null) + 1)
    return (1 + np.sum(null <= real + EPS)) / (len(null) + 1)


def real_cells(p: Panel, pname, sl=None):
    path, st, nc = p.paths()[pname]
    terc, Yz, M = p.terc[st:], p.Yz[st:], p.M[st:]
    if sl is not None:                                   # sl: boolean mask over the scored window (full length)
        m = sl[st:]
        path, terc, Yz, M = path[m], terc[m], Yz[m], M[m]
    return cellsums(path, nc, terc, Yz, M)


def keep_mask(path, nc):
    lab, ln = spells(path)
    cnt = np.bincount(lab, minlength=nc)
    return cnt >= THIN, cnt


def run_nulls(p: Panel, pname, Dn, seed, with_shift=True):
    """Real statistics and nulls for one partition of one series."""
    path, st, nc = p.paths()[pname]
    terc, Yz, M = p.terc[st:], p.Yz[st:], p.M[st:]
    kind = "P8" if pname == "P8" else ("Q" if pname.startswith("QD") else "P4")
    keep, spell_counts = keep_mask(path, nc)
    cnt, sm = cellsums(path, nc, terc, Yz, M)
    real = stats_vec(cnt, sm, keep, kind)
    labs, lens = spells(path)
    rng = np.random.default_rng(seed)
    nulls = np.empty((Dn, len(real)))
    for d in range(Dn):
        perm = rng.permutation(len(labs))
        l = np.repeat(labs[perm], lens[perm])
        c2, s2 = cellsums(l, nc, terc, Yz, M)
        nulls[d] = stats_vec(c2, s2, keep, kind)
    shifts = None
    if with_shift:
        N = len(path)
        ks = np.arange(52, N - 51)
        shifts = np.empty((len(ks), len(real)))
        for i, k in enumerate(ks):
            c2, s2 = cellsums(np.roll(path, int(k)), nc, terc, Yz, M)
            shifts[i] = stats_vec(c2, s2, keep, kind)
    return dict(real=real, nulls=nulls, shifts=shifts, kind=kind, keep=keep, spells=spell_counts,
                names=STAT_NAMES_P8 if kind == "P8" else STAT_NAMES_Q if kind == "Q" else STAT_NAMES_Q[:12],
                n_spells_total=len(labs), n=len(path))


def holm(pvals, alpha=0.05):
    """Holm-Bonferroni adjusted p-values (monotone), nan kept."""
    p = np.asarray(pvals, dtype=float)
    ok = np.flatnonzero(np.isfinite(p))
    m = len(ok)
    adj = np.full(len(p), np.nan)
    order = ok[np.argsort(p[ok])]
    run = 0.0
    for i, j in enumerate(order):
        run = max(run, (m - i) * p[j])
        adj[j] = min(1.0, run)
    return adj
