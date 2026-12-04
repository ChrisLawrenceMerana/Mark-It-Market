# Documented Raw Data Defects (2021–2025)

This log records structural, lexical, and statistical anomalies identified in the Department of Agriculture (DA) Bantay Presyo NCR daily market price CSVs (`2021`–`2025`, `383,838` loaded rows) and how each defect is handled in the pipeline.

## Summary of Pipeline Row Transitions

| Phase | Step | Rows Before | Rows After | Impact / Evidence |
| :--- | :--- | ---: | ---: | :--- |
| Phase 1 | `loaded` | 383,838 | 383,838 | 63 raw market strings; 68,125 rows missing `price_low` or `price_high` |
| Phase 1 | `normalise_market_names` | 383,838 | 383,838 | Collapses 63 distinct market labels to 48 canonical markets |
| Phase 1 | `drop_invalid_markets` | 383,838 | 381,956 | Drops 1,882 parsing-garbage rows (47 valid markets remain) |
| Phase 1 | `recode_nonpositive_prices` | 381,956 | 381,956 | Recodes `<= 0` prices to `NaN` (+67 rows with missing prices) |
| Phase 1 | `resolve_duplicates_by_filename_date` | 381,956 | 380,773 | Drops 1,183 mismatched duplicate rows from 2024 dual-PDF dates |
| Phase 1 | `drop_exact_duplicates` | 380,773 | 380,438 | Drops 335 exact duplicate records across PDFs |
| Phase 1 | `resolve_remaining_conflicts` | 380,438 | 380,431 | Keeps first row for 7 remaining conflicting duplicate keys |
| Phase 2 | `repair_labels` | 380,431 | 380,431 | Strips spilled section headers on 336 pork rows |
| Phase 2 | `drop_rare` | 380,431 | 380,403 | Drops 28 rows for `Sugar (Refined)` (`< 5` dates) |
| Phase 2 | `egg_unit` | 380,403 | 380,403 | Blanks 48 per-tray egg prices (`> PHP 30/piece`) to `NaN` |
| Phase 2 | `outliers` | 380,403 | 380,403 | Flags 4 extreme rows (`> 3.0x` or `< 1/3x` cell median); values retained |

## Catalogue of Defects

### 1. Multi-Year Schema Drift (`src/loading.py`)
* **Symptom:** Across the five annual files (`2021_market_prices.csv` through `2025_merged_markets.csv`), price bounds appear either as `price_min` / `price_max` or `price_low` / `price_high`, and `city`, `available`, and `source_file` are absent in earlier years.
* **Resolution:** `harmonise_columns()` lower-cases headers, maps `price_min -> price_low` and `price_max -> price_high`, and populates missing optional columns with `pd.NA`.

### 2. Market Name Fragmentation & Unicode Variants (`src/cleaning.py`)
* **Symptom:** Trailing `/City` suffixes (e.g., `Muñoz Market/Quezon City`), inconsistent Unicode normalization (`NFC` vs. decomposed `ñ`), whitespace differences, and spelling drift (`Da Best Sangangdaan Market`, `Marikina Zone`, `Pritil Public Market`, `La Huerta New Parañaque Market`) split single physical markets into 63 distinct strings.
* **Resolution:** `normalise_market_names()` applies Unicode `NFC`, strips `/City` suffixes, collapses whitespace, and applies `MARKET_NAME_FIXES`, consolidating 63 labels into 48 markets.

### 3. PDF Table Parsing Garbage in `market` Column (`src/cleaning.py`)
* **Symptom:** `1,882` rows contain non-market text fragments parsed from PDF footnotes or unit legends (strings shorter than 4 characters or not starting with a letter, such as `* per piece`).
* **Resolution:** `drop_invalid_markets()` removes all `1,882` rows, leaving `47` valid NCR markets.

### 4. Zero and Negative Prices Representing Missing Quotes (`src/cleaning.py`)
* **Symptom:** Unavailable commodity quotes in early PDF extractions were encoded as `0` rather than blank cells (`67` additional rows affected beyond existing `NaN`s).
* **Resolution:** `recode_nonpositive_prices()` converts all `price_low <= 0` and `price_high <= 0` entries to `np.nan`. No inverted ranges (`price_low > price_high`) remain in the refined dataset (`0` rows across all years).

