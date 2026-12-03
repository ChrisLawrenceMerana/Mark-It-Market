"""Q3 figures: market x group heatmap, and rank correlations by slice.

Usage (from the project root, after python -m src.q3_robustness):
    python -m src.plots_q3
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm

from src.loading import DataLoadError

BLUE, ORANGE, INK, GRID = "#2a78d6", "#eb6834", "#333333", "#dddddd"


def plot_heatmap(heat: pd.DataFrame):
    """Heatmap of mean price ratio (1.0 = median). Masked cells are grey."""
    if heat.empty or heat.isna().all().all():
        raise DataLoadError("The heatmap table has no values")
    t = heat.loc[heat.mean(axis=1).sort_values().index]
    values = np.ma.masked_invalid(t.to_numpy(dtype=float))
    spread = max(float(np.abs(values - 1).max()), 0.01)
    cmap = matplotlib.colormaps["RdBu_r"].with_extremes(bad=GRID)
    fig, ax = plt.subplots(figsize=(3 + 1.3 * t.shape[1], max(4, 0.3 * len(t) + 2)))
    im = ax.imshow(values, cmap=cmap, aspect="auto",
                   norm=TwoSlopeNorm(1.0, 1 - spread, 1 + spread))
    ax.set_xticks(range(t.shape[1]), t.columns, rotation=30, ha="right")
    ax.set_yticks(range(len(t)), t.index)
    for (i, j), v in np.ndenumerate(t.to_numpy(dtype=float)):
        if np.isfinite(v):
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7,
                    color="white" if abs(v - 1) > 0.6 * spread else INK)
    fig.colorbar(im, ax=ax, label="price / cell median")
    ax.set_title("Price level by market and group\n(grey = under 30 days)")
    fig.tight_layout()
    return fig


def plot_correlations(comparisons: pd.DataFrame):
    """Dot chart of each slice's Spearman correlation with the overall ranking."""
    t = comparisons[comparisons["slice_a"] == "overall"]
    if t.empty:
        raise DataLoadError("No comparisons against the overall ranking")
    fig, axes = plt.subplots(1, 2, sharey=True, sharex=True,
                             figsize=(11, max(4, 0.4 * t["slice_b"].nunique() + 1.5)))
    order = list(dict.fromkeys(t["slice_b"]))
    for ax, q, title, color in zip(axes, ("Q1", "Q2"),
                                   ("Q1 volatility ranking", "Q2 price ranking"),
                                   (BLUE, ORANGE)):
        part = t[t["question"] == q].set_index("slice_b").reindex(order)
        y = np.arange(len(order))
        ax.scatter(part["spearman"], y, color=color, s=40, zorder=3)
        for yi, (rho, n) in enumerate(zip(part["spearman"], part["n"])):
            ax.text(1.08, yi, f"n={0 if pd.isna(n) else int(n)}", va="center", fontsize=8)
            if pd.isna(rho):
                ax.text(0, yi, "not enough data", va="center", ha="center", fontsize=8)
        ax.axvline(0, color=INK, linewidth=1)
        ax.grid(color=GRID)
        ax.set_xlim(-1.05, 1.28)
        ax.set_title(title)
        ax.set_xlabel("Spearman vs overall")
    axes[0].set_yticks(np.arange(len(order)), order)
    axes[0].invert_yaxis()
    fig.tight_layout()
    return fig


def run_plots(data_dir="data", out_dir="data"):
    """Read the Q3 tables and save both figures."""
    data_dir, out = Path(data_dir), Path(out_dir)
    paths = [data_dir / "q3_heatmap.csv", data_dir / "q3_rank_correlation.csv"]
    for p in paths:
        if not p.exists():
            raise DataLoadError(f"Not found: {p} (run python -m src.q3_robustness first)")
    out.mkdir(parents=True, exist_ok=True)
    for name, fig in (("q3_heatmap.png", plot_heatmap(pd.read_csv(paths[0], index_col=0))),
                      ("q3_rank_correlation.png", plot_correlations(pd.read_csv(paths[1])))):
        fig.savefig(out / name, dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Q3 figures")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="data")
    a = ap.parse_args()
    run_plots(a.data_dir, a.out_dir)
