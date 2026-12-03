"""Q2: which markets are cheapest and priciest?

A *cell* is one (date, commodity_series) pair with at least ``min_markets``
priced markets. Inside a cell every market's ``price_mid`` is divided by the cell
median. Per market we report the mean ratio and the share of its cells in which
it was cheapest / priciest. Ties are split equally (k tied markets get 1/k each).
Each share is compared with the share expected by chance, the mean of 1/n over
the cells the market appears in (n = markets in the cell).

Three implementations give the same table: ``q2_numpy`` (the one used),
``q2_loop`` (slow reference for the test) and ``q2_pandas`` (for the benchmark).

Usage (from the project root):
    python -m src.q2_prices
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from src.analysis_base import SUSPECT_DATES
from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

CELL = ["date", "commodity_series"]
REQUIRED_COLUMNS = CELL + ["market", "price_mid"]
MIN_MARKETS = 10
RESULT_COLUMNS = [
    "market", "n_cells", "mean_ratio",
    "cheapest_share", "priciest_share", "expected_share",
    "cheapest_vs_expected", "priciest_vs_expected",
]


def prepare(df: pd.DataFrame, exclude_outliers: bool = True,
            exclude_suspect_dates: bool = False) -> pd.DataFrame:
    """Return the priced rows used by Q2, checking one row per market per cell.

    Rows without a ``price_mid`` are dropped. Rows with ``outlier_flag`` are
    dropped by default (the same rule as ``src.merge.monthly_prices``). With
    ``exclude_suspect_dates`` the rows on ``SUSPECT_DATES`` (known data errors)
    are dropped too; ``run_q2`` and Q3 turn this on.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Q2 input is missing column(s): {missing}")
    keep = df["price_mid"].notna()
    if exclude_outliers and "outlier_flag" in df.columns:
        keep &= ~df["outlier_flag"].astype("boolean").fillna(False).astype(bool)
    if exclude_suspect_dates:
        keep &= ~pd.to_datetime(df["date"]).isin(pd.to_datetime(list(SUSPECT_DATES)))
    out = df.loc[keep, REQUIRED_COLUMNS].reset_index(drop=True)
    # (low + high) / 2 can differ in the last bit for equal midpoints; round so ties stay ties.
    out["price_mid"] = out["price_mid"].astype(float).round(6)
    if out[CELL + ["market"]].isna().any().any():
        raise SchemaError("Q2 input has missing date, commodity_series or market")
    if out.duplicated(CELL + ["market"]).any():
        raise SchemaError("Q2 input has more than one row per (date, commodity_series, market)")
    if (out["price_mid"] <= 0).any():
        raise SchemaError("Q2 input has non-positive price_mid values")
    return out


def encode(d: pd.DataFrame):
    """Turn a prepared frame into integer cell codes, market codes and prices."""
    cell = d.groupby(CELL, sort=False).ngroup().to_numpy(dtype=np.int64)
    market, names = pd.factorize(d["market"], sort=True)
    return cell, market.astype(np.int64), d["price_mid"].to_numpy(dtype=np.float64), np.asarray(names)


def q2_kernel(cell, market, price, n_markets: int, min_markets: int = MIN_MARKETS):
    """Vectorised NumPy core of Q2.

    Args:
        cell: Integer cell code per row, covering 0..n_cells-1 with no gaps.
        market: Integer market code per row, in 0..n_markets-1.
        price: Positive, finite price per row.
        n_markets: Number of distinct markets.
        min_markets: Smallest cell size that is kept.

    Returns:
        Array of shape (n_markets, 5): n_cells, mean ratio, cheapest share,
        priciest share, expected share. Markets with no eligible cell have
        n_cells = 0 and NaN elsewhere.
    """
    out = np.full((n_markets, 5), np.nan)
    out[:, 0] = 0
    if price.size == 0:
        return out

    # Sort by cell, then price: each cell becomes a contiguous ascending block.
    order = np.lexsort((price, cell))
    cell, market, price = cell[order], market[order], price[order]
    size = np.bincount(cell)
    start = np.cumsum(size) - size
    low_mid = start + (size - 1) // 2
    high_mid = start + size // 2
    med = (price[low_mid] + price[high_mid]) / 2

    keep = size[cell] >= min_markets
    ratio = price / med[cell]
    is_min = price == price[start][cell]
    is_max = price == price[start + size - 1][cell]
    n_min = np.bincount(cell, weights=is_min)
    n_max = np.bincount(cell, weights=is_max)

    c, m = cell[keep], market[keep]
    count = np.bincount(m, minlength=n_markets)
    totals = [
        np.bincount(m, weights=w, minlength=n_markets)
        for w in (ratio[keep], is_min[keep] / n_min[c], is_max[keep] / n_max[c], 1 / size[c])
    ]
    seen = count > 0
    out[:, 0] = count
    for k, total in enumerate(totals, start=1):
        out[seen, k] = total[seen] / count[seen]
    return out


