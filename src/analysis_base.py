"""Shared base for the analysis: load the refined data, apply exclusions, build Q1 pairs.

A *Q1 pair* is two consecutive priced observations of the same (market,
commodity_series) that are at most ``MAX_GAP_DAYS`` calendar days apart, for
the fixed commodity set, with both dates inside the Q1 window
(``Q1_START`` to ``Q1_END``, i.e. September 2021 to December 2025).
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

SERIES_KEY = ["market", "commodity_series"]
REQUIRED_COLUMNS = ["date"] + SERIES_KEY + ["price_mid"]

# The series priced throughout the Q1 window (September 2021 - December 2025)
# with the most observations. ``check_fixed_commodities`` verifies that every
# series has priced rows in every calendar year of the window.
FIXED_COMMODITIES = (
    "Ampalaya",
    "Egg (Medium)",
    "Fresh Pork Kasim/Pigue",
    "Fresh Pork Liempo",
    "Fresh Whole Chicken",
    "Galunggong (Local)",
    "Red Onion (Local)",
    "Sugar (Washed)",
    "Tilapia",
    "Tomato",
    "Well-milled Rice (Local)",
)
# Q1 window, inclusive. The 2021 data begin in September 2021 (the CPI merge
# covers 52 months from Sep 2021), so the window opens on 1 Sep 2021.
Q1_START = "2021-09-01"
Q1_END = "2025-12-31"
Q3_YEARS = (2022, 2025)  # full calendar years used for Q3's per-year slices (2021 is partial)
MAX_GAP_DAYS = 3         # bridges a weekend (Friday to Monday)

# Dates where prices appear under the wrong commodity (e.g. egg prices under
# Ampalaya). Found by inspecting the data. These are DATA ERRORS (the prices
# are valid numbers attached to the wrong commodity, consistent with PDF column
# misalignment in the source file), so every analysis (Q1, Q2, Q3) excludes
# them. The excluded rows are listed by suspect_date_report for transparency.
SUSPECT_DATES = ("2022-11-28", "2022-12-28", "2022-12-29", "2022-12-30",
                 "2024-09-03", "2025-09-26", "2025-11-04")


def load_refined(path="data/clean_markets_v2.csv") -> pd.DataFrame:
    """Read the refined data written by ``src.refine``."""
    path = Path(path)
    if not path.exists():
        raise DataLoadError(f"Refined data not found: {path} (run run_pipeline.py first)")
    df = pd.read_csv(path, parse_dates=["date"], low_memory=False)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Refined data is missing column(s): {missing}")
    return df


def apply_exclusions(df: pd.DataFrame, exclude_outliers: bool = True,
                     exclude_suspect_dates: bool = False) -> pd.DataFrame:
    """Keep priced rows and validate the result.

    Args:
        df: Refined table with ``date``, the series key and ``price_mid``.
        exclude_outliers: Drop rows with ``outlier_flag`` set.
        exclude_suspect_dates: Also drop every row dated in
            :data:`SUSPECT_DATES`, which are known data errors (default
            False so that callers can still inspect those dates; the Q1, Q2
            and Q3 runs all pass True).

    Returns:
        Filtered copy with a unique (date, market, commodity_series) key.

    Raises:
        SchemaError: If columns are missing or the key/price checks fail.
    """

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Input is missing column(s): {missing}")
    keep = df["price_mid"].notna()
    if exclude_outliers and "outlier_flag" in df.columns:
        keep &= ~df["outlier_flag"].astype("boolean").fillna(False).astype(bool)
    if exclude_suspect_dates:
        on_suspect = pd.to_datetime(df["date"]).isin(pd.to_datetime(list(SUSPECT_DATES)))
        n_flagged = int((keep & on_suspect).sum())
        if n_flagged:
            logger.info(
                "Excluded %d priced row(s) on %d suspect date(s) (data errors); "
                "see suspect_date_report()", n_flagged,
                df.loc[on_suspect, "date"].nunique())
        keep &= ~on_suspect
    out = df.loc[keep].copy()
    out["price_mid"] = out["price_mid"].astype(float).round(6)  # equal midpoints stay equal
    if out[["date"] + SERIES_KEY].isna().any().any():
        raise SchemaError("Input has missing date, market or commodity_series")
    if out.duplicated(["date"] + SERIES_KEY).any():
        raise SchemaError("More than one row per (date, market, commodity_series)")
    if (out["price_mid"] <= 0).any():
        raise SchemaError("Input has non-positive price_mid values")
    return out.reset_index(drop=True)


def q1_pairs(df: pd.DataFrame, commodities=FIXED_COMMODITIES, start=Q1_START,
             end=Q1_END, max_gap_days: int = MAX_GAP_DAYS) -> pd.DataFrame:
    """Day-to-day pairs from data that has been through :func:`apply_exclusions`.

    Only rows dated from ``start`` to ``end`` (inclusive) are used, so both
    dates of every pair lie inside the window.

    Returns one row per pair with prev_date, date, gap_days, prev_mid,
    price_mid and abs_pct (absolute % change in the midpoint).
    """
    keep = (df["commodity_series"].isin(commodities)
            & (df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end)))
    d = df.loc[keep, REQUIRED_COLUMNS].sort_values(SERIES_KEY + ["date"])
    g = d.groupby(SERIES_KEY, sort=False)
    d = d.assign(prev_date=g["date"].shift(), prev_mid=g["price_mid"].shift())
    d["gap_days"] = (d["date"] - d["prev_date"]).dt.days
    d = d[d["gap_days"] <= max_gap_days].copy()
    d["gap_days"] = d["gap_days"].astype(int)
    d["abs_pct"] = (d["price_mid"] / d["prev_mid"] - 1).abs() * 100
    cols = SERIES_KEY + ["prev_date", "date", "gap_days", "prev_mid", "price_mid", "abs_pct"]
    return d[cols].reset_index(drop=True)


def check_fixed_commodities(df: pd.DataFrame, commodities=FIXED_COMMODITIES,
                            start=Q1_START, end=Q1_END) -> pd.DataFrame:
    """Check that every fixed commodity is priced in every year of the Q1 window.

    Args:
        df: Data that has been through :func:`apply_exclusions`.
        commodities: The fixed commodity set.
        start, end: The Q1 window.

    Returns:
        One row per (commodity_series, year) that has NO priced row, with
        columns ``commodity_series`` and ``year``. Empty if the set is valid.
    """
    d = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]
    years = range(pd.Timestamp(start).year, pd.Timestamp(end).year + 1)
    seen = set(zip(d["commodity_series"], d["date"].dt.year))
    rows = [{"commodity_series": c, "year": y} for c in commodities for y in years
            if (c, y) not in seen]
    return pd.DataFrame(rows, columns=["commodity_series", "year"])


def suspect_date_report(df: pd.DataFrame) -> pd.DataFrame:
    """List the rows on :data:`SUSPECT_DATES` for transparency (they are excluded as data errors).

    Args:
        df: Refined table with ``date``, ``market``, ``commodity_series`` and
            ``price_mid``.

    Returns:
        One row per (date, commodity_series) with ``rows``, ``markets``,
        ``mean_price_mid`` and ``status`` (always ``"excluded - data error"``).
        Empty (with the same columns) if no suspect date is present.
    """
    cols = ["date", "commodity_series", "rows", "markets", "mean_price_mid", "status"]
    d = df[pd.to_datetime(df["date"]).isin(pd.to_datetime(list(SUSPECT_DATES)))]
    d = d.dropna(subset=["price_mid"])
    if d.empty:
        return pd.DataFrame(columns=cols)
    out = (d.groupby(["date", "commodity_series"], as_index=False)
             .agg(rows=("price_mid", "size"), markets=("market", "nunique"),
                  mean_price_mid=("price_mid", "mean")))
    out["status"] = "excluded - data error"
    return out[cols]
