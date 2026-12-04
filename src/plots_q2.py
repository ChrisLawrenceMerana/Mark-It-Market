"""Q2 figure: mean price ratio, and cheapest/priciest share against chance, per market.

Usage (from the project root, after python -m src.q2_prices):
    python -m src.plots_q2
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  
import numpy as np  
import pandas as pd  

from src.loading import DataLoadError  

BLUE, ORANGE, INK, GRID = "#2a78d6", "#eb6834", "#333333", "#dddddd"


Q2_NOTE = "Sep 2021 to Dec 2025; outlier rows and the 7 data-error dates excluded."


def plot_q2(table: pd.DataFrame, min_cells: int = 100, note: str = ""):
    """Return the figure. Markets with fewer than ``min_cells`` cells are left out."""
    t = table[table["n_cells"] >= min_cells].sort_values("mean_ratio", ascending=False)
    if t.empty:
        raise DataLoadError(f"No market has at least {min_cells} cells")
    y = np.arange(len(t))
    fig, axes = plt.subplots(1, 3, sharey=True, figsize=(13, max(4, 0.28 * len(t) + 1.8)),
                             gridspec_kw={"width_ratios": [1.2, 1, 1]})

    ax = axes[0]
    ax.hlines(y, 1, t["mean_ratio"], color=GRID, linewidth=2)
    ax.scatter(t["mean_ratio"], y, color=INK, s=30, zorder=3)
    ax.axvline(1, color=INK, linewidth=1)
    ax.set_title("Mean price / cell median")
    ax.set_xlabel("1.0 = at the median")
    ax.set_yticks(y, [f"{m} ({n:,})" for m, n in zip(t["market"], t["n_cells"])])

    limit = 100 * t[["cheapest_share", "priciest_share", "expected_share"]].to_numpy().max() * 1.08
    for ax, col, color, title in ((axes[1], "cheapest_share", BLUE, "Share of cells cheapest"),
                                  (axes[2], "priciest_share", ORANGE, "Share of cells priciest")):
        ax.barh(y, 100 * t[col], height=0.7, color=color, label="Observed")
        ax.scatter(100 * t["expected_share"], y, marker="|", s=110, linewidths=2,
                   color=INK, zorder=3, label="Expected (1/n)")
        ax.set_title(title)
        ax.set_xlabel("% of the market's cells (ties split)")
        ax.set_xlim(0, limit)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.8 / fig.get_figheight()),
                  ncols=2, frameon=False, fontsize=8)

    for ax in axes:
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    axes[0].set_ylim(-0.7, len(t) - 0.3)
    hidden = len(table) - len(t)
    fig.suptitle("Q2: which markets are cheapest and priciest?")
    footnote = (f"Market (number of cells). {hidden} market(s) with fewer than "
                f"{min_cells} cells not shown.")
    if note:
        footnote += f"  {note}"
    fig.text(0.01, 0.005, footnote, fontsize=8, color=INK)
    fig.tight_layout(rect=(0, 0.02, 1, 0.98))
    return fig


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Draw the Q2 figure")
    ap.add_argument("--input", default="data/q2_market_summary.csv")
    ap.add_argument("--output", default="figures/q2_markets.png")
    ap.add_argument("--min-cells", type=int, default=100)
    a = ap.parse_args()
    if not Path(a.input).exists():
        raise SystemExit(f"{a.input} not found (run python -m src.q2_prices first)")
    figure = plot_q2(pd.read_csv(a.input), a.min_cells, note=Q2_NOTE)
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(a.output, dpi=200)
    print(f"Saved: {a.output}")
