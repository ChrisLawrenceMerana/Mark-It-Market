"""Merge refined market prices with the PSA CPI (NCR) and sanity-check the join.

Pipeline: refined daily prices -> monthly mean per (month, market, commodity)
-> join commodity to a CPI code via a committed mapping -> join CPI on (month, cpi_code).
Every join is many-to-one and checked: row count unchanged, unmapped commodities,
(month, code) pairs missing from the CPI, and key uniqueness.
"""
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.cpi import load_cpi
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
    if not (cpi["month"] == pd.Timestamp(base_month)).any():
        raise MergeCheckError(f"Base month {pd.Timestamp(base_month):%Y-%m} not found in the CPI data")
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


def mom_validity(merged: pd.DataFrame, min_months: int = 12) -> pd.DataFrame:
    """Do market prices move with the CPI? Compare month-on-month log changes per CPI code.

    Price changes are computed within each (market, commodity) over consecutive months only,
    so markets entering or leaving do not create fake changes.
    """
    d = merged.dropna(subset=["price", "cpi"]).sort_values(["market", "commodity", "month"]).copy()
    d["mi"] = d["month"].dt.year * 12 + d["month"].dt.month
    g = d.groupby(["market", "commodity"])
    d["dlp"] = np.log(d["price"]) - g["price"].transform(lambda s: np.log(s).shift())
    d = d[(d["mi"] - g["mi"].shift()) == 1]
    price_mom = d.groupby(["cpi_code", "month"])["dlp"].mean().rename("price_mom").reset_index()

    c = merged.drop_duplicates(["cpi_code", "month"])[["cpi_code", "cpi_label", "month", "cpi"]].sort_values(["cpi_code", "month"])
    c["mi"] = c["month"].dt.year * 12 + c["month"].dt.month
    cg = c.groupby("cpi_code")
    c["cpi_mom"] = np.log(c["cpi"]) - cg["cpi"].transform(lambda s: np.log(s).shift())
    c = c[(c["mi"] - cg["mi"].shift()) == 1]
    j = price_mom.merge(c[["cpi_code", "cpi_label", "month", "cpi_mom"]], on=["cpi_code", "month"], how="inner")

    rows = []
    for code, grp in j.groupby("cpi_code"):
        if len(grp) < min_months:
            continue
        rows.append({"cpi_code": code, "cpi_label": grp["cpi_label"].iloc[0], "n_months": len(grp),
                     "pearson": grp["price_mom"].corr(grp["cpi_mom"]),
                     # Spearman = Pearson on ranks; avoids pandas' hidden scipy dependency
                     "spearman": grp["price_mom"].rank().corr(grp["cpi_mom"].rank())})
    return pd.DataFrame(rows, columns=["cpi_code", "cpi_label", "n_months", "pearson", "spearman"])


def run_merge(refined_path="data/clean_markets_v2.csv", cpi_path="data/raw/psa_cpi_ncr.xlsx",
              mapping_path="data/mapping/commodity_to_cpi.csv", out_dir="data", strict=True):
    refined_path = Path(refined_path)
    if not refined_path.exists():
        raise DataLoadError(f"Refined data not found: {refined_path} (run python -m src.refine first)")
    df = pd.read_csv(refined_path, parse_dates=["date"], low_memory=False)
    cpi = rebase_cpi(load_cpi(cpi_path))
    mapping = load_mapping(mapping_path, cpi)
    merged, checks = merge_with_cpi(monthly_prices(df), mapping, cpi, strict=strict)
    validity = mom_validity(merged)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    merged.to_csv(out_dir / "merged_monthly.csv", index=False)
    checks.to_csv(out_dir / "merge_checks.csv", index=False)
    validity.to_csv(out_dir / "cpi_validity.csv", index=False)
    return merged, checks, validity


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Merge refined prices with PSA CPI")
    ap.add_argument("--refined", default="data/clean_markets_v2.csv")
    ap.add_argument("--cpi", default="data/raw/psa_cpi_ncr.xlsx")
    ap.add_argument("--mapping", default="data/mapping/commodity_to_cpi.csv")
    ap.add_argument("--out-dir", default="data")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    _, chk, val = run_merge(a.refined, a.cpi, a.mapping, a.out_dir)
    print(chk.to_string(index=False)); print(); print(val.round(2).to_string(index=False))
