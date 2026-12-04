# Data Documentation

**Project:** Mark It, Market! (Group 2 - 2DSA2, DSA4153 Final Project)
**Scope:** sources, provenance, usage conditions, input version, data dictionary, and the quality and integration checks for every table the workflow reads or writes.

---

## 1. Sources

| | Bantay Presyo daily price monitoring | PSA Consumer Price Index (CPI) |
|---|---|---|
| **Publisher** | Department of Agriculture (DA), Philippines | Philippine Statistics Authority (PSA), OpenSTAT |
| **Source URL** | <https://www.da.gov.ph/price-monitoring/> | <https://openstat.psa.gov.ph/PXWeb/pxweb/en/DB/DB__2M__PI__CPI__2018NEW/?tablelist=true> |
| **Content** | Daily retail price ranges (low and high) per commodity per NCR public market | Monthly CPI (2018=100), National Capital Region, by commodity |
| **Format as published** | One PDF report per day | PXWeb table, exported as Excel |
| **Format used here** | One CSV per year, made by our own converters (`converters/`) | `psa_cpi_ncr.xlsx` (export, unchanged) |
| **Coverage** | 1 Sep 2021 to 31 Dec 2025; 63 market labels in the raw files, 47 real NCR markets after cleaning | Monthly, Sep 2021 to Dec 2025 (52 months); 9 of the table's 334 CPI codes are used |
| **Access date** | 22 November 2026 | 22 November 2026 |
| **Role** | Questions Q1-Q3 (volatility, price levels, robustness) | External check: do cleaned prices move with official inflation? |

## 2. Provenance and acquisition

**Bantay Presyo.** The DA publishes only PDFs, so acquisition has two parts.

1. *Download.* PDFs were downloaded from the DA price-monitoring archive. `converters/2022/download_2022.py` and `converters/2023/download_pdfs.py` automate this for 2022 and 2023. **2021, 2024, and 2025 PDFs were manually downloaded by Galleto, Ello, and Meraña, respectively.** This initial download is a manual or semi-manual step that cannot be fully repeated by running one command, because the DA archive layout may change.
2. *Conversion.* The per-year scripts in `converters/<year>/` parse the PDFs into one market-level CSV and one NCR-summary CSV per year (see `converters/2021/README.md` and `converters/2024/README.md`). Some 2021 PDFs are image-only, so their values were typed by hand (`converters/2021/manual_*.csv`). These dates are the least reliable part of the data.

**PSA CPI.** Exported from OpenSTAT as an Excel file and saved as `data/raw/psa_cpi_ncr.xlsx`. `src/cpi.py` finds the two-row Year/Month header, reshapes the wide table to a tidy long table, and validates it.

**Raw inputs are preserved.** The workflow only reads `data/raw/`; every cleaned table is a new file in `data/`. Raw files are never edited.

## 3. Usage conditions and responsible use

