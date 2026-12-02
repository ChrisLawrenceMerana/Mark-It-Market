"""Tests for src/refine.py (phase-2 refinement of clean_markets.csv)."""
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.loading import DataLoadError, SchemaError
from src.refine import LABEL_FIXES, market_coverage, refine_markets, run_refine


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
        refine_markets(frame([row(), row()]), min_commodity_dates=1)


def test_date_column_is_converted_to_datetime():
    out, _ = refine_markets(frame([row(date="2024-01-02")]), min_commodity_dates=1)
    assert pd.api.types.is_datetime64_any_dtype(out["date"])


# ---------- 1. label repair ----------

def test_polluted_labels_are_repaired():
    rows = many_dates() + [row(date="2023-11-17", commodity=bad) for bad in LABEL_FIXES]
    out, _ = refine_markets(frame(rows), min_commodity_dates=1)
    assert not out["commodity"].isin(LABEL_FIXES).any()
    assert {"Fresh Pork Kasim/Pigue", "Frozen Pork Liempo"} <= set(out["commodity"])


def test_repair_keeps_prices_and_row_count():
    df = frame([row(commodity="Fresh Pork Liempo Fresh Whole Chicken", low=340, high=360)])
    out, report = refine_markets(df, min_commodity_dates=1)
    assert len(out) == 1
    assert out.loc[0, "commodity"] == "Fresh Pork Liempo"
    assert out.loc[0, "price_low"] == 340 and out.loc[0, "price_high"] == 360
    assert report.loc[report.step == "repair_labels", "rows_changed"].iloc[0] == 1


# ---------- 2. rare commodities ----------

def test_rare_commodity_dropped_and_common_kept():
    rows = many_dates("Tomato", 5) + [row(commodity="Sugar (Refined)")]
    out, report = refine_markets(frame(rows), min_commodity_dates=5)
    assert "Sugar (Refined)" not in set(out["commodity"])
    assert (out["commodity"] == "Tomato").sum() == 5
    assert report.loc[report.step == "drop_rare", "rows_changed"].iloc[0] == 1


# ---------- 3. egg unit ----------

def test_egg_tray_price_blanked():
    rows = many_dates("Egg (Medium)", 3, unit="PHP/piece", low=8.0, high=8.0)
    rows.append(row(date="2024-02-01", commodity="Egg (Medium)", unit="PHP/piece", low=240.0, high=250.0))
    out, report = refine_markets(frame(rows), min_commodity_dates=1)
    bad = out[out["date"] == "2024-02-01"].iloc[0]
    assert pd.isna(bad["price_low"]) and pd.isna(bad["price_high"])
    assert (out["price_low"].dropna() == 8.0).all()
    assert report.loc[report.step == "egg_unit", "rows_changed"].iloc[0] == 1


def test_high_price_for_other_commodity_not_touched_by_egg_rule():
    out, _ = refine_markets(frame([row(commodity="Well-milled Rice (Local)", low=45, high=250)]),
                            min_commodity_dates=1, min_cell_markets=99)
    assert out.loc[0, "price_high"] == 250


# ---------- 4. outliers ----------

def six_market_cell(outlier_price):
    rows = [row(market=f"M{i}", low=50.0, high=50.0) for i in range(5)]
    rows.append(row(market="M5", low=outlier_price, high=outlier_price))
    return frame(rows)


def test_outlier_flagged_but_kept_by_default():
    out, _ = refine_markets(six_market_cell(500.0), min_commodity_dates=1)
    bad = out[out["market"] == "M5"].iloc[0]
    assert bool(bad["outlier_flag"]) and bad["price_low"] == 500.0 and bad["price_mid"] == 500.0
    assert out["outlier_flag"].sum() == 1
    assert len(out) == 6


def test_outlier_recoded_only_when_asked():
    out, _ = refine_markets(six_market_cell(500.0), min_commodity_dates=1, recode_outliers=True)
    bad = out[out["market"] == "M5"].iloc[0]
    assert bool(bad["outlier_flag"]) and pd.isna(bad["price_low"]) and pd.isna(bad["price_mid"])


def test_small_cell_not_flagged():
    rows = [row(market=f"M{i}", low=50.0, high=50.0) for i in range(3)]
    rows.append(row(market="M3", low=500.0, high=500.0))
    out, _ = refine_markets(frame(rows), min_commodity_dates=1, min_cell_markets=5)
    assert not out["outlier_flag"].any()


def test_normal_variation_not_flagged():
    rows = [row(market=f"M{i}", low=40.0 + 5 * i, high=40.0 + 5 * i) for i in range(6)]
    out, _ = refine_markets(frame(rows), min_commodity_dates=1)
    assert not out["outlier_flag"].any()


# ---------- 5. midpoint ----------

def test_price_mid_is_average():
    out, _ = refine_markets(frame([row(low=40.0, high=60.0)]), min_commodity_dates=1)
    assert out.loc[0, "price_mid"] == 50.0


def test_price_mid_nan_when_one_side_missing():
    out, _ = refine_markets(frame([row(low=40.0, high=None)]), min_commodity_dates=1)
    assert pd.isna(out.loc[0, "price_mid"])