### 5. 2024 Dual-PDF Duplicate Key Defect (`src/cleaning.py`)
* **Symptom:** On `2024-06-04` and `2024-12-04`, the raw 2024 table ingested rows from two adjacent daily PDFs (the 3rd and the 4th) under the same `(date, market, commodity)` key, creating conflicting duplicate prices.
* **Resolution:** `resolve_duplicates_by_filename_date()` parses the calendar date embedded in `source_file` (`Price-Monitoring-<Month>-<Day>-<Year>.pdf`) and drops `1,183` rows whose filename date disagrees with the row `date`. Remaining exact duplicates (`335` rows) and residual key conflicts (`7` rows) are resolved deterministically.

### 6. Spilled Header Text in 2023 Pork Labels (`src/refine.py`)
* **Symptom:** In 3 PDFs from 2023, adjacent table header text bled into `336` pork commodity strings (e.g., `Fresh Pork Kasim/Pigue Fresh & Frozen Pork Liempo`).
* **Resolution:** `repair_labels` maps the 4 corrupted strings back to canonical pork names while preserving their valid prices.

### 7. Sparse / One-Off Commodity (`src/refine.py`)
* **Symptom:** `Sugar (Refined)` appears on fewer than 5 dates (`28` rows total), preventing time-series or volatility estimation.
* **Resolution:** `drop_rare` removes commodities observed on `< 5` dates (`28` rows dropped).

### 8. Per-Tray Egg Prices Leaked into `PHP/piece` (`src/refine.py`)
* **Symptom:** `48` rows for `Egg (Medium)` (`PHP/piece`) contain values `> PHP 30.0` (consistent with per-tray 30-piece pricing rather than single-egg retail quotes).
* **Resolution:** `egg_unit` blanks `price_low` and `price_high` to `NaN` on those `48` rows without dropping the row record.

### 9. Extreme Cross-Market Outliers & Suspect Dates (`src/refine.py`, `src/analysis_base.py`)
* **Symptom:** `4` rows exceed `3.0x` (or fall below `1/3x`) the same-day, same-commodity cross-market median (`1` in 2022, `2` in 2024, `1` in 2025). Seven scrape dates (`SUSPECT_DATES`: `2022-11-28`, `2022-12-28`, `2022-12-29`, `2022-12-30`, `2024-09-03`, `2025-09-26`, `2025-11-04`; `1,779` rows in total) show prices under the wrong commodity (e.g. egg prices under Ampalaya), which produces abnormal cross-market jumps.
* **Status: RESOLVED – excluded as data errors.** The prices on these dates are attached to the wrong commodity, so they are data errors rather than genuine market movements, and they are excluded from Q1 to Q3. Q1, Q2 and Q3 all drop these dates (`apply_exclusions(..., exclude_suspect_dates=True)` and `prepare(..., exclude_suspect_dates=True)`). The Phase 3 CPI merge (merge.monthly_prices) does not apply this rule and excludes only outlier-flagged rows, so the CPI consistency check still includes these dates (about 0.4% of priced rows; see data_documentation.md).The excluded rows remain in `clean_markets_v2.csv` and are listed in `data/suspect_dates_review.csv` (written by `run_q1`, status `excluded - data error`) so the exclusion can be audited. The suspected mechanism is PDF column misalignment in the source files; the exclusion does not depend on confirming it.
* **Resolution:** `outliers` records `outlier_flag = True` without deleting prices by default (`recode_outliers=False`); Q1, Q2 and Q3 exclude flagged rows at analysis time.

### 10. Yearly Missingness and Short-History Markets (`src/diagnostics.py`)
* **Symptom:** Midpoint price missingness (`price_mid` is `NaN`) varies by year—`7.45%` in 2021, `16.50%` in 2022, `29.72%` in 2023, `20.75%` in 2024, and `5.95%` in 2025 (`66,129` missing out of `380,403` refined rows). Markets with `< 100` priced days account for `4,936` rows (`short_history_market = True`).
* **Resolution:** All markets are retained in `clean_markets_v2.csv` with `short_history_market` flagged; Q1, Q2, and Q3 filter or mask low-coverage cells (`min_days`) explicitly.
