"""Index-split weeks on the page's own data (T16 rev1, 2014-09 -> 2026-11, parents, 20.8 bps).

Each decision governs the span from its trade_date close to the next decision's trade_date close.
k = number of the three indices on BUY. Parent = hold_parent NAV; gold = GOLDBEES level.
"""
import csv, math, sys
from collections import defaultdict

T16 = sys.argv[1]  # .../AA/tests/T16/evidence
BOOKS = ['SCMO_0003', 'SCMO_0007', 'SCMO_0010', 'SCMO_0029']

spans = defaultdict(list)  # book -> list of dicts (k, gold, regime, a, b, par, gld)
for w in ('w1', 'w2'):
    nav = defaultdict(dict)
    for r in csv.DictReader(open(f'{T16}/rev1/{w}/daily_nav.csv')):
        if r['run'] == 'hold_parent' and r['cost_bps'] == '20.8':
            nav[r['book']][r['date']] = float(r['nav'])
    gold = defaultdict(dict)
    for r in csv.DictReader(open(f'{T16}/headline/{w}/regime_basis_levels.csv')):
        gold[r['book']][r['date']] = float(r['GOLDBEES'])
    dec = defaultdict(list)
    for r in csv.DictReader(open(f'{T16}/rev1/{w}/decisions.csv')):
        dec[r['book']].append(r)
    for b in BOOKS:
        D = dec[b]
        last = max(nav[b])
        for j, r in enumerate(D):
            a = r['trade_date']
            z = D[j + 1]['trade_date'] if j + 1 < len(D) else last
            if a >= z or a not in nav[b] or z not in nav[b]:
                continue
            spans[b].append(dict(k=int(r['k']), g=r['sign_MAUc1'], reg=r['regime'], d=r['decision_date'], a=a, z=z,
                                 par=math.log(nav[b][z] / nav[b][a]), gld=math.log(gold[b][z] / gold[b][a]), w=w))

def pct(x):
    return f'{(math.exp(x) - 1) * 100:+.0f}%'

def avg_pct(vals):  # simple average of the four books' compounded returns
    return f'{sum(math.exp(v) - 1 for v in vals) / len(vals) * 100:+.0f}%'

print('== weeks by index agreement x gold signal (parent vs gold, compounded; avg of four books) ==')
groups = [('all 3 BUY (IN)', lambda s: s['k'] == 3, None),
          ('split 1-2 BUY, gold SELL', lambda s: s['k'] in (1, 2), 'SELL'),
          ('split 1-2 BUY, gold BUY', lambda s: s['k'] in (1, 2), 'BUY'),
          ('all 3 SELL, gold SELL', lambda s: s['k'] == 0, 'SELL'),
          ('all 3 SELL, gold BUY', lambda s: s['k'] == 0, 'BUY')]
for name, f, g in groups:
    sel = {b: [s for s in spans[b] if f(s) and (g is None or s['g'] == g)] for b in BOOKS}
    n = len(sel[BOOKS[0]])
    P = [sum(s['par'] for s in sel[b]) for b in BOOKS]
    G = [sum(s['gld'] for s in sel[b]) for b in BOOKS]
    per = ' '.join(f'{b[-4:]}:{pct(p)}' for b, p in zip(BOOKS, P))
    print(f'{name:28} weeks {n:4}  parent {avg_pct(P):>6}  gold {avg_pct(G):>6}   parent by book {per}')

print('\n== split runs (consecutive weeks with 1 or 2 indices BUY) and how they end ==')
b0 = BOOKS[0]
S = spans[b0]
runs = []
i = 0
while i < len(S):
    if S[i]['k'] in (1, 2):
        j = i
        while j + 1 < len(S) and S[j + 1]['k'] in (1, 2) and S[j + 1]['w'] == S[i]['w']:
            j += 1
        nxt = S[j + 1]['k'] if j + 1 < len(S) and S[j + 1]['w'] == S[i]['w'] else None
        runs.append((i, j, nxt))
        i = j + 1
    else:
        i += 1
end = defaultdict(list)
for i, j, nxt in runs:
    lab = {3: 'ends all 3 BUY', 0: 'ends all 3 SELL', None: 'window end'}[nxt]
    end[lab].append((i, j))
for lab, rr in end.items():
    wk = sum(j - i + 1 for i, j in rr)
    P, G = [], []
    for b in BOOKS:
        # same decision dates in every book except SCMO_0007's first W2 week; match by decision date
        idx = {s['d']: s for s in spans[b]}
        P.append(sum(idx[S[t]['d']]['par'] for i, j in rr for t in range(i, j + 1) if S[t]['d'] in idx))
        G.append(sum(idx[S[t]['d']]['gld'] for i, j in rr for t in range(i, j + 1) if S[t]['d'] in idx))
    gs = defaultdict(int)
    for i, j in rr:
        for t in range(i, j + 1):
            gs[S[t]['g']] += 1
    print(f'{lab:16} runs {len(rr):3} weeks {wk:4} (gold SELL {gs["SELL"]}, BUY {gs["BUY"]})  parent {avg_pct(P):>6}  gold {avg_pct(G):>6}')
print('total split runs', len(runs), 'weeks', sum(j - i + 1 for i, j, _ in runs))
