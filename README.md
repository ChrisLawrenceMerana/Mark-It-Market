# Mark-It-Market

Reproducible Python workflow that cleans, validates and analyses Department of Agriculture (DA) **Bantay Presyo** daily retail prices for Metro Manila (NCR) markets, September 2021 to December 2025. It answers three questions about market price volatility and price levels, and checks the cleaned prices against the Philippine Statistics Authority (PSA) **Consumer Price Index (CPI)** for NCR.

---

## 1. Project

| | |
|---|---|
| Study Group | Group 5 - 2DSA2 |
| Course | DSA4153 Final Project |
| Repository URL | https://github.com/ChrisLawrenceMerana/Mark-It-Market |
| Final commit | [FILL IN: commit hash that matches the submitted ZIP] |

### Members

| Member | Main responsibility (modules / tests / docs) | Reviewed work of |
|---|---|---|
| Cabalfin, Aljur S. | Data evidence, documentation and reproduction (`diagnostics.py`, `plots_coverage.py`) | Galleto |
| Ello, Clarence John D. | Question 1 (volatility) and the shared base (`q1_volatility.py`, `plots_q1.py`, `analysis_base.py`) | Moises |
| Galleto, Sheryl Jane S. | Question 3 (ranking robustness) and the commodity groups (`q3_robustness.py`, `plots_q3.py`) | Ello |
| Meraña, Chris Lawrence O. | Data preparation, cleaning and refining, CPI merge, pipeline runner, documentation (`loading.py`, `cleaning.py`, `refine.py`, `cpi.py`, `merge.py`, `run_pipeline.py`) | Cabalfin |
| Moises, Macie L. | Question 2 (cheapest and priciest), NumPy task and timing (`q2_prices.py`, `plots_q2.py`, `scripts/benchmark.py`) | Meraña |

The responsibility matrix, contribution and review log, feedback responses and individual contribution statements are in docs/collaboration_records.md.

### Problem and audience

Metro Manila households buy rice, fish, meat, eggs and vegetables from public wet markets every day, and these items take up a large part of a family's budget. This analysis identifies which markets have the most volatile prices and which markets are consistently the cheapest and the most expensive. The intended audience is DA Bantay Presyo price monitors, local government units and market administrators, and consumers and households.

The DA publishes wet-market prices only as daily PDF reports. Before markets can be compared, the PDFs have to be parsed and the resulting tables cleaned and validated. This project does that and then answers the questions below.

### Analytical questions

1. **Q1 - Volatility.** Which NCR markets have the most volatile prices from September 2021 to December 2025? Volatility is the mean absolute day-to-day percentage change in the price midpoint, over a fixed set of 11 commodities (`src/q1_volatility.py`). Three of the 11 commodities (Fresh Pork Kasim/Pigue, Fresh Pork Liempo and Sugar (Washed)) are first priced in 2022, so the 2021 pairs use the other 8. Markets with fewer than 500 pairs are not ranked.
2. **Q2 - Price levels.** Which NCR markets are consistently the cheapest and the priciest for the same commodity on the same day? For every commodity-day cell with at least 10 markets, each market's price is divided by the cell median. A market's score is its mean ratio, and its cheapest and priciest shares are compared with the share expected by chance (`src/q2_prices.py`). The table reports all 47 markets. Markets with fewer than 1,000 cells (16 of 47) are treated as low-sample when the results are interpreted. This is a reading rule, not a filter in the code.
3. **Q3 - Robustness.** Do the Q1 and Q2 market rankings hold across years (2022 to 2025, the four full calendar years) and across four food groups (Staples, Fish, Livestock and Poultry, Vegetables)? Agreement is measured with Spearman rank correlation (`src/q3_robustness.py`).

Suspect dates (7 dates where prices appear under the wrong commodity) are excluded from Q1, Q2 and Q3 because they are data errors. The CPI consistency check still includes them. See docs/defects.md, item 9.

