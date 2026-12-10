"""Every incident behind the page's 'before and after the low' panel.

An OUT episode runs from the exit (regime leaves IN) to the re-entry (back IN); its low is the parent's
lowest close while OUT (AA/analysis/evidence/regime_lag/out_episodes_by_book.csv). Each OUT decision span
(trade_date close -> next decision's trade_date close, T16 rev1, hold_parent NAV at 20.8 bps) is put in one
of four kinds (OUT-SELL / OUT-BUY x all 3 indices SELL / split) and split at the low. A span that contains
the low is cut there: the part up to the low counts before, the rest after. Returns are compounded
(sum of log returns, exp - 1). Same logic as inside_data.compute()['phase']; totals are checked against it.

Writes data/phase_incidents.txt (one table per book, one row per OUT episode) and
data/phase_incidents.csv (one row per span per book, the finest level).
Usage: python -I phase_incidents.py <repo root>
"""
import csv, math, os, sys
from collections import defaultdict

ROOT = sys.argv[1].rstrip('/\\')
T16 = f'{ROOT}/AA/tests/T16/evidence'
EP = f'{ROOT}/AA/analysis/evidence/regime_lag/out_episodes_by_book.csv'
OUT = f'{ROOT}/reports/aa_case/data'
BOOKS = ['SCMO_0003', 'SCMO_0007', 'SCMO_0010', 'SCMO_0029']
AA = {'SCMO_0003': 'SCMO_0042', 'SCMO_0007': 'SCMO_0043', 'SCMO_0010': 'SCMO_0044', 'SCMO_0029': 'SCMO_0045'}
KINDS = [('os_all', 'OUT-SELL, all 3 SELL'), ('os_split', 'OUT-SELL, split'),
         ('ob_all', 'OUT-BUY, all 3 SELL'), ('ob_split', 'OUT-BUY, split')]

eps = defaultdict(list)
for r in csv.DictReader(open(EP)):
    eps[r['book']].append((r['exit'], r['trough'], r['reentry']))

rows = []  # one per span per book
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
        D = dec[b]
        for j, r in enumerate(D):
            a = r['trade_date']
            z = D[j + 1]['trade_date'] if j + 1 < len(D) else dates[-1]
            if a >= z or a not in P or z not in P or r['regime'] == 'IN':
                continue
            kind = f"{'os' if r['regime'] == 'OUT-SELL' else 'ob'}_{'all' if int(r['k']) == 0 else 'split'}"
            row = dict(book=b, aa_book=AA[b], window=w, decision_date=r['decision_date'], span_start=a, span_end=z,
                       regime=r['regime'], indices_on_buy=int(r['k']), gold_signal=r['sign_MAUc1'], kind=kind,
                       episode='', ep_exit='', ep_low='', ep_reentry='', phase='', lr_before=0.0, lr_after=0.0, lr_outside=0.0)
            e = [x for x in eps[b] if x[0] <= a and z <= x[2]]
            if not e:
                row.update(phase='outside an episode', lr_outside=math.log(P[z] / P[a]))
            else:
                t = e[0][1] if e[0][1] in P else max(d for d in dates if d <= e[0][1])
                row.update(episode=eps[b].index(e[0]) + 1, ep_exit=e[0][0], ep_low=t, ep_reentry=e[0][2],
                           phase='before' if z <= t else 'after' if a >= t else 'straddles the low')
                if a < t:
                    row['lr_before'] = math.log(P[min(z, t)] / P[a])
                if z > t:
                    row['lr_after'] = math.log(P[z] / P[max(a, t)])
            rows.append(row)

# ---- check against what the page uses ----
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inside_data
page = inside_data.compute(ROOT)['phase']
for b in BOOKS:
    for k, _ in KINDS:
        R = [x for x in rows if x['book'] == b and x['kind'] == k]
        for ph, col in (('before', 'lr_before'), ('after', 'lr_after'), ('outside', 'lr_outside')):
            mine = math.exp(sum(x[col] for x in R)) - 1
            assert abs(mine - page[b][k][ph]) < 1e-12, (b, k, ph, mine, page[b][k][ph])
        assert sum(x['phase'] == 'before' for x in R) == page[b][k]['wk_before']
        assert sum(x['phase'] == 'after' for x in R) == page[b][k]['wk_after']

