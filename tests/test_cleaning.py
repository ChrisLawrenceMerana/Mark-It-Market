"""Tests for src/cleaning.py, including the documented 2024 duplicate defect.

All tests use tiny synthetic DataFrames. The regression test
``test_regression_2024_duplicate_days`` reproduces the defect: the PDFs for
June 3 and June 4 2024 both contain rows dated 2024-06-04.
"""

import logging

import numpy as np
import pandas as pd
import pytest

from src import cleaning as C


def make_df(rows):
    """Build a market table from (date, market, commodity, low, high, file) rows."""
    df = pd.DataFrame(rows, columns=["date", "market", "commodity",
                                     "price_low", "price_high", "source_file"])
    df["date"] = pd.to_datetime(df["date"])
    df["unit"] = "PHP/kg"
    df["market"] = df["market"].astype("string")
    return df


# --- Market names ----------------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("Muñoz Market/Quezon City", "Muñoz Market"),
    ("Muñoz Market", "Muñoz Market"),
    ("  Agora   Public Market / San Juan ", "Agora Public Market"),
    ("Da Best Sangangdaan Market", "Da Best Sangandaan Market"),
    ("Marikina Zone", "Marikina Zone Market"),
    ("Pritil Public Market", "Pritil Market"),
])
def test_clean_market_name(raw, expected):
    assert C.clean_market_name(raw) == expected


def test_clean_market_name_unicode_forms_match():
    decomposed = "Mun\u0303oz Market"   # n + combining tilde
    composed = "Mu\u00f1oz Market"
    assert C.clean_market_name(decomposed) == C.clean_market_name(composed)


def test_clean_market_name_keeps_na():
    assert pd.isna(C.clean_market_name(pd.NA))


def test_normalise_market_names_reduces_distinct_count(caplog):
    df = make_df([
        ("2022-01-03", "Pritil Market/Manila", "Rice", 40, 45, "a.pdf"),
        ("2022-01-04", "Pritil Public Market", "Rice", 40, 45, "b.pdf"),
        ("2022-01-05", "Pritil Market", "Rice", 40, 45, "c.pdf"),
    ])
    with caplog.at_level(logging.INFO, logger="src.cleaning"):
        out = C.normalise_market_names(df)
    assert out["market"].nunique() == 1
    assert "3 distinct -> 1 distinct" in caplog.text
    assert df["market"].nunique() == 3          # input not modified


# --- Invalid markets -------------------------------------------------------

def test_drop_invalid_markets_removes_garbage_and_missing(caplog):
    df = make_df([
        ("2022-01-03", "Agora Public Market", "Rice", 40, 45, "a.pdf"),
        ("2022-01-03", "* per piece", "Rice", 40, 45, "a.pdf"),
        ("2022-01-03", None, "Rice", 40, 45, "a.pdf"),
        ("2022-01-03", "ab", "Rice", 40, 45, "a.pdf"),
    ])
    with caplog.at_level(logging.WARNING, logger="src.cleaning"):
        out = C.drop_invalid_markets(df)
    assert out["market"].tolist() == ["Agora Public Market"]
    assert "* per piece" in caplog.text


def test_drop_invalid_markets_empty_frame():
    df = make_df([])
    assert C.drop_invalid_markets(df).empty


# --- Prices ----------------------------------------------------------------

def test_recode_nonpositive_prices():
    df = make_df([
        ("2022-01-03", "Agora Public Market", "Rice", 0.0, 0.0, "a.pdf"),
        ("2022-01-03", "Agora Public Market", "Corn", -5.0, 30.0, "a.pdf"),
        ("2022-01-03", "Agora Public Market", "Fish", 40.0, 45.0, "a.pdf"),
    ])
    out = C.recode_nonpositive_prices(df)
    assert out.loc[0, ["price_low", "price_high"]].isna().all()
    assert np.isnan(out.loc[1, "price_low"]) and out.loc[1, "price_high"] == 30.0
    assert out.loc[2, "price_low"] == 40.0
    assert df.loc[0, "price_low"] == 0.0        # input not modified


def test_recode_keeps_existing_nan_and_warns_on_inverted(caplog):
    df = make_df([
        ("2022-01-03", "Agora Public Market", "Rice", np.nan, np.nan, "a.pdf"),
        ("2022-01-03", "Agora Public Market", "Corn", 50.0, 40.0, "a.pdf"),
    ])
    with caplog.at_level(logging.WARNING, logger="src.cleaning"):
        out = C.recode_nonpositive_prices(df)
    assert out["price_low"].isna().sum() == 1
    assert out.loc[1, "price_low"] == 50.0      # inverted rows are kept
    assert "price_low > price_high" in caplog.text


# --- Filename date ---------------------------------------------------------

def test_parse_filename_date():
    s = pd.Series(["Price-Monitoring-June-4-2024.pdf",
                   "Price-Monitoring-December-14-2025.csv",
                   "garbage.pdf", None], dtype="string")
    out = C.parse_filename_date(s)
    assert out[0] == pd.Timestamp("2024-06-04")
    assert out[1] == pd.Timestamp("2025-12-14")
    assert out[2:].isna().all()


# --- Duplicates ------------------------------------------------------------

def test_count_duplicate_groups():
    df = make_df([
        ("2024-06-04", "Agora", "Rice", 40, 45, "a.pdf"),
        ("2024-06-04", "Agora", "Rice", 41, 46, "b.pdf"),   # conflicting
        ("2024-06-04", "Agora", "Corn", 30, 35, "a.pdf"),
        ("2024-06-04", "Agora", "Corn", 30, 35, "b.pdf"),   # identical
        ("2024-06-04", "Agora", "Fish", 90, 95, "a.pdf"),   # unique
    ])
    assert C.count_duplicate_groups(df) == {"rows": 4, "groups": 2, "conflicting": 1}


