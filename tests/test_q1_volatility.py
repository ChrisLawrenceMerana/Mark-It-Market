"""Tests for src/analysis_base.py and src/q1_volatility.py."""

import pandas as pd
import pytest
import numpy as np
from src.q1_volatility import volatility
from src.analysis_base import FIXED_COMMODITIES, apply_exclusions, q1_pairs
from src.loading import SchemaError


def rows(dates, prices, market="A", series="Tomato"):
    return pd.DataFrame({"date": pd.to_datetime(dates), "market": market,
                         "commodity_series": series, "price_mid": prices})

def pairs_of(changes, market="A", series="Tomato"):
    return pd.DataFrame({"market": market, "commodity_series": series,
                         "abs_pct": np.asarray(changes, float)})

def test_gap_rule_keeps_the_limit_and_drops_one_day_more():
    d = rows(["2024-01-05", "2024-01-08", "2024-01-12"], [100.0, 110.0, 121.0])
    p = q1_pairs(d)
    assert p["gap_days"].tolist() == [3]
    assert p["abs_pct"].tolist() == pytest.approx([10.0])


def test_pairs_never_cross_markets_or_commodities():
    d = pd.concat([rows(["2024-01-01"], [100.0]), rows(["2024-01-02"], [200.0], market="B"),
                   rows(["2024-01-03"], [300.0], series="Tilapia")])
    assert q1_pairs(d).empty


def test_unsorted_input_and_price_falls():
    p = q1_pairs(rows(["2024-01-02", "2024-01-01"], [90.0, 100.0]))
    assert p["abs_pct"].tolist() == pytest.approx([10.0])


def test_fixed_set_and_years():
    assert len(set(FIXED_COMMODITIES)) == 11
    d = pd.concat([rows(["2024-01-01", "2024-01-02"], [1.0, 2.0], series="Eggplant"),
                   rows(["2021-12-31", "2022-01-01"], [1.0, 2.0])])
    assert q1_pairs(d).empty


def test_excluded_row_is_not_paired_and_gap_applies_across_it():
    d = rows(["2024-01-01", "2024-01-03", "2024-01-05"], [100.0, 900.0, 100.0])
    d["outlier_flag"] = [False, True, False]
    assert q1_pairs(apply_exclusions(d)).empty
    assert len(q1_pairs(apply_exclusions(d, exclude_outliers=False))) == 2


def test_suspect_dates_are_excluded_by_default():
    d = rows(["2025-09-25", "2025-09-26"], [100.0, 8.0])
    assert len(apply_exclusions(d)) == 1
    assert len(apply_exclusions(d, exclude_suspect_dates=False)) == 2


def test_apply_exclusions_rejects_duplicates():
    with pytest.raises(SchemaError):
        apply_exclusions(rows(["2024-01-01", "2024-01-01"], [1.0, 2.0]))

 
def test_metric_variants_hand_computed():
    p = pd.concat([pairs_of([0, 2, 4, 100]), pairs_of([2, 2, 2, 2], market="B")])
    t = volatility(p, min_pairs=1, winsor_q=0.75).set_index("market")
    cap = p["abs_pct"].quantile(0.75)
    assert t.loc["A", "mean_abs_pct"] == pytest.approx(26.5)
    assert t.loc["A", "zero_share"] == pytest.approx(0.25)
    assert t.loc["A", "winsorised"] == pytest.approx((0 + 2 + min(4, cap) + cap) / 4)
    assert t.loc["A", "standardised"] == pytest.approx(26.5 / 14.25)


def test_standardising_removes_commodity_mix():
    p = pd.concat([pairs_of([10] * 4, "A", "Tomato"), pairs_of([1] * 4, "B", "Sugar (Washed)")])
    t = volatility(p, min_pairs=1)
    assert t["standardised"].tolist() == pytest.approx([1.0, 1.0])


def test_minimum_pairs_boundary():
    p = pd.concat([pairs_of([1] * 500), pairs_of([1] * 499, market="B")])
    assert volatility(p)["market"].tolist() == ["A"]