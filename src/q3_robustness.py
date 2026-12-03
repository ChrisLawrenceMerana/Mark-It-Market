"""Q3: do the Q1 and Q2 market rankings hold across years and commodity groups?

Q1 (mean_abs_pct) and Q2 (mean_ratio) are repeated per full calendar year
(2022-2025; 2021 is not sliced because the data only begin in September 2021)
and per analysis group. The "overall" ranking and the group slices cover the Q1
window (September 2021 - December 2025). Suspect dates (data errors) are
excluded throughout. Each slice is
compared with the overall ranking and with every other slice of the same kind
using Spearman's rank correlation on the markets both have (n).

A slice vs "overall" comparison is optimistic, because the overall figure
contains the slice. The slice vs slice rows are the stricter check.

Usage (from the project root):
    python -m src.q3_robustness
"""
from __future__ import annotations

import argparse
import logging
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis_base import (Q1_END, Q1_START, Q3_YEARS, apply_exclusions, load_refined,
                               q1_pairs)
from src.loading import DataLoadError, SchemaError
from src.q1_volatility import MIN_PAIRS, volatility
from src.q2_prices import CELL, MIN_MARKETS, prepare, q2_numpy

logger = logging.getLogger(__name__)

YEARS = tuple(range(Q3_YEARS[0], Q3_YEARS[1] + 1))
MIN_DAYS = 30           # a market needs this many priced days in a Q2 slice or cell
# ASSUMPTION: a year or group holds far fewer pairs than the full period, so
# Q1's 500-pair minimum is lowered for slices. Confirm with the team.
MIN_SLICE_PAIRS = 100
MIN_COMMON = 3          # fewest shared markets for a correlation
VALUE = {"Q1": "mean_abs_pct", "Q2": "mean_ratio"}


def spearman(a: pd.Series, b: pd.Series) -> tuple[float, int]:
    """Spearman correlation of two market-indexed series, and the n used.

    Only labels present and non-missing in both are ranked. Returns NaN when
    n < MIN_COMMON or either side is constant. No scipy needed.
    """
    both = pd.concat([a, b], axis=1, join="inner").dropna()
    n = len(both)
    if n < MIN_COMMON or (both.nunique() < 2).any():
        return np.nan, n
    ranks = both.rank()
    return float(ranks.iloc[:, 0].corr(ranks.iloc[:, 1])), n


def add_group(data: pd.DataFrame, mapping_path) -> pd.DataFrame:
    """Add analysis_group from the mapping. Unmapped series get NaN (logged)."""
    path = Path(mapping_path)
    if not path.exists():
        raise DataLoadError(f"Mapping file not found: {path}")
    m = pd.read_csv(path)
    missing = [c for c in ("commodity", "analysis_group") if c not in m.columns]
    if missing:
        raise SchemaError(f"Mapping is missing column(s): {missing}")
    out = data.assign(analysis_group=data["commodity_series"].map(
        m.set_index("commodity")["analysis_group"]))
    unmapped = sorted(out.loc[out["analysis_group"].isna(), "commodity_series"].unique())
    if unmapped:
        logger.warning("Left out of group slices (unmapped): %s", unmapped)
    return out


def market_days(d: pd.DataFrame, min_markets: int = MIN_MARKETS) -> pd.Series:
    """Distinct dates per market, counting only cells Q2 can compare."""
    size = d.groupby(CELL)["market"].transform("size")
    return d[size >= min_markets].groupby("market")["date"].nunique()


def q1_slice(data: pd.DataFrame, start=Q1_START, end=Q1_END,
             min_pairs: int = MIN_SLICE_PAIRS) -> pd.Series:
    """Q1 metric per market for already-excluded data dated start..end."""
    pairs = q1_pairs(data, start=start, end=end)
    if pairs.empty:
        return pd.Series(dtype=float)
    return volatility(pairs, min_pairs).set_index("market")[VALUE["Q1"]]


def q2_slice(d: pd.DataFrame, min_days: int = MIN_DAYS,
             min_markets: int = MIN_MARKETS) -> pd.Series:
    """Q2 metric per market, keeping markets with at least min_days days."""
    if d.empty:
        return pd.Series(dtype=float)
    table = q2_numpy(d, min_markets).set_index("market")[VALUE["Q2"]]
    days = market_days(d, min_markets)
    return table[table.index.isin(days[days >= min_days].index)]


