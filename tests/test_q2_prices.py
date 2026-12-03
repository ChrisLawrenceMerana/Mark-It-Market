"""Tests for src/q2_prices.py, including the verified NumPy task."""
import numpy as np
import pandas as pd
import pytest

from src.loading import SchemaError
from src.q2_prices import prepare, q2_loop, q2_numpy, q2_pandas

NUMERIC = ["n_cells", "mean_ratio", "cheapest_share", "priciest_share",
           "expected_share", "cheapest_vs_expected", "priciest_vs_expected"]


def random_frame(seed, n_dates=25, n_series=4, n_markets=18):
    """Random panel with gaps (odd and even cell sizes, some below 10) and many ties."""
    rng = np.random.default_rng(seed)
    idx = pd.MultiIndex.from_product(
        [pd.date_range("2024-01-01", periods=n_dates),
         [f"item{i}" for i in range(n_series)],
         [f"M{i:02d}" for i in range(n_markets)]],
        names=["date", "commodity_series", "market"])
    df = idx.to_frame(index=False)
    df = df[rng.random(len(df)) < 0.65]
    df["price_mid"] = rng.integers(40, 52, len(df)) * 2.5
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)


def one_cell(prices):
    return pd.DataFrame({"date": pd.Timestamp("2024-01-01"), "commodity_series": "Rice",
                         "market": [f"M{i:02d}" for i in range(len(prices))], "price_mid": prices})


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("other", [q2_numpy, q2_pandas])
def test_vectorised_matches_loop(seed, other):
    d = prepare(random_frame(seed))
    slow, fast = q2_loop(d), other(d)
    assert not slow.empty
    assert slow["market"].tolist() == fast["market"].tolist()
    assert np.allclose(slow[NUMERIC].to_numpy(float), fast[NUMERIC].to_numpy(float),
                       rtol=1e-10, atol=1e-12)


def test_hand_computed_cell_with_ties():
    # median of 10 prices = (50 + 50) / 2; two tied cheapest, three tied priciest
    t = q2_numpy(prepare(one_cell([40, 40, 50, 50, 50, 50, 50, 60, 60, 60]))).set_index("market")
    assert t.loc["M00", "mean_ratio"] == pytest.approx(0.8)
    assert t.loc["M00", "cheapest_share"] == pytest.approx(1 / 2)
    assert t.loc["M09", "priciest_share"] == pytest.approx(1 / 3)
    assert t["expected_share"].tolist() == pytest.approx([0.1] * 10)
    assert t["cheapest_share"].sum() == pytest.approx(1)
    assert t["priciest_share"].sum() == pytest.approx(1)


def test_all_tied_cell_equals_expected():
    t = q2_numpy(prepare(one_cell([45.0] * 12)))
    assert np.allclose(t[["cheapest_share", "priciest_share"]], 1 / 12)


@pytest.mark.parametrize("func", [q2_loop, q2_numpy, q2_pandas])
def test_cells_under_ten_markets_are_ignored(func):
    assert func(prepare(one_cell(range(1, 10)))).empty
    assert len(func(prepare(one_cell(range(1, 11))))) == 10


def test_prepare_drops_missing_and_outliers():
    df = one_cell([50.0] * 10 + [np.nan, 500.0])
    df["outlier_flag"] = [False] * 11 + [True]
    assert len(prepare(df)) == 10
    assert len(prepare(df, exclude_outliers=False)) == 11


def test_prepare_can_drop_suspect_dates():
    from src.analysis_base import SUSPECT_DATES
    df = one_cell([50.0] * 10)
    df["date"] = pd.Timestamp(SUSPECT_DATES[0])
    assert len(prepare(df)) == 10
    assert prepare(df, exclude_suspect_dates=True).empty


def test_prepare_rejects_duplicates_and_missing_columns():
    df = one_cell([50.0] * 10)
    with pytest.raises(SchemaError):
        prepare(pd.concat([df, df.head(1)]))
    with pytest.raises(SchemaError):
        prepare(df.drop(columns="price_mid"))


def test_float_noise_does_not_break_ties():
    noisy = (0.1 + 0.2) * 100  # 30.000000000000004
    t = q2_numpy(prepare(one_cell([30.0, noisy] + [40.0] * 8))).set_index("market")
    assert t.loc[["M00", "M01"], "cheapest_share"].tolist() == pytest.approx([0.5, 0.5])