def test_count_duplicate_groups_no_duplicates():
    df = make_df([("2024-06-04", "Agora", "Rice", 40, 45, "a.pdf")])
    assert C.count_duplicate_groups(df) == {"rows": 0, "groups": 0, "conflicting": 0}


def test_regression_2024_duplicate_days(caplog):
    """DEFECT: 2024-06-04 appeared in both the June 3 and the June 4 PDFs, so
    keys were duplicated, sometimes with conflicting prices. FIX: keep the rows
    from the PDF whose filename date matches the row date."""
    df = make_df([
        # June 4 PDF (correct source)
        ("2024-06-04", "Agora", "Rice", 40, 45, "Price-Monitoring-June-4-2024.pdf"),
        ("2024-06-04", "Agora", "Corn", 30, 35, "Price-Monitoring-June-4-2024.pdf"),
        # June 3 PDF with rows wrongly dated June 4
        ("2024-06-04", "Agora", "Rice", 99, 99, "Price-Monitoring-June-3-2024.pdf"),
        ("2024-06-04", "Agora", "Corn", 30, 35, "Price-Monitoring-June-3-2024.pdf"),
        # unrelated normal day
        ("2024-06-05", "Agora", "Rice", 41, 46, "Price-Monitoring-June-5-2024.pdf"),
    ])
    assert C.count_duplicate_groups(df)["groups"] == 2          # defect present
    with caplog.at_level(logging.INFO, logger="src.cleaning"):
        out = C.resolve_duplicates_by_filename_date(df)
    assert not out.duplicated(C.KEY_COLUMNS).any()              # fix verified
    assert len(out) == 3
    rice = out[(out["date"] == "2024-06-04") & (out["commodity"] == "Rice")]
    assert rice["price_low"].iloc[0] == 40                      # conflict resolved
    assert set(out["source_file"]) == {"Price-Monitoring-June-4-2024.pdf",
                                       "Price-Monitoring-June-5-2024.pdf"}
    assert "2024-06-04" in caplog.text


def test_filename_rule_keeps_mismatched_rows_if_no_alternative():
    """A date seen only in a mismatched PDF must not be dropped."""
    df = make_df([
        ("2023-01-13", "Agora", "Rice", 40, 45, "Price-Monitoring-January-12-2023.pdf"),
    ])
    out = C.resolve_duplicates_by_filename_date(df)
    assert len(out) == 1


def test_filename_rule_does_not_touch_unique_rows_from_mismatched_pdf():
    df = make_df([
        ("2023-01-13", "Agora", "Rice", 40, 45, "Price-Monitoring-January-12-2023.pdf"),
        ("2023-01-13", "Pasig", "Rice", 40, 45, "Price-Monitoring-January-13-2023.pdf"),
    ])
    assert len(C.resolve_duplicates_by_filename_date(df)) == 2


def test_drop_exact_duplicates_ignores_source_file():
    df = make_df([
        ("2025-03-01", "Agora", "Rice", 40, 45, "a.csv"),
        ("2025-03-01", "Agora", "Rice", 40, 45, "b.csv"),
        ("2025-03-01", "Agora", "Corn", 30, 35, "a.csv"),
    ])
    out = C.drop_exact_duplicates(df)
    assert len(out) == 2
    assert out["source_file"].tolist() == ["a.csv", "a.csv"]


def test_resolve_remaining_conflicts_makes_key_unique(caplog):
    df = make_df([
        ("2025-03-01", "Agora", "Rice", 40, 45, "a.csv"),
        ("2025-03-01", "Agora", "Rice", 41, 46, "a.csv"),
    ])
    with caplog.at_level(logging.WARNING, logger="src.cleaning"):
        out = C.resolve_remaining_conflicts(df)
    assert len(out) == 1 and out["price_low"].iloc[0] == 40
    assert "1 duplicate key group" in caplog.text


# --- Whole pipeline --------------------------------------------------------

def test_clean_markets_returns_unique_keys_and_report():
    df = make_df([
        ("2024-06-04", "Agora Public Market/San Juan", "Rice", 40, 45,
         "Price-Monitoring-June-4-2024.pdf"),
        ("2024-06-04", "Agora Public Market/San Juan", "Rice", 99, 99,
         "Price-Monitoring-June-3-2024.pdf"),
        ("2024-06-04", "* per piece", "Rice", 10, 10,
         "Price-Monitoring-June-4-2024.pdf"),
        ("2024-06-05", "Agora Public Market", "Rice", 0, 0,
         "Price-Monitoring-June-5-2024.pdf"),
    ])
    out, report = C.clean_markets(df)
    assert not out.duplicated(C.KEY_COLUMNS).any()
    assert out["market"].nunique() == 1
    assert len(out) == 2
    assert report["step"].iloc[0] == "loaded"
    assert report["rows_before"].iloc[0] == 4
    assert report["rows_after"].iloc[-1] == 2
    assert report.loc[report["step"] == "drop_invalid_markets", "rows_after"].iloc[0] == 3
    assert out.loc[out["date"] == "2024-06-05", "price_low"].isna().all()


def test_clean_markets_empty_frame():
    out, report = C.clean_markets(make_df([]))
    assert out.empty
    assert (report["rows_after"] == 0).all()
