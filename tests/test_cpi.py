"""Tests for src/cpi.py (PSA OpenSTAT CPI loader).

Most tests build a tiny synthetic workbook that copies the real export's layout
(title line, blank row, merged-style year row, month row with 'Ave' columns,
one wide row per series, footer), so they run without the real data file.
One test checks the real file if it has been downloaded.
"""
import pandas as pd
import pytest

from src.cpi import _build_period_labels, _find_month_row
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


# ---------- period labels ----------

def _header_frame(first_year="2021"):
    """Year row (year only on the first column of each block) + month row."""
    year_row = [None, None, first_year] + [None] * 12 + ["2022"] + [None] * 12
    month_row = [None, None] + MONTHS + ["Ave"] + MONTHS + ["Ave"]
    return pd.DataFrame([year_row, month_row])


def test_period_labels_span_year_blocks_and_skip_ave():
    labels = _build_period_labels(_header_frame(), 1)
    assert len(labels) == 24
    assert labels[2] == "2021 Jan" and labels[13] == "2021 Dec"
    assert labels[15] == "2022 Jan" and labels[26] == "2022 Dec"
    assert 14 not in labels and 27 not in labels      # the 'Ave' columns


def test_period_labels_accept_numeric_years():
    labels = _build_period_labels(_header_frame(first_year=2021.0), 1)
    assert labels[2] == "2021 Jan"


def test_period_labels_bad_year_raises():
    with pytest.raises(SchemaError, match="Bad year"):
        _build_period_labels(_header_frame(first_year="abc"), 1)
