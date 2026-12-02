"""Tests for src/merge.py (monthly aggregation, CPI mapping, join checks, validity)."""
import numpy as np
import pandas as pd
import pytest

from src.loading import SchemaError
from src.merge import monthly_prices


# ---------- monthly_prices ----------

def daily(date, price, market="A", commodity="Rice", **extra):
    return {"date": date, "market": market, "commodity": commodity, "price_mid": price, **extra}


def test_monthly_mean_and_day_count():
    df = pd.DataFrame([daily("2024-01-02", 40.0), daily("2024-01-03", 50.0), daily("2024-02-01", 60.0)])
    m = monthly_prices(df).set_index("month")
    assert m.loc["2024-01-01", "price"] == 45.0 and m.loc["2024-01-01", "n_days"] == 2
    assert m.loc["2024-02-01", "price"] == 60.0


def test_nan_prices_ignored():
    df = pd.DataFrame([daily("2024-01-02", 40.0), daily("2024-01-03", np.nan)])
    m = monthly_prices(df)
    assert m["price"].iloc[0] == 40.0 and m["n_days"].iloc[0] == 1


def test_outliers_excluded_by_default_and_kept_on_request():
    df = pd.DataFrame([daily("2024-01-02", 40.0, outlier_flag=False), daily("2024-01-03", 900.0, outlier_flag=True)])
    assert monthly_prices(df)["price"].iloc[0] == 40.0
    assert monthly_prices(df, exclude_outliers=False)["price"].iloc[0] == 470.0


def test_monthly_prices_requires_columns():
    with pytest.raises(SchemaError):
        monthly_prices(pd.DataFrame({"date": ["2024-01-01"]}))
