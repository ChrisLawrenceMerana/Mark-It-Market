"""Merge refined market prices with the PSA CPI (NCR) and sanity-check the join.

Pipeline: refined daily prices -> monthly mean per (month, market, commodity)
-> join commodity to a CPI code via a committed mapping -> join CPI on (month, cpi_code).
Every join is many-to-one and checked: row count unchanged, unmapped commodities,
(month, code) pairs missing from the CPI, and key uniqueness.
"""
import logging
from pathlib import Path

import pandas as pd

from src.loading import DataLoadError, SchemaError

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


def load_mapping(path, cpi: pd.DataFrame) -> pd.DataFrame:
    """Read the commodity -> CPI mapping and validate it against the loaded CPI."""
    path = Path(path)
    if not path.exists():
        raise DataLoadError(f"Mapping file not found: {path}")
    m = pd.read_csv(path, dtype={"cpi_code": str})
    missing = [c for c in MAPPING_COLUMNS if c not in m.columns]
    if missing:
        raise SchemaError(f"Mapping is missing column(s): {missing}")
    if m["commodity"].duplicated().any():
        raise SchemaError(f"Duplicate commodities in mapping: {m.loc[m.commodity.duplicated(), 'commodity'].tolist()}")
    unknown = sorted(set(m["cpi_code"]) - set(cpi["cpi_code"]))
    if unknown:
        raise SchemaError(f"Mapping uses CPI codes not present in the CPI data: {unknown}")
    return m
