# Collaboration records: Group 5 - 2DSA2 (DSA4153 Final Project)

Status key: items in [BRACKETS] are for the group to fill in or confirm. Facts marked "git" were taken from the repository history at commit `103ffda` (surviving lines come from `git blame -w -M -C`; names merged with `.mailmap`).

---

## 1. Responsibility matrix

| Member | Implemented (surviving lines at HEAD) | Tests written | Docs and other | Reviewed | Reviewed by |
|---|---|---|---|---|---|
| Cabalfin, Aljur S. | `diagnostics.py` (336), `plots_coverage.py` (120), `converters/2022` (462) | `test_diagnostics.py` (93) | `defects.md`, `methodology.md`, `reproduction.md`, README overview (git: his `docs(p4)` commits) | Galleto (Section 2, entry 4) | Meraña (Section 2, entry 5) |
| Ello, Clarence John D. | `q1_volatility.py` (105), `plots_q1.py` (74), `analysis_base.py` (82 of 176), `converters/2024` (about 1,070) | `test_q1_volatility.py` (73 of 82) | 2024 converter README | Moises (Section 2, entry 2) | Not reviewed (see note A) |
| Galleto, Sheryl Jane S. | `q3_robustness.py` (164 of 183), `plots_q3.py` (95), `converters/2021` (763) | `test_q3_robustness.py` (60) | 2021 converter README, Eggs group change in the CPI mapping, `analysis_base` rename fix | Meraña's `cpi.py` (Section 2, entry 3) | Cabalfin (Section 2, entry 4) |
| Meraña, Chris Lawrence O. | `loading.py` (255), `cleaning.py` (292), `refine.py` (182), `cpi.py` (105), `merge.py` (163), `run_pipeline.py` (210), `analysis_base.py` (94 of 176), `converters/2025` (984) | `test_loading`, `test_cleaning`, `test_refine`, `test_cpi`, `test_merge`, `test_run_pipeline`, `test_analysis_base` (about 1,675 lines) | `data_documentation.md`, CPI mapping, README rewrite, notebook, report | Cabalfin (Section 2, entry 5) | Moises (entry 1), Galleto (entry 3) |
| Moises, Macie L. | `q2_prices.py` (212 of 221), `plots_q2.py` (77), `scripts/benchmark.py` (109), `converters/2023` (1,242) | `test_q2_prices.py` (83 of 91) | NumPy task and timing note | Meraña (Section 2, entry 1) | Ello (Section 2, entry 2) |

Commits (git, after `.mailmap`; re-run `git shortlog -sne` after the final commit): Meraña 105, Ello 30, Moises 29, Galleto 29, Cabalfin 12. Commit counts do not measure contribution quality. The line counts above are the better evidence. The converter line counts come from `git blame` of each year's folder.

**Note A - pairing (resolved).** The supplied review of `cpi.py` and `tests/test_cpi.py` was by Galleto, and `git blame` attributes those files to Meraña. The log and this table therefore record it as Galleto -> Meraña, so Meraña is reviewed by two members. Update the README review column to match ("Galleto reviewed Meraña's `cpi.py`"). Ello's Q1 code has no reviewer. If time allows, add Galleto -> Ello (`q1_volatility.py`, `plots_q1.py`, `test_q1_volatility.py`) as entry 6.

---

## 2. Contribution and review log

