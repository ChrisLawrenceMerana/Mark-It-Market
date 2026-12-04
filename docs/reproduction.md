# Reproduction Guide

## 1. Setup
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. Run Everything (Phases 1-5)
```powershell
python run_pipeline.py
```
`run_pipeline.py` runs phases 1-3 (data), phase 4 (diagnostics and coverage plots) and phase 5 (Q1-Q3 and their figures). Options: `--skip-merge` (no CPI file needed), `--skip-analysis` (stop after phase 3), `--figures-dir` (Q1/Q2 figures, default `figures/`).

Expected data outputs in data/ (requires the raw files listed in the README):
- clean_markets.csv: 380,431 rows (47 markets)
- clean_markets_v2.csv: 380,403 rows (314,270 priced, 66,129 missing price_mid)
- merged_monthly.csv: 17,143 rows (0 unmapped, 0 missing CPI months, 9 CPI codes across 52 months)

## 3. Phase 4 Diagnostics & Coverage Plots (included in step 2)
To re-run on their own: `python -m src.diagnostics` then `python -m src.plots_coverage`.

Expected outputs in data/:
- diag_missingness_by_year.csv, diag_missingness_by_commodity.csv, diag_market_quality.csv, diag_pipeline_summary.csv
- p4_market_coverage.png, p4_yearly_completeness.png

## 4. Q1-Q3 (included in step 2) & Tests
To re-run a single analysis on its own:
```powershell
python -m src.q1_volatility; python -m src.plots_q1
python -m src.q2_prices; python -m src.plots_q2
python -m src.q3_robustness; python -m src.plots_q3
```
Run the tests with:
```powershell
pytest -q
```
