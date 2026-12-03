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