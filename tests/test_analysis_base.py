"""Tests for src/analysis_base.apply_exclusions (suspect-date handling)."""
import pandas as pd
import pytest

from src.analysis_base import SUSPECT_DATES, apply_exclusions
from src.loading import SchemaError


def _frame():
    return pd.DataFrame({
        "date": pd.to_datetime(["2022-11-27", SUSPECT_DATES[0], "2022-11-29"]),
        "market": ["A", "A", "A"],
        "commodity_series": ["Tomato"] * 3,
        "price_mid": [50.0, 51.0, 52.0],
    })


def test_suspect_dates_kept_by_default():
    assert len(apply_exclusions(_frame())) == 3


def test_suspect_dates_dropped_when_requested():
    out = apply_exclusions(_frame(), exclude_suspect_dates=True)
    assert len(out) == 2
    assert pd.Timestamp(SUSPECT_DATES[0]) not in set(out["date"])


def test_missing_column_raises():
    with pytest.raises(SchemaError):
        apply_exclusions(_frame().drop(columns="price_mid"))


def test_suspect_dates_are_flagged_in_log(caplog):
    with caplog.at_level("WARNING"):
        apply_exclusions(_frame(), exclude_suspect_dates=True)
    assert "FLAG FOR INVESTIGATION" in caplog.text


def test_suspect_date_report_lists_only_suspect_rows():
    from src.analysis_base import suspect_date_report
    rep = suspect_date_report(_frame())
    assert len(rep) == 1 and rep.loc[0, "rows"] == 1
    assert rep.loc[0, "status"].startswith("excluded")