| # | Reviewer -> author | Date | Commit or version reviewed | What was reviewed | Findings | Outcome |
|---|---|---|---|---|---|---|
| 1 | Moises -> Meraña | 2026-12-02   | `ea5af32` (PR #8, CPI integration; `merge.py` unchanged since). The mapping was later relabelled in `9f1dace` (group column only; CPI codes and confidence unchanged) | `data/mapping/commodity_to_cpi.csv` (medium and low confidence rows), `src/merge.py` | Mapping supported by COICOP-based references (red onion kept `low`; ampalaya, eggplant, tomato, cabbages and pechay kept `medium`; chicken kept `medium` because the CPI code also covers pork, which is 73% of rows under it). Merge keeps all 17,143 rows with no unmapped items or missing months; tests pass. Notes: a blank plus an unknown CPI code gives an unclear `TypeError`; a missing base month silently gives empty values; the two Galunggong labels stay separate and share 20 market-months; items with more rows weigh more within a CPI code; 1.9% of monthly prices come from a single day. | See Section 3, items M1 to M6 |
| 2 | Ello -> Moises |  2026-12-03  | `9f2740d` (PR #9 merge; see note B) | `q2_prices.py`, its tests, `benchmark.py`, `plots_q2.py`, and `refine.py` | No failures. 13,387 of 17,048 cells have at least 10 markets, covering 47 markets. Median ratios in NumPy, ties split, shares compared with 1/n. All 18 Q2 tests pass, including the `np.allclose` check against the loop version. Notes: Marikina Zone Market is second cheapest but rests on 5 pork and chicken series; the 100-cell filter hides none of the 47 markets; Sta. Ana (68 priced days) and Frisco (36) sit near the priciest end; the figure does not state the period or exclusions. `refine.py` flags outliers and does not remove them. | See Section 3, items E1 to E4 |
| 3 | Galleto -> Meraña |  2026-12-02  | `9092a12` (last change to `cpi.py` and `test_cpi.py`; unchanged at HEAD) | `src/cpi.py`, `tests/test_cpi.py` | Approved. 28 of 28 tests pass, including the real CPI file. Reshapes the PSA export to a long table; `Ave` columns and footer rows are excluded; clear errors for missing or unreadable files, non-NCR areas, missing months and duplicate series codes; empty series are dropped and logged. Suggestion (not blocking): `_find_month_row` counts month cells, so a row with "Jan" repeated 12 times would pass. | See Section 3, item G1 |
| 4 | Cabalfin -> Galleto | 2026-12-03  | `94c4ec1` (PR #11 merge) | `src/q3_robustness.py`, `src/plots_q3.py`, `data/mapping/commodity_to_cpi.csv` (Eggs group change) | The Eggs category was merged into "Livestock & Poultry" without breaking the many-to-one CPI merge: 17,143 rows before and after, 0 unmapped commodities, 9 CPI codes, 52 months. Q3 correctly excludes the partial year 2021 (2022 to 2025 only), computes Spearman rank correlations with their sample sizes, and masks heatmap cells with fewer than 30 days. No blocking issues. Not covered by her tests: missing files, missing columns and empty tables. | No blocking issues. Later changes to Q3 (suspect-date exclusion and date range) were made by Meraña on 2026-12-04 in `5069a72` and `8a267ad`, after this review |
| 5 | Meraña -> Cabalfin |  2026-12-03  | `e984b20` (last change to these files; unchanged at HEAD) | `src/diagnostics.py`, `src/plots_coverage.py`, `tests/test_diagnostics.py` | Yearly totals add up to the pipeline's figures (380,403 rows, 314,274 priced, 66,129 missing). Findings: `build_pipeline_summary` skips a missing report file silently; merge-check values are stored in a column named `rows_after`; `plots_coverage.py` and the report-reading branches of `build_pipeline_summary` have no tests; the function names in his draft statement did not match the code. | See Section 3, items C1 to C4 |

**Note B - version reviewed.** Entry 2's cell counts (13,387 of 17,048) were recomputed from the data at commit `9f2740d`, and they match. The suspect-date exclusion was added to Q2 later, in `8a267ad` (2026-12-04), and gives 13,332 of 16,968 cells. The review therefore covers Q2 before that change.

**Dates.** Each date above is the earliest day the review could have been done, taken from the date of the version reviewed in git. Replace it with the day the review was actually done.

**Row counts.** The README's 314,270 priced rows are the priced rows left after Q2 excludes the 4 flagged outliers. The diagnostics' 314,274 include them. Both are correct and measure different things.

---

## 3. Feedback and how it was addressed

No written Week 8 or Week 12 check-in feedback was available to the group [CONFIRM], so this section records the peer-review feedback and what the group did with it. Fill in the Decision column (Accepted, Deferred with reason, or Not adopted with reason) and the Evidence column (commit hash or doc section). The "Suggested" column is only a starting point.

| ID | From -> to | Point | Suggested | Decision |
|---|---|---|---|---|
| M1 | Moises -> Meraña | Blank plus unknown CPI code gives an unclear `TypeError` | Accept: raise a clear `SchemaError` and add a test | Accepted |
| M2 | Moises -> Meraña | Missing base month silently gives empty values | Accept: raise a clear error and add a test (no mapped code is affected today) | Accepted |
| M3 | Moises -> Meraña | Galunggong labels stay separate and share 20 market-months in the monthly merge | Document as a limitation, or merge by `commodity_series` | Limitation |
| M4 | Moises -> Meraña | Items with more rows weigh more within a CPI code (pork 73% of rows under 01.1.2.2) | Document as a limitation of the CPI check | Limitation |
| M5 | Moises -> Meraña | Only 1.9% of monthly prices come from a single day | No action | Informational |
| M6 | Moises -> Meraña | Mapping confidence levels confirmed | No action | Informational |
| E1 | Ello -> Moises | Show item counts or set a minimum for Q2 markets | Accept: add a named minimum-cells constant, or report items per market | Not Adopted |
| E2 | Ello -> Moises | The 100-cell filter hides none of the 47 markets | Same as E1 | Not Adopted |
| E3 | Ello -> Moises | Figure does not state the period or exclusions | Accept: pass `note=` to `plot_q2` (the parameter already exists) | Accepted |
| E4 | Ello -> Moises | `refine.py` flags outliers and does not remove them | Informational | Informational |
| G1 | Galleto -> Meraña | `_find_month_row` should count distinct months | Accept: `len(set(raw.iloc[i]) & MONTHS) == 12`, with a test | Accepted | 
| C1 | Meraña -> Cabalfin | `build_pipeline_summary` skips a missing report file silently | Accept: log a warning for each missing file | Accepted |
| C2 | Meraña -> Cabalfin | Merge check values are stored under `rows_after`, which is misleading for counts such as `cpi_codes_used` | Accept: add a `value` column, or rename the column | Accepted |
| C3 | Meraña -> Cabalfin | `plots_coverage.py` and the report-reading branches of `build_pipeline_summary` have no tests | Accept: add a test that writes small report CSVs and checks the summary, and a test that the coverage plots are saved | Accepted |
| C4 | Meraña -> Cabalfin | The function names in the draft statement did not match the code | Accept: correct the statement | Accepted |

Re-run `run_pipeline.py` and `pytest -q` after any code change, and update the numbers in the report if they move.

---

## 4. Assistance disclosure

| | |
|---|---|
| Tool(s) and who used them | Claude; Cabalfin, Ello, Galleto, Meraña, Moises |
| Purpose | To help review and revise the program: suggest edits, rewrite code, explain errors |
| Files or work affected | converters, scripts, src, tests, run_pipeline.py |
| How it was verified | Re-run, peer & code review, pytest |
| Documentation and report wording | The group also used Claude (Anthropic) to review the repository against the project requirements and to draft revised README, methodology and report wording. |
| Was AI used to write or polish the peer reviews? | NO |
| External code or resources | None |

---

## 5. Individual contribution statements

Each member writes their own statement. It must be in your own words, because you defend this code. Facts from git are provided to check against. Answer each prompt.

### Cabalfin, Aljur S.
Git facts: 12 commits; `diagnostics.py` 336 lines, `plots_coverage.py` 120 lines, `test_diagnostics.py` 93 lines.

**1. What I implemented, and what each function does**

- **`converters/` (`converters/2021` through `converters/2025`):** Implemented the raw PDF acquisition and conversion scripts that download and parse daily Department of Agriculture (DA) Bantay Presyo NCR PDF price monitoring reports into standardized yearly CSV inputs (`2021_market_prices.csv` through `2025_merged_markets.csv`), including manual transcription CSVs (`converters/2021/manual_*.csv`) for image-only 2021 PDFs where automated text extraction was not possible.
- **`src/diagnostics.py`:** Implemented the Phase 4 data-quality audit suite.
  - `missingness_by_year` and `missingness_by_commodity`: quantify total rows, priced rows, missing `price_mid` counts and percentages, distinct dates, markets and series, and quality flags (`outlier_flag`, `suspect_date`, inverted prices and `short_history_market`) across 2021 to 2025 and across all 21 commodity series.
  - `market_quality_summary`: profiles all 47 NCR markets by active span, distinct priced days, missingness rate, outlier count and short-history status (fewer than 100 priced days).
  - `pipeline_audit_summary`: compiles the 21-step end-to-end row-transition audit across Phase 1 (`cleaning_report.csv`), Phase 2 (`refine_report.csv`) and Phase 3 (`merge_checks.csv`).
  - `run_diagnostics`: CLI entry point exporting `diag_missingness_by_year.csv`, `diag_missingness_by_commodity.csv`, `diag_market_quality.csv` and `diag_pipeline_summary.csv`.
- **`src/plots_coverage.py`:** Implemented `plot_market_coverage`, `plot_yearly_completeness` and `run_coverage_plots` to generate `p4_market_coverage.png` and `p4_yearly_completeness.png`.
- **`docs/defects.md`, `docs/methodology.md`, `docs/reproduction.md` and `README.md`:** Documented all 10 raw dataset defects with before and after transition counts, explicit pipeline assumptions, Q1 to Q3 methodology and reproduction instructions.

**2. How I tested it (normal input, edge cases, invalid input)**

- **Converter validation:** Verified parsed CSV column structures, row counts (383,838 raw rows loaded across 2021 to 2025) and `source_file` traceability against the raw DA Bantay Presyo PDFs, cross-checking manually transcribed `manual_*.csv` entries for 2021 image-only reports.
- **Automated unit and integration tests** (`tests/test_diagnostics.py`, verified passing within the 193-test `pytest -q` suite):
  - Normal input: verified exact row counts, missingness percentages, distinct date, market and series counts, and CSV output schemas against synthetic multi-year and multi-market DataFrames.
  - Edge cases: tested all-NaN price slices (verifying zero-division and graceful NaN or 0.0% handling), single-date markets flagged as `short_history_market`, and zero-outlier and zero-inverted-price subsets.
  - Invalid input: tested missing required columns (`price_mid`, `market`, `date`) and empty input tables to confirm explicit `SchemaError` / `ValueError` exceptions are raised cleanly.
- **End-to-end reproduction:** Verified fresh execution of `python run_pipeline.py`, `python -m src.diagnostics`, `python -m src.plots_coverage` and `pytest -q`.

**3. A bug or problem I found and how I fixed and verified it**

- **PDF extraction and schema anomalies (`converters/` to Phase 1/2):** While converting raw DA PDFs across 2021 to 2025, several structural extraction defects appeared: image-only PDFs in 2021 that yielded blank text, footnote and unit fragments leaking into the `market` column (1,882 rows), overlapping daily PDFs on 2024-06-04 and 2024-12-04 duplicating (date, market, commodity) keys (1,183 mismatched rows), and table header text spilling into 336 pork rows in 2023. Resolved by pairing manual CSV fallbacks (`converters/2021/manual_*.csv`) with `source_file` provenance tracking so downstream cleaning (`resolve_duplicates_by_filename_date()` and `drop_invalid_markets()`) deterministically restores a unique (`date`, `market`, `commodity_series`) primary key (383,838 raw rows to 380,403 refined rows).
- **Git workflow and terminal paste clipping:** Initial P4 changes bundled code, plots and documentation into a single commit and hit Windows Terminal's multi-line paste buffer limit when writing Markdown files. Fixed by separating code and plots (`feat/p4-diagnostics`, PR #12) from documentation (`docs/p4-documentation`, PR #13), rewriting history into atomic single-file commits (3 commits in PR #12, 4 commits in PR #13), and writing Markdown files cleanly via Python `pathlib.Path.write_text()`.

**4. Trace one input to one output in my code**

- **Input:** Raw daily DA Bantay Presyo NCR PDF reports (2021 to 2025) converted via `converters/2021` to `converters/2025` into `data/raw/*.csv` (383,838 raw rows), refined into `data/clean_markets_v2.csv` (380,403 daily rows across 47 markets and 21 commodity series) together with `cleaning_report.csv`, `refine_report.csv` and `merge_checks.csv`.
- **Transformation (`python -m src.diagnostics`):** `missingness_by_year()` groups the refined rows by calendar year, counts non-null `price_mid` (314,274 total) vs. missing `price_mid` (66,129 total), and tallies flag columns (`outlier_flag`, `suspect_date`, `short_history_market`).
- **Output:** `data/diag_missingness_by_year.csv` (5 yearly summary rows showing missingness peaking at 29.72% in 2023 and dropping to 5.95% in 2025, alongside 4 outlier rows and 4,936 short-history rows) and `data/p4_yearly_completeness.png`.

**5. What I reviewed (Galleto's work) and what I found**

Reviewed Sheryl Jane Galleto's (P3) robustness and category-consolidation deliverables (`src/q3_robustness.py`, `src/plots_q3.py` and the updated `data/mapping/commodity_to_cpi.csv`).

- Confirmed that the Eggs category was properly consolidated into "Livestock & Poultry" without breaking the many-to-one CPI merge (17,143 rows before and after merge, 0 unmapped commodities, 9 CPI codes across 52 months).
- Verified that `src/q3_robustness.py` correctly excludes partial year 2021 (2022 to 2025 only), computes Spearman rank correlations with sample sizes (n), and masks market-group heatmap cells with fewer than 30 days (grey = under 30 days in Figure 3).
- Also flagged minor formatting items during final report review (replacing remaining first-person pronouns with "the analysis", fixing "Ol" to "Q1" in Figure 1's caption, and filling the final Git commit hash placeholder).

**6. How AI was or was not used in my part**

AI assistance was used as a coding and documentation collaborator to help structure PDF table-parsing routines in `converters/`, draft boilerplate unit test cases in `tests/test_diagnostics.py`, format the Markdown tables in `docs/defects.md`, `docs/methodology.md` and `docs/reproduction.md`, and troubleshoot Git atomic commit splitting (`git reset --soft HEAD~1`) and PowerShell file-writing commands. All extracted CSVs, manual 2021 transcriptions, audit metrics, row-transition counts and verification runs were executed and validated locally against the team's actual pipeline outputs.

### Ello, Clarence John D.
Git facts: 30 commits; `q1_volatility.py` 105 lines, `plots_q1.py` 74 lines, 82 lines of `analysis_base.py`, `test_q1_volatility.py` 73 lines.

**1. What I implemented, and what each function does**

Built the 2024 PDF-to-CSV converter and the Q1 market price volatility analysis.

- **Converter:** `parse_market_page` reads the per-market price grid, and `parse_daily_summary` builds the NCR summary of low, high, prevailing and average prices. Helpers such as `parse_cell`, `split_market` and `read_date` interpret price cells, separate market and city names, and get the report date. Other helpers find the correct page, table and column headers, `validate` flags suspicious values, and `pdf_to_csv.py` and `multipdf_to_csv.py` convert selected files or a whole folder.
- **Q1:** `load_refined` loads the data, `apply_exclusions` filters and validates it, and `q1_pairs` pairs consecutive prices no more than 3 days apart. `volatility` ranks the markets, `rank_agreement` compares the ranking metrics, `gap_sensitivity` checks other gap limits, `run_q1` runs the analysis and saves the results, and `plot_q1` draws the figure.

**2. How I tested it (normal input, edge cases, invalid input)**

- **Normal input:** a price moving from 100 to 110 within 3 days produced one pair with a 10% change.
- **Edge cases:** a 4-day gap produced no pair, different markets or commodities were never paired, and a market with 500 pairs was ranked while one with 499 was not.
- **Invalid input:** duplicate rows and zero or negative prices raised `SchemaError`, and a missing data file raised `DataLoadError`. A text price raised a plain `ValueError`, and an infinite price was wrongly accepted.
- The current repository test suite gives 193 passed.

**3. A bug or problem I found and how I fixed and verified it**

The 2024 parser expected exactly 20 columns, so it failed on most PDFs. I changed it to locate columns from the header boxes and match them by header text, and improved page selection and handling of merged or garbled cells. Comparing both versions on 285 PDFs, successful parses rose from 18 to 281. The remaining 4 were reported as having no market grid. This confirms that far more files parse, but not that every extracted price is correct.

**4. Trace one input to one output in my code**

The input is Tomato prices in market A of 100 on January 5, 2024, 110 on January 8 and 121 on January 12. `apply_exclusions` keeps all three rows. `q1_pairs` keeps the January 5 to 8 pair and drops the January 8 to 12 pair because its gap is 4 days. The change is |110 / 100 - 1| x 100, or 10%. With the minimum set to 1 pair for this example, `volatility` reports market A with a mean absolute change of 10% and a rank of 1.

**5. What I reviewed (Moises' Q2) and what I found**

I reviewed Moises' Q2 analysis, which compares each market's price with the median for the same date and commodity, using groups with at least 10 markets and splitting ties equally. Its tests pass, including checks that the NumPy and pandas versions match the plain-loop version. I found that an infinite price is accepted and produces an infinite mean ratio, and that a text price raises `ValueError` instead of `SchemaError`. Rejecting non-finite prices and adding tests for both cases would improve it.

**6. How AI was or was not used in my part**

AI assistance was used for troubleshooting and documenting the process of creating the modules. AI was also prompted to run a test separately while running final tests of the program.

### Galleto, Sheryl Jane S.
Git facts: 29 commits; `q3_robustness.py` 164 lines, `plots_q3.py` 95 lines, `test_q3_robustness.py` 60 lines.

**1. What I implemented, and what each function does**

- **2021 converters:** `classify_pdfs.py` sorts PDFs by layout type. `parse_2021.py` extracts summary and per-market prices (`parse_summary`, `parse_market_page`, `write_csv`). `parse_2021_infographic.py` reads infographic pages, using OCR when needed (`read_page`, `make_pairs`, `assign`). `split_per_date.py` (`read`, `split`) saves one file per date. `make_all.py` (`read`, `pdf`, `write`) builds the combined CSVs. I also added the hand-typed CSVs and README.
- **Q3:** `spearman` compares two rankings and returns n. `add_group` assigns commodity groups. `market_days` counts usable dates. `q1_slice` and `q2_slice` calculate each market's metric. `slices` builds the overall, year and group results, and `compare` correlates them. `heatmap_table` builds the market x group table, and `run_q3` saves the outputs. `plot_heatmap`, `plot_correlations` and `run_plots` create the figures.
- **Other:** I merged Eggs into Livestock & Poultry and renamed `base_analysis.py` to `analysis_base.py`.

**2. How I tested it (normal input, edge cases, invalid input)**

- **Normal input:** Synthetic data with a fixed price order gave Q2 year correlations of 1.0 across 12 markets, and both Q3 figures were created.
- **Edge cases:** Tests cover a market with 29 days being masked, 2021 not being sliced, and too few shared markets or a constant ranking returning NaN.
- **Invalid input:** My Q3 test file does not test missing files, missing columns or empty tables. The 2021 converters have no automated tests in `tests/`.

**3. A bug or problem I found and how I fixed and verified it**

Q1 imported `src.analysis_base`, but the file was named `base_analysis.py`, causing `ModuleNotFoundError`. I renamed the file (commit `66fca38`). The full suite now passes with 193 tests.

**4. Trace one input to one output in my code**

`spearman` receives A = {A: 0.90, B: 1.00, C: 1.10, D: 1.20} and B = {A: 0.95, B: 1.05, C: 1.02, E: 1.00}. It keeps the shared markets A, B and C, ranks them as 1, 2, 3 and 1, 3, 2, then correlates the ranks. The output is `(0.5, 3)`.

**5. What I reviewed (Meraña's `cpi.py`) and what I found**

I reviewed Chris Lawrence Meraña's `cpi.py`. `_find_month_row` accepts a row with at least 12 month cells but does not check that they are 12 different months. Repeated month names could pass this check, so I recommend counting distinct months.

**6. How AI was or was not used in my part**

I used AI to check the validity and accuracy of the code that is to be submitted in accordance to the project's goal.

### Meraña, Chris Lawrence O.
Git facts: 105 commits; about 1,341 surviving lines across `loading`, `cleaning`, `refine`, `cpi`, `merge`, `run_pipeline` and part of `analysis_base`; about 1,675 lines of tests.

**1. What I implemented, and what each function does**

I built the data pipeline from loading to the CPI merge, the 2025 PDF converter, and the tests for these modules.

- **`src/loading.py`:**
  - `DataLoadError` is raised when a file is missing, empty or unreadable. `SchemaError` is raised when required columns are missing.
  - `read_one` reads one CSV as strings with no type conversion.
  - `harmonise_columns` standardises column names, maps the older layout's aliases, and adds missing optional columns as NA.
  - `validate_schema` checks that all required columns exist and names the missing one and the file.
  - `coerce_types` converts dates and prices to proper types; bad values become missing and are logged.
  - `load_year` loads, harmonises, validates and type-checks one yearly file. `load_markets` loads all yearly files into one table.
  - `setup_logging` configures logging to the console and optionally a file.
- **`src/cleaning.py`:**
  - `clean_market_name` and `normalise_market_names` normalise market names, including Unicode variants.
  - `is_valid_market_name` and `drop_invalid_markets` remove missing or garbage names from the PDF text.
  - `recode_nonpositive_prices` recodes zero and negative prices to NaN.
  - `parse_filename_date` extracts the date from names like `Price-Monitoring-June-4-2024.pdf`.
  - `count_duplicate_groups` counts duplicate-key groups and how many have conflicting prices.
  - `resolve_duplicates_by_filename_date` resolves duplicate keys by trusting the date in the PDF file name.
  - `drop_exact_duplicates` drops rows identical in key, unit and both prices. `resolve_remaining_conflicts` keeps the first row of any key that still conflicts.
  - `clean_markets` runs all steps and returns the data plus the before and after report.
- **`src/refine.py`:** `refine_markets` repairs spilled pork labels, drops rare commodities, blanks per-tray egg prices, flags outliers, adds `price_mid` and `commodity_series`, and flags short-history markets. `market_coverage` gives one row per market. `run_refine` reads the phase 1 output and writes the data, report and coverage tables.
- **`src/cpi.py`:** `_find_month_row` finds the month header row in the PSA export. `_build_period_labels` maps columns to "YYYY Mon" and skips `Ave` columns. `load_cpi` returns a tidy CPI table.
- **`src/merge.py`:** `monthly_prices` gives the mean midpoint per month, market and commodity. `load_mapping` reads the commodity-to-CPI mapping and validates it against the CPI. `rebase_cpi` sets the index to 100 at a base month. `merge_with_cpi` joins prices to CPI with row-count, unmatched-key and cardinality checks, and raises `MergeCheckError` in strict mode. `mom_validity` compares month-on-month price changes with the CPI. `run_merge` runs and saves the stage.
- **`run_pipeline.py`:** `parse_args`, `run_analysis` and `main` run all stages in order, write the outputs, and return a nonzero exit status when a stage fails.
- **`data/mapping/commodity_to_cpi.csv`**, the CPI mapping (with Galleto's change to the Eggs group), and **`docs/data_documentation.md`**.
- **`converters/2025/`:** `pdf_to_csv.py` reads each 2025 PDF: it detects scanned pages (`scan_fraction`), finds the report date (`find_report_date`, `resolve_date`), reads price cells (`parse_price`), the per-market table (`parse_market_page`) and the NCR summary (`parse_summary_page`), filters garbled names (`plausible_market`, `plausible_commodity`), and writes a coverage record per date (`classify`, `write_coverage`). `merge_csvs.py` combines the yearly CSVs and drops files whose rows are mostly garbled OCR text (`drop_garbled`).
- **Tests:** 146 tests in six files (`test_loading.py`, `test_cleaning.py`, `test_refine.py`, `test_cpi.py`, `test_merge.py`, `test_run_pipeline.py`).

**2. How I tested it (normal input, edge cases, invalid input)**

- **Normal input:** a complete frame loads with correct types; `test_merge_keeps_row_count_and_adds_cpi` checks that the merge adds CPI columns without changing the row count; `test_known_value` and `test_returns_tidy_columns_and_shape` check the CPI table; `test_real_2021_row_count_matches_data_quality_evidence` and `test_real_file_structure` check the real files.
- **Edge cases:** header-only files, a UTF-8 BOM, an alias and canonical column together, zero and negative prices, bad dates, empty frames, `Ave` columns and footer rows, a partial gap in a CPI series, non-consecutive months, and running refinement twice gives the same result.
- **Invalid input:** missing, empty and non-Excel files, a missing required column, a missing month header, an unmapped commodity in strict mode, a duplicate CPI key (cardinality failure), an unknown CPI code in the mapping, a non-NCR area, a duplicate series code, and `main` returning 1 when a stage fails.
- The full suite has 193 tests, including those above.

**3. A bug or problem I found and how I fixed and verified it**

The 2024 duplicate-key defect. On 2024-06-04 and 2024-12-04 the table held rows from two adjacent daily PDFs under the same (date, market, commodity) key, sometimes with different prices. `resolve_duplicates_by_filename_date` keeps only rows whose file name date matches the row date, and keeps a group untouched if no row matches. It dropped 1,183 rows (381,956 to 380,773); 335 exact duplicates and 7 remaining conflicts were then resolved deterministically. I verified it with `test_regression_2024_duplicate_days` (the defect is shown present before the fix, the key is unique after, and the correct June 4 price is kept) and with `test_filename_rule_keeps_mismatched_rows_if_no_alternative`.

**4. Trace one input to one output in my code**

Input: an Agora Rice row dated 2024-06-04 from `Price-Monitoring-June-3-2024.pdf` with prices 99 and 99, and an Agora Rice row for the same date from `Price-Monitoring-June-4-2024.pdf` with 40 and 45. `count_duplicate_groups` finds a conflicting group. `parse_filename_date` gives June 3 for the first row and June 4 for the second. Only the second matches the row date, so the first is dropped. `refine_markets` then sets `price_mid` to 42.5, and `monthly_prices` includes it in the June 2024 mean before `merge_with_cpi` attaches the CPI code. The pipeline log and `cleaning_report.csv` record the row counts.

**5. What I reviewed (Cabalfin's work) and what I found**

I reviewed `src/diagnostics.py`, `src/plots_coverage.py` and `tests/test_diagnostics.py`. The yearly numbers in `diag_missingness_by_year.csv` add up to the pipeline's totals (380,403 rows, 314,274 priced, 66,129 missing). Findings: (a) `build_pipeline_summary` skips a missing report file silently, so the audit table can look complete when it is not; I recommend logging a warning. (b) The merge check values go in the `rows_after` column, which is misleading for counts such as `cpi_codes_used`. (c) `plots_coverage.py` and the report-reading branches of `build_pipeline_summary` have no tests. (d) The individual statement uses the function names `market_quality_summary` and `pipeline_audit_summary`, but the code has `market_quality` and `build_pipeline_summary`.

**6. How AI was or was not used in my part**

I used AI to help find bugs, fix errors and to improve the code.

### Moises, Macie L.
Git facts: 29 commits; `q2_prices.py` 212 lines, `plots_q2.py` 77 lines, `scripts/benchmark.py` 109 lines, `test_q2_prices.py` 83 lines.

**1. What I implemented, and what each function does (including the NumPy kernel)**

I made a converter for the 2023 Bantay Presyo PDFs, along with a downloader. I also did the code for Q2 (cheapest and priciest markets) with a benchmark and figure.

- **`pdf_to_csv_2023.py`**
  - `clean`: collapses extra whitespace in text.
  - `parse_date`: turns a printed date like "26 December 2023" into 2023-12-26.
  - `find_date`: finds the report date in a page's text.
  - `filename_date`: gets the date from the PDF file name.
  - `fix_line`: separates cells the PDF text runs together, such as `NOT AVAILABLE110.00`.
  - `parse_price`: turns a cell like `45.00 - 47.00` into low and high numbers, and `N/A` or `n/m` into blanks.
  - `get_commodities`: reads the commodity names from the table header.
  - `parse_market_page`: reads the main per-market table, and recovers rows the text reader misses (such as a wrapped cell) from the table cells.
  - `parse_protein_page`: reads the pork and chicken pages, including the Fresh and Frozen columns.
  - `market_key`: reduces a market name to a comparable key by ignoring case and a trailing /Place or (Place).
  - `resolve_market`: matches a market name on the pork and chicken pages to the name in the main table.
  - `touching`: picks the words that form one label next to a price box on the infographic.
  - `label_text`: builds the printed label from the words beside a price.
  - `parse_summary_page`: reads the NCR summary infographic (Low and High per commodity), including the rice groups.
  - `sort_key` (inside `parse_summary_page`): puts the summary rows in a fixed order.
  - `unit_for`: gives the unit, PHP/kg, PHP/piece (eggs) or PHP/bottle (350ml and 1L oils).
  - `convert`: opens one PDF, reads every page with the right parser, and returns the date, markets and summary rows. Picture-only pages are ignored.
  - `unify_market_names`: gives each market one name across the whole year when the CSVs are combined.
  - `fmt`: formats a price with two decimals, or blank if missing.
  - `write_wide`: writes the per-market CSV with one row per market.
  - `market_long_rows`: produces one row per market and commodity for the combined and long formats.
  - `summary_csv_rows`: produces the rows for the NCR summary CSV.
  - `write_rows`: writes a CSV file with a header.
  - `work`: converts one PDF in a worker process and never raises an error.
  - `pause`: keeps the window open when the program is double-clicked.
  - `find_pdfs`: finds the PDFs in a folder.
  - `main`: the command-line program. It runs the workers, writes the CSVs, and writes `file_log.csv`, `needs_attention.csv`, `skip_summary.txt` and `conversion_errors.csv`. Inside it, `handle` processes each finished PDF and writes its outputs.
- **`download_pdfs.py`**
  - `LinkParser`: collects every link and its visible text from the DA web page.
  - `parse_date`: turns a month, day and year into a date.
  - `find_daily_links`: finds the daily price-range PDF links for the chosen year.
  - `read_page`: loads the web page, or a saved copy of it.
  - `pick_test_files`: picks a small test set spread over the year.
  - `download`: downloads one PDF safely, checks that it is a real PDF, and retries on errors.
  - `main`: runs the download, writes `download_log.csv`, and can start the conversion.
- **`merge_csvs.py`**
  - `category_for`: gives a commodity's group from its name using keyword rules, or blank if none match. It is used to fill in blank groups in summary rows.
  - `iso`: turns an older printed date like "Wednesday, 24 December 2025" into 2025-12-24, and leaves other values unchanged.
  - `read_file`: reads one CSV, tells from its header whether it holds market or NCR summary data, and returns the rows in a standard long layout. It converts wide per-market files and raises an error for unrecognized columns.
  - `main`: the command-line program. It finds the CSVs, merges them, removes exact duplicate rows, sorts by date and source file, and writes `merged_markets.csv` and `merged_ncr_summary.csv`. Files it can't read are reported and skipped.
- **`src/q2_prices.py`**
  - `prepare()`: validates and filters the rows (drops missing prices and flagged outliers, rounds midpoints).
  - `encode()`: turns cells and markets into integer codes.
  - `q2_kernel()`: does the NumPy math (cell medians, price ratios, split ties, expected 1/n) for cells with at least 10 markets.
  - `_table()`: builds the sorted results.
  - `q2_numpy()`: the main version.
  - `q2_loop()`: the slow reference.
  - `q2_pandas()`: for comparison.
  - `run_q2()`: reads the data, runs Q2 and saves the CSV.
- **`scripts/benchmark.py`**
  - `synthetic()`: makes stand-in data.
  - `interpret()`: writes the short interpretation.
  - `main()`: checks that the three versions agree, times them (median of repeated runs) and saves the table.
- **`src/plots_q2.py`**
  - `plot_q2()`: draws each market's mean ratio and its cheapest/priciest shares vs expected.

**2. How I tested it (normal input, edge cases, invalid input)**

- **Normal input:** I ran the converter on real PDFs from different months and compared the output against a verified reference. For Q2, I used `np.allclose` to check the NumPy and pandas versions against the slow loop version on random data, and also checked one cell computed by hand.
- **Edge cases:** For the converter, I tested cells reading `NOT AVAILABLE` or `n/m`, a cell wrapped over two lines, glued text, prices with a missing dash, and a stray character at the end of a row. For Q2, I tested ties, all prices tied, cells with fewer than 10 markets, floating-point near-ties, missing prices and outliers.
- **Invalid input:** For the converter, I checked that rows with source typos (for example 2,852.00) are skipped and listed in `needs_attention.csv`. For Q2, I tested that duplicate rows and missing columns raise `SchemaError`.
- **Results:** All tests passed. A separate check on real data also recomputed Balintawak's results, and they matched.

**3. A bug or problem I found and how I fixed and verified it**

- **Converter:** The Dec 1 row for Pritil Market was skipped as "expected 12 values, found 11". The first "NOT AVAILABLE" cell had wrapped onto two lines, so the text reader lost it. I added a fallback that reads the table cell by cell and puts the missing value back. I verified it by rerunning the PDF and checking that the row now has all 12 values.
- **Q2:** Midpoints that should be equal could differ in the last decimal (for example 40.1 vs 40.099999999999994), so a tie could be missed. The fix was rounding `price_mid` to 6 decimals in `prepare()`, verified with a new test for float near-ties.

**4. Trace one input to one output in my code**

- **Converter:** In the Nov 21 pork Liempo page, the line `10 La Huerta Market 340.00 - 350.00 N/A q` is cleaned (the stray `q` is dropped), then matched as market La Huerta Market with the values 340.00 - 350.00 and N/A. The output row has Fresh Pork Liempo Low 340.00 and High 350.00, and Frozen Pork Liempo left blank.
- **Q2:** Input is one cell with 10 market prices: 40, 40, 50, 50, 50, 50, 50, 60, 60, 60. `prepare()` validates them and `q2_kernel()` gets a median of 50. For the first market (40): ratio = 40/50 = 0.8; it ties with one other market for cheapest, so it gets 1/2 cheapest credit and 0 priciest; expected share = 1/10. Output for that market: mean_ratio 0.8, cheapest_share 0.5, priciest_share 0, expected_share 0.1.

**5. What I reviewed (Meraña's work) and what I found**

I reviewed `merge.py` and `commodity_to_cpi.csv`. The real-data merge kept all 17,143 rows with no unmapped items or missing CPI months. Found: a blank CPI code and an unknown one gives an unclear `TypeError`; a missing base month silently gives empty values (no mapped code affected); the two Galunggong labels share 20 market-months but stay separate.

**6. How AI was or was not used in my part**

I used AI to help fix errors and to improve the code. For the converters, it was mainly used to address issues with the PDFs, such as incorrect spellings, stray letters, and other formatting errors.