| Source | Conditions |
|---|---|
| **PSA CPI** | Open Data under the Creative Commons Attribution licence (CC-BY), per the OpenSTAT Terms of Use (<https://openstat.psa.gov.ph/Terms>). Reuse and redistribution are allowed with attribution to the PSA, a link to the terms, a note of any changes made, and no suggestion that PSA endorses the work. **Changes made here:** the table was reshaped to long format, rebased to 100 in September 2021 (`cpi_rebased`), and mapped to commodities. |
| **DA Bantay Presyo** | No explicit licence or reuse terms were found on the DA pages searched as of 22 November 2026. The data is public daily monitoring information, used here for non-commercial coursework with attribution to the DA. Redistribution rights are **unconfirmed**.        |

Responsible use:
- The data contains market names and commodity prices only. It has no personal information.
- Prices are reported ranges, not transaction prices. Differences between markets may reflect product quality, unit conventions or reporting practice. The results do not show that any market overcharges.
- The raw PDFs are not redistributed. The converted CSVs are provided for reproduction only (Section 9).

## 4. Input version and snapshot

There is no official version number for either source, so the version is the exact set of files below, as snapshotted on **22 November 2026**. Compare the SHA-256 hash to confirm that you are using the same inputs.

| File | Role | Rows | Size | SHA-256 |
|---|---|---|---|---|
| `2021_market_prices.csv` | Market-level prices (**used**) | 10,040 | 1.1 MB | `1dc9e3ed0e8809db5ec644d71b2179fe943a839b212dbf1134f505e247201178` |
| `2022_all_markets.csv` | Market-level prices (**used**) | 48,632 | 5.2 MB | `4848b2003a6784071f3baf8e67dc60ef9a30a51a8668e02e12212c7e388b9222` |
| `2023_all_markets.csv` | Market-level prices (**used**) | 78,381 | 8.2 MB | `190eff1d2277264846cf000c01cd57924a5145357bc8f87aab099890931b5e6c` |
| `2024_market_prices.csv` | Market-level prices (**used**) | 135,040 | 14.8 MB | `28ffacb79dcd0703a2b55574f094b44023168d7f77a4a2ac27db670b4b3e37dc` |
| `2025_merged_markets.csv` | Market-level prices (**used**) | 111,745 | 11.9 MB | `64b7e99e0fa7182d317cee4e71f82119e8356623ab7126e021f1bb28a5d742fe` |
| `2021_daily_summary.csv` | NCR daily summary (not used by the analysis) | 12,798 | 1.8 MB | `823ddb1527ce9bde57d6a7d3484591b6a24e52094d5516f0b554b9bd0a56169f` |
| `2022_ncr_summary.csv` | NCR daily summary (not used by the analysis) | 2,908 | 0.3 MB | `e68f95bead84eca0fd0ce95e0072bd523e8b5f29785f6e665b2ef2f3937d21d7` |
| `2023_all_ncr_summary.csv` | NCR daily summary (not used by the analysis) | 12,435 | 1.3 MB | `381bab640975f66bc267795080d039346b97bba110545ee0da7e83fe271f8175` |
| `2024_daily_summary.csv` | NCR daily summary (not used by the analysis) | 15,105 | 2.2 MB | `19b91d2d55177d1a0ff59e92078ec6d0c512ba475aa3287c0d0ce7b86a9e6d89` |
| `2025_merged_ncr_summary.csv` | NCR daily summary (not used by the analysis) | 24,056 | 3.1 MB | `42279a0b1dfa95943255bb64fc8f3eb566298376deec05ce9b192000d70147f3` |
| `psa_cpi_ncr.xlsx` | PSA CPI export (**used**) | n/a (workbook) | 0.2 MB | `e28123597345b0d66e086efb3b39c32a3e743f54e6767115247d33610c877bc4` |

## 5. Data dictionary

### 5.1 Raw yearly market files (read by `src/loading.py`)

Header variants (`price_min` / `price_max`) are renamed to `price_low` / `price_high` on load. Required fields: `date`, `market`, `commodity`, `unit`, `price_low`, `price_high`.

| Column | Type after loading | Meaning | Notes |
|---|---|---|---|
| `year` | int | Year of the source file | Added by the loader |
| `file` | text | Name of the yearly CSV | Added by the loader |
| `date` | date | Monitoring date (ISO) | Range 2021-09-01 to 2025-12-31 |
| `market` | text | Market name as printed | 63 labels in the raw files (spelling and `/City` suffix variants) |
| `commodity` | text | Commodity as printed | 27 labels in the raw files |
| `unit` | text | Price unit | `PHP/kg` or `PHP/piece` (eggs) |
| `price_low`, `price_high` | float, PHP | Lowest and highest reported price | Missing when the item was not quoted |
| `city` | text | City printed beside the market | Present for part of the data only |
| `available` | boolean | Whether the item was available | Missing for most rows (236,311 of 380,403 after cleaning) |
| `source_file` | text | Name of the PDF the row came from | Used to resolve the 2024 duplicate dates |

### 5.2 Refined prices: `data/clean_markets_v2.csv` (380,403 rows)

All columns above, with these changes and additions:

| Column | Type | Meaning |
|---|---|---|
| `market` | text | Harmonised name (47 markets) |
| `commodity` | text | Label after repairing spilled pork headings; never relabelled further |
| `price_low`, `price_high` | float | Zero prices set to missing; per-tray egg values (above PHP 30 per piece) set to missing |
| `outlier_flag` | boolean | True for 4 rows beyond 3x or below 1/3 of the (date, commodity) median. Flagged, not deleted; the analyses exclude them |
| `price_mid` | float, PHP | (`price_low` + `price_high`) / 2; missing if either is missing (66,129 rows) |
| `commodity_series` | text | Stable series id; `Galunggong` and `Galunggong (Local)` share one id (21 series) |
| `short_history_market` | boolean | True for markets with fewer than 100 priced days |

The 7 **data-error dates** (2022-11-28, 2022-12-28, 2022-12-29, 2022-12-30, 2024-09-03, 2025-09-26, 2025-11-04) show prices recorded under the wrong commodity, consistent with PDF column misalignment. They remain in the file but are **excluded from Q1, Q2 and Q3**. The excluded rows are listed in `data/suspect_dates_review.csv`.

### 5.3 CPI table (`src/cpi.py`)

| Column | Type | Meaning |
|---|---|---|
| `cpi_code` | text | PSA commodity code, for example `01.1.1.12` |
| `cpi_label` | text | PSA commodity label |
| `month` | date | First day of the month |
| `cpi` | float | Index value, 2018 = 100 |
| `cpi_rebased` | float | `cpi` rescaled to 100 in September 2021 (added by `rebase_cpi`) |

### 5.4 Integration key: `data/mapping/commodity_to_cpi.csv` (22 rows)

| Column | Meaning |
|---|---|
| `commodity` | Bantay Presyo commodity (unique) |
| `cpi_code`, `cpi_label` | The CPI item it is mapped to |
| `analysis_group` | Fish, Livestock & Poultry, Staples or Vegetables (used by Q3) |
| `confidence` | `high` / `medium` / `low` (how exact the mapping is) |
| `rationale` | Reason for the mapping |

### 5.5 Merged monthly table: `data/merged_monthly.csv` (17,143 rows)

One row per (month, market, commodity).

| Column | Meaning |
|---|---|
| `month` | First day of the month |
| `market`, `commodity` | As in the refined table |
| `price` | Mean `price_mid` over the month's priced days (outlier rows excluded) |
| `n_days` | Number of priced days behind `price` |
| `cpi_code`, `cpi_label`, `analysis_group` | From the mapping |
| `cpi`, `cpi_rebased` | CPI value for that month and code |

### 5.6 Analysis outputs

| File | Key columns |
|---|---|
| `data/market_coverage.csv` | `market`, `first_date`, `last_date`, `priced_days`, `priced_rows`, `short_history` |
| `data/q1_volatility.csv` | `market`, `n_pairs`, `n_commodities`, `mean_abs_pct` (mean absolute % change per pair), `zero_share`, `winsorised`, `standardised`, `rank_*` |
| `data/q2_market_summary.csv` | `market`, `n_cells`, `mean_ratio` (price / cell median), `cheapest_share`, `priciest_share`, `expected_share`, `cheapest_vs_expected`, `priciest_vs_expected` |
| `data/q3_rank_correlation.csv` | `question`, `dimension` (year or group), `slice_a`, `slice_b`, `spearman`, `n` |
| `data/cpi_validity.csv` | `cpi_code`, `cpi_label`, `n_months`, `pearson`, `spearman` (month-on-month changes) |
| `data/merge_checks.csv` | `check`, `value`, `detail` |

## 6. Quality checks and cleaning evidence

Every step is logged and counted (`data/cleaning_report.csv`, `data/refine_report.csv`). Row counts are from the last run of `run_pipeline.py`.

| Step | Rows before | Rows after | Effect |
|---|---|---|---|
| Load five yearly files | 383,838 | 383,838 | Schema and type checks pass; 63 market labels; 68,125 rows with no price |
| Normalise market names | 383,838 | 383,838 | 63 labels collapse to 48 (Unicode form, `/City` suffixes, spelling variants) |
| Drop invalid markets | 383,838 | 381,956 | 1,882 PDF-parsing fragments removed; 47 real markets remain |
| Recode non-positive prices | 381,956 | 381,956 | 67 zero prices set to missing |
| Resolve duplicates by filename date | 381,956 | 380,773 | 1,183 rows from overlapping 2024 PDFs dropped |
| Drop exact duplicates | 380,773 | 380,438 | 335 identical rows dropped |
| Resolve remaining conflicts | 380,438 | 380,431 | 7 conflicting keys, first row kept |
| Repair labels | 380,431 | 380,431 | 336 pork rows had spilled section headers removed |
| Drop rare commodity | 380,431 | 380,403 | 28 rows of `Sugar (Refined)` (seen on fewer than 5 dates) |
| Blank per-tray egg prices | 380,403 | 380,403 | 48 prices set to missing |
| Flag cross-market outliers | 380,403 | 380,403 | 4 rows flagged, not deleted |

Result: 383,838 rows become 380,403 (3,435 rows, 0.9%), and the duplicate-key count falls from 1,525 to 0. The documented defects and their handling are in `docs/defects.md`; the 2024 duplicate-key defect has a regression test (`test_regression_2024_duplicate_days`).

**Further checks before analysis:** `apply_exclusions` asserts one row per (date, market, commodity series), positive prices and no missing keys. `check_fixed_commodities` reports commodity-years with no priced rows (Fresh Pork Kasim/Pigue, Fresh Pork Liempo and Sugar (Washed) have none in 2021). **[CONFIRM: note here how the team resolved the 11-commodity wording, if changed.]**

## 7. Integration checks (prices and CPI)

| Item | Detail |
|---|---|
| Join key | Commodity to CPI code through the mapping, then (`cpi_code`, `month`) |
| Cardinality | Many-to-one at both joins. `(cpi_code, month)` is unique in the CPI table, and the mapping has one row per commodity. Both are checked and raise `MergeCheckError` if violated |
| Rows before / after | 17,143 / 17,143 (must be equal) |
| Unmapped commodities | 0 |
| Months with no CPI value | 0 |
| CPI codes used / months covered | 9 / 52 |
| External validation | Month-on-month price changes correlate positively with the matching CPI code for all 9 codes (Pearson 0.64 to 0.90; `data/cpi_validity.csv`) |

## 8. Known limitations

- Prices come from PDF parsing and some manual entry; unknown parsing errors may remain.
- About 17% of cleaned rows (66,129 of 380,403) have no usable price.
- Seven data-error dates and four outlier rows are excluded from the analysis.
- The CPI mapping is judgement-based: 1 `low` and 9 `medium` confidence rows (12 `high`), and CPI categories are broader than single commodities. CPI is monthly; Bantay Presyo is daily.
- The CPI merge uses all cleaned rows except outliers, so it still includes the seven data-error dates. 
- Bantay Presyo redistribution conditions are unconfirmed (Section 3).

## 9. How the instructor can access the data

The raw data is git-ignored and is not committed. It is available as follows:

1. **Provided copy:** the converted CSVs and `psa_cpi_ncr.xlsx` are in `data/raw/` of the submitted ZIP and in this folder: **https://drive.google.com/drive/folders/1fj9MxUSVel2SwQEvXJkAWtZplc577_m_?usp=sharing**.
2. **Rebuild:** download the PDFs from the DA archive, convert them with `converters/<year>/` (Section 2), export the CPI table from OpenSTAT, and place the six files in `data/raw/` with the names in Section 4. Check the result against the SHA-256 hashes.
3. **Run:** `python run_pipeline.py`, then `pytest -q` (steps in `README.md` and `docs/reproduction.md`).
