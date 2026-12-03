# Reproduction Guide

## 1. Setup
`powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
`

## 2. Run Pipeline (Phases 1-3)
`powershell
python run_pipeline.py
`
Expected outputs in data/ (requires the raw files listed in the README):
- clean_markets.csv: 380,431 rows (47 markets)
- clean_markets_v2.csv: 380,403 rows (314,274 priced, 66,129 missing price_mid)
- merged_monthly.csv: 17,143 rows (0 unmapped, 0 missing CPI months, 9 CPI codes across 52 months)

## 3. Run Phase 4 Diagnostics & Coverage Plots
`powershell
python -m src.diagnostics
python -m src.plots_coverage
`
Expected outputs in data/:
- diag_missingness_by_year.csv, diag_missingness_by_commodity.csv, diag_market_quality.csv, diag_pipeline_summary.csv
- p4_market_coverage.png, p4_yearly_completeness.png

## 4. Run Q1-Q3 & Tests
`powershell
python -m src.q1_volatility; python -m src.plots_q1
python -m src.q2_prices; python -m src.plots_q2
python -m src.q3_robustness; python -m src.plots_q3
pytest -q
`