# ---- CSV: every span ----
cols = list(rows[0].keys()) + ['ret_before', 'ret_after', 'ret_outside']
with open(f'{OUT}/phase_incidents.csv', 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=cols)
    wr.writeheader()
    for x in sorted(rows, key=lambda x: (x['book'], x['span_start'])):
        wr.writerow(x | {c.replace('lr', 'ret'): round(math.exp(x[c]) - 1, 6) for c in ('lr_before', 'lr_after', 'lr_outside')}
                    | {c: round(x[c], 8) for c in ('lr_before', 'lr_after', 'lr_outside')})

# ---- TXT: one row per episode per book ----
def cell(R, ph):
    n = sum(x['phase'] == ph for x in R)
    s = sum(x['phase'] == 'straddles the low' for x in R)
    lr = sum(x[f'lr_{ph}'] for x in R)
    if not n and not (s and lr):
        return f'{"":>14}'
    return f'{n:>2}w{"*" if s else " "} {(math.exp(lr) - 1) * 100:+7.1f}%'

L = []
p = L.append
p('Parent return in OUT weeks, before and after the low of each OUT episode: every episode, every book')
p('Source: T16 rev1 decisions + hold_parent daily NAV (20.8 bps), episodes from regime_lag/out_episodes_by_book.csv.')
p('Window 2014-09-01 -> 2026-11-20. Low = the parent\'s lowest close while OUT (known only in hindsight).')
p('Cell = weeks wholly on that side of the low, then the compounded parent return. "*" = the episode also has a')
p('week that contains the low: it is cut at the low, its return is in both cells, and it is not in either week count')
p('(the page counts weeks the same way). Blank = no weeks of that kind on that side of the low.')
p('Totals reconcile exactly with the page panel (checked against inside_data.compute()).')
p('Per-span detail (dates, regime, indices on BUY, gold signal): phase_incidents.csv.\n')

hdr = f'{"#":>2} {"exit":10} {"low":10} {"re-entry":10} |' + '|'.join(f'{lab:^31}' for _, lab in KINDS)
sub = f'{"":>2} {"":10} {"":10} {"":10} |' + '|'.join(f'{"before the low":>14} {"after the low":>16}' for _ in KINDS)
for b in BOOKS:
    B = [x for x in rows if x['book'] == b]
    p(f'===== {AA[b]} (parent {b}) =====')
    p(hdr)
    p(sub)
    p('-' * len(hdr))
    for i, (ex, _, re_) in enumerate(eps[b], 1):
        E = [x for x in B if x['episode'] == i]
        if not E:
            continue
        low = E[0]['ep_low']
        p(f'{i:>2} {ex:10} {low:10} {re_:10} |' + '|'.join(f'{cell([x for x in E if x["kind"] == k], "before")} {cell([x for x in E if x["kind"] == k], "after"):>16}' for k, _ in KINDS))
    p('-' * len(hdr))
    p(f'{"":>2} {"Total (page panel)":32} |' + '|'.join(f'{cell([x for x in B if x["kind"] == k and x["episode"] != ""], "before")} {cell([x for x in B if x["kind"] == k and x["episode"] != ""], "after"):>16}' for k, _ in KINDS))
    O = [x for x in B if x['episode'] == '']
    if O:
        p(f'   OUT spans outside any episode (not in the panel): ' + ', '.join(
            f'{x["span_start"]}->{x["span_end"]} {x["kind"]} {(math.exp(x["lr_outside"]) - 1) * 100:+.1f}%' for x in O))
    p('')

p('Average of four (what the page shows with "Average of four" picked): simple average of the four compounded totals')
for k, lab in KINDS:
    v = {ph: sum(page[b][k][ph] for b in BOOKS) / 4 for ph in ('before', 'after')}
    p(f'   {lab:22} before {v["before"] * 100:+6.1f}%   after {v["after"] * 100:+6.1f}%')

open(f'{OUT}/phase_incidents.txt', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))