def slices(data: pd.DataFrame, min_pairs=MIN_SLICE_PAIRS, overall_pairs=MIN_PAIRS,
           min_days=MIN_DAYS, min_markets=MIN_MARKETS) -> dict:
    """{(question, dimension, slice): market -> value}. data needs analysis_group."""
    base = apply_exclusions(data, exclude_suspect_dates=True)
    base = base[base["date"].between(Q1_START, Q1_END)]
    q2 = prepare(data, exclude_suspect_dates=True)
    q2 = q2[q2["date"].between(Q1_START, Q1_END)]
    groups = data.dropna(subset=["analysis_group"]).set_index("commodity_series")["analysis_group"]
    groups = groups[~groups.index.duplicated()]
    q2_group = q2["commodity_series"].map(groups)

    out = {("Q1", "overall", "overall"): q1_slice(base, min_pairs=overall_pairs),
           ("Q2", "overall", "overall"): q2_slice(q2, min_days, min_markets)}
    for y in YEARS:
        out["Q1", "year", str(y)] = q1_slice(base, f"{y}-01-01", f"{y}-12-31", min_pairs)
        out["Q2", "year", str(y)] = q2_slice(q2[q2["date"].dt.year == y], min_days, min_markets)
    for g in sorted(groups.unique()):
        out["Q1", "group", g] = q1_slice(base[base["analysis_group"] == g], min_pairs=min_pairs)
        out["Q2", "group", g] = q2_slice(q2[q2_group == g], min_days, min_markets)
    return out


def compare(results: dict) -> pd.DataFrame:
    """One row per comparison: slice vs overall, and slice vs slice."""
    rows = []
    for q in VALUE:
        for dim in ("year", "group"):
            names = [s for (qq, d, s) in results if qq == q and d == dim]
            todo = [(("overall", "overall"), (dim, s)) for s in names]
            todo += [((dim, a), (dim, b)) for a, b in combinations(names, 2)]
            for left, right in todo:
                rho, n = spearman(results[(q, *left)], results[(q, *right)])
                rows.append({"question": q, "dimension": dim, "slice_a": left[1],
                             "slice_b": right[1], "spearman": rho, "n": n})
    return pd.DataFrame(rows)


def heatmap_table(data: pd.DataFrame, min_days: int = MIN_DAYS,
                  min_markets: int = MIN_MARKETS):
    """Market x group tables (mean price ratio, days). Ratios under min_days are NaN."""
    d = prepare(data, exclude_suspect_dates=True)
    d = d[d["date"].between(Q1_START, Q1_END)]
    groups = data.dropna(subset=["analysis_group"]).set_index("commodity_series")["analysis_group"]
    groups = groups[~groups.index.duplicated()]
    ratios, days = {}, {}
    for g, part in d.groupby(d["commodity_series"].map(groups)):
        ratios[g] = q2_numpy(part, min_markets).set_index("market")["mean_ratio"]
        days[g] = market_days(part, min_markets)
    markets = sorted(d["market"].unique())
    r = pd.DataFrame(ratios, dtype=float).reindex(markets)
    n = pd.DataFrame(days).reindex(index=markets, columns=r.columns).fillna(0).astype(int)
    r.index.name = n.index.name = "market"
    return r.where(n >= min_days), n


def run_q3(input_path="data/clean_markets_v2.csv",
           mapping_path="data/mapping/commodity_to_cpi.csv", out_dir="data"):
    """Compute and save the slice values, comparisons and heatmap tables."""
    data = add_group(load_refined(input_path), mapping_path)
    results = slices(data)
    values = pd.concat(
        [pd.DataFrame({"question": q, "dimension": d, "slice": s,
                       "market": v.index, "value": v.to_numpy()})
         for (q, d, s), v in results.items() if len(v)], ignore_index=True)
    comparisons = compare(results)
    heat, days = heatmap_table(data)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    values.to_csv(out / "q3_slice_values.csv", index=False)
    comparisons.to_csv(out / "q3_rank_correlation.csv", index=False)
    heat.to_csv(out / "q3_heatmap.csv")
    days.to_csv(out / "q3_heatmap_days.csv")
    return comparisons, heat, days


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Q3: do the rankings hold?")
    ap.add_argument("--input", default="data/clean_markets_v2.csv")
    ap.add_argument("--mapping", default="data/mapping/commodity_to_cpi.csv")
    ap.add_argument("--out-dir", default="data")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    comp, _, _ = run_q3(a.input, a.mapping, a.out_dir)
    print(comp.round(3).to_string(index=False))
