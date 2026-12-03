from __future__ import annotations

import argparse
import platform
import sys
import timeit
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.q2_prices import encode, prepare, q2_kernel, q2_loop, q2_numpy, q2_pandas  # noqa: E402


def synthetic(n_dates=800, n_series=22, n_markets=30, seed=0) -> pd.DataFrame:
    """Random stand-in data (not real prices), only for timing."""
    rng = np.random.default_rng(seed)
    df = pd.MultiIndex.from_product(
        [pd.date_range("2022-01-01", periods=n_dates),
         [f"item{i}" for i in range(n_series)], [f"M{i:02d}" for i in range(n_markets)]],
        names=["date", "commodity_series", "market"]).to_frame(index=False)
    df = df[rng.random(len(df)) < 0.7]
    df["price_mid"] = rng.integers(80, 140, len(df)) * 0.5
    return df.reset_index(drop=True)


def interpret(t: pd.DataFrame) -> str:
    """Short reading of the results, built from the measured medians."""
    s = t.set_index("method")["median_s"]
    loop, pdv, npv, kern = s["loop"], s["pandas"], s["numpy"], s["numpy kernel only"]
    order = " < ".join(s.drop("numpy kernel only").sort_values().index)
    return (
        f"Fastest to slowest: {order}. NumPy is {loop / npv:.1f}x as fast as the loop and "
        f"{pdv / npv:.1f}x as fast as pandas (ratios below 1 mean slower). "
        f"The array kernel is {kern / npv:.0%} of the NumPy time; the rest is encoding "
        "keys as integers and building the output table. The loop does its work row by row "
        "in the interpreter. pandas runs compiled code but groups the cells several times, "
        "while the kernel sorts once and reuses that order for the median, minimum and "
        "maximum. Timings depend on the machine and data size.")