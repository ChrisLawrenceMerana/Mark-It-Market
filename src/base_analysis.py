"""Shared base for the analysis: load the refined data, apply exclusions, build Q1 pairs.

A *Q1 pair* is two consecutive priced observations of the same (market,
commodity_series) that are at most ``MAX_GAP_DAYS`` calendar days apart, for
the fixed commodity set, with both dates inside ``Q1_YEARS``.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.loading import DataLoadError, SchemaError

SERIES_KEY = ["market", "commodity_series"]
REQUIRED_COLUMNS = ["date"] + SERIES_KEY + ["price_mid"]

# The series priced in every year 2022-2025 with the most observations.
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
Q1_YEARS = (2022, 2025)  # inclusive
MAX_GAP_DAYS = 3         # bridges a weekend (Friday to Monday)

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