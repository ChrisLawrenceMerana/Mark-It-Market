"""Phase 2 of data preparation: refine data/clean_markets.csv (output of phase 1).

Phase 1 (src/cleaning.py) fixed structure: names, duplicates, non-positive prices.
Phase 2 fixes problems found when checking the cleaned data against the analytical
questions. Every step is rule-based, logged, and counted in a report table.

Steps (in order):
  1. repair_labels      strip header text spilled into 4 pork commodity labels
  2. drop_rare          drop commodities seen on fewer than `min_commodity_dates` dates
  3. egg_unit           blank egg prices above `egg_max_per_piece` (per-tray values in a per-piece column)
  4. outliers           flag prices far from their (date, commodity) median in `outlier_flag`; prices are kept
                        unless recode_outliers=True
  5. price_mid          add price_mid = (low + high) / 2 (NaN if either side is missing)
  6. commodity_series   add a stable series id (relabelled items share one id); `commodity` is never rewritten
  7. coverage           flag markets with fewer than `min_market_days` priced days (flagged, not dropped)
  8. dtypes             make `available` a nullable boolean

Flags are added instead of deleting rows wherever a later analysis may reasonably choose
differently (short-history markets, outliers).
"""
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["date", "market", "commodity", "unit", "price_low", "price_high"]
KEY = ["date", "market", "commodity"]

# Header text from the next category spilled into the label (3 PDFs in 2023).
# The prices match the clean item, so the label is wrong and the price is right.
LABEL_FIXES = {
    "Fresh Pork Kasim/Pigue Fresh & Frozen Pork Liempo": "Fresh Pork Kasim/Pigue",
    "Frozen Pork Kasim/Pigue Fresh & Frozen Pork Liempo": "Frozen Pork Kasim/Pigue",
    "Fresh Pork Liempo Fresh Whole Chicken": "Fresh Pork Liempo",
    "Frozen Pork Liempo Fresh Whole Chicken": "Frozen Pork Liempo",
}
# Same item under two labels in non-overlapping periods. Kept as a separate column
# so the team can decide; `commodity` itself is never rewritten by this rule.
SERIES_MERGES = {"Galunggong": "Galunggong (Local)"}

EGG_COMMODITY = "Egg (Medium)"
EGG_UNIT = "PHP/piece"


def _blank_prices(df: pd.DataFrame, mask) -> None:
    df.loc[mask, ["price_low", "price_high"]] = np.nan


