# -*- coding: utf-8 -*-
"""Frozen stock selection (PLAN section 4). Reads the basket weights and the stock list of the price file, no price value.

Group A  = the 8 stocks held in the most of SCMO_0003's 52 baskets (ties: mean weight over all baskets, then name),
           with bars on >= 99.5% of the window's sessions and a last bar on or after 2026-11-20.
Group B  = control: 8 stocks drawn at random (numpy default_rng(SEED)) from the stocks with the same bar coverage
           that are not in group A.
"""
import sys
sys.modules["numexpr"] = None
import numpy as np
import pandas as pd
from pathlib import Path

import sd_data as D

SEED = 20261207


def main():
    w = pd.read_csv(D.AA / D.WEIGHTS, index_col=0).fillna(0)
    c = pd.read_csv(D.AA / D.COLUMNS).set_index("stock")
    px = D.read_stock_daily_all()[["date", "stock"]]
    sess = px["date"].nunique()
    g = px.groupby("stock")["date"].agg(["count", "max"])
    ok = g[(g["count"] >= 0.995 * sess) & (g["max"] >= pd.Timestamp(D.END))].index
    held = (w > 0).sum()
    t = pd.DataFrame({"held": held, "mean_w_all": w.mean()}).loc[[s for s in w.columns if s in ok]]
    t = t.reset_index().rename(columns={"index": "stock"}).sort_values(["held", "mean_w_all", "stock"], ascending=[False, False, True])
    A = t.head(8)["stock"].tolist()
    pool = sorted(set(ok) - set(A))
    rng = np.random.default_rng(SEED)
    B = sorted(rng.choice(pool, size=8, replace=False).tolist())
    rows = []
    for g_, lst in (("A_most_held", A), ("B_random_control", B)):
        for s in lst:
            rows.append({"group": g_, "stock": s, "name": c.loc[s, "name"] if s in c.index else "",
                         "baskets_held": int(held.get(s, 0)),
                         "mean_weight_all_baskets": float(w[s].mean()) if s in w.columns else np.nan})
    out = pd.DataFrame(rows)
    out.to_csv(D.ROOT / "data" / "stocks.csv", index=False)
    print(out.to_string())
    print("sessions in window:", sess, "eligible stocks:", len(ok), "pool for B:", len(pool))


if __name__ == "__main__":
    main()
