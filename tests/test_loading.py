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


# --- Exceptions -------------------------------------------------------------

def test_schema_error_is_a_dataload_error():
    assert issubclass(L.SchemaError, L.DataLoadError)


# --- read_one --------------------------------------------------------------

def test_read_one_returns_strings_without_conversion(tmp_path):
    p = write_csv(tmp_path, "a.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,45,x.pdf\n")
    df = L.read_one(p)
    assert df.loc[0, "price_low"] == "40"
    assert df.loc[0, "date"] == "2022-01-03"


def test_read_one_missing_file_raises(tmp_path):
    with pytest.raises(L.DataLoadError, match="not found"):
        L.read_one(tmp_path / "nope.csv")


def test_read_one_empty_file_raises(tmp_path):
    p = write_csv(tmp_path, "empty.csv", "")
    with pytest.raises(L.DataLoadError, match="empty"):
        L.read_one(p)


def test_read_one_strips_utf8_bom(tmp_path):
    p = write_csv(tmp_path, "bom.csv", NEW_HEADER + "\n"
                  "2022-01-03,Agora,Rice,PHP/kg,40,45,x.pdf\n",
                  encoding="utf-8-sig")
    assert "date" in L.read_one(p).columns


# --- harmonise_columns -----------------------------------------------------

def test_harmonise_maps_aliases_and_normalises_names():
    raw = pd.DataFrame(columns=[" Date ", "MARKET", "Price_Min", "price_max"])
    out = L.harmonise_columns(raw)
    assert {"date", "market", "price_low", "price_high"} <= set(out.columns)
    assert "price_min" not in out.columns


def test_harmonise_adds_missing_optional_columns_as_na():
    out = L.harmonise_columns(pd.DataFrame({"date": ["2022-01-03"]}))
    for col in L.OPTIONAL_COLUMNS:
        assert out[col].isna().all()


def test_harmonise_does_not_mutate_input():
    raw = pd.DataFrame({"Price_Min": ["1"]})
    L.harmonise_columns(raw)
    assert list(raw.columns) == ["Price_Min"]


def test_harmonise_rejects_alias_and_canonical_together():
    raw = pd.DataFrame(columns=["price_low", "price_min"])
    with pytest.raises(L.SchemaError, match="Duplicate columns"):
        L.harmonise_columns(raw)


# --- validate_schema -------------------------------------------------------

def test_validate_schema_accepts_complete_frame():
    L.validate_schema(pd.DataFrame(columns=L.REQUIRED_COLUMNS))


def test_validate_schema_names_missing_column_and_file():
    cols = [c for c in L.REQUIRED_COLUMNS if c != "price_high"]
    with pytest.raises(L.SchemaError) as exc:
        L.validate_schema(pd.DataFrame(columns=cols), name="bad.csv")
    assert "price_high" in str(exc.value)
    assert "bad.csv" in str(exc.value)


# --- coerce_types ----------------------------------------------------------

def _raw_frame(**overrides):
    row = {"date": "2022-01-03", "market": " Agora ", "commodity": "Rice",
           "unit": "PHP/kg", "price_low": "40", "price_high": "45",
           "city": pd.NA, "available": pd.NA, "source_file": pd.NA}
    row.update(overrides)
    return pd.DataFrame([row])


def test_coerce_types_converts_and_strips():
    out = L.coerce_types(_raw_frame())
    assert out.loc[0, "date"] == pd.Timestamp("2022-01-03")
    assert out["price_low"].dtype == "float64"
    assert out.loc[0, "market"] == "Agora"


def test_coerce_types_bad_values_become_missing_and_are_logged(caplog):
    with caplog.at_level(logging.WARNING, logger="src.loading"):
        out = L.coerce_types(_raw_frame(date="nope", price_low="abc"), name="f.csv")
    assert pd.isna(out.loc[0, "date"])
    assert np.isnan(out.loc[0, "price_low"])
    assert "1 unparseable date" in caplog.text
    assert "1 non-numeric" in caplog.text


def test_coerce_types_keeps_zero_and_does_not_mutate_input():
    raw = _raw_frame(price_low="0")
    out = L.coerce_types(raw)
    assert out.loc[0, "price_low"] == 0.0
    assert raw.loc[0, "price_low"] == "0"
