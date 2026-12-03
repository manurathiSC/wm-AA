"""Build evidence/inference.html: a short, inference-first summary of T16 and T16 rev1.

Reads only T16's own evidence (evidence/rev1/{w1,w2}, which holds every T16 rule plus 80-par)
and writes one self-contained HTML page next to evidence/report.html. Nothing is typed by hand
except the wording of the conclusions; every number comes from the CSVs at build time.

Regime attribution follows evidence/regime_basis.md (E13 spans): decision j governs the
close-to-close returns from its trade session to the next decision's trade session, so the
return of session t belongs to the latest decision traded on or before session t-1.
Annualised = growth ** (252 / sessions) - 1.

    python tests/T16/build_inference_page.py
"""
import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
EV = HERE / "evidence"
SRC = EV / "rev1"
OUT = EV / "inference.html"
COST = 20.8
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
CURVE_RUNS = ["80-par", "80-all", "80-half", "80-orig", "hold_parent"]
TABLE_RUNS = ["80-par", "80-all", "80-half", "80-idx", "80-liq", "80-orig", "hold_parent"]
WINDOWS = {
    "w1": "W1 2014-09-01 → 2019-01-02 (rebuilt parents)",
    "w2": "W2 2019-01-02 → 2026-11-20 (published-NAV calendar)",
}
REGIMES = ["IN", "OUT-BUY", "OUT-SELL"]


def regime_per_session(dec, dates):
    """Regime held over the span ending at each session (by the convention above)."""
    d = dec.sort_values("trade_date")
    td = pd.to_datetime(d["trade_date"]).values
    rg = d["regime"].values
    s = pd.to_datetime(pd.Series(dates)).values
    # regime held at close of session i = latest decision with trade_date <= session i
    idx = np.searchsorted(td, s, side="right") - 1
    held = np.where(idx >= 0, rg[np.clip(idx, 0, None)], rg[0])
    return held


def build_window(w):
    nav = pd.read_csv(SRC / w / "daily_nav.csv")
    nav = nav[nav.cost_bps == COST]
    stats = pd.read_csv(SRC / w / "stats.csv")
    st = stats[stats.cost_bps == COST].set_index(["book", "run"])
    st0 = stats[stats.cost_bps == 0.0].set_index(["book", "run"])
    dec = pd.read_csv(SRC / w / "decisions.csv")
    led = pd.read_csv(SRC / w / "regime_ledger.csv")

    all_dates = sorted(nav.date.unique())
    out = {"label": WINDOWS[w], "dates": all_dates, "books": {}}
    for b in BOOKS:
        nb = nav[nav.book == b]
        piv = nb.pivot(index="date", columns="run", values="nav").reindex(all_dates)
        bdates = list(nb.date.unique())
        held = regime_per_session(dec[dec.book == b], bdates)
        held_full = pd.Series(held, index=bdates).reindex(all_dates)

        # curves (rounded; None where the book has no session yet)
        curves = {
            r: [None if pd.isna(v) else round(float(v), 5) for v in piv[r].values]
            for r in CURVE_RUNS
        }

        # whole-window statistics
        tstats = {}
        for r in TABLE_RUNS:
            row = st.loc[(b, r)]
            tstats[r] = {
                "cagr": row.cagr, "max_dd": row.max_dd, "calmar": row.calmar,
                "vol": row.vol, "trades": int(row.trades), "cost_paid": row.cost_paid,
                "end_nav": row.end_nav,
            }

        # regime decomposition from daily returns
        p = piv.loc[bdates]
        rets = p.pct_change().iloc[1:]
        reg = pd.Series(held[:-1], index=rets.index)  # span ending at t held since close t-1
        regstats = {}
        for g in REGIMES:
            m = (reg == g).values
            n = int(m.sum())
            regstats[g] = {"sessions": n, "rules": {}}
            for r in TABLE_RUNS:
                rr = rets[r].values[m]
                growth = float(np.prod(1 + rr)) if n else 1.0
                ann = growth ** (252 / n) - 1 if n else float("nan")
                # worst fall while in this regime (chained regime-only curve)
                curve = np.cumprod(1 + rr) if n else np.array([1.0])
                dd = float(np.min(curve / np.maximum.accumulate(np.r_[1.0, curve])[1:] - 1)) if n else 0.0
                regstats[g]["rules"][r] = {"growth": growth - 1, "ann": ann, "dd": min(dd, 0.0)}
        weeks = dec[dec.book == b]["regime"].value_counts().to_dict()
        for g in REGIMES:
            regstats[g]["weeks"] = int(weeks.get(g, 0))

        # OUT-SELL spell ledger
        sp = led[(led.book == b) & (led.level == "spell")].sort_values("spell_no")
        spells = [
            {
                "no": int(x.spell_no), "first": x.first_decision, "last": x.last_decision,
                "weeks": int(x.weeks), "from": x.entered_from, "to": x.exited_to,
                "parent": x.parent_return, "goldbees": x.goldbees_return, "cash": x.cash_return,
                "80-par": x["ret_80-par"], "80-all": x["ret_80-all"],
                "80-half": x["ret_80-half"], "80-orig": x["ret_80-orig"],
            }
            for _, x in sp.iterrows()
        ]
        ob = led[(led.book == b) & (led.level == "out_buy_spell")].sort_values("spell_no")
        obs = [
            {"no": int(x.spell_no), "first": x.first_decision, "last": x.last_decision,
             "weeks": int(x.weeks), "parent": x.parent_return, "goldbees": x.goldbees_return,
             "80-par": x["ret_80-par"], "hold_parent": x.ret_hold_parent}
            for _, x in ob.iterrows()
        ]

        # regime bands for shading: consecutive sessions with the same held regime
        bands = []
        cur, start = None, None
        for d, g in held_full.items():
            if pd.isna(g):
                continue
            if g != cur:
                if cur is not None:
                    bands.append([start, prev, cur])
                cur, start = g, d
            prev = d
        bands.append([start, prev, cur])

        out["books"][b] = {
            "curves": curves, "stats": tstats, "regimes": regstats,
            "spells": spells, "ob_spells": obs,
            "bands": [x for x in bands if x[2] != "IN"],
            "parent_cagr0": float(st0.loc[(b, "hold_parent")].cagr),
        }
    return out


