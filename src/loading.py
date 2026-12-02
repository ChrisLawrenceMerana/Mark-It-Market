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


def harmonise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardise column names and add missing optional columns as NA.

    Names are stripped and lower-cased, then aliases such as ``price_min`` are
    mapped to ``price_low``. Optional columns that are absent are added as NA.

    Args:
        df: Raw DataFrame from :func:`read_one`.

    Returns:
        A new DataFrame with canonical column names.
    """
    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]
    out = out.rename(columns=COLUMN_ALIASES)
    if out.columns.duplicated().any():
        dupes = out.columns[out.columns.duplicated()].tolist()
        raise SchemaError(f"Duplicate columns after harmonising: {dupes}")
    for col in OPTIONAL_COLUMNS:
        if col not in out.columns:
            out[col] = pd.NA
    return out


def validate_schema(df: pd.DataFrame, name: str = "data") -> None:
    """Check that all required columns exist.

    Args:
        df: DataFrame after :func:`harmonise_columns`.
        name: Label used in the error message (usually the filename).

    Raises:
        SchemaError: If any required column is missing.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(
            f"{name}: missing required column(s) {missing}. "
            f"Found: {list(df.columns)}"
        )


def coerce_types(df: pd.DataFrame, name: str = "data") -> pd.DataFrame:
    """Convert dates and prices to proper types and log failures.

    Values that cannot be parsed become ``NaT`` / ``NaN`` rather than raising,
    but the number of failures is logged so it shows up as evidence. Text
    columns are stripped of surrounding whitespace.

    Args:
        df: Harmonised DataFrame with string values.
        name: Label used in log messages.

    Returns:
        A new DataFrame with ``date`` as datetime and prices as float.
    """
    out = df.copy()

    for col in ["market", "commodity", "unit", "city", "source_file"]:
        out[col] = out[col].astype("string").str.strip()

    parsed = pd.to_datetime(out["date"].str.strip(), format="ISO8601", errors="coerce")
    bad_dates = int(parsed.isna().sum() - out["date"].isna().sum())
    if bad_dates:
        logger.warning("%s: %d unparseable date(s) set to NaT", name, bad_dates)
    out["date"] = parsed

    for col in PRICE_COLUMNS:
        raw = out[col]
        num = pd.to_numeric(raw, errors="coerce")
        bad = int(num.isna().sum() - raw.isna().sum())
        if bad:
            logger.warning("%s: %d non-numeric value(s) in %s set to NaN",
                           name, bad, col)
        zeros = int((num == 0).sum())
        if zeros:
            logger.info("%s: %d zero value(s) in %s (recoded later in cleaning)",
                        name, zeros, col)
        negatives = int((num < 0).sum())
        if negatives:
            logger.warning("%s: %d negative value(s) in %s", name, negatives, col)
        out[col] = num.astype("float64")

    if "available" in out.columns:
        out["available"] = out["available"].astype("string")
    return out


# --- Public entry points --------------------------------------------------

def load_year(path: str | Path, year: int) -> pd.DataFrame:
    """Load, harmonise, validate and type-check one yearly market file.

    Args:
        path: Location of the CSV file.
        year: Year label stored in the ``year`` column.

    Returns:
        DataFrame with columns :data:`OUTPUT_COLUMNS`.

    Raises:
        DataLoadError: If the file is missing, empty or unparseable.
        SchemaError: If required columns are missing.
    """
    path = Path(path)
    df = harmonise_columns(read_one(path))
    validate_schema(df, name=path.name)
    if df.empty:
        logger.warning("%s has a header but no rows", path.name)
    df = coerce_types(df, name=path.name)
    df.insert(0, "year", year)
    df.insert(1, "file", path.name)
    return df[OUTPUT_COLUMNS]


def load_markets(
    data_dir: str | Path = "data/raw",
    files: dict[int, str] | None = None,
) -> pd.DataFrame:
    """Load all yearly market files into one DataFrame.

    Args:
        data_dir: Folder holding the raw CSVs.
        files: Optional ``{year: filename}`` mapping. Defaults to
            :data:`MARKET_FILES`.

    Returns:
        One concatenated DataFrame with a consistent schema, a ``year`` column
        and a ``file`` column recording where each row came from.

    Raises:
        DataLoadError: If any file is missing, empty or unparseable.
        SchemaError: If any file lacks required columns.
    """
    data_dir = Path(data_dir)
    files = MARKET_FILES if files is None else files

    frames = []
    for year, filename in sorted(files.items()):
        frames.append(load_year(data_dir / filename, year))

    if not frames:
        raise DataLoadError("No files were given to load")

    combined = pd.concat(frames, ignore_index=True)
    logger.info(
        "Loaded %d rows from %d file(s); %d markets, %d commodities, %s to %s",
        len(combined), len(frames),
        combined["market"].nunique(), combined["commodity"].nunique(),
        combined["date"].min().date() if combined["date"].notna().any() else "n/a",
        combined["date"].max().date() if combined["date"].notna().any() else "n/a",
    )
    return combined


def setup_logging(level: int = logging.INFO, log_file: str | Path | None = None) -> None:
    """Configure logging to the console and, optionally, a file.

    Args:
        level: Logging level, e.g. ``logging.INFO``.
        log_file: Optional path for a log file (parent folder is created).
    """
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )
