"""Weekly 1/0 equity signal: 1 = hold the parent (equity), 0 = GOLDBEES + liquid.

Rule 1 (three-index switch): IN when Nifty 100, Midcap 100, Smallcap 100 weekly supertrend SIGNs are all BUY.
Rule 2 (OUT-SELL): switch OUT and weekly MAUc1 gold SIGN = SELL -> also 1 (T16 rev1 `80-par`).
So: 1 in IN and OUT-SELL, 0 only in OUT-BUY (switch OUT and gold BUY).
Source: T16 rev1 stored decisions (W1 2014-09-01..2019-01-02, W2 2019-01-02..2026-11-20). Reads no price.
Run from AA/:  python -I analysis/equity_signal.py
"""
import csv, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "tests/T16/evidence/rev1"
OUT = ROOT / "analysis/evidence/equity_signal"
OUT.mkdir(parents=True, exist_ok=True)

rows = {}
for w in ("w1", "w2"):
    seen = {}
    for r in csv.DictReader(open(EV / w / "decisions.csv")):
        if r["book"] != "SCMO_0003":
            continue
        seen[r["decision_date"]] = r
    for d, r in seen.items():
        rows[d] = r          # w2 overwrites the shared 2019-01-02 row

# books must agree on regime (checked on every book)
for w in ("w1", "w2"):
    reg = {}
    for r in csv.DictReader(open(EV / w / "decisions.csv")):
        reg.setdefault(r["decision_date"], set()).add((r["regime"], r["e_80-par"]))
    bad = [d for d, v in reg.items() if len(v) > 1]
    assert not bad, (w, bad[:3])

out, fails = [], 0
for d in sorted(rows):
    r = rows[d]
    idx_buy = all(r[f"sign_{n}"] == "BUY" for n in ("Nifty100", "MC100", "SC100"))
    gold_sell = r["sign_MAUc1"] == "SELL"
    sig = 1 if (idx_buy or gold_sell) else 0
    regime = "IN" if idx_buy else ("OUT-SELL" if gold_sell else "OUT-BUY")
    # cross-checks against the engine's own labels and equity weight
    if regime != r["regime"] or float(r["e_80-par"]) != sig:
        fails += 1
    out.append(dict(decision_date=d, trade_date=r["trade_date"], signal=sig, regime=regime,
                    nifty100=r["sign_Nifty100"], midcap100=r["sign_MC100"], smallcap100=r["sign_SC100"],
                    gold_mauc1=r["sign_MAUc1"]))
assert fails == 0, fails

with open(OUT / "equity_signal_weekly.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0]))
    wr.writeheader(); wr.writerows(out)

# daily: position held on each session = signal of the latest decision whose trade_date <= session
nav = set()
for w in ("w1", "w2"):
    for r in csv.DictReader(open(EV / w / "daily_nav.csv")):
        if r["book"] == "SCMO_0003" and r["cost_bps"] == "0.0" and r["run"] == "80-par":
            nav.add(r["date"])
dec = [(o["trade_date"], o["signal"], o["regime"]) for o in out if o["trade_date"]]
daily, i, cur = [], 0, None
for s in sorted(nav):
    while i < len(dec) and dec[i][0] <= s:
        cur = dec[i]; i += 1
    if cur: daily.append(dict(date=s, signal=cur[1], regime=cur[2]))
with open(OUT / "equity_signal_daily.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=["date", "signal", "regime"])
    wr.writeheader(); wr.writerows(daily)

n1 = sum(o["signal"] for o in out)
print(f"weekly decisions {len(out)}  {out[0]['decision_date']} -> {out[-1]['decision_date']}  1s {n1}  0s {len(out)-n1}")
for g in ("IN", "OUT-SELL", "OUT-BUY"):
    print(g, sum(o["regime"] == g for o in out))
print(f"daily sessions {len(daily)}  {daily[0]['date']} -> {daily[-1]['date']}  1s {sum(d['signal'] for d in daily)}")
print("last", out[-1])