# ---------- 6. series id ----------

def test_commodity_series_merges_galunggong_without_touching_commodity():
    rows = [row(commodity="Galunggong"), row(date="2024-01-03", commodity="Galunggong (Local)")]
    out, _ = refine_markets(frame(rows), min_commodity_dates=1)
    assert set(out["commodity_series"]) == {"Galunggong (Local)"}
    assert set(out["commodity"]) == {"Galunggong", "Galunggong (Local)"}


def test_commodity_series_identity_for_others():
    out, _ = refine_markets(frame([row(commodity="Tilapia")]), min_commodity_dates=1)
    assert out.loc[0, "commodity_series"] == "Tilapia"


# ---------- 7. coverage ----------

def coverage_frame():
    rows = [row(date=f"2024-01-0{d}", market="A") for d in (1, 2, 3)]
    rows += [row(date=f"2024-01-0{d}", market="B") for d in (1, 2)]
    rows.append(row(date="2024-01-03", market="B", low=None, high=None))  # unpriced day
    return frame(rows).drop_duplicates(["date", "market", "commodity"], keep="last")


def test_short_history_flag_counts_priced_days_only():
    out, _ = refine_markets(coverage_frame(), min_commodity_dates=1, min_market_days=3)
    assert not out.loc[out.market == "A", "short_history_market"].any()
    assert out.loc[out.market == "B", "short_history_market"].all()


def test_market_coverage_table():
    out, _ = refine_markets(coverage_frame(), min_commodity_dates=1, min_market_days=3)
    cov = market_coverage(out, min_days=3).set_index("market")
    assert cov.loc["A", "priced_days"] == 3 and cov.loc["B", "priced_days"] == 2
    assert cov.loc["B", "short_history"] and not cov.loc["A", "short_history"]
    assert cov.loc["A", "first_date"] == pd.Timestamp("2024-01-01")


# ---------- 8. dtypes ----------

def test_available_becomes_nullable_boolean():
    rows = [row(available="True"), row(date="2024-01-03", available="False"),
            row(date="2024-01-04", available=None)]
    out, _ = refine_markets(frame(rows), min_commodity_dates=1)
    assert str(out["available"].dtype) == "boolean"
    assert out["available"].tolist()[:2] == [True, False] and pd.isna(out["available"].iloc[2])


# ---------- contract and robustness ----------

def test_missing_required_column_raises():
    with pytest.raises(SchemaError, match="unit"):
        refine_markets(frame([row()]).drop(columns="unit"))


def test_input_not_modified():
    df = six_market_cell(500.0)
    snapshot = df.copy()
    refine_markets(df, min_commodity_dates=1)
    assert_frame_equal(df, snapshot)


def test_output_key_unique_and_report_consistent():
    out, report = refine_markets(six_market_cell(500.0), min_commodity_dates=1)
    assert not out.duplicated(["date", "market", "commodity"]).any()
    assert list(report["step"]) == ["repair_labels", "drop_rare", "egg_unit", "outliers",
                                    "price_mid", "commodity_series", "coverage", "dtypes"]
    assert report["rows_after"].iloc[-1] == len(out)


def test_running_twice_gives_same_result():
    rows = (many_dates("Egg (Medium)", 3, unit="PHP/piece", low=8.0, high=8.0)
            + [row(date="2024-02-01", commodity="Egg (Medium)", unit="PHP/piece", low=240.0, high=250.0)]
            + [row(date="2023-11-17", commodity="Fresh Pork Liempo Fresh Whole Chicken")])
    rows += six_market_cell(500.0).to_dict("records")
    once, _ = refine_markets(frame(rows), min_commodity_dates=1)
    twice, _ = refine_markets(once, min_commodity_dates=1)
    assert_frame_equal(once, twice)


def test_empty_frame_returns_empty():
    empty = frame([row()]).iloc[0:0]
    out, report = refine_markets(empty, min_commodity_dates=1)
    assert len(out) == 0 and len(report) == 8


# ---------- file runner ----------

def test_run_refine_writes_outputs(tmp_path):
    src = tmp_path / "clean.csv"
    six_market_cell(500.0).to_csv(src, index=False)
    refined, report, cov = run_refine(src, tmp_path / "v2.csv", tmp_path / "rep.csv",
                                      tmp_path / "cov.csv", min_commodity_dates=1)
    assert (tmp_path / "v2.csv").exists() and (tmp_path / "rep.csv").exists()
    assert (tmp_path / "cov.csv").exists()
    assert len(pd.read_csv(tmp_path / "v2.csv")) == len(refined)


def test_run_refine_missing_input_raises(tmp_path):
    with pytest.raises(DataLoadError):
        run_refine(tmp_path / "nope.csv", tmp_path / "o.csv", tmp_path / "r.csv", tmp_path / "c.csv")


# ---------- command line ----------

def test_cli_fails_when_input_is_missing(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", "src.refine", "--input", str(tmp_path / "nope.csv"),
         "--output", str(tmp_path / "o.csv"), "--report", str(tmp_path / "r.csv"),
         "--coverage", str(tmp_path / "c.csv")],
        cwd=project_root, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "not found" in result.stderr
