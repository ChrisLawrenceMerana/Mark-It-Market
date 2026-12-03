"""Q1: which NCR markets have the most volatile prices (2022-2025)?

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

from src.analysis_base import MAX_GAP_DAYS, apply_exclusions, load_refined, q1_pairs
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