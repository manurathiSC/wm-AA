"""Is the all-3-SELL OUT-SELL gain a rebound the weekly supertrend is late to confirm?

A. Parent return in OUT weeks, split at each OUT episode's low (the parent's lowest close while OUT,
   from regime_lag/out_episodes_by_book.csv): before the low vs after it. Hindsight split, descriptive.
   T16 rev1 decisions + hold_parent daily NAVs (20.8 bps), 2014-09-01 -> 2026-11-20.
B. Each index's weekly supertrend (approved D03 Master files, extended to 2026-11-20): for every
   SELL spell that ends in a BUY flip inside 2014-09-01 -> 2026-11-20, the rise from the spell's lowest
   weekly close to the flip week's close, the weeks it took, the gap to the ST line at the low, and the
   share of the low -> next-peak rally that came before the flip.
Usage: python -I outsell_supertrend.py <repo root>
"""
import csv, math, sys, statistics as st
from collections import defaultdict
import openpyxl

ROOT = sys.argv[1].rstrip('/\\')
T16 = f'{ROOT}/AA/tests/T16/evidence'
EP = f'{ROOT}/AA/analysis/evidence/regime_lag/out_episodes_by_book.csv'
MASTER = f'{ROOT}/AA/Historical Data/extended_2026-11-20/Master'
BOOKS = ['SCMO_0003', 'SCMO_0007', 'SCMO_0010', 'SCMO_0029']
START, END = '2014-09-01', '2026-11-20'

# ---------------- A. before / after the episode low ----------------
eps = defaultdict(list)
for r in csv.DictReader(open(EP)):
    eps[r['book']].append((r['exit'], r['trough'], r['reentry']))

acc = defaultdict(lambda: defaultdict(float))  # book -> (kind, phase) -> log return
wks = defaultdict(lambda: defaultdict(int))
for w in ('w1', 'w2'):
    nav = defaultdict(dict)
    for r in csv.DictReader(open(f'{T16}/rev1/{w}/daily_nav.csv')):
        if r['run'] == 'hold_parent' and r['cost_bps'] == '20.8':
            nav[r['book']][r['date']] = float(r['nav'])
    dec = defaultdict(list)
    for r in csv.DictReader(open(f'{T16}/rev1/{w}/decisions.csv')):
        dec[r['book']].append(r)
    for b in BOOKS:
        P = nav[b]
        dates = sorted(P)
        last = dates[-1]
        D = dec[b]
        for j, r in enumerate(D):
            a = r['trade_date']
            z = D[j + 1]['trade_date'] if j + 1 < len(D) else last
            if a >= z or a not in P or z not in P or r['regime'] == 'IN':
                continue
            k = int(r['k'])
            kind = f"{r['regime']}, {'all 3 SELL' if k == 0 else 'split'}"
            e = [x for x in eps[b] if x[0] <= a and z <= x[2]]
            if not e:
                acc[b][(kind, 'outside an episode')] += math.log(P[z] / P[a])
                continue
            tr = e[0][1]
            # trough is a session in P (lowest parent close while OUT)
            t = tr if tr in P else max(d for d in dates if d <= tr)
            if a < t:
                acc[b][(kind, 'before the low')] += math.log(P[min(z, t)] / P[a])
            if z > t:
                acc[b][(kind, 'after the low')] += math.log(P[z] / P[max(a, t)])
            wks[b][(kind, 'before the low' if z <= t else 'after the low' if a >= t else 'straddles the low')] += 1

def avg(vals):
    return sum(math.exp(v) - 1 for v in vals) / len(vals)