def comparisons(data):
    """P1-P8 per window, recomputed from stats (headline cost) as a cross-check."""
    rows = {}
    spec = [("P1", "80-orig", "cagr"), ("P2", "80-orig", "max_dd"), ("P3", "80-half", "cagr"),
            ("P4", "80-half", "max_dd"), ("P5", "80-all", "cagr"), ("P6", "80-all", "max_dd"),
            ("P7", "hold_parent", "cagr"), ("P8", "hold_parent", "max_dd")]
    for w, d in data.items():
        rows[w] = {}
        for pid, comp, stat in spec:
            diffs = [d["books"][b]["stats"]["80-par"][stat] - d["books"][b]["stats"][comp][stat] for b in BOOKS]
            n = sum(x >= 0 if stat == "max_dd" else x > 0 for x in diffs)
            rows[w][pid] = {"vs": comp, "stat": stat, "diffs": diffs, "n": n}
    return rows


SPEC = [("P1", "80-orig", "cagr"), ("P2", "80-orig", "max_dd"), ("P3", "80-half", "cagr"),
        ("P4", "80-half", "max_dd"), ("P5", "80-all", "cagr"), ("P6", "80-all", "max_dd"),
        ("P7", "hold_parent", "cagr"), ("P8", "hold_parent", "max_dd")]
# T16_rev1.md 4.4, books passing P1..P8 per robustness run (cross-check of the recomputation)
EXPECT_ROBUST = {
    "w1": {"r1_0": "43404103", "r1_50": "43404203", "r2_liq": "43404103", "r3": "41304103",
           "r4_s1": "43203103", "r4_s2": "43404103", "r4_s3": "43414204", "r4_s4": "41404003",
           "r4_s5": "43424204", "r4_s6": "43404103", "r4_s7": "42404103", "r4_s8": "44404103"},
    "w2": {"r1_0": "41423044", "r1_50": "41423044", "r2_liq": "41423044", "r3": "41321044",
           "r4_s1": "41423044", "r4_s2": "41423044", "r4_s3": "41121044", "r4_s4": "41423044",
           "r4_s5": "41434044", "r4_s6": "41424044", "r4_s7": "41312144", "r4_s8": "41422044"},
}


def _count(s80par, comp):
    """s80par / comp: {(book, run): row}; returns books passing P1..P8."""
    out = []
    for _, c, st in SPEC:
        n = 0
        for b in BOOKS:
            d = s80par[(b, "80-par")][st] - comp[(b, c)][st]
            n += int(d >= 0) if st == "max_dd" else int(d > 0)
        out.append(n)
    return out


def robustness():
    res = {}
    for w in WINDOWS:
        s = pd.read_csv(SRC / w / "stats.csv")
        r = pd.read_csv(SRC / w / "robustness.csv")
        head = s[s.cost_bps == COST].set_index(["book", "run"]).to_dict("index")
        runs = {}
        for c, key in [(0.0, "r1_0"), (50.0, "r1_50")]:
            t = s[s.cost_bps == c].set_index(["book", "run"]).to_dict("index")
            runs[key] = _count(t, t)
        for v in r.variant.unique():
            t = r[(r.variant == v) & (r.cost_bps == COST)].set_index(["book", "run"]).to_dict("index")
            # R4 rows hold only the changed rule; its comparators are the headline's
            comp = t if (BOOKS[0], "80-orig") in t else head
            runs[v] = _count(t, comp)
        for k, e in EXPECT_ROBUST[w].items():
            assert "".join(map(str, runs[k])) == e, (w, k, runs[k], e)
        res[w] = runs
    return res


def main():
    data = {w: build_window(w) for w in WINDOWS}
    comp = comparisons(data)
    for w in comp:
        for p in comp[w].values():
            p["n"] = int(p["n"])
            p["diffs"] = [float(x) for x in p["diffs"]]
    robust = robustness()
    # cross-check against T16_rev1.md 4.1: W1 P1-P8 books 4,3,4,0,4,1,0,3 ; W2 4,1,4,2,3,0,4,4
    expect = {"w1": [4, 3, 4, 0, 4, 1, 0, 3], "w2": [4, 1, 4, 2, 3, 0, 4, 4]}
    for w, e in expect.items():
        got = [comp[w][f"P{i}"]["n"] for i in range(1, 9)]
        assert got == e, (w, got, e)
    payload = {"windows": data, "comparisons": comp, "robust": robust}
    tpl = (HERE / "inference_template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*__DATA__*/null", json.dumps(payload, separators=(",", ":"), allow_nan=False))
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1e6:.2f} MB); P1-P8 counts match T16_rev1.md 4.1")


if __name__ == "__main__":
    main()
