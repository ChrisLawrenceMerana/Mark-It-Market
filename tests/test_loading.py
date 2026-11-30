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
