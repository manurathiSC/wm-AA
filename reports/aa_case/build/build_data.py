"""Build data.json for the AA recommendation page from stored, verified evidence.

Inputs (read only):
  AA/tests/T16/evidence/rev1/{w1,w2}/  daily_nav.csv, stats.csv, robustness.csv, decisions.csv
  AA/analysis/evidence/regime_lag/out_episodes_by_book.csv
  AA/Historical Data/extended_2026-11-25/published_nav/SCMO_*.csv
No backtest is re-run. CAGR uses the T16 basis (252 sessions a year); gate G1
checks that our recomputed W1/W2 CAGR and worst fall equal stats.csv.
"""
import csv, json, math, os, sys
from collections import defaultdict

ROOT = 'C:/Users/manur/Repos/wm-AA/AA'
EV = ROOT + '/tests/T16/evidence/rev1'
OUT = 'C:/Users/manur/Repos/wm-AA/reports/aa_case/data/data.json'
BOOKS = ['SCMO_0003', 'SCMO_0007', 'SCMO_0010', 'SCMO_0029']
AA = {'SCMO_0003': 'SCMO_0042', 'SCMO_0007': 'SCMO_0043', 'SCMO_0010': 'SCMO_0044', 'SCMO_0029': 'SCMO_0045'}
RUNS = ['hold_parent', '80-orig', '80-par']
LIVE0 = '2021-11-01'


def rd(p):
    with open(p, newline='') as f:
        return list(csv.DictReader(f))


def cagr(v0, v1, n):  # n = sessions elapsed
    return (v1 / v0) ** (252 / n) - 1


def maxdd(vals):
    pk, m = vals[0], 0.0
    for v in vals:
        pk = max(pk, v)
        m = min(m, v / pk - 1)
    return m


# ---- daily NAVs at 20.8 bps ------------------------------------------------
nav = {w: defaultdict(lambda: defaultdict(list)) for w in ('w1', 'w2')}
for w in ('w1', 'w2'):
    for r in rd(f'{EV}/{w}/daily_nav.csv'):
        if r['cost_bps'] == '20.8' and r['run'] in RUNS:
            nav[w][r['book']][r['run']].append((r['date'], float(r['nav'])))

# ---- gate G1: recompute W1/W2 stats and compare with stats.csv --------------
stats = {}
gate = []
for w in ('w1', 'w2'):
    for r in rd(f'{EV}/{w}/stats.csv'):
        if r['cost_bps'] == '20.8' and r['run'] in RUNS + ['80-half'] and r['variant'] == 'headline':
            stats[(w, r['book'], r['run'])] = r
    for b in BOOKS:
        for run in RUNS:
            s = nav[w][b][run]
            v = [x[1] for x in s]
            c, d = cagr(v[0], v[-1], len(v) - 1), maxdd(v)
            st = stats[(w, b, run)]
            gate.append(abs(c - float(st['cagr'])) < 1e-9 and abs(d - float(st['max_dd'])) < 1e-9)
print('G1 recomputed stats == stats.csv:', sum(gate), 'of', len(gate))
if not all(gate):
    sys.exit('G1 FAIL')

# ---- published NAVs (parent and live AA) -----------------------------------
pub = {}
for s in BOOKS + list(AA.values()):
    rows = rd(f'{ROOT}/Historical Data/extended_2026-11-25/published_nav/{s}.csv')
    pub[s] = {r['_id.date'].replace('/', '-'): float(r['index']) for r in rows}

# ---- chained series 2014-09-01 -> 2026-11-20 -------------------------------
chain = {}
for b in BOOKS:
    chain[b] = {}
    for run in RUNS:
        a = nav['w1'][b][run]
        z = nav['w2'][b][run]
        assert a[-1][0] == '2019-01-02' and z[0][0] in ('2019-01-02', '2019-01-04')  # 0007's NAV starts 01-04
        k = a[-1][1] / z[0][1]
        chain[b][run] = a + [(d, v * k) for d, v in z[1:]]
bdates = {b: [d for d, _ in chain[b]['80-par']] for b in BOOKS}
for b in BOOKS:
    for run in RUNS:
        assert [d for d, _ in chain[b][run]] == bdates[b]
dates = bdates['SCMO_0003']
import bisect
cmap = {b: {run: dict(chain[b][run]) for run in RUNS} for b in BOOKS}
def at(b, run, d):  # value on the latest session on or before d
    ds = bdates[b]
    return cmap[b][run][ds[bisect.bisect_right(ds, d) - 1]]


def window_metrics(series, i0, i1):
    v = [x[1] for x in series[i0:i1 + 1]]
    return {'cagr': cagr(v[0], v[-1], len(v) - 1), 'dd': maxdd(v), 'growth': v[-1] / v[0] - 1}