print('A. Parent return in OUT weeks, split at the OUT episode low (avg of four books, compounded)')
print('   weeks: counted for SCMO_0003; a week that contains the low is split at it\n')
kinds = ['OUT-SELL, all 3 SELL', 'OUT-SELL, split', 'OUT-BUY, all 3 SELL', 'OUT-BUY, split']
for kind in kinds:
    row = []
    for ph in ('before the low', 'after the low', 'outside an episode'):
        v = [acc[b][(kind, ph)] for b in BOOKS]
        row.append(f'{ph} {avg(v) * 100:+5.0f}% [' + ' '.join(f'{(math.exp(x) - 1) * 100:+.0f}' for x in v) + ']')
    W = wks['SCMO_0003']
    print(f'{kind:22} wks before/straddle/after {W[(kind, "before the low")]:3}/{W[(kind, "straddles the low")]:2}/{W[(kind, "after the low")]:3} | ' + ' | '.join(row))

# ---------------- B. supertrend lag at each SELL -> BUY flip ----------------
def master(name):
    ws = openpyxl.load_workbook(f'{MASTER}/Master_{name}.xlsx', read_only=True, data_only=True).active
    it = ws.iter_rows(values_only=True)
    h = next(it)
    ix = {c: i for i, c in enumerate(h)}
    out = []
    for r in it:
        if r[ix['Date']] is None or r[ix['SIGN']] not in ('BUY', 'SELL'):
            continue
        out.append((r[ix['Date']].strftime('%Y-%m-%d'), float(r[ix['Index']]), float(r[ix['ST']]), r[ix['SIGN']]))
    return out

print('\nB. Weekly supertrend: SELL spells that end in a BUY flip, 2014-09 -> 2026-11')
print('   rise = flip-week close / lowest close in the SELL spell - 1; gap = ST line / close - 1 at the low;')
print('   share = log(flip/low) / log(next peak/low), next peak = highest close in the BUY spell that follows\n')
summary = {}
for name in ('Nifty100', 'MC100', 'SC100'):
    W = [x for x in master(name) if START <= x[0] <= END]
    rows = []
    i = 0
    while i < len(W):
        if W[i][3] == 'SELL':
            j = i
            while j + 1 < len(W) and W[j + 1][3] == 'SELL':
                j += 1
            if j + 1 < len(W) and i > 0:  # spell starts and ends inside the window
                f = j + 1
                lo = min(range(i, j + 1), key=lambda t: W[t][1])
                m = f
                while m + 1 < len(W) and W[m + 1][3] == 'BUY':
                    m += 1
                pk = max(range(f, m + 1), key=lambda t: W[t][1])
                rise = W[f][1] / W[lo][1] - 1
                full = math.log(W[pk][1] / W[lo][1])
                share = math.log(W[f][1] / W[lo][1]) / full if full > 0 else float('nan')
                rows.append(dict(low=W[lo][0], flip=W[f][0], wk=f - lo, rise=rise, gap=W[lo][2] / W[lo][1] - 1,
                                 fall=W[lo][1] / W[i - 1][1] - 1, peak=W[pk][0], share=share, sell_wk=j - i + 1))
            i = j + 1
        else:
            i += 1
    summary[name] = rows
    print(f'{name}: {len(rows)} SELL spells ending in BUY')
    print(f'   {"low week":10} {"flip week":10} {"wks low->flip":>13} {"rise before flip":>16} {"gap at low":>10} {"share of rally":>14}')
    for r in rows:
        print(f'   {r["low"]:10} {r["flip"]:10} {r["wk"]:13} {r["rise"] * 100:+15.1f}% {r["gap"] * 100:+9.1f}% {r["share"] * 100:13.0f}%')
    big = [r for r in rows if r['sell_wk'] >= 4]
    for lab, R in (('all spells', rows), ('spells of 4+ weeks', big)):
        if R:
            print(f'   median, {lab} ({len(R)}): weeks low->flip {st.median(r["wk"] for r in R):.0f}, '
                  f'rise before flip {st.median(r["rise"] for r in R) * 100:+.1f}%, gap at low {st.median(r["gap"] for r in R) * 100:+.1f}%, '
                  f'share of rally before flip {st.median(r["share"] for r in R if r["share"] == r["share"]) * 100:.0f}%')
    print()
