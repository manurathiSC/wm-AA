"""T17 charts and summary (PLAN_v2 §6). Reads only the CSVs that analysis/t17_null.py wrote; writes
tests/T17/evidence/<run>/charts/<window>_<null>.png (four PNGs) and tests/T17/evidence/<run>/summary.md.

Colour: one sequential blue ramp (palette.md steps 150, 250, 600; the 5-95 and 25-75 bands and the
histograms) and text inks (Rule 2 in the primary text ink, hold-the-parent dashed in the secondary ink).
No categorical series, so the categorical validator does not apply.

CLI: python tests/T17/charts.py --run v2
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AA = Path(__file__).resolve().parents[2]
EVID = AA / "tests" / "T17" / "evidence"
BOOKS = ["SCMO_0003", "SCMO_0007", "SCMO_0010", "SCMO_0029"]
WINDOWS = ["w1", "w2"]
NULLS = {"A": "Null A: N4.10 on Rule 2's 1/0 series (random step-aside timing)",
         "B": "Null B: N4.10-g on the MAUc1 gold series (random gold timing, real switch)"}
WIN_LABEL = {"w1": "W1 2014-09-01 to 2019-01-02", "w2": "W2 2019-01-02 to 2026-11-20"}
COST = 20.8

# palette (palette.md, sequential blue + text tokens), light surface
BLUE_150, BLUE_250, BLUE_600 = "#b6d5f8", "#84b9f3", "#1757ac"
INK, INK2, SURFACE = "#191919", "#666666", "#ffffff"
RULE_KIND = {"growth": "growth of 100 (log scale)", "drawdown": "fall from previous high"}


def chart(run_dir: Path, win: str, nul: str, bands: pd.DataFrame, draws: pd.DataFrame, pct: pd.DataFrame, n_draws: int):
    fig, axes = plt.subplots(4, len(BOOKS), figsize=(4.2 * len(BOOKS), 11.5), facecolor=SURFACE, squeeze=False)
    fig.suptitle(f"{WIN_LABEL[win]} · {NULLS[nul]}\ncost {COST} bps round trip · {n_draws:,} draws · "
                 "bands are per-session percentiles of the draws (a fan, not the path of any one draw)",
                 fontsize=10, color=INK, y=0.995)
    for j, b in enumerate(BOOKS):
        bb = bands[(bands["book"] == b) & (bands["null"] == nul)]
        dates = pd.to_datetime(bb[bb["kind"] == "growth"]["date"])
        for i, kind in enumerate(["growth", "drawdown"]):
            ax = axes[i][j]
            k = bb[bb["kind"] == kind]
            ax.fill_between(dates, k["p5"], k["p95"], color=BLUE_150, lw=0, label="5-95 %")
            ax.fill_between(dates, k["p25"], k["p75"], color=BLUE_250, lw=0, label="25-75 %")
            ax.plot(dates, k["p50"], color=BLUE_600, lw=1, label="median")
            ax.plot(dates, k["rule2"], color=INK, lw=2, label="Rule 2 (80-par)")
            ax.plot(dates, k["hold_parent"], color=INK2, lw=1, ls="--", label="hold the parent")
            if kind == "growth":
                ax.set_yscale("log")
                ax.set_ylabel("growth of 100 (log)", fontsize=8)
            else:
                ax.set_ylabel("fall from previous high", fontsize=8)
                ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
            ax.set_title(f"{b} · {RULE_KIND[kind]}", fontsize=8, color=INK)
            ax.tick_params(labelsize=7)
            ax.grid(color="#e6e6e6", lw=0.6)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
        for i, stat, fmt in ((2, "cagr", "CAGR"), (3, "max_dd", "worst fall")):
            ax = axes[i][j]
            d = draws[(draws["book"] == b) & (draws["null"] == nul)][stat]
            row = pct[(pct["book"] == b) & (pct["null"] == nul) & (pct["stat"] == stat)].iloc[0]
            ax.hist(d * 100, bins=40, color=BLUE_250, edgecolor=SURFACE, lw=0.3)
            ax.axvline(row["rule2"] * 100, color=INK, lw=2)
            ax.axvline(row["null_median"] * 100, color=BLUE_600, lw=1, ls=":")
            ax.set_title(f"{b} · {fmt}: Rule 2 at percentile {row['percentile']:.1f}", fontsize=8, color=INK)
            ax.set_xlabel(f"{fmt} of the draws (%); line = Rule 2, dotted = null median", fontsize=7)
            ax.tick_params(labelsize=7)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
    axes[0][0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = run_dir / "charts" / f"{win}_{nul}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130, facecolor=SURFACE)
    plt.close(fig)
    return out


def table(pct: pd.DataFrame, nul: str) -> str:
    lines = ["| Book | W1 CAGR pctile | W1 worst-fall pctile | W2 CAGR pctile | W2 worst-fall pctile |", "|---|---|---|---|---|"]
    for b in BOOKS:
        cells = []
        for w in WINDOWS:
            for stat in ("cagr", "max_dd"):
                r = pct[(pct["window"] == w) & (pct["book"] == b) & (pct["null"] == nul) & (pct["stat"] == stat)].iloc[0]
                fmt = (lambda x: f"{x * 100:.2f}%")
                cells.append(f"**{r['percentile']:.1f}** (Rule 2 {fmt(r['rule2'])}; null median {fmt(r['null_median'])})")
        lines.append(f"| {b} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    run_dir = EVID / a.run
    pct_all, n_draws = [], None
    bands_all, draws_all = [], []
    for w in WINDOWS:
        d = run_dir / w
        pct = pd.read_csv(d / "percentiles.csv")
        pct["window"] = w
        pct_all.append(pct)
        bands = pd.read_csv(d / "curve_bands.csv")
        bands_all.append(bands)
        draws = pd.read_csv(d / "draws.csv")
        draws_all.append(draws)
        n_draws = int(pct["draws"].iloc[0])
        for nul in NULLS:
            chart(run_dir, w, nul, bands, draws, pct, n_draws)
    # the charts need per-window frames; the summary uses the combined percentile table
    pct_all = pd.concat(pct_all, ignore_index=True)
    lines = [f"# T17 summary: run `{a.run}`", "",
             f"Rule 2 (`80-par`), cost {COST} bps round trip, {n_draws:,} draws per null, window and book. "
             "Percentile = Rule 2's place among the draws (higher is better on both statistics; worst fall is negative, so a shallower fall is higher).",
             ""]
    for nul, label in NULLS.items():
        lines += [f"## {label}", "", table(pct_all, nul), ""]
    lines += [
        "Caveats (verbatim from PLAN_v2 §6):",
        "- \"Both windows were seen before Rule 2 was chosen (T16 rev1 was designed after T16's ledger). A high percentile here does not establish Rule 2; a low one shows it is not special.\"",
        "- \"Null A randomises the three-index switch and the gold signal together; Null B randomises the gold signal only, with the real switch.\"",
        "- \"9 (W1) and 11 (W2) step-aside spells: few events, so percentiles move a lot with one spell; the worst-fall percentile turns mostly on 2018 and March 2020.\"",
        "- \"Price return, no dividends; 20.8 bps a round trip; W1 parents are rebuilds with no published series to check them against.\"",
        "",
        "Step-aside weeks (null B draws, min / median / max) are in `percentiles.csv` (stat `step_aside_weeks`).",
        "Charts: `charts/<window>_<null>.png`, four in all.",
        "",
    ]
    (run_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {run_dir / 'summary.md'} and four PNGs in {run_dir / 'charts'}")


if __name__ == "__main__":
    main()
