"""Tests for src/cpi.py (PSA OpenSTAT CPI loader).

Most tests build a tiny synthetic workbook that copies the real export's layout
(title line, blank row, merged-style year row, month row with 'Ave' columns,
one wide row per series, footer), so they run without the real data file.
One test checks the real file if it has been downloaded.
"""
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.cpi import _build_period_labels, _find_month_row, load_cpi
from src.loading import DataLoadError, SchemaError

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

AREA = "..National Capital Region (NCR)"
START, END = "2021-09-01", "2022-02-01"  # 6 months, spans a year boundary


def _values(base):
    """24 monthly values for 2021 Jan .. 2022 Dec: base, base+1, ..."""
    return [base + i for i in range(24)]


def default_series():
    return {
        "0 - ALL ITEMS": _values(100.0),
        "01 - FOOD AND NON-ALCOHOLIC BEVERAGES": _values(200.0),
        "01.1.1.12 - Rice": _values(300.0),
        "02.900 - NON-FOOD": _values(400.0),
    }


def make_cpi_xlsx(path, series=None, area=AREA, footer=True, month_header=True):
    """Write a workbook with the same layout as the OpenSTAT export."""
    series = default_series() if series is None else series
    ncols = 2 + 2 * 13
    title = ["Consumer Price Index for All Income Households (2018=100)"] + [None] * (ncols - 1)
    blank = [None] * ncols
    year_row, month_row = [None, None], [None, None]
    for year in ("2021", "2022"):
        year_row += [year] + [None] * 12          # merged cell: year only on first column
        month_row += MONTHS + ["Ave"]
    rows = [title, blank, year_row, month_row if month_header else [None] * ncols]
    first = True
    for label, vals in series.items():
        vals = list(vals)
        line = [area if first else None, label]
        line += vals[:12] + [999.0] + vals[12:] + [999.0]  # 999 marks the Ave columns
        rows.append(line)
        first = False
    if footer:
        rows += [blank, ["Internal reference code:"] + [None] * (ncols - 1),
                 ["TESTCODE"] + [None] * (ncols - 1)]
    pd.DataFrame(rows).to_excel(path, header=False, index=False)
    return path


@pytest.fixture
def cpi_path(tmp_path):
    return make_cpi_xlsx(tmp_path / "cpi.xlsx")


# ---------- header detection ----------

def _raw_with_month_row(index, months=MONTHS):
    rows = [[None] * 14 for _ in range(6)]
    rows[index] = [None, None] + list(months)
    width = max(len(r) for r in rows)
    return pd.DataFrame([list(r) + [None] * (width - len(r)) for r in rows])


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


# ---------- happy path ----------

def test_returns_tidy_columns_and_shape(cpi_path):
    df = load_cpi(cpi_path, START, END)
    assert list(df.columns) == ["month", "cpi_code", "cpi_label", "cpi_depth", "is_special", "cpi"]
    assert df.shape == (4 * 6, 6)
    assert df["cpi_code"].nunique() == 4


def test_known_value(cpi_path):
    df = load_cpi(cpi_path, START, END)
    # Rice base 300 at Jan 2021, so Sep 2021 is index 8 -> 308
    val = df[(df.cpi_code == "01.1.1.12") & (df.month == "2021-09-01")]["cpi"].iloc[0]
    assert val == pytest.approx(308.0)
    # crosses the year boundary correctly: Jan 2022 is index 12 -> 312
    val = df[(df.cpi_code == "01.1.1.12") & (df.month == "2022-01-01")]["cpi"].iloc[0]
    assert val == pytest.approx(312.0)


def test_label_split_from_code(cpi_path):
    df = load_cpi(cpi_path, START, END)
    row = df[df.cpi_code == "01.1.1.12"].iloc[0]
    assert row["cpi_label"] == "Rice"


def test_window_filter_bounds(cpi_path):
    df = load_cpi(cpi_path, START, END)
    assert df["month"].min() == pd.Timestamp(START)
    assert df["month"].max() == pd.Timestamp(END)
    assert df["month"].nunique() == 6


def test_ave_columns_ignored(cpi_path):
    df = load_cpi(cpi_path, "2021-01-01", "2022-12-01")
    assert (df["cpi"] == 999.0).sum() == 0
    assert df["month"].nunique() == 24


def test_footer_rows_ignored(cpi_path):
    df = load_cpi(cpi_path, START, END)
    assert not df["cpi_code"].str.contains("TESTCODE|Internal", case=False).any()


def test_unique_code_month_key(cpi_path):
    df = load_cpi(cpi_path, START, END)
    assert not df.duplicated(["cpi_code", "month"]).any()


def test_sorted_by_code_then_month(cpi_path):
    df = load_cpi(cpi_path, START, END)
    assert df.equals(df.sort_values(["cpi_code", "month"]).reset_index(drop=True))


# ---------- depth and special aggregates ----------

def test_depth_from_code(cpi_path):
    df = load_cpi(cpi_path, START, END).drop_duplicates("cpi_code").set_index("cpi_code")
    assert df.loc["0", "cpi_depth"] == 0
    assert df.loc["01", "cpi_depth"] == 1
    assert df.loc["01.1.1.12", "cpi_depth"] == 4


