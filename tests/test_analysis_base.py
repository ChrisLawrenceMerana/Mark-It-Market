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


def test_suspect_date_exclusion_is_logged_as_data_error(caplog):
    with caplog.at_level("INFO"):
        apply_exclusions(_frame(), exclude_suspect_dates=True)
    assert "data errors" in caplog.text
    assert "INVESTIGATION" not in caplog.text


def test_suspect_date_report_lists_only_suspect_rows():
    from src.analysis_base import suspect_date_report
    rep = suspect_date_report(_frame())
    assert len(rep) == 1 and rep.loc[0, "rows"] == 1
    assert rep.loc[0, "status"] == "excluded - data error"


def test_check_fixed_commodities_reports_missing_years():
    from src.analysis_base import check_fixed_commodities
    d = pd.DataFrame({
        "date": pd.to_datetime(["2021-09-01", "2022-03-01", "2021-09-01"]),
        "commodity_series": ["Tomato", "Tomato", "Tilapia"],
    })
    out = check_fixed_commodities(d, ("Tomato", "Tilapia"), "2021-09-01", "2022-12-31")
    assert out.to_dict("records") == [{"commodity_series": "Tilapia", "year": 2022}]
