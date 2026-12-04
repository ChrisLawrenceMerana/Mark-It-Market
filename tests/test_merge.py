"""Tests for src/merge.py (monthly aggregation, CPI mapping, join checks, validity)."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import merge as M
from src.loading import DataLoadError, SchemaError
from src.merge import (MergeCheckError, load_mapping, merge_with_cpi, mom_validity,
                       monthly_prices, rebase_cpi)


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


def make_monthly():
    rows = []
    for m in MONTHS:
        for market in ("A", "B"):
            rows.append({"month": m, "market": market, "commodity": "Rice", "price": 45.0, "n_days": 20})
            rows.append({"month": m, "market": market, "commodity": "Cabbage", "price": 80.0, "n_days": 20})
    return pd.DataFrame(rows)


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


# ---------- merge checks ----------

def run_merge(tmp_path, monthly=None, cpi=None, strict=True):
    cpi = rebase_cpi(make_cpi() if cpi is None else cpi)
    mapping = load_mapping(make_mapping(tmp_path), cpi)
    return merge_with_cpi(make_monthly() if monthly is None else monthly, mapping, cpi, strict=strict)


def test_merge_keeps_row_count_and_adds_cpi(tmp_path):
    monthly = make_monthly()
    merged, checks = run_merge(tmp_path, monthly)
    assert len(merged) == len(monthly)
    assert merged["cpi"].notna().all() and merged["analysis_group"].notna().all()
    vals = checks.set_index("check")["value"]
    assert vals["rows_before_merge"] == vals["rows_after_merge"] == len(monthly)
    assert vals["rows_unmapped_commodity"] == 0 and vals["rows_no_cpi_for_month"] == 0


def test_unmapped_commodity_raises_when_strict(tmp_path):
    monthly = pd.concat([make_monthly(), make_monthly().assign(commodity="Tilapia")])
    with pytest.raises(MergeCheckError, match="unmapped"):
        run_merge(tmp_path, monthly)


def test_unmapped_commodity_reported_when_not_strict(tmp_path):
    monthly = pd.concat([make_monthly(), make_monthly().assign(commodity="Tilapia")])
    merged, checks = run_merge(tmp_path, monthly, strict=False)
    assert len(merged) == len(monthly)
    row = checks.set_index("check").loc["rows_unmapped_commodity"]
    assert row["value"] == len(make_monthly()) and "Tilapia" in row["detail"]


def test_month_missing_from_cpi_is_counted(tmp_path):
    cpi = make_cpi()
    cpi = cpi[cpi["month"] != "2021-12-01"]
    with pytest.raises(MergeCheckError, match="no CPI"):
        run_merge(tmp_path, cpi=cpi)
    _, checks = run_merge(tmp_path, cpi=cpi, strict=False)
    row = checks.set_index("check").loc["rows_no_cpi_for_month"]
    assert row["value"] == 4 and "2021-12" in row["detail"]


def test_duplicate_cpi_keys_fail_cardinality(tmp_path):
    cpi = make_cpi()
    cpi = pd.concat([cpi, cpi.iloc[:1]])
    with pytest.raises(MergeCheckError, match="Cardinality"):
        run_merge(tmp_path, cpi=cpi)


# ---------- validity ----------

def test_validity_is_high_when_prices_follow_cpi(tmp_path):
    rng = np.random.default_rng(0)
    growth = rng.normal(0.01, 0.02, len(MONTHS))
    cpi = make_cpi(codes=("01.1.1.12",), growth=growth)
    rows = []
    for market in ("A", "B"):
        level = 45.0
        for i, m in enumerate(MONTHS):
            level *= 1 + growth[i]
            rows.append({"month": m, "market": market, "commodity": "Rice", "price": level, "n_days": 20})
    mapping = pd.DataFrame({"commodity": ["Rice"], "cpi_code": ["01.1.1.12"], "analysis_group": ["Staples"]})
    merged, _ = merge_with_cpi(pd.DataFrame(rows), mapping, rebase_cpi(cpi))
    out = mom_validity(merged, min_months=5)
    assert len(out) == 1 and out["pearson"].iloc[0] > 0.99


def test_validity_skips_codes_with_too_few_months(tmp_path):
    merged, _ = run_merge(tmp_path)
    assert mom_validity(merged, min_months=100).empty


def test_validity_ignores_non_consecutive_months(tmp_path):
    monthly = make_monthly()
    monthly = monthly[monthly["month"].dt.month % 2 == 1]   # every other month: no consecutive pairs
    merged, _ = run_merge(tmp_path, monthly, strict=False)
    assert mom_validity(merged, min_months=1).empty


# ---------- run_merge ----------

def test_run_merge_missing_refined_file_raises(tmp_path):
    with pytest.raises(DataLoadError, match="not found"):
        M.run_merge(tmp_path / "nope.csv", tmp_path / "cpi.xlsx", tmp_path / "map.csv", tmp_path)


def test_run_merge_writes_the_three_output_files(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "load_cpi", lambda path: make_cpi())
    refined = tmp_path / "refined.csv"
    pd.DataFrame([daily(str(m.date()), 45.0) for m in MONTHS]).to_csv(refined, index=False)
    merged, checks, validity = M.run_merge(refined, tmp_path / "cpi.xlsx",
                                           make_mapping(tmp_path), tmp_path / "out")
    assert len(merged) == len(MONTHS)
    for name in ("merged_monthly.csv", "merge_checks.csv", "cpi_validity.csv"):
        assert (tmp_path / "out" / name).exists()


# ---------- command line ----------

def test_cli_fails_when_refined_file_is_missing(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", "src.merge", "--refined", str(tmp_path / "nope.csv"),
         "--cpi", str(tmp_path / "cpi.xlsx"), "--mapping", str(tmp_path / "map.csv"),
         "--out-dir", str(tmp_path / "out")],
        cwd=project_root, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "not found" in result.stderr


def test_rebase_cpi_missing_base_month_raises():
    with pytest.raises(MergeCheckError, match="Base month"):
        rebase_cpi(make_cpi(), base_month="2019-01-01")