def test_special_aggregate_flagged(cpi_path):
    df = load_cpi(cpi_path, START, END)
    assert set(df.loc[df.is_special, "cpi_code"]) == {"02.900"}


# ---------- error handling ----------

def test_missing_file_raises(tmp_path):
    with pytest.raises(DataLoadError):
        load_cpi(tmp_path / "nope.xlsx")


def test_non_excel_file_raises(tmp_path):
    bad = tmp_path / "fake.xlsx"
    bad.write_text("this is not an excel file")
    with pytest.raises(DataLoadError):
        load_cpi(bad)


def test_missing_month_header_raises(tmp_path):
    p = make_cpi_xlsx(tmp_path / "nohdr.xlsx", month_header=False)
    with pytest.raises(SchemaError):
        load_cpi(p, START, END)


def test_no_series_rows_raises(tmp_path):
    p = make_cpi_xlsx(tmp_path / "empty.xlsx", series={"not a code row": _values(1.0)})
    with pytest.raises(SchemaError):
        load_cpi(p, START, END)


def test_wrong_area_raises(tmp_path):
    p = make_cpi_xlsx(tmp_path / "area.xlsx", area="..Region IV-A (CALABARZON)")
    with pytest.raises(SchemaError, match="area"):
        load_cpi(p, START, END)


def test_window_beyond_data_raises(cpi_path):
    # file ends Dec 2022; asking for 2023 months must fail loudly, not return a short table
    with pytest.raises(SchemaError, match="months"):
        load_cpi(cpi_path, "2022-06-01", "2023-03-01")


def test_duplicate_series_code_raises(tmp_path):
    series = {"01 - FOOD": _values(1.0), "01 - FOOD (copy)": _values(2.0)}
    p = make_cpi_xlsx(tmp_path / "dup.xlsx", series=series)
    with pytest.raises(SchemaError, match="Duplicate"):
        load_cpi(p, START, END)


# ---------- missing values ----------

def test_all_empty_series_dropped_and_logged(tmp_path, caplog):
    series = default_series()
    series["01.1.5.9 - Other animal oils and fats (ND)"] = [np.nan] * 24
    p = make_cpi_xlsx(tmp_path / "empty_series.xlsx", series=series)
    with caplog.at_level(logging.WARNING):
        df = load_cpi(p, START, END)
    assert "01.1.5.9" not in set(df["cpi_code"])
    assert df["cpi_code"].nunique() == 4
    assert any("no values" in r.message for r in caplog.records)


def test_drop_empty_false_keeps_series(tmp_path):
    series = default_series()
    series["01.1.5.9 - Other animal oils and fats (ND)"] = [np.nan] * 24
    p = make_cpi_xlsx(tmp_path / "keep.xlsx", series=series)
    df = load_cpi(p, START, END, drop_empty=False)
    assert "01.1.5.9" in set(df["cpi_code"])
    assert df.loc[df.cpi_code == "01.1.5.9", "cpi"].isna().all()


def test_partial_gap_kept_and_logged(tmp_path, caplog):
    series = default_series()
    vals = _values(300.0)
    vals[9] = np.nan  # Oct 2021
    series["01.1.1.12 - Rice"] = vals
    p = make_cpi_xlsx(tmp_path / "gap.xlsx", series=series)
    with caplog.at_level(logging.WARNING):
        df = load_cpi(p, START, END)
    assert df["cpi"].isna().sum() == 1
    assert any("missing CPI values" in r.message for r in caplog.records)


def test_non_numeric_value_becomes_nan(tmp_path):
    series = default_series()
    vals = _values(300.0)
    vals[8] = "n/a"  # Sep 2021
    series["01.1.1.12 - Rice"] = vals
    p = make_cpi_xlsx(tmp_path / "text.xlsx", series=series)
    df = load_cpi(p, START, END)
    row = df[(df.cpi_code == "01.1.1.12") & (df.month == "2021-09-01")]
    assert row["cpi"].isna().all()


# ---------- real data (skipped until the file is downloaded) ----------

REAL = Path(__file__).resolve().parents[1] / "data" / "raw" / "psa_cpi_ncr.xlsx"


@pytest.mark.skipif(not REAL.exists(), reason="real CPI file not downloaded")
def test_real_file_structure():
    df = load_cpi(REAL)
    assert df["month"].min() == pd.Timestamp("2021-09-01")
    assert df["month"].max() == pd.Timestamp("2025-12-01")
    assert df["month"].nunique() == 52
    assert not df.duplicated(["cpi_code", "month"]).any()
    assert df["cpi"].notna().all()               # empty series were dropped
    rice = df[(df.cpi_code == "01.1.1.12") & (df.month == "2021-09-01")]["cpi"].iloc[0]
    assert rice == pytest.approx(97.87, abs=0.01)


def test_find_month_row_rejects_repeated_month():
    raw = pd.DataFrame([["Jan"] * 12 + [None] * 4])
    with pytest.raises(SchemaError, match="month header"):
        _find_month_row(raw)


def test_find_month_row_accepts_twelve_distinct_months():
    raw = pd.DataFrame([[None, None] + MONTHS * 2])
    assert _find_month_row(raw) == 0
