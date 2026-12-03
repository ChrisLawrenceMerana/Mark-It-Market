"""Phase 4 figures: market coverage bar chart and yearly completeness/anomaly overview.

Usage (from the project root, after python -m src.diagnostics):
    python -m src.plots_coverage
    python -m src.plots_coverage --data-dir data --out-dir data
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

BLUE, ORANGE, GREY, INK, GRID = "#2a78d6", "#eb6834", "#9aa0a6", "#333333", "#e0e0e0"


def plot_market_coverage(market_df: pd.DataFrame, min_days: int = 100):
    """Horizontal bar chart of priced days per market with short-history threshold."""
    if market_df.empty:
        raise DataLoadError("The market quality table has no rows")

    t = market_df.sort_values("priced_days", ascending=True).reset_index(drop=True)
    colors = [ORANGE if d < min_days else BLUE for d in t["priced_days"]]

    fig, ax = plt.subplots(figsize=(10, max(5, 0.28 * len(t) + 1.8)))
    y = np.arange(len(t))
    ax.barh(y, t["priced_days"], color=colors, height=0.72, zorder=3)
    ax.axvline(min_days, color=INK, linestyle="--", linewidth=1.1, zorder=4,
               label=f"Short-history cutoff ({min_days} days)")

    max_days = max(int(t["priced_days"].max()), min_days)
    for yi, days in enumerate(t["priced_days"]):
        ax.text(days + max_days * 0.012, yi, f"{int(days)}", va="center", fontsize=7.5, color=INK)

    ax.set_yticks(y, t["market"], fontsize=8)
    ax.set_xlim(0, max_days * 1.12)
    ax.set_xlabel("Priced days (2021–2025)")
    ax.set_title("Bantay Presyo Market Coverage by Priced Days\n(orange = short-history < 100 days, blue = >= 100 days)")
    ax.grid(axis="x", color=GRID, zorder=0)
    ax.legend(loc="lower right", frameon=True)
    fig.tight_layout()
    return fig


def plot_yearly_completeness(year_df: pd.DataFrame):
    """Two-panel chart: yearly priced vs missing rows, and anomaly flag counts."""
    if year_df.empty:
        raise DataLoadError("The yearly missingness table has no rows")

    t = year_df.sort_values("year").reset_index(drop=True)
    years = t["year"].astype(str).tolist()
    x = np.arange(len(t))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6))

    # Panel 1: Stacked priced vs missing midpoint rows
    ax1.bar(x, t["priced_rows"], color=BLUE, width=0.55, label="Priced rows", zorder=3)
    ax1.bar(x, t["missing_mid_rows"], bottom=t["priced_rows"], color=GREY, width=0.55,
            label="Missing price_mid", zorder=3)
    for xi, (tot, pct) in enumerate(zip(t["total_rows"], t["missing_mid_pct"])):
        ax1.text(xi, tot + t["total_rows"].max() * 0.015, f"{pct:.1f}% miss",
                 ha="center", va="bottom", fontsize=8, color=INK)
    ax1.set_xticks(x, years)
    ax1.set_ylim(0, t["total_rows"].max() * 1.14)
    ax1.set_ylabel("Row count")
    ax1.set_title("Row Completeness by Year")
    ax1.grid(axis="y", color=GRID, zorder=0)
    ax1.legend(loc="upper left", frameon=True)

    # Panel 2: Outlier and suspect-date row counts
    w = 0.36
    ax2.bar(x - w / 2, t["outlier_rows"], width=w, color=ORANGE, label="Outlier flags (3x median)", zorder=3)
    ax2.bar(x + w / 2, t["suspect_date_rows"], width=w, color=INK, label="Suspect-date rows", zorder=3)
    top_anom = max(int(t["outlier_rows"].max()), int(t["suspect_date_rows"].max()), 1)
    for xi, (o_cnt, s_cnt) in enumerate(zip(t["outlier_rows"], t["suspect_date_rows"])):
        ax2.text(xi - w / 2, o_cnt + top_anom * 0.02, str(int(o_cnt)), ha="center", va="bottom", fontsize=8)
        ax2.text(xi + w / 2, s_cnt + top_anom * 0.02, str(int(s_cnt)), ha="center", va="bottom", fontsize=8)
    ax2.set_xticks(x, years)
    ax2.set_ylim(0, top_anom * 1.18)
    ax2.set_ylabel("Flagged row count")
    ax2.set_title("Anomaly & Suspect-Date Counts by Year")
    ax2.grid(axis="y", color=GRID, zorder=0)
    ax2.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return fig


def run_coverage_plots(data_dir: str | Path = "data", out_dir: str | Path = "data") -> None:
    """Read P4 diagnostic tables and save both coverage/completeness figures."""
    data_dir, out = Path(data_dir), Path(out_dir)
    mq_path = data_dir / "diag_market_quality.csv"
    yr_path = data_dir / "diag_missingness_by_year.csv"
    for p in (mq_path, yr_path):
        if not p.exists():
            raise DataLoadError(f"Not found: {p} (run python -m src.diagnostics first)")

    out.mkdir(parents=True, exist_ok=True)
    for name, fig in (
        ("p4_market_coverage.png", plot_market_coverage(pd.read_csv(mq_path))),
        ("p4_yearly_completeness.png", plot_yearly_completeness(pd.read_csv(yr_path))),
    ):
        fig.savefig(out / name, dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Phase 4 coverage and completeness figures")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="data")
    args = ap.parse_args()
    run_coverage_plots(args.data_dir, args.out_dir)