**How the CPI is used.** The CPI is the second dataset. It is joined to monthly average prices and used as an external consistency check on the cleaned data (price-vs-CPI month-on-month correlations in `data/cpi_validity.csv`). It is not an input to Q1, Q2 or Q3, and because the check uses NCR-wide monthly averages, it does not validate the ranking of individual markets.

---

## 2. Data and access

### Sources

| Dataset | Publisher | Source URL | Used for |
|---|---|---|---|
| Bantay Presyo daily price monitoring (NCR), 2021 to 2025 | Department of Agriculture | <https://www.da.gov.ph/price-monitoring/> | Market-level retail prices (Q1 to Q3) |
| Consumer Price Index for All Income Households by Commodity Group (2018=100), NCR | Philippine Statistics Authority (OpenSTAT) | <https://openstat.psa.gov.ph/PXWeb/pxweb/en/DB/DB__2M__PI__CPI__2018NEW/?tablelist=true> | Monthly CPI joined to monthly average prices (`merged_monthly.csv`, `cpi_validity.csv`) |

| | Bantay Presyo | PSA CPI |
|---|---|---|
| Access date | November 22, 2026 | November 22, 2026 |
| Input version and coverage | Daily DA price-monitoring PDFs, converted to CSV with the scripts in `converters/` and snapshotted on November 22, 2026. Coverage: September 2021 to December 2025. | Excel export of the OpenSTAT table, area National Capital Region (NCR), all commodity groups, monthly values for January 2018 to October 2026. The loader (`src/cpi.py`) keeps the 52 months from September 2021 to December 2025. |
| Usage conditions | No explicit licence or reuse terms found on the DA pages (public monitoring data; see `docs/data_documentation.md`, Section 3). | Open Data, CC-BY, per the OpenSTAT Terms of Use. |

The two datasets share no column, so they are joined on **CPI code and month**. Each commodity is mapped to a CPI code through `data/mapping/commodity_to_cpi.csv`, with a stated confidence and rationale for every mapping. The data dictionary, quality checks and integration checks are in `docs/data_documentation.md`. Row-level cleaning evidence is in `docs/defects.md`.

### Raw data is not included in the ZIP

Raw inputs are git-ignored (`data/raw/`) because the DA has published no reuse terms, so the group does not redistribute them. To obtain them:

1. **Bantay Presyo (preferred for the instructor).** Download the group's snapshot of the five converted yearly CSVs from the shared folder: https://drive.google.com/drive/folders/1fj9MxUSVel2SwQEvXJkAWtZplc577_m_?usp=sharing (shared with the instructor: [CONFIRM sharing is set before submission]).
2. **Bantay Presyo (from scratch).** Download the daily PDFs from the DA archive above and convert them with the scripts in `converters/<year>/` (see `converters/2021/README.md` and `converters/2024/README.md`). Some 2021 PDFs are image-only, so `converters/2021/manual_*.csv` holds hand-typed values for those dates.
3. **PSA CPI.** Open the OpenSTAT table linked above, export it as Excel with area NCR and all commodity groups, and save it as `data/raw/psa_cpi_ncr.xlsx`. The workbook has one sheet (`2M4ACP22`) titled "Consumer Price Index for All Income Households by Commodity Group (2018=100): January 2018 - October 2026". [CONFIRM the menu selections against your original export.]
4. Place the files in `data/raw/` with these names (they can be changed in `MARKET_FILES` in `src/loading.py`):

```text
data/raw/2021_market_prices.csv
data/raw/2022_all_markets.csv
data/raw/2023_all_markets.csv
data/raw/2024_market_prices.csv
data/raw/2025_merged_markets.csv
data/raw/psa_cpi_ncr.xlsx
```

The Drive folder also holds the yearly NCR summary files. The pipeline does not use them.

---

## 3. Setup and execution

**Python version:** 3.14.7 (results produced on Windows 11).
**Dependencies:** pinned in `requirements.txt` (pandas, NumPy, Matplotlib, openpyxl, pdfplumber, ipykernel and pytest, with their dependencies). `pdfplumber` is needed only by the PDF converters.

