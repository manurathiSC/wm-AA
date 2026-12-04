"""Build analysis/evidence/outsell_anatomy/outsell_anatomy.html from the evidence of
analysis/outsell_anatomy.py (run that first) and T16's inference page data.

Every number on the page comes from these files at build time; only the wording is typed.

    python analysis/outsell_anatomy.py && python analysis/outsell_anatomy_page.py
"""
import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

AA = Path(__file__).resolve().parents[1]
EV = AA / "analysis" / "evidence" / "outsell_anatomy"
INF = AA / "tests" / "T16" / "evidence" / "inference.html"
TPL = EV / "page_template.html"
OUT = EV / "outsell_anatomy.html"
NAME = {"Nifty100": "Nifty 100", "MC100": "Midcap 100", "SC100": "Smallcap 100"}


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 5)
    if isinstance(o, np.integer):
        return int(o)
    if o is pd.NA or (isinstance(o, float) and np.isnan(o)):
        return None
    return o


def bucket(name):
    t = pd.read_csv(EV / f"bucket_{name}.csv")
    return t.rename(columns={"b": "bucket"}).to_dict(orient="records")


def main():
    S = json.loads((EV / "summary.json").read_text())
    sp = pd.read_csv(EV / "outsell_spell_table.csv")
    sp["type"] = np.where(sp["fall"] > -0.01, "recovery", "fell")
    cols = ["spell", "first_decision", "start", "end", "weeks", "prev", "next", "entry_sells",
            "entry_binding_idx", "entry_binding_gap", "k_path", "exit_index", "dd_at_entry",
            "dd_at_exit", "deepest_dd_in_spell",
            "fall", "fall_sessions", "recovery", "ret", "next_ret", "next_sessions", "eq3_ret", "type", "sessions"]
    spells = sp[cols].replace({np.nan: None}).to_dict(orient="records")

    # session share of each regime per window, from the weekly spans (one book; regimes are shared)
    wk = pd.read_csv(EV / "weekly_spans.csv")
    wk = wk[wk.book == "SCMO_0003"]
    share = {}
    for wname, lo, hi in [("w1", "2014-09-01", "2019-01-02"), ("w2", "2019-01-02", "2026-12-31")]:
        x = wk[(wk.trade_date >= lo) & (wk.trade_date < hi)]
        share[wname] = (x.groupby("regime")["n"].sum() / x["n"].sum()).to_dict()

    # T16 inference page: created / repaired / felt drawdown by regime, mean of the four books
    t = INF.read_text(encoding="utf-8")
    i = t.index("const P = ") + len("const P = ")
    P, _ = json.JSONDecoder().raw_decode(t[i:])
    inf = {}
    for w in ["w1", "w2"]:
        inf[w] = {}
        for r in ["80-par", "hold_parent", "80-all"]:
            rows = [P["windows"][w]["books"][b]["dd"]["regime"][r] for b in P["windows"][w]["books"]]
            inf[w][r] = {g: {k: float(np.mean([x[g][k] for x in rows])) for k in ["created", "repaired", "felt"]}
                         for g in ["IN", "OUT-BUY", "OUT-SELL"]}
            inf[w][r]["os_repairs_more_books"] = int(sum(x["OUT-SELL"]["repaired"] > x["OUT-SELL"]["created"] for x in rows))
        # deepest falls of 80-par made mostly in OUT-SELL
        eps = []
        for b, bk in P["windows"][w]["books"].items():
            for e in bk["dd"]["episodes"]["80-par"]:
                main_reg = min(e["split"], key=lambda g: e["split"][g])
                eps.append({"book": b, "peak": e["peak"], "trough": e["trough"], "depth": e["depth"], "made_in": main_reg})
        inf[w]["episodes_80par"] = eps

    ddr = pd.read_csv(EV / "drawdown_by_regime.csv").groupby("regime").mean(numeric_only=True)
    ddr["session_share"] = ddr["sessions"] / ddr["sessions"].sum()
    D = {
        "t16": S["t16"], "long": S["long"], "rebuild": S["rebuild_check"], "long_overlap": S["long_overlap"],
        "spells": spells, "types": S["spell_types"], "after_exit": S["after_exit"],
        "buckets": {k: bucket(k) for k in ["k", "binding_gap", "wk_in_spell", "wk_to_exit", "entry_from", "exit_to",
                                           "binding_idx", "gap_moving", "k_W1", "k_W2", "binding_gap_W1",
                                           "binding_gap_W2", "wk_in_spell_W1", "wk_in_spell_W2"]},
        "dd": ddr.reset_index().to_dict(orient="records"),
        "trough_split": S["trough_split_by_book"],
        "share": share, "inf": inf,
    }
    html = TPL.read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(clean(D), separators=(",", ":"), allow_nan=False))
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
