"""Tests for src/loading.py.

All tests use tiny synthetic CSVs built in ``tmp_path`` so they run fast and
do not depend on the real data. One optional test checks real row counts and
is skipped when ``data/raw`` is not present.
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import loading as L

NEW_HEADER = "date,market,commodity,unit,price_low,price_high,source_file"
OLD_HEADER = ("date,market,city,commodity,unit,price_min,price_max,"
              "available,source_file")


def write_csv(folder: Path, name: str, text: str, encoding: str = "utf-8") -> Path:
    """Write ``text`` to ``folder/name`` and return the path."""
    path = folder / name
    path.write_text(text, encoding=encoding)
    return path


# --- Normal input ----------------------------------------------------------

def test_normal_input_loads_with_correct_types(tmp_path):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,45,x.pdf\n"
                  "2022-01-03,Agora,Corn,PHP/kg,30.5,35,x.pdf\n")
    df = L.load_year(p, 2022)
    assert list(df.columns) == L.OUTPUT_COLUMNS
    assert len(df) == 2
    assert pd.api.types.is_datetime64_any_dtype(df["date"])
    assert df["price_low"].dtype == "float64"
    assert df["price_high"].tolist() == [45.0, 35.0]
    assert (df["year"] == 2022).all()
    assert (df["file"] == "a.csv").all()


def test_whitespace_in_text_columns_is_stripped(tmp_path):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,  Agora  ,Rice ,PHP/kg,40,45,x.pdf\n")
    df = L.load_year(p, 2022)
    assert df.loc[0, "market"] == "Agora"
    assert df.loc[0, "commodity"] == "Rice"


# --- Layout harmonisation --------------------------------------------------

def test_old_layout_aliases_are_mapped(tmp_path):
    p = write_csv(tmp_path, "old.csv", OLD_HEADER + "\n"
                  "2024-04-01,Agora,San Juan,Rice,PHP/kg,43,50,True,x.pdf\n")
    df = L.load_year(p, 2024)
    assert "price_min" not in df.columns
    assert df.loc[0, "price_low"] == 43.0
    assert df.loc[0, "price_high"] == 50.0
    assert df.loc[0, "city"] == "San Juan"


def test_missing_optional_columns_are_added_as_na(tmp_path):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER[:-len(",source_file")] + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,45\n")
    df = L.load_year(p, 2022)
    for col in ["city", "available", "source_file"]:
        assert col in df.columns
        assert df[col].isna().all()


def test_column_names_are_case_and_space_insensitive(tmp_path):
    p = write_csv(tmp_path, "a.csv",
                  " Date ,MARKET,Commodity,Unit,Price_Low,Price_High\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,45\n")
    df = L.load_year(p, 2022)
    assert df.loc[0, "price_low"] == 40.0


def test_utf8_bom_header_is_handled(tmp_path):
    """Regression: BOM made the first column '\\ufeffdate' in real files."""
    p = write_csv(tmp_path, "bom.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,45,x.pdf\n",
                  encoding="utf-8-sig")
    df = L.load_year(p, 2022)
    assert df.loc[0, "date"] == pd.Timestamp("2022-01-03")


def test_both_alias_and_canonical_column_raises(tmp_path):
    p = write_csv(tmp_path, "dup.csv",
                  "date,market,commodity,unit,price_low,price_min,price_high\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,41,45\n")
    with pytest.raises(L.SchemaError, match="Duplicate columns"):
        L.load_year(p, 2022)


# --- Error handling --------------------------------------------------------

def test_missing_file_raises(tmp_path):
    with pytest.raises(L.DataLoadError, match="not found"):
        L.load_year(tmp_path / "nope.csv", 2022)


def test_empty_file_raises(tmp_path):
    p = write_csv(tmp_path, "empty.csv", "")
    with pytest.raises(L.DataLoadError, match="empty"):
        L.load_year(p, 2022)


def test_header_only_file_returns_empty_frame_and_warns(tmp_path, caplog):
    p = write_csv(tmp_path, "h.csv", NEW_HEADER + "\n")
    with caplog.at_level(logging.WARNING, logger="src.loading"):
        df = L.load_year(p, 2022)
    assert df.empty
    assert list(df.columns) == L.OUTPUT_COLUMNS
    assert "no rows" in caplog.text


def test_missing_required_column_raises_and_names_it(tmp_path):
    p = write_csv(tmp_path, "bad.csv", "date,market,commodity,unit,price_low\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40\n")
    with pytest.raises(L.SchemaError) as exc:
        L.load_year(p, 2022)
    assert "price_high" in str(exc.value)
    assert "bad.csv" in str(exc.value)


def test_schema_error_is_a_dataload_error():
    assert issubclass(L.SchemaError, L.DataLoadError)


# --- Bad values ------------------------------------------------------------

def test_non_numeric_price_becomes_nan_and_is_logged(tmp_path, caplog):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,abc,45,x.pdf\n"
                  "2022-01-03,Agora,Corn,PHP/kg,30,35,x.pdf\n")
    with caplog.at_level(logging.WARNING, logger="src.loading"):
        df = L.load_year(p, 2022)
    assert np.isnan(df.loc[0, "price_low"])
    assert df.loc[1, "price_low"] == 30.0
    assert "1 non-numeric" in caplog.text


def test_blank_price_is_nan_without_warning(tmp_path, caplog):
    """Blank prices are genuine missing values, not parse failures."""
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,,,x.pdf\n")
    with caplog.at_level(logging.WARNING, logger="src.loading"):
        df = L.load_year(p, 2022)
    assert df["price_low"].isna().all()
    assert "non-numeric" not in caplog.text


def test_zero_price_is_kept_at_load_time_and_logged(tmp_path, caplog):
    """Recoding zeros is cleaning's job; the loader only reports them."""
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,0.00,0.00,x.pdf\n")
    with caplog.at_level(logging.INFO, logger="src.loading"):
        df = L.load_year(p, 2022)
    assert df.loc[0, "price_low"] == 0.0
    assert "zero value" in caplog.text