metrics = {}
for b in BOOKS:
    dates = bdates[b]
    iL = dates.index(LIVE0); iW2 = dates.index('2019-01-02'); iEnd = len(dates) - 1
    periods = {'full': (0, iEnd), 'w1': (0, iW2), 'w2': (iW2 + (b == 'SCMO_0007'), iEnd), 'live': (iL, iEnd)}
    metrics[b] = {}
    for p, (i0, i1) in periods.items():
        metrics[b][p] = {run: window_metrics(chain[b][run], i0, i1) for run in RUNS}
        if p == 'live':  # live AA, published, on the same sessions
            aa = pub[AA[b]]
            v = [aa[d] for d in dates[i0:i1 + 1]]
            metrics[b][p]['live_aa'] = {'cagr': cagr(v[0], v[-1], len(v) - 1), 'dd': maxdd(v), 'growth': v[-1] / v[0] - 1}
            pp = pub[b]
            v = [pp[d] for d in dates[i0:i1 + 1]]
            metrics[b][p]['parent_pub'] = {'cagr': cagr(v[0], v[-1], len(v) - 1), 'dd': maxdd(v), 'growth': v[-1] / v[0] - 1}
        # trades from stats.csv (W1/W2 only)
    for w in ('w1', 'w2'):
        for run in RUNS:
            metrics[b][w][run]['trades'] = int(stats[(w, b, run)]['trades'])
            metrics[b][w][run]['calmar'] = float(stats[(w, b, run)]['calmar'])

# ---- weekly curves (every Friday decision date + last date) ----------------
dec = {}
for w in ('w1', 'w2'):
    for r in rd(f'{EV}/{w}/decisions.csv'):
        if r['book'] == 'SCMO_0003':
            dec[r['decision_date']] = r
wk = sorted(dec)
dates = bdates['SCMO_0003']
didx = {d: i for i, d in enumerate(dates)}
pts = [d for d in wk if d in didx]
if pts[-1] != dates[-1]:
    pts.append(dates[-1])
curves = {}
for b in BOOKS:
    c = {'d': pts}
    for run in RUNS:
        c[run] = [round(at(b, run, d) * 100, 3) for d in pts]
    aa = pub[AA[b]]
    c['live_aa'] = [round(aa[d], 3) if d in aa and d >= LIVE0 else None for d in pts]
    curves[b] = c

# ---- regime timeline (weekly, shared by all books) -------------------------
timeline = []
for d in wk:
    r = dec[d]
    timeline.append([d, r['regime'], r['sign_Nifty100'][0], r['sign_MC100'][0], r['sign_SC100'][0], r['sign_MAUc1'][0]])
# identical across books?
same = True
for w in ('w1', 'w2'):
    byd = defaultdict(set)
    for r in rd(f'{EV}/{w}/decisions.csv'):
        byd[r['decision_date']].add(r['regime'])
    same &= all(len(s) == 1 for s in byd.values())
print('regime identical across the four books:', same)

# ---- spells (consecutive weeks of one regime) with returns per book --------
# a spell's holding is filled on the session after its first Friday; measured
# here close to close from that trade session to the next spell's trade session.
trade_date = {d: (dec[d]['trade_date'] or None) for d in wk}
spells = []
for i, d in enumerate(wk):
    reg = dec[d]['regime']
    if spells and spells[-1]['reg'] == reg:
        spells[-1]['last'] = d
        spells[-1]['weeks'] += 1
    else:
        spells.append({'reg': reg, 'first': d, 'last': d, 'weeks': 1})
for k, s in enumerate(spells):
    a = trade_date.get(s['first']) or s['first']
    if k + 1 < len(spells):
        bdate = trade_date.get(spells[k + 1]['first']) or spells[k + 1]['first']
        s['open'] = False
    else:
        bdate = dates[-1]
        s['open'] = True
    if a not in didx:  # first decision of the whole window has no earlier trade
        a = s['first']
    s['a'], s['b'] = a, bdate
    s['ret'] = {}
    for b in BOOKS:
        s['ret'][b] = {run: round(at(b, run, bdate) / at(b, run, a) - 1, 5) for run in RUNS}
print('spells:', len(spells), {r: sum(1 for s in spells if s['reg'] == r) for r in ('IN', 'OUT-SELL', 'OUT-BUY')})

# ---- the key insight: what each asset earned while OUT ---------------------
ep = rd(ROOT + '/analysis/evidence/regime_lag/out_episodes_by_book.csv')
# Each column is a log return over the episode's sessions of that regime, so the sum over
# episodes compounds them: exp(sum) - 1 is the book's total growth in those sessions.
# "mean" is the simple average of the four books' compounded figures (what a hand check gives).
insight = {}
COLS = {'parent': 'out_in', 'gold': 'gold_in', 'cash': 'cash_in', 'rule1': 'orig_in', 'rule2': 'par_in'}
for b in BOOKS:
    rows = [x for x in ep if x['book'] == b]
    insight[b] = {reg: {k: math.exp(sum(float(x[f'{c}_{reg}']) for x in rows)) - 1 for k, c in COLS.items()}
                  for reg in ('OUT-SELL', 'OUT-BUY')}
