# Methodology and Analytical Design

## 1. Pipeline Architecture

The Mark-It-Market pipeline transforms raw daily Bantay Presyo NCR market tables (`2021`–`2025`) and Philippine Statistics Authority (PSA) NCR Consumer Price Index (CPI) series into clean market-level panels and monthly CPI-linked series:

1. **Phase 1 — Ingestion & Structural Cleaning (`src/loading.py`, `src/cleaning.py`)**: Harmonises column aliases (`price_min`/`price_max` -> `price_low`/`price_high`), enforces ISO8601 date parsing, normalises market names (Unicode `NFC`, `/City` stripping, canonical spelling map), removes non-market parsing garbage, recodes `<= 0` prices to `NaN`, and deduplicates keys using PDF filename dates (`clean_markets.csv`, `cleaning_report.csv`).
2. **Phase 2 — Semantic Refinement & Quality Flagging (`src/refine.py`)**: Repairs spilled 2023 pork labels, drops ultra-sparse commodities (`< 5` dates), blanks per-tray egg unit errors (`> PHP 30/piece`), computes `price_mid = (price_low + price_high) / 2`, creates `commodity_series` (linking `Galunggong` and `Galunggong (Local)`), and attaches non-destructive boolean flags (`outlier_flag`, `short_history_market`) (`clean_markets_v2.csv`, `refine_report.csv`, `market_coverage.csv`).
3. **Phase 3 — Monthly Aggregation & PSA CPI Merge (`src/cpi.py`, `src/merge.py`)**: Maps refined `commodity_series` to PSA NCR 2018-based CPI commodity groups (`data/mapping/commodity_to_cpi.csv`), aggregates market prices to monthly averages, and validates join cardinality (`merged_monthly.csv`, `merge_checks.csv`, `cpi_validity.csv`).
4. **Phase 4 — Diagnostics & Coverage Audits (`src/diagnostics.py`, `src/plots_coverage.py`)**: Produces year-level, commodity-level, market-level, and end-to-end audit tables (`diag_*.csv`) alongside coverage and completeness figures (`p4_market_coverage.png`, `p4_yearly_completeness.png`).

## 2. Analytical Research Questions

* **Q1 — Cross-Market Price Volatility (`src/q1_volatility.py`, `src/plots_q1.py`)**: Measures within-market price dispersion and day-to-day log-return volatility across NCR wet markets after excluding `SUSPECT_DATES` (flagged for investigation; see `data/suspect_dates_review.csv`) and short-history markets (`< 100` priced days).
* **Q2 — Spatial Price Levels & CPI Co-Movement (`src/q2_prices.py`, `src/plots_q2.py`)**: Compares market-level price premiums/discounts relative to the NCR median and benchmarks monthly commodity price movements against official PSA NCR CPI sub-indices.
* **Q3 — Temporal & Cross-Category Robustness (`src/q3_robustness.py`, `src/plots_q3.py`)**: Evaluates year-over-year Spearman rank stability (`2022`–`2025`) of market price rankings (`0.55`–`0.86`, `n = 23–29`) and volatility rankings (`-0.04` to `0.58`, `n = 23–30`) across consolidated food groups (including merged `Livestock & Poultry`).

## 3. Documented Pipeline Assumptions

1. **Market Identity Equivalence (`src/cleaning.py` — `MARKET_NAME_FIXES`)**: `Da Best Sangangdaan Market`, `Marikina Zone`, `Pritil Public Market`, and `La Huerta New Parañaque Market` refer to the same physical markets as `Da Best Sangandaan Market`, `Marikina Zone Market`, `Pritil Market`, and `La Huerta Market`, respectively, after stripping `/City` suffixes.
2. **Non-Positive Quotes Equal Missing (`src/cleaning.py`)**: Any `price_low <= 0` or `price_high <= 0` represents an unquoted/unavailable item rather than a free good and is recoded to `NaN`.
3. **PDF Filename Date Authority (`src/cleaning.py`)**: When duplicate `(date, market, commodity)` keys appear in 2024 due to overlapping daily PDF scrapes, the date parsed from `source_file` identifies the authoritative record.
4. **Egg Unit Threshold (`src/refine.py`)**: Quotes for `Egg (Medium)` labeled `PHP/piece` exceeding `PHP 30.00` reflect 30-piece tray prices mistakenly entered in the per-piece field and are blanked to `NaN`.
5. **Non-Destructive Outlier & Coverage Flagging (`src/refine.py`)**: Observations outside `[1/3x, 3.0x]` of the `(date, commodity)` median (`outlier_flag`) and markets with `< 100` priced days (`short_history_market`) are flagged rather than deleted so downstream analyses can apply task-specific thresholds.
6. **Galunggong Series Continuity (`src/refine.py`)**: `Galunggong` and `Galunggong (Local)` represent the same underlying price series across non-overlapping reporting periods and are linked via `commodity_series = "Galunggong (Local)"` without mutating the raw `commodity` column.
