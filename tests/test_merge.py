"""Tests for src/merge.py (monthly aggregation, CPI mapping, join checks, validity)."""
import numpy as np
import pandas as pd
import pytest

from src.loading import DataLoadError, SchemaError
from src.merge import load_mapping, monthly_prices, rebase_cpi


MONTHS = pd.date_range("2021-09-01", periods=14, freq="MS")


def make_cpi(codes=("01.1.1.12", "01.1.7.1"), growth=None):
    rows = []
    for k, code in enumerate(codes):
        level = 100.0
        for i, m in enumerate(MONTHS):
            level *= 1 + (growth[i] if growth is not None else 0.01 * (k + 1))
            rows.append({"month": m, "cpi_code": code, "cpi_label": f"label {code}",
                         "cpi_depth": 4, "is_special": False, "cpi": level})
    return pd.DataFrame(rows)


def make_mapping(tmp_path, extra=None, dup=False, bad_code=False):
    rows = [("Rice", "01.1.1.12", "Staples"), ("Cabbage", "01.1.7.1", "Vegetables")]
    if dup:
        rows.append(("Rice", "01.1.1.12", "Staples"))
    if bad_code:
        rows.append(("Mystery", "99.9.9", "Other"))
    path = tmp_path / "map.csv"
    pd.DataFrame(rows, columns=["commodity", "cpi_code", "analysis_group"]).to_csv(path, index=False)
    return path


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


# ---------- mapping ----------

def test_mapping_loads_and_keeps_code_as_text(tmp_path):
    m = load_mapping(make_mapping(tmp_path), make_cpi())
    assert m["cpi_code"].tolist() == ["01.1.1.12", "01.1.7.1"]


def test_mapping_duplicate_commodity_raises(tmp_path):
    with pytest.raises(SchemaError, match="Duplicate"):
        load_mapping(make_mapping(tmp_path, dup=True), make_cpi())


def test_mapping_unknown_cpi_code_raises(tmp_path):
    with pytest.raises(SchemaError, match="99.9.9"):
        load_mapping(make_mapping(tmp_path, bad_code=True), make_cpi())


def test_mapping_missing_file_raises(tmp_path):
    with pytest.raises(DataLoadError):
        load_mapping(tmp_path / "nope.csv", make_cpi())


# ---------- rebase ----------

def test_rebase_is_100_at_base_month():
    r = rebase_cpi(make_cpi())
    base = r[r["month"] == "2021-09-01"]
    assert np.allclose(base["cpi_rebased"], 100.0)
    assert (r.loc[r["month"] > "2021-09-01", "cpi_rebased"] > 100).all()