def test_negative_price_is_logged(tmp_path, caplog):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,-5,45,x.pdf\n")
    with caplog.at_level(logging.WARNING, logger="src.loading"):
        L.load_year(p, 2022)
    assert "negative" in caplog.text


def test_bad_date_becomes_nat_and_is_logged(tmp_path, caplog):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "not-a-date,Agora,Rice,PHP/kg,40,45,x.pdf\n"
                  "2022-01-03,Agora,Corn,PHP/kg,30,35,x.pdf\n")
    with caplog.at_level(logging.WARNING, logger="src.loading"):
        df = L.load_year(p, 2022)
    assert pd.isna(df.loc[0, "date"])
    assert df.loc[1, "date"] == pd.Timestamp("2022-01-03")
    assert "1 unparseable date" in caplog.text


# --- Duplicate keys --------------------------------------------------------

def test_loader_does_not_drop_duplicate_keys(tmp_path):
    """Deduping belongs in cleaning; the loader must keep every row so the
    before/after evidence stays honest."""
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-06-04,Agora,Rice,PHP/kg,40,45,a.pdf\n"
                  "2022-06-04,Agora,Rice,PHP/kg,41,46,b.pdf\n"
                  "2022-06-04,Agora,Rice,PHP/kg,40,45,a.pdf\n")
    df = L.load_year(p, 2022)
    assert len(df) == 3
    key = ["date", "market", "commodity"]
    assert df.duplicated(key).sum() == 2


# --- load_markets ----------------------------------------------------------

def test_load_markets_combines_both_layouts(tmp_path):
    write_csv(tmp_path, "y21.csv", OLD_HEADER + "\n"
              "2021-09-01,Pasig,,Rice,PHP/kg,40,45,True,x.pdf\n")
    write_csv(tmp_path, "y22.csv", NEW_HEADER + "\n"
              "2022-01-03,Agora,Rice,PHP/kg,41,46,x.pdf\n"
              "2022-01-03,Agora,Corn,PHP/kg,30,35,x.pdf\n")
    df = L.load_markets(tmp_path, {2022: "y22.csv", 2021: "y21.csv"})
    assert len(df) == 3
    assert list(df.columns) == L.OUTPUT_COLUMNS
    assert df["year"].tolist() == [2021, 2022, 2022]  # sorted by year
    assert df["file"].tolist() == ["y21.csv", "y22.csv", "y22.csv"]
    assert df.index.tolist() == [0, 1, 2]


def test_load_markets_fails_loudly_if_one_file_is_bad(tmp_path):
    write_csv(tmp_path, "ok.csv", NEW_HEADER + "\n"
              "2022-01-03,Agora,Rice,PHP/kg,41,46,x.pdf\n")
    write_csv(tmp_path, "bad.csv", "date,market\n2023-01-01,Pasig\n")
    with pytest.raises(L.SchemaError):
        L.load_markets(tmp_path, {2022: "ok.csv", 2023: "bad.csv"})


def test_load_markets_with_no_files_raises(tmp_path):
    with pytest.raises(L.DataLoadError, match="No files"):
        L.load_markets(tmp_path, {})


def test_load_markets_logs_row_counts(tmp_path, caplog):
    write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
              "2022-01-03,Agora,Rice,PHP/kg,41,46,x.pdf\n")
    with caplog.at_level(logging.INFO, logger="src.loading"):
        L.load_markets(tmp_path, {2022: "a.csv"})
    assert "Read a.csv: 1 rows" in caplog.text
    assert "Loaded 1 rows from 1 file" in caplog.text


# --- setup_logging ---------------------------------------------------------

def test_setup_logging_writes_file(tmp_path):
    log = tmp_path / "logs" / "run.log"
    L.setup_logging(log_file=log)
    logging.getLogger("src.loading").info("hello log")
    for h in logging.getLogger().handlers:
        h.flush()
    assert "hello log" in log.read_text(encoding="utf-8")


# --- Optional: real data ---------------------------------------------------

REAL_DIR = Path("data/raw")


@pytest.mark.skipif(not (REAL_DIR / L.MARKET_FILES[2021]).exists(),
                    reason="real data not in data/raw")
def test_real_2021_row_count_matches_data_quality_evidence():
    df = L.load_year(REAL_DIR / L.MARKET_FILES[2021], 2021)
    assert len(df) == 10_040
    assert df["market"].nunique() == 13
