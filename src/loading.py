"""Repeatable loading of the Bantay Presyo NCR market-level price files.

The yearly files come in three slightly different layouts (``price_min`` /
``price_max`` vs ``price_low`` / ``price_high``, optional ``city`` and
``available`` columns). This module harmonises them into one schema, checks
required fields and types, and logs what happened at each step.

Loading does NOT clean the data (no renaming of markets, no dedupe, no
zero-price recoding). Those steps belong in ``cleaning.py`` so that the
before-and-after evidence is easy to show.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# --- Schema ---------------------------------------------------------------

REQUIRED_COLUMNS = [
    "date", "market", "commodity", "unit", "price_low", "price_high",
]
OPTIONAL_COLUMNS = ["city", "available", "source_file"]
OUTPUT_COLUMNS = ["year", "file"] + REQUIRED_COLUMNS + OPTIONAL_COLUMNS
PRICE_COLUMNS = ["price_low", "price_high"]

# Alternative column names seen across years -> canonical name.
COLUMN_ALIASES = {
    "price_min": "price_low",
    "price_max": "price_high",
}

# Market-level file for each year (edit here if filenames change).
MARKET_FILES = {
    2021: "2021_market_prices.csv",
    2022: "2022_all_markets.csv",
    2023: "2023_all_markets.csv",
    2024: "2024_market_prices.csv",
    2025: "2025_merged_markets.csv",
}


# --- Errors ---------------------------------------------------------------

class DataLoadError(Exception):
    """Raised when a file is missing, empty or unreadable."""


class SchemaError(DataLoadError):
    """Raised when required columns are missing after harmonisation."""


# --- Single-file steps ----------------------------------------------------

def read_one(path: str | Path) -> pd.DataFrame:
    """Read one CSV as strings, with no type conversion yet.

    Args:
        path: Location of the CSV file.

    Returns:
        Raw DataFrame with every column as ``str`` (or NA).

    Raises:
        DataLoadError: If the file does not exist, is empty, or cannot be parsed.
    """
    path = Path(path)
    if not path.is_file():
        raise DataLoadError(f"File not found: {path}")
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=True, encoding="utf-8-sig")
    except pd.errors.EmptyDataError as exc:
        raise DataLoadError(f"File is empty: {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DataLoadError(f"Could not parse {path}: {exc}") from exc
    logger.info("Read %s: %d rows, %d columns", path.name, len(df), df.shape[1])
    return df
