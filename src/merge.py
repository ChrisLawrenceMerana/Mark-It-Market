"""Merge refined market prices with the PSA CPI (NCR) and sanity-check the join.

Pipeline: refined daily prices -> monthly mean per (month, market, commodity)
-> join commodity to a CPI code via a committed mapping -> join CPI on (month, cpi_code).
Every join is many-to-one and checked: row count unchanged, unmapped commodities,
(month, code) pairs missing from the CPI, and key uniqueness.
"""
import logging

import pandas as pd

from src.loading import SchemaError

logger = logging.getLogger(__name__)

MAPPING_COLUMNS = ["commodity", "cpi_code", "analysis_group"]


class MergeCheckError(Exception):
    """A join check failed (row count, unmatched keys or cardinality)."""


def monthly_prices(df: pd.DataFrame, exclude_outliers: bool = True) -> pd.DataFrame:
    """Mean midpoint per (month, market, commodity), plus the number of priced days."""
    for col in ("date", "market", "commodity", "price_mid"):
        if col not in df.columns:
            raise SchemaError(f"monthly_prices needs column {col!r}")
    d = df.dropna(subset=["price_mid"])
    if exclude_outliers and "outlier_flag" in d.columns:
        d = d[~d["outlier_flag"].fillna(False).astype(bool)]
    d = d.assign(month=pd.to_datetime(d["date"]).dt.to_period("M").dt.to_timestamp())
    return (d.groupby(["month", "market", "commodity"], as_index=False)
              .agg(price=("price_mid", "mean"), n_days=("price_mid", "size")))
