from __future__ import annotations

import argparse
import logging
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

CELL = ["date", "commodity_series"]
REQUIRED_COLUMNS = CELL + ["market", "price_mid"]
MIN_MARKETS = 10
RESULT_COLUMNS = [
    "market", "n_cells", "mean_ratio",
    "cheapest_share", "priciest_share", "expected_share",
    "cheapest_vs_expected", "priciest_vs_expected",
]


def prepare(df: pd.DataFrame, exclude_outliers: bool = True) -> pd.DataFrame:
    """Return the priced rows used by Q2, checking one row per market per cell.

    Rows without a ``price_mid`` are dropped. Rows with ``outlier_flag`` are
    dropped by default (the same rule as ``src.merge.monthly_prices``).
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Q2 input is missing column(s): {missing}")
    keep = df["price_mid"].notna()
    if exclude_outliers and "outlier_flag" in df.columns:
        keep &= ~df["outlier_flag"].astype("boolean").fillna(False).astype(bool)
    out = df.loc[keep, REQUIRED_COLUMNS].reset_index(drop=True)
    # (low + high) / 2 can differ in the last bit for equal midpoints; round so ties stay ties.
    out["price_mid"] = out["price_mid"].astype(float).round(6)
    if out[CELL + ["market"]].isna().any().any():
        raise SchemaError("Q2 input has missing date, commodity_series or market")
    if out.duplicated(CELL + ["market"]).any():
        raise SchemaError("Q2 input has more than one row per (date, commodity_series, market)")
    if (out["price_mid"] <= 0).any():
        raise SchemaError("Q2 input has non-positive price_mid values")
    return out


def encode(d: pd.DataFrame):
    """Turn a prepared frame into integer cell codes, market codes and prices."""
    cell = d.groupby(CELL, sort=False).ngroup().to_numpy(dtype=np.int64)
    market, names = pd.factorize(d["market"], sort=True)
    return cell, market.astype(np.int64), d["price_mid"].to_numpy(dtype=np.float64), np.asarray(names)


def q2_kernel(cell, market, price, n_markets: int, min_markets: int = MIN_MARKETS):
    """Vectorised NumPy core of Q2.

    Args:
        cell: Integer cell code per row, covering 0..n_cells-1 with no gaps.
        market: Integer market code per row, in 0..n_markets-1.
        price: Positive, finite price per row.
        n_markets: Number of distinct markets.
        min_markets: Smallest cell size that is kept.

    Returns:
        Array of shape (n_markets, 5): n_cells, mean ratio, cheapest share,
        priciest share, expected share. Markets with no eligible cell have
        n_cells = 0 and NaN elsewhere.
    """
    out = np.full((n_markets, 5), np.nan)
    out[:, 0] = 0
    if price.size == 0:
        return out

    # Sort by cell, then price: each cell becomes a contiguous ascending block.
    order = np.lexsort((price, cell))
    cell, market, price = cell[order], market[order], price[order]
    size = np.bincount(cell)
    start = np.cumsum(size) - size
    low_mid = start + (size - 1) // 2
    high_mid = start + size // 2
    med = (price[low_mid] + price[high_mid]) / 2

    keep = size[cell] >= min_markets
    ratio = price / med[cell]
    is_min = price == price[start][cell]
    is_max = price == price[start + size - 1][cell]
    n_min = np.bincount(cell, weights=is_min)
    n_max = np.bincount(cell, weights=is_max)

    c, m = cell[keep], market[keep]
    count = np.bincount(m, minlength=n_markets)
    totals = [
        np.bincount(m, weights=w, minlength=n_markets)
        for w in (ratio[keep], is_min[keep] / n_min[c], is_max[keep] / n_max[c], 1 / size[c])
    ]
    seen = count > 0
    out[:, 0] = count
    for k, total in enumerate(totals, start=1):
        out[seen, k] = total[seen] / count[seen]
    return out