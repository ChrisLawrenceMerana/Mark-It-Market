"""Q1: which NCR markets have the most volatile prices (September 2021 - December 2025)?

Per market, over the pairs from ``src.analysis_base.q1_pairs``:
    mean_abs_pct    mean absolute % change in the midpoint (the main metric)
    zero_share      share of pairs with no change at all
    winsorised      same mean after capping changes at a pooled percentile
    standardised    mean of (change / that commodity's pooled mean change);
                    1.0 = typical for the commodities the market reports
Markets with fewer than ``MIN_PAIRS`` pairs are left out of the ranking.

Usage (from the project root):
    python -m src.q1_volatility
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis_base import (MAX_GAP_DAYS, apply_exclusions, check_fixed_commodities,
                               load_refined, q1_pairs, suspect_date_report)
from src.loading import DataLoadError

logger = logging.getLogger(__name__)

MIN_PAIRS = 500
WINSOR_Q = 0.99
METRICS = ["mean_abs_pct", "winsorised", "standardised"]


def volatility(pairs: pd.DataFrame, min_pairs: int = MIN_PAIRS,
               winsor_q: float = WINSOR_Q) -> pd.DataFrame:
    """One row per eligible market, most volatile (by mean_abs_pct) first.

    The winsorising cap and the commodity means use all pairs, including those
    of markets that are later dropped for having too few.
    """
    cap = pairs["abs_pct"].quantile(winsor_q)
    commodity_mean = pairs.groupby("commodity_series")["abs_pct"].transform("mean")
    p = pairs.assign(
        zero=np.isclose(pairs["abs_pct"], 0),
        winsorised=pairs["abs_pct"].clip(upper=cap),
        standardised=pairs["abs_pct"] / commodity_mean.where(commodity_mean > 0),
    )
    t = p.groupby("market").agg(
        n_pairs=("abs_pct", "size"), n_commodities=("commodity_series", "nunique"),
        mean_abs_pct=("abs_pct", "mean"), zero_share=("zero", "mean"),
        winsorised=("winsorised", "mean"), standardised=("standardised", "mean"))
    t = t[t["n_pairs"] >= min_pairs].reset_index()
    for m in METRICS:
        t[f"rank_{m}"] = t[m].rank(ascending=False, method="min").astype(int)
    return t.sort_values(["mean_abs_pct", "market"], ascending=[False, True]).reset_index(drop=True)


def rank_agreement(table: pd.DataFrame) -> pd.DataFrame:
    """Spearman correlation between the metric variants (Pearson on ranks)."""
    return table[METRICS].rank().corr()


def gap_sensitivity(data: pd.DataFrame, gaps=(1, 3, 7), min_pairs: int = MIN_PAIRS) -> pd.DataFrame:
    """Rank correlation of mean_abs_pct under other gap limits against the default."""
    def means(gap):
        return volatility(q1_pairs(data, max_gap_days=gap), min_pairs).set_index("market")["mean_abs_pct"]

    base = means(MAX_GAP_DAYS)
    rows = []
    for gap in gaps:
        other = means(gap)
        both = pd.concat([base, other], axis=1, join="inner")
        ranks = both.rank()
        rows.append({"max_gap_days": gap, "markets_compared": len(both),
                     "spearman_vs_default": ranks.iloc[:, 0].corr(ranks.iloc[:, 1])})
    return pd.DataFrame(rows)


def run_q1(input_path="data/clean_markets_v2.csv", out_dir="data", min_pairs: int = MIN_PAIRS):
    """Compute the Q1 table and sensitivity checks and save them."""
    refined = load_refined(input_path)
    data = apply_exclusions(refined, exclude_suspect_dates=True)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    suspect_date_report(refined).to_csv(out / "suspect_dates_review.csv", index=False)
    gaps_in_set = check_fixed_commodities(data)
    if not gaps_in_set.empty:
        logger.warning("Fixed commodity set is not priced in every year of the Q1 window: %s",
                       gaps_in_set.to_dict("records"))
    pairs = q1_pairs(data)
    table = volatility(pairs, min_pairs)
    if table.empty:
        raise DataLoadError(f"No market has at least {min_pairs} pairs")
    agreement, gaps = rank_agreement(table), gap_sensitivity(data, min_pairs=min_pairs)
    logger.info("Q1: %d pairs, %d of %d markets have >= %d",
                len(pairs), len(table), pairs["market"].nunique(), min_pairs)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "q1_volatility.csv", index=False)
    agreement.to_csv(out / "q1_rank_agreement.csv")
    gaps.to_csv(out / "q1_gap_sensitivity.csv", index=False)
    return table, agreement, gaps


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Q1: market price volatility")
    ap.add_argument("--input", default="data/clean_markets_v2.csv")
    ap.add_argument("--out-dir", default="data")
    ap.add_argument("--min-pairs", type=int, default=MIN_PAIRS)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    t, agr, g = run_q1(a.input, a.out_dir, a.min_pairs)
    print(t.round(3).to_string(index=False))
    print("\nRank agreement (Spearman)\n" + agr.round(3).to_string())
    print("\nGap limit sensitivity\n" + g.round(3).to_string(index=False))