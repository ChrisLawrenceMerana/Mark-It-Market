"""Tests for src/cpi.py (PSA OpenSTAT CPI loader).

Most tests build a tiny synthetic workbook that copies the real export's layout
(title line, blank row, merged-style year row, month row with 'Ave' columns,
one wide row per series, footer), so they run without the real data file.
One test checks the real file if it has been downloaded.
"""
import pandas as pd
import pytest

from src.cpi import _find_month_row
from src.loading import SchemaError

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------- header detection ----------

def _raw_with_month_row(index, months=MONTHS):
    rows = [[None] * 14 for _ in range(6)]
    rows[index] = [None, None] + list(months)
    return pd.DataFrame(rows)


def test_find_month_row_returns_its_index():
    assert _find_month_row(_raw_with_month_row(3)) == 3


def test_find_month_row_needs_all_twelve_months():
    with pytest.raises(SchemaError, match="month header"):
        _find_month_row(_raw_with_month_row(3, MONTHS[:11]))


def test_find_month_row_raises_when_absent():
    with pytest.raises(SchemaError):
        _find_month_row(pd.DataFrame([[None] * 14 for _ in range(6)]))
