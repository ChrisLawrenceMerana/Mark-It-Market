"""Cleaning of the loaded Bantay Presyo market table.

Input is the DataFrame returned by :func:`src.loading.load_markets`. Each step
is a small function that logs what it changed, and :func:`clean_markets` runs
them in order and returns a before/after evidence table.

Order matters:
    1. normalise market names (so duplicate keys line up across layouts)
    2. drop rows with invalid or garbage market names
    3. recode zero/negative prices to missing
    4. resolve duplicate keys using the date in the PDF filename (the
       documented 2024 defect, see ``docs/defects.md``)
    5. drop exact duplicates
    6. resolve any remaining conflicting duplicates (keep first, and log)
"""

from __future__ import annotations

import logging
import unicodedata

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

KEY_COLUMNS = ["date", "market", "commodity"]
PRICE_COLUMNS = ["price_low", "price_high"]

# Names that refer to the same market but are spelled differently across years.
# Keys are names AFTER the "/City" suffix has been removed.
# ASSUMPTION: confirm with the team that these are the same physical markets.
MARKET_NAME_FIXES = {
    "Da Best Sangangdaan Market": "Da Best Sangandaan Market",  # typo
    "Marikina Zone": "Marikina Zone Market",
    "Pritil Public Market": "Pritil Market",
    "La Huerta New Parañaque Market": "La Huerta Market",
}

_FILENAME_DATE = r"-([A-Za-z]+)-(\d{1,2})-(\d{4})"


# --- Step 1: names ---------------------------------------------------------

def clean_market_name(name: object) -> object:
    """Normalise a single market name.

    Applies Unicode NFC (so ``ñ`` is always one character), collapses spaces,
    removes a trailing ``/City`` suffix such as ``Muñoz Market/Quezon City``,
    and applies :data:`MARKET_NAME_FIXES`.

    Args:
        name: Raw market name; NA values are returned unchanged.

    Returns:
        The normalised name.
    """
    if pd.isna(name):
        return name
    text = unicodedata.normalize("NFC", str(name))
    text = text.split("/")[0]
    text = " ".join(text.split())
    return MARKET_NAME_FIXES.get(text, text)


