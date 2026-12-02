"""Merge refined market prices with the PSA CPI (NCR) and sanity-check the join.

Pipeline: refined daily prices -> monthly mean per (month, market, commodity)
-> join commodity to a CPI code via a committed mapping -> join CPI on (month, cpi_code).
Every join is many-to-one and checked: row count unchanged, unmapped commodities,
(month, code) pairs missing from the CPI, and key uniqueness.
"""
import logging
from pathlib import Path

import pandas as pd

from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

MAPPING_COLUMNS = ["commodity", "cpi_code", "analysis_group"]


class MergeCheckError(Exception):
    """A join check failed (row count, unmatched keys or cardinality)."""


def monthly_prices(df: pd.DataFrame, exclude_outliers: bool = True) -> pd.DataFrame:
    """Mean midpoint per (month, market, commodity), plus the number of priced days."""
    for col in ("date", "market", "commodity", "price_mid"):
        if col not in df.columns:
            raise SchemaError(f"monthly_prices needs column {col!r}")
    d = df.dropna(subset=["price_mid"])
    if exclude_outliers and "outlier_flag" in d.columns:
        d = d[~d["outlier_flag"].fillna(False).astype(bool)]
    d = d.assign(month=pd.to_datetime(d["date"]).dt.to_period("M").dt.to_timestamp())
    return (d.groupby(["month", "market", "commodity"], as_index=False)
              .agg(price=("price_mid", "mean"), n_days=("price_mid", "size")))


def load_mapping(path, cpi: pd.DataFrame) -> pd.DataFrame:
    """Read the commodity -> CPI mapping and validate it against the loaded CPI."""
    path = Path(path)
    if not path.exists():
        raise DataLoadError(f"Mapping file not found: {path}")
    m = pd.read_csv(path, dtype={"cpi_code": str})
    missing = [c for c in MAPPING_COLUMNS if c not in m.columns]
    if missing:
        raise SchemaError(f"Mapping is missing column(s): {missing}")
    if m["commodity"].duplicated().any():
        raise SchemaError(f"Duplicate commodities in mapping: {m.loc[m.commodity.duplicated(), 'commodity'].tolist()}")
    unknown = sorted(set(m["cpi_code"]) - set(cpi["cpi_code"]))
    if unknown:
        raise SchemaError(f"Mapping uses CPI codes not present in the CPI data: {unknown}")
    return m


def rebase_cpi(cpi: pd.DataFrame, base_month="2021-09-01") -> pd.DataFrame:
    """Add cpi_rebased (= 100 at base_month) so series are comparable with price movements."""
    if cpi.duplicated(["cpi_code", "month"]).any():
        raise MergeCheckError("Cardinality check failed: duplicate (cpi_code, month) keys in CPI")
    base = cpi.loc[cpi["month"] == pd.Timestamp(base_month), ["cpi_code", "cpi"]].rename(columns={"cpi": "_base"})
    out = cpi.merge(base, on="cpi_code", how="left", validate="many_to_one")
    out["cpi_rebased"] = out["cpi"] / out["_base"] * 100
    return out.drop(columns="_base")


def merge_with_cpi(monthly: pd.DataFrame, mapping: pd.DataFrame, cpi: pd.DataFrame, strict: bool = True):
    """Return (merged, checks). With strict=True any failed check raises MergeCheckError."""
    n_left = len(monthly)
    try:
        step1 = monthly.merge(mapping[MAPPING_COLUMNS], on="commodity", how="left", validate="many_to_one")
        cpi_cols = cpi[["month", "cpi_code", "cpi_label", "cpi", "cpi_rebased"]]
        merged = step1.merge(cpi_cols, on=["month", "cpi_code"], how="left", validate="many_to_one")
    except pd.errors.MergeError as exc:
        raise MergeCheckError(f"Cardinality check failed: {exc}") from exc

    unmapped = merged["cpi_code"].isna()
    no_cpi = merged["cpi_code"].notna() & merged["cpi"].isna()
    checks = pd.DataFrame([
        ("rows_before_merge", n_left, ""),
        ("rows_after_merge", len(merged), "must equal rows_before_merge"),
        ("rows_unmapped_commodity", int(unmapped.sum()), ", ".join(sorted(merged.loc[unmapped, "commodity"].unique()))),
        ("rows_no_cpi_for_month", int(no_cpi.sum()), ", ".join(sorted(merged.loc[no_cpi, "month"].dt.strftime("%Y-%m").unique()))),
        ("cpi_codes_used", int(merged["cpi_code"].nunique()), ""),
        ("months_covered", int(merged["month"].nunique()), ""),
    ], columns=["check", "value", "detail"])
    for _, r in checks.iterrows():
        logger.info("merge check %s = %s %s", r["check"], r["value"], r["detail"])

    problems = []
    if len(merged) != n_left:
        problems.append(f"row count changed {n_left} -> {len(merged)}")
    if unmapped.any():
        problems.append(f"{int(unmapped.sum())} rows with unmapped commodity")
    if no_cpi.any():
        problems.append(f"{int(no_cpi.sum())} rows with no CPI value for their month")
    if problems:
        message = "; ".join(problems)
        if strict:
            raise MergeCheckError(message)
        logger.warning("Merge checks failed (strict=False, continuing): %s", message)
    return merged, checks
