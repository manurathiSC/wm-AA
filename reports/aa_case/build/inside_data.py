"""Data for the page's "Inside the OUT weeks" section (called by build_data.py).

Same definitions as the side scripts split_weeks.py, outsell_split.py and outsell_supertrend.py:
- each weekly decision governs the span from its trade_date close to the next decision's trade_date close;
- k = number of the three indices on BUY; split = k in (1, 2); all 3 SELL = k == 0;
- parent = hold_parent, Rule 1 = 80-orig, Rule 2 = 80-par daily NAVs at 20.8 bps (T16 rev1, w1 + w2);
  gold = GOLDBEES and cash = LBES levels from T16 headline regime_basis_levels.csv;
- returns compound over the weeks of each kind (exp of summed log returns - 1), per book;
- the OUT episode low is the parent's lowest close while OUT (regime_lag/out_episodes_by_book.csv);
- supertrend: approved D03 weekly Master files to 2026-11-20 (Index = weekly close, ST = line, SIGN).
"""
import csv, math
from collections import defaultdict
import openpyxl

BOOKS = ['SCMO_0003', 'SCMO_0007', 'SCMO_0010', 'SCMO_0029']
NAVRUN = {'hold_parent': 'parent', '80-orig': 'rule1', '80-par': 'rule2'}
COLS = ['parent', 'gold', 'cash', 'rule1', 'rule2']
START, END = '2014-09-01', '2026-11-20'


def _spans(T16):
    spans = defaultdict(list)
    for w in ('w1', 'w2'):
        nav = defaultdict(lambda: defaultdict(dict))
        for r in csv.DictReader(open(f'{T16}/rev1/{w}/daily_nav.csv')):
            if r['run'] in NAVRUN and r['cost_bps'] == '20.8':
                nav[r['book']][NAVRUN[r['run']]][r['date']] = float(r['nav'])
        lv = defaultdict(lambda: defaultdict(dict))
        for r in csv.DictReader(open(f'{T16}/headline/{w}/regime_basis_levels.csv')):
            lv[r['book']]['gold'][r['date']] = float(r['GOLDBEES'])
            lv[r['book']]['cash'][r['date']] = float(r['cash'])
        dec = defaultdict(list)
        for r in csv.DictReader(open(f'{T16}/rev1/{w}/decisions.csv')):
            dec[r['book']].append(r)
        for b in BOOKS:
            D, P = dec[b], nav[b]['parent']
            last = max(P)
            for j, r in enumerate(D):
                a = r['trade_date']
                z = D[j + 1]['trade_date'] if j + 1 < len(D) else last
                if a >= z or a not in P or z not in P:
                    continue
                s = dict(k=int(r['k']), g=r['sign_MAUc1'], reg=r['regime'], d=r['decision_date'], a=a, z=z, w=w)
                for name, ser in list(nav[b].items()) + list(lv[b].items()):
                    s[name] = math.log(ser[z] / ser[a])
                spans[b].append(s)
    return spans, nav


def _comp(ss, c):
    return math.exp(sum(s[c] for s in ss)) - 1