def normalise_market_names(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of ``df`` with normalised ``market`` names.

    Logs the number of distinct market names before and after.

    Args:
        df: Loaded market table with a ``market`` column.

    Returns:
        New DataFrame with cleaned names.
    """
    out = df.copy()
    before = out["market"].nunique()
    mapping = {n: clean_market_name(n) for n in out["market"].dropna().unique()}
    out["market"] = out["market"].map(mapping).astype("string")
    after = out["market"].nunique()
    logger.info("Normalised market names: %d distinct -> %d distinct", before, after)
    return out


# --- Step 2: invalid markets ----------------------------------------------

def is_valid_market_name(name: object) -> bool:
    """Return True if ``name`` looks like a real market name.

    A name is invalid if it is missing, shorter than 4 characters, or does not
    start with a letter (parsing garbage such as ``'* per piece'``).
    """
    if pd.isna(name):
        return False
    text = str(name).strip()
    return len(text) >= 4 and text[0].isalpha()


def drop_invalid_markets(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows whose market name is missing or parsing garbage.

    Args:
        df: Table with a ``market`` column.

    Returns:
        New DataFrame without the invalid rows. The dropped names are logged.
    """
    valid = df["market"].map(is_valid_market_name).astype(bool)
    dropped = df.loc[~valid, "market"]
    if len(dropped):
        names = sorted(dropped.dropna().astype(str).unique())[:10]
        logger.warning("Dropped %d row(s) with invalid market names: %s",
                       len(dropped), names)
    else:
        logger.info("No invalid market names found")
    return df.loc[valid].reset_index(drop=True)


# --- Step 3: prices --------------------------------------------------------

def recode_nonpositive_prices(df: pd.DataFrame) -> pd.DataFrame:
    """Recode zero and negative prices to NaN (a price of 0 means 'no data').

    Args:
        df: Table with ``price_low`` and ``price_high``.

    Returns:
        New DataFrame; the number of recoded values per column is logged.
    """
    out = df.copy()
    for col in PRICE_COLUMNS:
        bad = out[col] <= 0
        n = int(bad.sum())
        if n:
            logger.info("Recoded %d non-positive value(s) in %s to NaN", n, col)
        out[col] = out[col].mask(bad, np.nan)
    inverted = int((out["price_low"] > out["price_high"]).sum())
    if inverted:
        logger.warning("%d row(s) have price_low > price_high (kept as is)", inverted)
    return out


# --- Step 4-6: duplicates --------------------------------------------------

def parse_filename_date(source_file: pd.Series) -> pd.Series:
    """Extract the date from names like ``Price-Monitoring-June-4-2024.pdf``.

    Args:
        source_file: Series of source filenames.

    Returns:
        Series of datetimes; filenames that do not match become NaT.
    """
    parts = source_file.astype("string").str.extract(_FILENAME_DATE)
    text = parts[0] + " " + parts[1] + " " + parts[2]
    return pd.to_datetime(text, format="%B %d %Y", errors="coerce")


def count_duplicate_groups(df: pd.DataFrame) -> dict[str, int]:
    """Count duplicate-key groups and how many have conflicting prices.

    Args:
        df: Table with the key and price columns.

    Returns:
        Dict with ``rows`` (rows in duplicate groups), ``groups`` (distinct
        duplicated keys) and ``conflicting`` (groups whose prices differ).
    """
    dup = df[df.duplicated(KEY_COLUMNS, keep=False)]
    if dup.empty:
        return {"rows": 0, "groups": 0, "conflicting": 0}
    grouped = dup.groupby(KEY_COLUMNS, dropna=False)
    differs = (grouped["price_low"].nunique(dropna=False) > 1) | (
        grouped["price_high"].nunique(dropna=False) > 1)
    return {"rows": len(dup), "groups": int(grouped.ngroups),
            "conflicting": int(differs.sum())}


def resolve_duplicates_by_filename_date(df: pd.DataFrame) -> pd.DataFrame:
    """Resolve duplicate keys by trusting the date in the PDF filename.

    Background (the documented 2024 defect): on 2024-06-04 and 2024-12-04 the
    table holds rows from two PDFs (the 3rd and the 4th), so the same
    ``(date, market, commodity)`` appears twice, sometimes with different
    prices. Rule: within a duplicate group, keep only rows whose filename date
    equals the row date. If no row in the group matches, nothing is dropped
    here (later steps handle it).

    Args:
        df: Table with ``date``, ``source_file`` and the key columns.

    Returns:
        New DataFrame with the mismatched duplicate rows removed.
    """
    out = df.copy()
    before = count_duplicate_groups(out)
    out["_matches"] = parse_filename_date(out["source_file"]) == out["date"]
    in_dup = out.duplicated(KEY_COLUMNS, keep=False)
    group_has_match = out.groupby(KEY_COLUMNS, dropna=False)["_matches"].transform("any")
    drop = in_dup & group_has_match & ~out["_matches"]
    removed = out.loc[drop]
    if len(removed):
        days = sorted(removed["date"].dt.strftime("%Y-%m-%d").unique())
        logger.info(
            "Filename-date rule: duplicate groups=%d (conflicting=%d); "
            "removed %d row(s) from mismatched PDFs on %s",
            before["groups"], before["conflicting"], len(removed), days)
    else:
        logger.info("Filename-date rule: nothing to remove (groups=%d)",
                    before["groups"])
    return out.loc[~drop].drop(columns="_matches").reset_index(drop=True)


def drop_exact_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows identical in key, unit and both prices (keeps the first).

    ``source_file`` is ignored so the same record reported in two PDFs counts
    as a duplicate.

    Args:
        df: Market table.

    Returns:
        New DataFrame without exact duplicates.
    """
    subset = KEY_COLUMNS + ["unit"] + PRICE_COLUMNS
    dup = df.duplicated(subset, keep="first")
    logger.info("Dropped %d exact duplicate row(s)", int(dup.sum()))
    return df.loc[~dup].reset_index(drop=True)


def resolve_remaining_conflicts(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the first row of any duplicate key that still has conflicting prices.

    This is a last-resort rule so each ``(date, market, commodity)`` is unique.
    The number of affected groups is logged as a warning for the report.

    Args:
        df: Market table after the earlier duplicate steps.

    Returns:
        New DataFrame with a unique key.
    """
    counts = count_duplicate_groups(df)
    if counts["groups"]:
        logger.warning(
            "%d duplicate key group(s) with conflicting prices remain; "
            "keeping the first row of each", counts["groups"])
    dup = df.duplicated(KEY_COLUMNS, keep="first")
    return df.loc[~dup].reset_index(drop=True)


# --- Orchestration ---------------------------------------------------------

def clean_markets(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run all cleaning steps and return the data plus before/after evidence.

    Args:
        df: Output of :func:`src.loading.load_markets`.

    Returns:
        ``(clean_df, report)`` where ``report`` has one row per step with
        ``rows_before``, ``rows_after``, ``markets_after`` and
        ``missing_prices_after``.
    """
    steps = [
        ("normalise_market_names", normalise_market_names),
        ("drop_invalid_markets", drop_invalid_markets),
        ("recode_nonpositive_prices", recode_nonpositive_prices),
        ("resolve_duplicates_by_filename_date", resolve_duplicates_by_filename_date),
        ("drop_exact_duplicates", drop_exact_duplicates),
        ("resolve_remaining_conflicts", resolve_remaining_conflicts),
    ]
    rows = [{
        "step": "loaded", "rows_before": len(df), "rows_after": len(df),
        "markets_after": df["market"].nunique(),
        "missing_prices_after": int(df[PRICE_COLUMNS].isna().any(axis=1).sum()),
    }]
    current = df
    for name, func in steps:
        before = len(current)
        current = func(current)
        rows.append({
            "step": name, "rows_before": before, "rows_after": len(current),
            "markets_after": current["market"].nunique(),
            "missing_prices_after":
                int(current[PRICE_COLUMNS].isna().any(axis=1).sum()),
        })
    report = pd.DataFrame(rows)
    logger.info("Cleaning done: %d -> %d rows", len(df), len(current))
    return current, report
