"""Q1 figure: volatility, zero-change share and rank under each metric, per market.

Usage (from the project root, after python -m src.q1_volatility):
    python -m src.plots_q1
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


def plot_q1(table: pd.DataFrame):
    """Return the figure, most volatile market at the top."""
    if table.empty:
        raise DataLoadError("The Q1 table is empty")
    t = table.sort_values("mean_abs_pct")
    y = np.arange(len(t))
    fig, axes = plt.subplots(1, 3, sharey=True, figsize=(13, max(4, 0.28 * len(t) + 1.8)),
                             gridspec_kw={"width_ratios": [1.2, 1, 1]})

    ax = axes[0]
    ax.barh(y, t["mean_abs_pct"], height=0.7, color=BLUE)
    ax.set_title("Mean absolute change")
    ax.set_xlabel("% between paired observations")
    ax.set_yticks(y, [f"{m} ({n:,})" for m, n in zip(t["market"], t["n_pairs"])])

    ax = axes[1]
    ax.barh(y, 100 * t["zero_share"], height=0.7, color=ORANGE)
    ax.set_title("Pairs with no change")
    ax.set_xlabel("% of the market's pairs")

    ax = axes[2]
    for col, marker, color, label in (("rank_mean_abs_pct", "o", BLUE, "Mean"),
                                      ("rank_winsorised", "x", INK, "Winsorised"),
                                      ("rank_standardised", "D", ORANGE, "Commodity-standardised")):
        ax.scatter(t[col], y, marker=marker, s=28, color=color, label=label,
                   facecolors="none" if marker == "D" else color)
    ax.set_title("Rank under each metric")
    ax.set_xlabel("1 = most volatile")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.8 / fig.get_figheight()),
              ncols=3, frameon=False, fontsize=8)

    for ax in axes:
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    axes[0].set_ylim(-0.7, len(t) - 0.3)
    fig.suptitle("Q1: which markets have the most volatile prices, 2022 to 2025?")
    fig.text(0.01, 0.005, "Market (number of pairs). 11 fixed commodities.", fontsize=8, color=INK)
    fig.tight_layout(rect=(0, 0.02, 1, 0.98))
    return fig


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Draw the Q1 figure")
    ap.add_argument("--input", default="data/q1_volatility.csv")
    ap.add_argument("--output", default="figures/q1_volatility.png")
    a = ap.parse_args()
    if not Path(a.input).exists():
        raise SystemExit(f"{a.input} not found (run python -m src.q1_volatility first)")
    figure = plot_q1(pd.read_csv(a.input))
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(a.output, dpi=200)
    print(f"Saved: {a.output}")