def refine_markets(
    df: pd.DataFrame,
    *,
    min_commodity_dates: int = 5,
    egg_max_per_piece: float = 30.0,
    outlier_ratio: float = 3.0,
    min_cell_markets: int = 5,
    recode_outliers: bool = False,
    min_market_days: int = 100,
):
    """Return (refined_df, report_df). The input frame is not modified."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Phase-2 input is missing required column(s): {missing}")

    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    report = []

    def record(step, before, changed, note=""):
        report.append({"step": step, "rows_before": before, "rows_after": len(out),
                       "rows_changed": int(changed), "note": note})
        logger.info("%s: %d -> %d rows, %d changed. %s", step, before, len(out), changed, note)

    # 1. repair spilled labels
    before = len(out)
    mask = out["commodity"].isin(LABEL_FIXES)
    out["commodity"] = out["commodity"].replace(LABEL_FIXES)
    record("repair_labels", before, mask.sum(), f"{len(LABEL_FIXES)} label patterns")

    # 2. drop commodities that appear on too few dates
    before = len(out)
    dates_per = out.groupby("commodity")["date"].nunique()
    rare = sorted(dates_per[dates_per < min_commodity_dates].index)
    out = out[~out["commodity"].isin(rare)]
    record("drop_rare", before, before - len(out), f"commodities seen on < {min_commodity_dates} dates: {rare}")

    # 3. egg per-tray values stored in a per-piece column
    before = len(out)
    bad = ((out["commodity"] == EGG_COMMODITY) & (out["unit"] == EGG_UNIT)
           & ((out["price_low"] > egg_max_per_piece) | (out["price_high"] > egg_max_per_piece)))
    _blank_prices(out, bad)
    record("egg_unit", before, bad.sum(), f"egg price > {egg_max_per_piece} per piece set to NaN")

    # 4. outliers relative to the (date, commodity) median across markets
    before = len(out)
    mid = (out["price_low"] + out["price_high"]) / 2
    grp = mid.groupby([out["date"], out["commodity"]])
    n_cell, med = grp.transform("count"), grp.transform("median")
    ratio = mid / med
    flag = (n_cell >= min_cell_markets) & ((ratio > outlier_ratio) | (ratio < 1 / outlier_ratio))
    previous = out["outlier_flag"].fillna(False).astype(bool) if "outlier_flag" in out else False
    out["outlier_flag"] = flag | previous      # keeps earlier flags, so a second run is stable
    if recode_outliers:
        _blank_prices(out, flag)
    record("outliers", before, flag.sum(),
           f"ratio to cell median > {outlier_ratio} or < 1/{outlier_ratio} "
           f"(cells with >= {min_cell_markets} markets); recoded={recode_outliers}")

    # 5. midpoint
    out["price_mid"] = (out["price_low"] + out["price_high"]) / 2
    record("price_mid", len(out), out["price_mid"].notna().sum(), "rows_changed = rows with a midpoint; NaN if low or high is missing")

    # 6. stable series id
    before = len(out)
    out["commodity_series"] = out["commodity"].replace(SERIES_MERGES)
    record("commodity_series", before, (out["commodity_series"] != out["commodity"]).sum(),
           f"relabelled items sharing one id: {SERIES_MERGES}")

    # 7. market coverage flag
    before = len(out)
    days = out.loc[out["price_mid"].notna()].groupby("market")["date"].nunique()
    out["short_history_market"] = out["market"].map(days).fillna(0) < min_market_days
    record("coverage", before, out["short_history_market"].sum(),
           f"rows flagged for markets with < {min_market_days} priced days")

    # 8. dtypes
    before = len(out)
    if "available" in out.columns:
        out["available"] = out["available"].map(
            {True: True, False: False, "True": True, "False": False}).astype("boolean")
    record("dtypes", before, 0, "available -> nullable boolean")

    if out.duplicated(KEY).any():
        raise SchemaError("Duplicate (date, market, commodity) keys after refinement")
    return out.reset_index(drop=True), pd.DataFrame(report)


def market_coverage(df: pd.DataFrame, min_days: int = 100) -> pd.DataFrame:
    """One row per market: first/last priced date, priced days, rows, short-history flag."""
    priced = df[df["price_mid"].notna()]
    cov = priced.groupby("market").agg(first_date=("date", "min"), last_date=("date", "max"),
                                       priced_days=("date", "nunique"), priced_rows=("price_mid", "size"))
    cov = cov.reindex(sorted(df["market"].unique())).fillna({"priced_days": 0, "priced_rows": 0})
    cov["short_history"] = cov["priced_days"] < min_days
    return cov.sort_values("priced_days").reset_index()


def run_refine(input_path="data/clean_markets.csv", output_path="data/clean_markets_v2.csv",
               report_path="data/refine_report.csv", coverage_path="data/market_coverage.csv", **kwargs):
    """Read phase-1 output, refine it, and write the data, report and coverage tables."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise DataLoadError(f"Phase-1 output not found: {input_path} (run run_pipeline.py first)")
    try:
        df = pd.read_csv(input_path, parse_dates=["date"], low_memory=False)
    except Exception as exc:
        raise DataLoadError(f"Cannot read {input_path}: {exc}") from exc

    refined, report = refine_markets(df, **kwargs)
    coverage = market_coverage(refined, kwargs.get("min_market_days", 100))
    for path, frame in ((output_path, refined), (report_path, report), (coverage_path, coverage)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
    logger.info("Saved %s (%d rows), %s, %s", output_path, len(refined), report_path, coverage_path)
    return refined, report, coverage


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 2 data refinement")
    parser.add_argument("--input", default="data/clean_markets.csv")
    parser.add_argument("--output", default="data/clean_markets_v2.csv")
    parser.add_argument("--report", default="data/refine_report.csv")
    parser.add_argument("--coverage", default="data/market_coverage.csv")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    _, rep, _ = run_refine(args.input, args.output, args.report, args.coverage)
    print(rep.to_string(index=False))