### Setup

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS / Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Run the whole workflow

From the project root, after placing the raw files in `data/raw/`:

```powershell
python run_pipeline.py
```

This runs five stages in order: load and clean, refine, merge with CPI, diagnostics, then Q1 to Q3 with all figures.

| Option | Effect |
|---|---|
| `--skip-merge` | Skip the CPI merge (use this if you have no CPI file) |
| `--skip-analysis` | Stop after the data stages (1 to 3) |
| `--data-dir`, `--cpi-file`, `--mapping-file` | Use different input locations |
| `--out-dir`, `--figures-dir`, `--log-file` | Use different output locations |

### Run the tests

```powershell
pytest -q
```

The last recorded run (193 passed) is saved in `docs/test_results.txt`.

### Run the performance benchmark

```powershell
python scripts/benchmark.py              # real data (needs data/clean_markets_v2.csv)
python scripts/benchmark.py --synthetic  # no data needed
```

This compares a Python loop, pandas and NumPy for Q2, checks that all three return the same table, and writes `data/q2_benchmark.md`. The real-data run uses the Q2 input without the suspect-date exclusion (314,270 priced rows), so its size differs from the 285,176 cell observations in the final Q2 table.

### Run one step on its own

```powershell
python -m src.q1_volatility; python -m src.plots_q1
python -m src.q2_prices;     python -m src.plots_q2
python -m src.q3_robustness; python -m src.plots_q3
python -m src.diagnostics;   python -m src.plots_coverage
```

The ZIP is built manually from the final commit: git archive --format=zip -o DSA4153_Group_5_FinalProject.zip HEAD. 

---

## 4. Outputs

| Location | Contents | In the ZIP? |
|---|---|---|
| `data/cleaning_report.csv`, `data/refine_report.csv`, `data/market_coverage.csv` | Row counts for every cleaning and refining step; priced days per market | Yes |
| `data/merge_checks.csv`, `data/cpi_validity.csv` | Join checks; price-vs-CPI correlations | Yes |
| `data/diag_*.csv`, `data/p4_*.png` | Missingness, market quality, audit summary and coverage figures | Yes |
| `data/q1_*.csv`, `data/suspect_dates_review.csv` | Q1 tables, sensitivity checks and the excluded suspect dates | Yes |
| `data/q2_market_summary.csv`, `data/q2_benchmark.md` | Q2 table and performance note | Yes |
| `data/q3_*.csv`, `data/q3_*.png` | Q3 tables and figures | Yes |
| `figures/q1_volatility.png`, `figures/q2_markets.png` | Q1 and Q2 figures | Yes |
| `data/clean_markets.csv`, `data/clean_markets_v2.csv`, `data/merged_monthly.csv` | Large cleaned and merged tables (git-ignored, rebuilt by `run_pipeline.py`) | No |
| `logs/run.log` | Log of the last pipeline run (git-ignored) | No |
| `docs/test_results.txt` | Saved `pytest -q` output | Yes |

Expected row counts for a full run are in `docs/reproduction.md`.

**Notebook:** `analysis.ipynb` (executed top to bottom) and `analysis.html` (exported from that run), both in the project root.
**Technical report:** `Technical_report.pdf`.
**Test results:** `pytest -q` passes all 193 tests (`docs/test_results.txt`; Technical report, Section 6.1).
**Debugging example:** the 2024 duplicate-key defect (item 5 in `docs/defects.md`), with a regression test in `tests/test_cleaning.py`. It is described in the report (Section 6.2) and the notebook.
**Peer reproduction record:** [FILL IN: who reproduced the results, on what machine, when, and the outcome.]

---

## 5. Folder structure

