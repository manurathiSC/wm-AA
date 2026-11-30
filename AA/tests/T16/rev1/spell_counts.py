"""T16 revision 1, Step 1: the counts the new rule `80-par` needs, from signals, calendars and basket dates only (no price, NAV or return is read).

    python tests/T16/rev1/spell_counts.py      (from AA/)  writes tests/T16/logs/rev1/step_1_spell_counts.json and prints a table

`80-par`: IN parent; OUT-BUY 80% GOLDBEES / 20% cash; OUT-SELL parent (e = 1). T14's trigger: a trade on the session after decision j (j >= 1, a session exists) iff e[j] != e[j-1]
(or e[j] < 1 and gw[j] != gw[j-1]); so only OUT-BUY <-> (IN or OUT-SELL) trades, IN <-> OUT-SELL does not. A parent rebalance while e = 1 is a full reset trade.
Reuses T16 Step 1's signal readers and decision rule (tests/T16/spell_counts.py, imported, not edited); basket dates as the engine reads them (D19 weight-matrix dates minus the
skipped baskets of `_holding_weight_sources.csv`), first session on or after the availableDate.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
T16 = HERE.parent
AA = T16.parents[1]
sys.path.insert(0, str(T16))
sys.path.insert(0, str(AA / "analysis"))
import approved_data as ad  # noqa: E402
import spell_counts as S16  # noqa: E402   T16's Step 1 script (read-only reuse of its readers)

HM = "data/holdings_matrix/"
OUT = T16 / "logs" / "rev1" / "step_1_spell_counts.json"
REG = ("IN", "OUT-BUY", "OUT-SELL")


def e_par(st, g):
    """(e, gw) of 80-par for one decision."""
    if st == 1 or g == 0:
        return 1.0, (0.8 if g else 0.2)
    return 0.0, 0.8


def e_orig80(st, g):
    return (1.0, 0.8 if g else 0.2) if st == 1 else (0.0, 0.8 if g else 0.2)


def due(idx, T, tg):
    return [q for q in range(1, len(tg)) if idx[q] + 1 < T and (tg[q][0] != tg[q - 1][0] or (tg[q][0] < 1 and tg[q][1] != tg[q - 1][1]))]


def basket_sessions(p, cal):
    wm = pd.read_csv(ad.require(HM + f"{p}_holding_weight_matrix.csv"), index_col=0, usecols=[0])
    eff = pd.to_datetime(wm.index)
    src = pd.read_csv(ad.require(HM + f"{p}_holding_weight_sources.csv"))
    skipped = set(pd.to_datetime(src.loc[src["source"] == "csv_only_skipped", "rebalance_date"]))
    eff = pd.DatetimeIndex(sorted(d for d in eff if d not in skipped))
    b = np.searchsorted(cal.values, eff.values)
    return sorted({int(i) for i in b if 0 < i < len(cal)})


def summary(p, cal, idx, st, g):
    T = len(cal)
    reg = [0 if s else (1 if gg else 2) for s, gg in zip(st, g)]
    par = [e_par(s, gg) for s, gg in zip(st, g)]
    orig = [e_orig80(s, gg) for s, gg in zip(st, g)]
    dpar = due(idx, T, par)
    dorig = due(idx, T, orig)
    # which decision's target is held on session t: decision j from session idx[j]+1 (decision 0 from T0) to idx[j+1] inclusive
    held = np.zeros(T, dtype=int)
    for j in range(len(idx)):
        a = 0 if j == 0 else idx[j] + 1
        b = idx[j + 1] if j + 1 < len(idx) else T - 1
        held[a:b + 1] = reg[j]
    bs = basket_sessions(p, cal)
    par_due_sessions = {idx[q] + 1 for q in dpar}
    by_reg = {REG[r]: sum(1 for t in bs if held[t] == r) for r in range(3)}
    # basket changes on a session of an 80-par regime trade are one trade (T16 2.2 item 6), so they are not separate basket trades
    par_basket_trades = [t for t in bs if held[t] in (0, 2) and t not in par_due_sessions]
    # held regime of 80-par before the trade session also matters: a basket event on a session where par holds e = 1 before any trade on it
    trans = {"IN->OUT-SELL": 0, "OUT-SELL->IN": 0, "OUT-BUY->OUT-SELL": 0, "OUT-SELL->OUT-BUY": 0, "IN->OUT-BUY": 0, "OUT-BUY->IN": 0}
    for q in range(1, len(reg)):
        if reg[q] != reg[q - 1]:
            trans[f"{REG[reg[q - 1]]}->{REG[reg[q]]}"] += 1
    par_weeks = sum(1 for r in reg if r != 1)
    ob_spells = [c for v, c in S16.runs(reg) if v == 1]
    return {"start": str(cal[0].date()), "end": str(cal[-1].date()), "sessions": T, "weeks": len(reg),
            "weeks_IN": reg.count(0), "weeks_OUT_BUY": reg.count(1), "weeks_OUT_SELL": reg.count(2),
            "weeks_80par_holds_parent": par_weeks, "weeks_80orig_holds_parent": reg.count(0),
            "OUT_BUY_spells": len(ob_spells), "OUT_BUY_lengths": ob_spells,
            "regime_transitions": trans, "untraded_IN_OUTSELL_transitions": trans["IN->OUT-SELL"] + trans["OUT-SELL->IN"],
            "trades_due_80par": len(dpar), "trades_due_80orig": len(dorig),
            "trade_sessions_80par": [str(cal[idx[q] + 1].date()) for q in dpar],
            "basket_changes_in_window": len(bs), "basket_changes_by_held_regime": by_reg,
            "basket_trades_80par": len(par_basket_trades), "basket_trades_80par_inside_OUT_SELL": sum(1 for t in par_basket_trades if held[t] == 2),
            "basket_sessions_inside_OUT_SELL": [str(cal[t].date()) for t in bs if held[t] == 2]}


def main():
    for rel in S16.FILES.values():
        ad.require(rel)
    ad.guard_window(S16.FILES["SC100"], S16.SC_USABLE_FROM)
    ad.guard_window(S16.FILES["SC100_w2"], S16.SC_USABLE_FROM)
    sig = S16.read_sig(S16.FILES)
    sig2 = S16.read_sig({n: S16.FILES[n + "_w2"] for n in S16.INDICES})

    def gold(key):
        gm = pd.read_excel(AA / S16.FILES[key], parse_dates=["Date"])
        s = gm.dropna(subset=["SIGN"]).set_index("Date")["SIGN"].sort_index()
        return s[~s.index.duplicated(keep="last")]
    g1, g2 = gold("gold_w1"), gold("gold_w2")
    END2 = min(max(s_.index.max() for s_ in sig2.values()), g2.index.max(), S16.W2_END)
    assert END2 == S16.W2_END, END2
    out = {"rule": "80-par: IN parent; OUT-BUY GOLDBEES 0.8 / cash 0.2; OUT-SELL parent (e = 1), drifting, traded only at parent rebalances", "END_W2": str(END2.date()),
           "w1": {}, "w2": {}, "t16_step1": "tests/T16/logs/step_1_spell_counts.json (the T16 rules' counts; unchanged)"}
    cal1_all = pd.DatetimeIndex(sorted(pd.to_datetime(pd.read_csv(AA / S16.FILES["cal_w1"])["date"])))
    for name, start in (("full", S16.W1_T0), ("r3", S16.W1_R3)):
        cal = cal1_all[(cal1_all >= start) & (cal1_all <= S16.W1_END)]
        c, idx, st, g, B = S16.regimes(cal, sig, g1, S16.W1_END)
        out["w1"][name] = {p: summary(p, c, idx, st, g) for p in S16.PARENTS}
    for p in S16.PARENTS:
        cal_all = S16.read_pub_dates(p)
        cal = cal_all[cal_all <= END2]
        out["w2"][p] = {"full": summary(p, *S16.regimes(cal, sig2, g2, END2)[:4]),
                        "live": summary(p, *S16.regimes(cal[cal >= S16.W2_LIVE], sig2, g2, END2)[:4])}
    # the regime counts must equal T16 Step 1's
    s16 = json.loads((T16 / "logs" / "step_1_spell_counts.json").read_text(encoding="utf-8"))
    chk = []
    for p in S16.PARENTS:
        for mine, ref in ((out["w1"]["full"][p], s16["w1"]["full"]), (out["w1"]["r3"][p], s16["w1"]["r3"]), (out["w2"][p]["full"], s16["w2"][p]["full"]), (out["w2"][p]["live"], s16["w2"][p]["live"])):
            chk.append(all(mine[k] == ref[k] for k in ("weeks", "sessions", "weeks_IN", "weeks_OUT_BUY", "weeks_OUT_SELL"))
                       and mine["trades_due_80orig"] == ref["rules"]["80-orig"]["trades_from_regime_gold_and_B_changes"])
    out["equal_to_t16_step1"] = bool(all(chk))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for lab, x in [(f"W1 full {p}", out["w1"]["full"][p]) for p in S16.PARENTS] + [(f"W1 R3 {p}", out["w1"]["r3"][p]) for p in S16.PARENTS[:1]] + \
                  [(f"W2 full {p}", out["w2"][p]["full"]) for p in S16.PARENTS] + [(f"W2 live {p}", out["w2"][p]["live"]) for p in S16.PARENTS]:
        print(f"{lab}: {x['start']} -> {x['end']}, {x['weeks']} decisions; IN {x['weeks_IN']} OB {x['weeks_OUT_BUY']} OS {x['weeks_OUT_SELL']}; 80-par holds the parent {x['weeks_80par_holds_parent']} wk; "
              f"OB spells {x['OUT_BUY_spells']}; untraded IN<->OS {x['untraded_IN_OUTSELL_transitions']}; trades 80-par {x['trades_due_80par']} (80-orig {x['trades_due_80orig']}); "
              f"baskets {x['basket_changes_in_window']} {x['basket_changes_by_held_regime']}, 80-par basket trades {x['basket_trades_80par']} ({x['basket_trades_80par_inside_OUT_SELL']} inside OUT-SELL)")
    print("transitions W1:", out["w1"]["full"]["SCMO_0003"]["regime_transitions"])
    print("transitions W2 0003:", out["w2"]["SCMO_0003"]["full"]["regime_transitions"])
    print("equal to T16 Step 1:", out["equal_to_t16_step1"])
    return 0 if out["equal_to_t16_step1"] else 1


if __name__ == "__main__":
    sys.exit(main())