def _table(names, stats) -> pd.DataFrame:
    """Build the sorted result table from a (n_markets, 5) array."""
    t = pd.DataFrame(stats, columns=RESULT_COLUMNS[1:6])
    t.insert(0, "market", names)
    t = t[t["n_cells"] > 0].copy()
    t["n_cells"] = t["n_cells"].astype(int)
    t["cheapest_vs_expected"] = t["cheapest_share"] / t["expected_share"]
    t["priciest_vs_expected"] = t["priciest_share"] / t["expected_share"]
    return t.sort_values(["mean_ratio", "market"]).reset_index(drop=True)[RESULT_COLUMNS]


def q2_numpy(d: pd.DataFrame, min_markets: int = MIN_MARKETS) -> pd.DataFrame:
    """Q2 table using the NumPy kernel. ``d`` must come from :func:`prepare`."""
    cell, market, price, names = encode(d)
    return _table(names, q2_kernel(cell, market, price, len(names), min_markets))


def q2_loop(d: pd.DataFrame, min_markets: int = MIN_MARKETS) -> pd.DataFrame:
    """Slow, plain-Python reference. Deliberately shares no maths with NumPy."""
    cells: dict = {}
    for date, series, market, price in zip(*(d[c].tolist() for c in REQUIRED_COLUMNS)):
        cells.setdefault((date, series), []).append((market, price))

    acc: dict = {}
    for rows in cells.values():
        n = len(rows)
        if n < min_markets:
            continue
        prices = [p for _, p in rows]
        med, lo, hi = median(prices), min(prices), max(prices)
        n_lo, n_hi = prices.count(lo), prices.count(hi)
        for market, p in rows:
            a = acc.setdefault(market, [0, 0.0, 0.0, 0.0, 0.0])
            a[0] += 1
            a[1] += p / med
            a[2] += 1 / n_lo if p == lo else 0.0
            a[3] += 1 / n_hi if p == hi else 0.0
            a[4] += 1 / n

    names = sorted(acc)
    stats = [[acc[m][0]] + [v / acc[m][0] for v in acc[m][1:]] for m in names]
    return _table(names, np.array(stats, dtype=float).reshape(len(names), 5))


def q2_pandas(d: pd.DataFrame, min_markets: int = MIN_MARKETS) -> pd.DataFrame:
    """Idiomatic pandas version (built-in group transforms, no Python lambdas)."""
    n = d.groupby(CELL)["price_mid"].transform("size")
    d = d.assign(n=n)[n >= min_markets]
    if d.empty:
        return _table(np.array([], dtype=object), np.empty((0, 5)))
    g = d.groupby(CELL)["price_mid"]
    d = d.assign(
        ratio=d["price_mid"] / g.transform("median"),
        is_min=d["price_mid"] == g.transform("min"),
        is_max=d["price_mid"] == g.transform("max"),
    )
    ties = d.groupby(CELL)[["is_min", "is_max"]].transform("sum")
    d = d.assign(cheap=d["is_min"] / ties["is_min"], pricey=d["is_max"] / ties["is_max"],
                 expected=1 / d["n"])
    t = d.groupby("market").agg(
        n_cells=("ratio", "size"), mean_ratio=("ratio", "mean"),
        cheapest_share=("cheap", "mean"), priciest_share=("pricey", "mean"),
        expected_share=("expected", "mean"))
    return _table(t.index.to_numpy(), t.to_numpy(dtype=float))


def run_q2(input_path="data/clean_markets_v2.csv", output_path="data/q2_market_summary.csv",
           min_markets: int = MIN_MARKETS, exclude_outliers: bool = True) -> pd.DataFrame:
    """Read the refined data, compute the Q2 table and save it."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise DataLoadError(f"Refined data not found: {input_path} (run run_pipeline.py first)")
    df = pd.read_csv(input_path, parse_dates=["date"], low_memory=False)
    d = prepare(df, exclude_outliers, exclude_suspect_dates=True)
    table = q2_numpy(d, min_markets)
    if table.empty:
        raise DataLoadError(f"No (date, commodity_series) cell has at least {min_markets} markets")
    size = d.groupby(CELL).size()
    logger.info("Q2: %d of %d cells have >= %d markets; %d markets",
                int((size >= min_markets).sum()), len(size), min_markets, len(table))
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_path, index=False)
    return table


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Q2: cheapest and priciest markets")
    ap.add_argument("--input", default="data/clean_markets_v2.csv")
    ap.add_argument("--output", default="data/q2_market_summary.csv")
    ap.add_argument("--min-markets", type=int, default=MIN_MARKETS)
    ap.add_argument("--keep-outliers", action="store_true", help="include outlier_flag rows")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    result = run_q2(a.input, a.output, a.min_markets, not a.keep_outliers)
    print(result.round(3).to_string(index=False))
    print(f"\nSaved: {a.output}")
