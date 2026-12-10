"""OUT-SELL weeks split by index agreement: split (1-2 of 3 indices BUY) vs all three SELL.

Same data as the page: T16 rev1 decisions and daily NAVs (w1 + w2, 20.8 bps), T16 headline GOLDBEES / cash levels.
Each decision governs the span from its trade_date close to the next decision's trade_date close.
Rule 1 = 80-orig NAV, Rule 2 = 80-par NAV, parent = hold_parent NAV (all include their own trading costs).
Returns compound over the weeks of each kind; "avg" = simple average of the four books' compounded figures.
Usage: python -I outsell_split.py <AA/tests/T16/evidence>
"""
import csv, math, sys
from collections import defaultdict

T16 = sys.argv[1]
BOOKS = ['SCMO_0003', 'SCMO_0007', 'SCMO_0010', 'SCMO_0029']
AA = {'SCMO_0003': '0042', 'SCMO_0007': '0043', 'SCMO_0010': '0044', 'SCMO_0029': '0045'}
RUNS = {'hold_parent': 'parent', '80-orig': 'rule1', '80-par': 'rule2'}

spans = defaultdict(list)
for w in ('w1', 'w2'):
    nav = defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader(open(f'{T16}/rev1/{w}/daily_nav.csv')):
        if r['run'] in RUNS and r['cost_bps'] == '20.8':
            nav[r['book']][RUNS[r['run']]][r['date']] = float(r['nav'])
    lv = defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader(open(f'{T16}/headline/{w}/regime_basis_levels.csv')):
        lv[r['book']]['gold'][r['date']] = float(r['GOLDBEES'])
        lv[r['book']]['cash'][r['date']] = float(r['cash'])
    dec = defaultdict(list)
    for r in csv.DictReader(open(f'{T16}/rev1/{w}/decisions.csv')):
        dec[r['book']].append(r)
    for b in BOOKS:
        D = dec[b]
        P = nav[b]['parent']
        last = max(P)
        for j, r in enumerate(D):
            a = r['trade_date']
            z = D[j + 1]['trade_date'] if j + 1 < len(D) else last
            if a >= z or a not in P or z not in P:
                continue
            s = dict(k=int(r['k']), B=r['B'], reg=r['regime'], d=r['decision_date'])
            for name, ser in list(nav[b].items()) + list(lv[b].items()):
                s[name] = math.log(ser[z] / ser[a])
            spans[b].append(s)

COLS = ['parent', 'gold', 'cash', 'rule1', 'rule2']
def comp(ss, c):
    return math.exp(sum(s[c] for s in ss)) - 1
def f(x):
    return f'{x * 100:+.0f}%'

kinds = [('OUT-SELL, split (1-2 BUY)', lambda s: s['reg'] == 'OUT-SELL' and s['k'] in (1, 2)),
         ('OUT-SELL, all 3 SELL', lambda s: s['reg'] == 'OUT-SELL' and s['k'] == 0),
         ('OUT-SELL, all', lambda s: s['reg'] == 'OUT-SELL')]

for name, sel in kinds:
    print(f'== {name} ==')
    print(f'{"book":6} {"weeks":>5} ' + ' '.join(f'{c:>7}' for c in COLS) + '  parent>0 wks  worst wk  best wk')
    acc = defaultdict(list)
    for b in BOOKS:
        ss = [s for s in spans[b] if sel(s)]
        vals = {c: comp(ss, c) for c in COLS}
        for c in COLS:
            acc[c].append(vals[c])
        wk = [math.exp(s['parent']) - 1 for s in ss]
        up = sum(1 for x in wk if x > 0)
        print(f'{AA[b]:6} {len(ss):5} ' + ' '.join(f'{f(vals[c]):>7}' for c in COLS) +
              f'  {up:3}/{len(ss):<3}      {min(wk) * 100:+.1f}%   {max(wk) * 100:+.1f}%')
    print(f'{"avg":6} {"":5} ' + ' '.join(f'{f(sum(acc[c]) / 4):>7}' for c in COLS))
    print()

print('== OUT-SELL split weeks by which indices were BUY (avg of four) ==')
b0 = BOOKS[0]
for B in sorted({s['B'] for s in spans[b0] if s['reg'] == 'OUT-SELL' and s['k'] in (1, 2)}):
    acc = defaultdict(list)
    n = 0
    for b in BOOKS:
        ss = [s for s in spans[b] if s['reg'] == 'OUT-SELL' and s['B'] == B]
        n = max(n, len(ss))
        for c in COLS:
            acc[c].append(comp(ss, c))
    print(f'{B:22} weeks {n:3}  ' + ' '.join(f'{c} {f(sum(acc[c]) / 4)}' for c in COLS))

print('\n== OUT-SELL split weeks by calendar year (avg of four) ==')
years = sorted({s['d'][:4] for s in spans[b0] if s['reg'] == 'OUT-SELL' and s['k'] in (1, 2)})
for y in years:
    acc = defaultdict(list)
    n = 0
    for b in BOOKS:
        ss = [s for s in spans[b] if s['reg'] == 'OUT-SELL' and s['k'] in (1, 2) and s['d'][:4] == y]
        n = max(n, len(ss))
        for c in COLS:
            acc[c].append(comp(ss, c))
    print(f'{y} weeks {n:3}  ' + ' '.join(f'{c} {f(sum(acc[c]) / 4)}' for c in COLS))