```text
Mark-It-Market/
├── run_pipeline.py          # runs every stage end to end
├── requirements.txt         # pinned dependencies
├── pytest.ini
├── analysis.ipynb           # executed analysis notebook (calls src/)
├── analysis.html            # HTML export of the notebook
├── src/
│   ├── loading.py           # load yearly CSVs, schema and type checks, logging setup
│   ├── cleaning.py          # phase 1: market names, garbage rows, bad prices, duplicates
│   ├── refine.py            # phase 2: label repairs, midpoint, series id, quality flags
│   ├── cpi.py               # PSA CPI loader and validation
│   ├── merge.py             # price-CPI join with row-count, unmatched and cardinality checks
│   ├── diagnostics.py       # phase 4: missingness and market-quality tables
│   ├── analysis_base.py     # shared Q1 to Q3 rules: window, fixed commodities, suspect dates
│   ├── q1_volatility.py     # Q1
│   ├── q2_prices.py         # Q2 (loop, pandas and NumPy versions)
│   ├── q3_robustness.py     # Q3
│   └── plots_*.py           # figures
├── tests/                   # pytest suite (one file per module)
├── scripts/
│   ├── benchmark.py         # Q2 timing comparison
├── converters/              # PDF-to-CSV scripts for each year (2021 to 2025)
├── figures/                 # Q1 and Q2 figures
├── data/
│   ├── mapping/commodity_to_cpi.csv   # commodity -> CPI code mapping
│   └── raw/                           # git-ignored inputs (see Section 2)
└── docs/
    ├── data_documentation.md  # sources, dictionary, quality and integration checks
    ├── defects.md             # raw-data defects, cleaning decisions and row counts
    ├── methodology.md         # pipeline design, Q1 to Q3 and assumptions
    ├── reproduction.md        # reproduction steps and expected outputs
    └── test_results.txt       # saved pytest output
```

---

## 6. Limitations

- **Source quality.** The prices come from PDFs parsed by our own converters, and some 2021 PDFs were image-only and entered by hand. The pipeline handles known defects (`docs/defects.md`), but unknown parsing errors may remain.
- **Excluded and missing data.** Seven suspect dates (1,254 priced rows, listed in `data/suspect_dates_review.csv`) and four extreme outliers are excluded. Roughly 17% of cleaned rows (66,129 of 380,403) have no usable price, and missingness is uneven across years (about 6% in 2025 against about 30% in 2023). The CPI check excludes only the four outliers, so it still includes the suspect dates (about 0.4% of priced rows).
- **Q1 coverage and basket.** The 2021 data begin in September 2021, so Q1 covers September 2021 to December 2025. Q1 uses 11 commodities. Three of them are first priced in 2022, so 2021 pairs use only 8. `check_fixed_commodities` logs this on every run. Markets with fewer than 500 pairs are not ranked (34 markets are ranked).
- **Q2 sample sizes.** Q2 reports 47 markets, but 16 have fewer than 1,000 commodity-day cells (the smallest has 108). Rankings at the extremes for those markets are suggestive, not firm. Examples are Sta. Ana, Frisco, Da Best Sangandaan and Marikina Zone Market (930 cells).
- **Rankings are descriptive.** Q3 shows that the price-level ranking is fairly stable across years but the volatility ranking is not. The overall Q1 ranking should be read as a period average, not a permanent trait of a market.
- **CPI mapping.** Retail commodities are mapped to broader CPI categories by judgement (`confidence` column in the mapping file), so the price-vs-CPI comparison is approximate. CPI is monthly and Bantay Presyo is daily. The check applies to NCR-wide averages, not to individual markets.
- **Interpretation.** Results describe the prices reported by the markets in the data. Differences between markets may reflect product quality or reporting practice and are not proof of market behaviour.
- **Environment.** Results were produced on Windows 11 and Python 3.14.7. Timings in the benchmark depend on the machine.

---

## 7. Assistance disclosure

Claude was used to find bugs, fix errors, and improve the overall program.

---

## 8. Further documentation

- `docs/methodology.md` - pipeline architecture, Q1 to Q3 design and assumptions
- `docs/defects.md` - raw-data defects, cleaning decisions and row counts
- `docs/data_documentation.md` - sources, data dictionary, quality and integration checks
- `docs/reproduction.md` - reproduction steps and expected outputs
