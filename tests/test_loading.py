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
