"""Tests for src/refine.py (phase-2 refinement of clean_markets.csv)."""
import pandas as pd
import pytest

from src.loading import SchemaError
from src.refine import refine_markets


def row(date="2024-01-02", market="A", commodity="Tomato", unit="PHP/kg",
        low=50.0, high=60.0, **extra):
    base = {"year": 2024, "file": "f.csv", "date": date, "market": market, "commodity": commodity,
            "unit": unit, "price_low": low, "price_high": high, "city": None,
            "available": True, "source_file": "s.pdf"}
    base.update(extra)
    return base


def frame(rows):
    return pd.DataFrame(rows)


def many_dates(commodity="Tomato", n=5, market="A", **kw):
    return [row(date=str(d.date()), commodity=commodity, market=market, **kw)
            for d in pd.date_range("2024-01-01", periods=n)]


# ---------- skeleton ----------

def test_duplicate_keys_raise():
    with pytest.raises(SchemaError, match="Duplicate"):
        refine_markets(frame([row(), row()]))


def test_date_column_is_converted_to_datetime():
    out, _ = refine_markets(frame([row(date="2024-01-02")]))
    assert pd.api.types.is_datetime64_any_dtype(out["date"])


# ---------- contract and robustness ----------

def test_missing_required_column_raises():
    with pytest.raises(SchemaError, match="unit"):
        refine_markets(frame([row()]).drop(columns="unit"))
