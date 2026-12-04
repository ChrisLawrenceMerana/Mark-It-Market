"""Loader for the PSA OpenSTAT CPI (2018=100) NCR export, by commodity.

The export is an .xlsx with a title line, a two-row header (year row with merged
cells, then month row), one wide row per CPI series, and a footer. This module
reshapes it to a tidy long table and validates it. It does not join or aggregate.
"""
import logging
import re
from pathlib import Path

import pandas as pd

from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

CODE_RE = re.compile(r"^(?P<code>\d+(?:\.\d+)*)\s*-\s*(?P<label>.+?)\s*$")
MONTHS = {"Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"}
# Aggregates that sit outside the COICOP code hierarchy (e.g. NON-FOOD).
SPECIAL_AGGREGATES = {"02.900"}


def _find_month_row(raw: pd.DataFrame) -> int:
    for i in range(min(len(raw), 15)):
        if len(set(raw.iloc[i].dropna()) & MONTHS) == 12:  # 12 distinct months, not 12 cells
            return i
    raise SchemaError("Could not find the month header row (Jan..Dec) in CPI file")


def _build_period_labels(raw: pd.DataFrame, month_row: int) -> dict:
    """Map column index -> 'YYYY Mon' for monthly columns ('Ave' columns skipped)."""
    years = raw.iloc[month_row - 1].ffill()
    labels = {}
    for j in range(2, raw.shape[1]):
        month = raw.iat[month_row, j]
        if month in MONTHS:
            try:
                year = str(int(float(years.iat[j])))
            except (TypeError, ValueError) as exc:
                raise SchemaError(f"Bad year header at column {j}: {years.iat[j]!r}") from exc
            labels[j] = f"{year} {month}"
    return labels


def load_cpi(path, start="2021-09-01", end="2025-12-01", drop_empty=True) -> pd.DataFrame:
    """Return tidy CPI: month, cpi_code, cpi_label, cpi_depth, is_special, cpi.

    Raises DataLoadError if the file is unreadable and SchemaError if its layout,
    area, months or keys are not as expected.
    """
    path = Path(path)
    if not path.exists():
        raise DataLoadError(f"CPI file not found: {path}")
    try:
        raw = pd.read_excel(path, header=None)
    except Exception as exc:  # corrupt or non-Excel file
        raise DataLoadError(f"Cannot read CPI file {path}: {exc}") from exc

    month_row = _find_month_row(raw)
    labels = _build_period_labels(raw, month_row)

    body = raw.iloc[month_row + 1:, :].copy()
    body[0] = body[0].ffill()  # area appears only on the first row (merged cell)
    keep = body[1].astype(str).str.match(CODE_RE)
    body = body[keep]
    if body.empty:
        raise SchemaError("No CPI series rows found (expected '<code> - <label>')")
    if not body[0].astype(str).str.contains("NCR").all():
        raise SchemaError(f"Unexpected area(s) in CPI file: {body[0].unique().tolist()}")

    parts = body[1].astype(str).str.extract(CODE_RE)
    wide = pd.DataFrame({"cpi_code": parts["code"].values, "cpi_label": parts["label"].values})
    for j, lab in labels.items():
        wide[lab] = pd.to_numeric(body[j].values, errors="coerce")

    long = wide.melt(id_vars=["cpi_code", "cpi_label"], var_name="period", value_name="cpi")
    long["month"] = pd.to_datetime(long["period"], format="%Y %b")
    long = long[(long["month"] >= start) & (long["month"] <= end)].drop(columns="period")

    expected = pd.period_range(start, end, freq="M")
    got = long["month"].dt.to_period("M").unique()
    missing = [str(m) for m in expected if m not in got]
    if missing:
        raise SchemaError(f"CPI file lacks months in window: {missing[:6]}...")

    if long.duplicated(["cpi_code", "month"]).any():
        raise SchemaError("Duplicate (cpi_code, month) keys in CPI file")

    empty = long.groupby("cpi_code")["cpi"].apply(lambda s: s.isna().all())
    empty_codes = empty[empty].index.tolist()
    if empty_codes:
        logger.warning("%d CPI series have no values in window: %s%s", len(empty_codes),
                       empty_codes[:5], "..." if len(empty_codes) > 5 else "")
        if drop_empty:
            long = long[~long["cpi_code"].isin(empty_codes)]
    n_nan = int(long["cpi"].isna().sum())
    if n_nan:
        logger.warning("%d remaining missing CPI values in window", n_nan)

    long["cpi_depth"] = long["cpi_code"].map(lambda c: 0 if c == "0" else c.count(".") + 1)
    long["is_special"] = long["cpi_code"].isin(SPECIAL_AGGREGATES)
    logger.info("Loaded CPI: %d series x %d months", long["cpi_code"].nunique(), len(expected))
    cols = ["month", "cpi_code", "cpi_label", "cpi_depth", "is_special", "cpi"]
    return long[cols].sort_values(["cpi_code", "month"]).reset_index(drop=True)
