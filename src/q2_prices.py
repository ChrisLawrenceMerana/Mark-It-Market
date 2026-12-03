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


