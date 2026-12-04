﻿"""Tests for src/diagnostics.py."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import pytest

from src.diagnostics import (
    build_pipeline_summary,
    market_quality,
    missingness_by_commodity,
    missingness_by_year,
    run_diagnostics,
)
from src.loading import SchemaError


def _sample_refined() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.to_datetime(
                [
                    "2021-06-01",
                    "2022-05-10",
                    "2022-11-28",  # in SUSPECT_DATES
                    "2024-03-15",
                    "2024-03-16",
                ]
            ),
            "market": ["Market A", "Market A", "Market A", "Market B", "Market B"],
            "commodity": [
                "Galunggong",
                "Galunggong (Local)",
                "Ampalaya",
                "Tilapia",
                "Tilapia",
            ],
            "commodity_series": [
                "Galunggong (Local)",
                "Galunggong (Local)",
                "Ampalaya",
                "Tilapia",
                "Tilapia",
            ],
            "price_low": [180.0, 200.0, 90.0, np.nan, 150.0],
            "price_high": [200.0, 220.0, 100.0, np.nan, 140.0],  # inverted on last row
            "price_mid": [190.0, 210.0, 95.0, np.nan, 145.0],
            "outlier_flag": [False, True, False, False, False],
            "short_history_market": [False, False, False, True, True],
        }
    )


def test_missingness_by_year_counts_flags_and_missing():
    yr = missingness_by_year(_sample_refined()).set_index("year")
    assert list(yr.index) == [2021, 2022, 2024]
    assert yr.loc[2022, "total_rows"] == 2
    assert yr.loc[2022, "outlier_rows"] == 1
    assert yr.loc[2022, "suspect_date_rows"] == 1
    assert yr.loc[2024, "missing_mid_rows"] == 1
    assert yr.loc[2024, "missing_mid_pct"] == pytest.approx(50.0)
    assert yr.loc[2024, "inverted_price_rows"] == 1


def test_missingness_by_commodity_merges_series():
    comm = missingness_by_commodity(_sample_refined()).set_index("commodity_series")
    assert comm.loc["Galunggong (Local)", "active_years"] == 2
    assert comm.loc["Galunggong (Local)", "priced_dates"] == 2
    assert comm.loc["Tilapia", "missing_mid_pct"] == pytest.approx(50.0)


def test_market_quality_flags_short_history_and_inversions():
    mq = market_quality(_sample_refined(), min_days=2).set_index("market")
    assert mq.loc["Market A", "priced_days"] == 3
    assert bool(mq.loc["Market A", "short_history"]) is False
    assert mq.loc["Market B", "priced_days"] == 1
    assert bool(mq.loc["Market B", "short_history"]) is True
    assert mq.loc["Market B", "inverted_price_rows"] == 1


def test_schema_error_on_missing_columns():
    bad = pd.DataFrame({"date": ["2022-01-01"], "market": ["Market A"]})
    with pytest.raises(SchemaError):
        missingness_by_year(bad)


def test_run_diagnostics_writes_all_tables(tmp_path):
    inp = tmp_path / "clean_markets_v2.csv"
    _sample_refined().to_csv(inp, index=False)
    tables = run_diagnostics(input_path=inp, out_dir=tmp_path, min_days=2)
    assert len(tables) == 4
    for name in tables:
        assert (tmp_path / name).exists()


def test_build_pipeline_summary_warns_for_each_missing_report(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        summary = build_pipeline_summary(tmp_path)
    assert summary.empty
    for name in ("cleaning_report.csv", "refine_report.csv", "merge_checks.csv"):
        assert name in caplog.text