insight['mean'] = {reg: {k: sum(insight[b][reg][k] for b in BOOKS) / len(BOOKS) for k in COLS}
                   for reg in ('OUT-SELL', 'OUT-BUY')}
insight['episodes'] = len(ep) // 4
insight['first'] = min(x['exit'] for x in ep)
insight['last'] = max(x['reentry'] for x in ep)

# ---- calendar-year returns --------------------------------------------------
years = {}
for b in BOOKS:
    years[b] = []
    dates = bdates[b]
    ys = sorted({d[:4] for d in dates})
    for y in ys:
        idx = [i for i, d in enumerate(dates) if d[:4] == y]
        i0 = idx[0] - 1 if idx[0] > 0 else 0
        i1 = idx[-1]
        row = {'y': y, 'from': dates[i0], 'to': dates[i1]}
        for run in RUNS:
            row[run] = chain[b][run][i1][1] / chain[b][run][i0][1] - 1
        aa = pub[AA[b]]
        if dates[i0] >= LIVE0:
            row['live_aa'] = aa[dates[i1]] / aa[dates[i0]] - 1
        years[b].append(row)

# ---- robustness: Rule 2 minus Rule 1, and minus the parent, CAGR pp --------
rob = {}
for w in ('w1', 'w2'):
    allst = rd(f'{EV}/{w}/stats.csv') + rd(f'{EV}/{w}/robustness.csv')
    look = {(r['window'], r['variant'], r['cost_bps'], r['book'], r['run']): float(r['cagr']) for r in allst}
    cases = [('Base case, 20.8 bps', 'full', 'headline', '20.8'),
             ('No cost', 'full', 'headline', '0.0'),
             ('50 bps a round trip', 'full', 'headline', '50.0'),
             ('LIQUIDCASE as the cash leg', 'full', 'r2_liq', '20.8')]
    if w == 'w2':
        cases.append(('Live decisions only (2021-11 on)', 'r3', 'r3', '20.8'))
    out = []
    for lab, win, var, cb in cases:
        out.append({'case': lab,
                    'vs1': [look[(win, var, cb, b, '80-par')] - look[(win, var, cb, b, '80-orig')] for b in BOOKS],
                    'vsP': [look[(win, var, cb, b, '80-par')] - look[(win, var, cb, b, 'hold_parent')] for b in BOOKS]})
    lo1, loP = [], []
    for s in range(1, 9):
        var = f'r4_s{s}'
        if any(k[1] == var for k in look):
            lo1.append([look[('full', var, '20.8', b, '80-par')] - look[('full', 'headline', '20.8', b, '80-orig')] for b in BOOKS])
            loP.append([look[('full', var, '20.8', b, '80-par')] - look[('full', 'headline', '20.8', b, 'hold_parent')] for b in BOOKS])
    out.append({'case': 'Worst of leave-one-OUT-SELL-spell-out', 'vs1': [min(x[i] for x in lo1) for i in range(4)],
                'vsP': [min(x[i] for x in loP) for i in range(4)]})
    rob[w] = out

# ---- today ------------------------------------------------------------------
last = dec[wk[-1]]
since = {}
for key in ('sign_Nifty100', 'sign_MC100', 'sign_SC100', 'sign_MAUc1', 'regime'):
    s = wk[-1]
    for d in reversed(wk):
        if dec[d][key] != last[key]:
            break
        s = d
    since[key] = s
dates = bdates['SCMO_0003']
today = {'date': wk[-1], 'regime': last['regime'],
         'signals': {k: [last[k], since[k]] for k in ('sign_Nifty100', 'sign_MC100', 'sign_SC100', 'sign_MAUc1')},
         'regime_since': since['regime']}

# ---- inside the OUT weeks: index splits, before / after the low, supertrend lag ----
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inside_data
inside = inside_data.compute(os.path.dirname(ROOT))

data = {'books': BOOKS, 'aa': AA, 'end': dates[-1], 'start': dates[0], 'metrics': metrics, 'curves': curves,
        'timeline': timeline, 'spells': spells, 'insight': insight, 'years': years, 'rob': rob, 'today': today,
        'inside': inside}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w') as f:
    json.dump(data, f, separators=(',', ':'), default=lambda x: round(x, 6))
print('wrote', OUT, os.path.getsize(OUT), 'bytes')
for b in BOOKS:
    m = metrics[b]
    print(b, {p: {r: (round(m[p][r]['cagr'] * 100, 1), round(m[p][r]['dd'] * 100, 1)) for r in m[p]} for p in m})
print('today', today)
