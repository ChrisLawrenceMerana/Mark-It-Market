"""Phase 4 diagnostics: data quality, missingness, outlier, and coverage audits.

Reads the refined market table (``data/clean_markets_v2.csv``) and optional
pipeline audit reports (``cleaning_report.csv``, ``refine_report.csv``,
``merge_checks.csv``) and writes summary diagnostic tables under ``<out-dir>``:

    diag_missingness_by_year.csv       yearly row, date, market, missingness & flag counts
    diag_missingness_by_commodity.csv  per-commodity_series span, coverage & flag counts
    diag_market_quality.csv            per-market coverage, outliers, suspect dates & inversions
    diag_pipeline_summary.csv          combined end-to-end pipeline audit summary

Usage (from the project root):
    python -m src.diagnostics
    python -m src.diagnostics --input data/clean_markets_v2.csv --out-dir data
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from src.analysis_base import SUSPECT_DATES, load_refined
from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

REQUIRED_DIAG_COLUMNS = [
    "date",
    "market",
    "commodity",
    "commodity_series",
    "price_low",
    "price_high",
    "price_mid",
]


def _prepare_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Validate schema and attach normalized boolean diagnostic columns."""
    missing = [c for c in REQUIRED_DIAG_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Diagnostics input missing column(s): {missing}")

    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    out["year"] = out["date"].dt.year
    out["is_priced"] = out["price_mid"].notna()
    out["is_outlier"] = (
        out["outlier_flag"].astype("boolean").fillna(False).astype(bool)
        if "outlier_flag" in out.columns
        else False
    )
    out["is_short_history"] = (
        out["short_history_market"].astype("boolean").fillna(False).astype(bool)
        if "short_history_market" in out.columns
        else False
    )
    suspect_ts = pd.to_datetime(list(SUSPECT_DATES))
    out["is_suspect_date"] = out["date"].isin(suspect_ts)
    out["is_inverted"] = (
        out["price_low"].notna()
        & out["price_high"].notna()
        & (out["price_low"] > out["price_high"])
    )
    return out


def missingness_by_year(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize row counts, missingness rates, and anomaly flags per year."""
    d = _prepare_flags(df)
    if d.empty:
        return pd.DataFrame(
            columns=[
                "year",
                "total_rows",
                "priced_rows",
                "missing_mid_rows",
                "missing_mid_pct",
                "distinct_dates",
                "distinct_markets",
                "distinct_series",
                "outlier_rows",
                "suspect_date_rows",
                "inverted_price_rows",
                "short_history_rows",
            ]
        )

    grp = d.groupby("year", sort=True)
    summary = grp.agg(
        total_rows=("price_mid", "size"),
        priced_rows=("is_priced", "sum"),
        distinct_dates=("date", "nunique"),
        distinct_markets=("market", "nunique"),
        distinct_series=("commodity_series", "nunique"),
        outlier_rows=("is_outlier", "sum"),
        suspect_date_rows=("is_suspect_date", "sum"),
        inverted_price_rows=("is_inverted", "sum"),
        short_history_rows=("is_short_history", "sum"),
    ).reset_index()

    summary["missing_mid_rows"] = summary["total_rows"] - summary["priced_rows"]
    summary["missing_mid_pct"] = (
        (summary["missing_mid_rows"] / summary["total_rows"]) * 100
    ).round(2)

    cols = [
        "year",
        "total_rows",
        "priced_rows",
        "missing_mid_rows",
        "missing_mid_pct",
        "distinct_dates",
        "distinct_markets",
        "distinct_series",
        "outlier_rows",
        "suspect_date_rows",
        "inverted_price_rows",
        "short_history_rows",
    ]
    return summary[cols]


def missingness_by_commodity(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize date span, active years, missingness, and flags per commodity_series."""
    d = _prepare_flags(df)
    if d.empty:
        return pd.DataFrame(
            columns=[
                "commodity_series",
                "first_date",
                "last_date",
                "active_years",
                "total_rows",
                "priced_rows",
                "missing_mid_pct",
                "priced_dates",
                "outlier_rows",
                "suspect_date_rows",
            ]
        )

    priced = d[d["is_priced"]]
    priced_dates = priced.groupby("commodity_series")["date"].nunique()
    active_years = priced.groupby("commodity_series")["year"].nunique()

    summary = (
        d.groupby("commodity_series", sort=True)
        .agg(
            first_date=("date", "min"),
            last_date=("date", "max"),
            total_rows=("price_mid", "size"),
            priced_rows=("is_priced", "sum"),
            outlier_rows=("is_outlier", "sum"),
            suspect_date_rows=("is_suspect_date", "sum"),
        )
        .reset_index()
    )
    summary["active_years"] = (
        summary["commodity_series"].map(active_years).fillna(0).astype(int)
    )
    summary["priced_dates"] = (
        summary["commodity_series"].map(priced_dates).fillna(0).astype(int)
    )
    summary["missing_mid_pct"] = (
        ((summary["total_rows"] - summary["priced_rows"]) / summary["total_rows"]) * 100
    ).round(2)

    cols = [
        "commodity_series",
        "first_date",
        "last_date",
        "active_years",
        "total_rows",
        "priced_rows",
        "missing_mid_pct",
        "priced_dates",
        "outlier_rows",
        "suspect_date_rows",
    ]
    return summary[cols].sort_values(["active_years", "priced_rows"], ascending=[False, False]).reset_index(drop=True)


def market_quality(df: pd.DataFrame, min_days: int = 100) -> pd.DataFrame:
    """Summarize per-market priced days, row counts, and anomaly counts."""
    d = _prepare_flags(df)
    if d.empty:
        return pd.DataFrame(
            columns=[
                "market",
                "first_priced_date",
                "last_priced_date",
                "priced_days",
                "total_rows",
                "priced_rows",
                "missing_mid_pct",
                "outlier_rows",
                "suspect_date_rows",
                "inverted_price_rows",
                "short_history",
            ]
        )

    priced = d[d["is_priced"]]
    p_agg = priced.groupby("market").agg(
        first_priced_date=("date", "min"),
        last_priced_date=("date", "max"),
        priced_days=("date", "nunique"),
        priced_rows=("price_mid", "size"),
    )

    all_agg = d.groupby("market").agg(
        total_rows=("price_mid", "size"),
        outlier_rows=("is_outlier", "sum"),
        suspect_date_rows=("is_suspect_date", "sum"),
        inverted_price_rows=("is_inverted", "sum"),
    )

    out = all_agg.join(p_agg, how="left")
    out["priced_days"] = out["priced_days"].fillna(0).astype(int)
    out["priced_rows"] = out["priced_rows"].fillna(0).astype(int)
    out["missing_mid_pct"] = (
        ((out["total_rows"] - out["priced_rows"]) / out["total_rows"]) * 100
    ).round(2)
    out["short_history"] = out["priced_days"] < min_days

    cols = [
        "market",
        "first_priced_date",
        "last_priced_date",
        "priced_days",
        "total_rows",
        "priced_rows",
        "missing_mid_pct",
        "outlier_rows",
        "suspect_date_rows",
        "inverted_price_rows",
        "short_history",
    ]
    return out.reset_index()[cols].sort_values("priced_days").reset_index(drop=True)


def _warn_missing(path: Path) -> None:
    """Log that an audit report is absent, so an incomplete summary is not mistaken for a full one."""
    logger.warning("Pipeline summary is incomplete: %s not found (run run_pipeline.py first)", path)


def build_pipeline_summary(out_dir: str | Path = "data") -> pd.DataFrame:
    """Combine phase-1, phase-2, and phase-3 audit CSVs if available."""
    out_dir = Path(out_dir)
    records: list[dict[str, object]] = []

    clean_rep = out_dir / "cleaning_report.csv"
    if not clean_rep.exists():
        _warn_missing(clean_rep)
    else:
        c = pd.read_csv(clean_rep)
        for _, row in c.iterrows():
            records.append(
                {
                    "phase": "phase_1_cleaning",
                    "step": row["step"],
                    "rows_before": row["rows_before"],
                    "rows_after": row["rows_after"],
                    "detail": f"markets={row['markets_after']}, missing_prices={row['missing_prices_after']}",
                }
            )

    ref_rep = out_dir / "refine_report.csv"
    if not ref_rep.exists():
        _warn_missing(ref_rep)
    else:
        r = pd.read_csv(ref_rep)
        for _, row in r.iterrows():
            records.append(
                {
                    "phase": "phase_2_refine",
                    "step": row["step"],
                    "rows_before": row["rows_before"],
                    "rows_after": row["rows_after"],
                    "detail": f"changed={row['rows_changed']}; {row['note']}",
                }
            )

    merge_rep = out_dir / "merge_checks.csv"
    if not merge_rep.exists():
        _warn_missing(merge_rep)
    else:
        m = pd.read_csv(merge_rep)
        for _, row in m.iterrows():
            records.append(
                {
                    "phase": "phase_3_merge",
                    "step": row["check"],
                    "rows_before": pd.NA,
                    "rows_after": row["value"],
                    "detail": "merge_checks",
                }
            )

    return pd.DataFrame(
        records, columns=["phase", "step", "rows_before", "rows_after", "detail"]
    )


def run_diagnostics(
    input_path: str | Path = "data/clean_markets_v2.csv",
    out_dir: str | Path = "data",
    min_days: int = 100,
) -> dict[str, pd.DataFrame]:
    """Run all P4 diagnostics and save CSV outputs under ``out_dir``."""
    df = load_refined(input_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    tables = {
        "diag_missingness_by_year.csv": missingness_by_year(df),
        "diag_missingness_by_commodity.csv": missingness_by_commodity(df),
        "diag_market_quality.csv": market_quality(df, min_days=min_days),
        "diag_pipeline_summary.csv": build_pipeline_summary(out),
    }

    for filename, table in tables.items():
        table.to_csv(out / filename, index=False)
        logger.info("Saved %s (%d rows)", out / filename, len(table))

    return tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 4 data quality and coverage diagnostics")
    parser.add_argument("--input", default="data/clean_markets_v2.csv")
    parser.add_argument("--out-dir", default="data")
    parser.add_argument("--min-days", type=int, default=100)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    res = run_diagnostics(args.input, args.out_dir, args.min_days)
    print("\n--- Missingness by Year ---")
    print(res["diag_missingness_by_year.csv"].to_string(index=False))
    print("\n--- Pipeline Audit Summary ---")
    print(res["diag_pipeline_summary.csv"].to_string(index=False))