def compute(repo):
    T16 = f'{repo}/AA/tests/T16/evidence'
    spans, _ = _spans(T16)
    out = {}

    # 1. OUT weeks by index agreement x gold signal
    kinds = {'split_sell': lambda s: s['k'] in (1, 2) and s['g'] == 'SELL',
             'split_buy': lambda s: s['k'] in (1, 2) and s['g'] == 'BUY',
             'all_sell': lambda s: s['k'] == 0 and s['g'] == 'SELL',
             'all_buy': lambda s: s['k'] == 0 and s['g'] == 'BUY'}
    out['agree'] = {b: {kk: dict(weeks=len(ss), **{c: _comp(ss, c) for c in COLS})
                        for kk, f in kinds.items() for ss in [[s for s in spans[b] if f(s)]]} for b in BOOKS}

    # 2. split runs and how they end (all 3 BUY = 'up', all 3 SELL = 'down')
    runs = {}
    for b in BOOKS:
        S = spans[b]
        res = {'up': defaultdict(float), 'down': defaultdict(float)}
        i = 0
        while i < len(S):
            if S[i]['k'] in (1, 2):
                j = i
                while j + 1 < len(S) and S[j + 1]['k'] in (1, 2) and S[j + 1]['w'] == S[i]['w']:
                    j += 1
                nxt = S[j + 1]['k'] if j + 1 < len(S) and S[j + 1]['w'] == S[i]['w'] else None
                lab = {3: 'up', 0: 'down'}.get(nxt)
                if lab:
                    res[lab]['runs'] += 1
                    res[lab]['weeks'] += j - i + 1
                    for c in ('parent', 'gold'):
                        res[lab][c] += sum(S[t][c] for t in range(i, j + 1))
                i = j + 1
            else:
                i += 1
        runs[b] = {lab: {'runs': int(v['runs']), 'weeks': int(v['weeks']),
                         'parent': math.exp(v['parent']) - 1, 'gold': math.exp(v['gold']) - 1} for lab, v in res.items()}
    out['runs'] = runs

    # 3. parent return in OUT weeks before / after the OUT episode low
    eps = defaultdict(list)
    for r in csv.DictReader(open(f'{repo}/AA/analysis/evidence/regime_lag/out_episodes_by_book.csv')):
        eps[r['book']].append((r['exit'], r['trough'], r['reentry']))
    _, navs = None, None
    phase = {}
    for b in BOOKS:
        acc = defaultdict(float)
        cnt = defaultdict(int)
        for w in ('w1', 'w2'):
            P = {}
            for r in csv.DictReader(open(f'{T16}/rev1/{w}/daily_nav.csv')):
                if r['book'] == b and r['run'] == 'hold_parent' and r['cost_bps'] == '20.8':
                    P[r['date']] = float(r['nav'])
            dates = sorted(P)
            for s in spans[b]:
                if s['w'] != w or s['reg'] == 'IN':
                    continue
                kind = f"{'os' if s['reg'] == 'OUT-SELL' else 'ob'}_{'all' if s['k'] == 0 else 'split'}"
                a, z = s['a'], s['z']
                e = [x for x in eps[b] if x[0] <= a and z <= x[2]]
                if not e:
                    acc[(kind, 'outside')] += math.log(P[z] / P[a])
                    continue
                t = e[0][1] if e[0][1] in P else max(d for d in dates if d <= e[0][1])
                if a < t:
                    acc[(kind, 'before')] += math.log(P[min(z, t)] / P[a])
                if z > t:
                    acc[(kind, 'after')] += math.log(P[z] / P[max(a, t)])
                cnt[(kind, 'before' if z <= t else 'after' if a >= t else 'straddle')] += 1
        phase[b] = {kind: {ph: math.exp(acc[(kind, ph)]) - 1 for ph in ('before', 'after', 'outside')} |
                    {'wk_' + ph: cnt[(kind, ph)] for ph in ('before', 'after', 'straddle')}
                    for kind in ('os_all', 'os_split', 'ob_all', 'ob_split')}
    out['phase'] = phase

    # 4. supertrend lag at each SELL -> BUY flip
    st = {}
    for name in ('Nifty100', 'MC100', 'SC100'):
        ws = openpyxl.load_workbook(f'{repo}/AA/Historical Data/extended_2026-11-20/Master/Master_{name}.xlsx',
                                    read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        ix = {c: i for i, c in enumerate(next(it))}
        W = []
        for r in it:
            if r[ix['Date']] is None or r[ix['SIGN']] not in ('BUY', 'SELL'):
                continue
            d = r[ix['Date']].strftime('%Y-%m-%d')
            if START <= d <= END:
                W.append((d, float(r[ix['Index']]), float(r[ix['ST']]), r[ix['SIGN']]))
        rows = []
        i = 0
        while i < len(W):
            if W[i][3] == 'SELL':
                j = i
                while j + 1 < len(W) and W[j + 1][3] == 'SELL':
                    j += 1
                if j + 1 < len(W) and i > 0:
                    f = j + 1
                    lo = min(range(i, j + 1), key=lambda t: W[t][1])
                    m = f
                    while m + 1 < len(W) and W[m + 1][3] == 'BUY':
                        m += 1
                    pk = max(range(f, m + 1), key=lambda t: W[t][1])
                    full = math.log(W[pk][1] / W[lo][1])
                    rows.append(dict(low=W[lo][0], flip=W[f][0], wk=f - lo, rise=W[f][1] / W[lo][1] - 1,
                                     gap=W[lo][2] / W[lo][1] - 1,
                                     share=(math.log(W[f][1] / W[lo][1]) / full) if full > 0 else None))
                i = j + 1
            else:
                i += 1
        st[name] = rows
    out['st'] = st
    return out


if __name__ == '__main__':
    import sys, json
    d = compute(sys.argv[1].rstrip('/\\'))
    avg = lambda f: sum(f(b) for b in BOOKS) / 4
    for k in ('split_sell', 'split_buy', 'all_sell', 'all_buy'):
        print(k, d['agree']['SCMO_0003'][k]['weeks'], {c: round(avg(lambda b: d['agree'][b][k][c]) * 100) for c in COLS})
    for lab in ('up', 'down'):
        print(lab, d['runs']['SCMO_0003'][lab]['runs'], d['runs']['SCMO_0003'][lab]['weeks'],
              {c: round(avg(lambda b: d['runs'][b][lab][c]) * 100) for c in ('parent', 'gold')})
    for k in ('os_all', 'os_split', 'ob_all', 'ob_split'):
        print(k, {ph: round(avg(lambda b: d['phase'][b][k][ph]) * 100) for ph in ('before', 'after', 'outside')},
              {x: d['phase']['SCMO_0003'][k][x] for x in ('wk_before', 'wk_straddle', 'wk_after')})
    for n, rows in d['st'].items():
        print(n, len(rows))
