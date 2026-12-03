# Mark-It-Market

Reproducible data engineering, quality diagnostics, and econometric analysis pipeline for DA **Bantay Presyo** NCR retail market prices (2021-2025) benchmarked against PSA NCR CPI series.

## Quickstart
`powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_pipeline.py
python -m src.diagnostics
python -m src.plots_coverage
pytest -q
`

## Documentation
- docs/defects.md — Catalogue of 2021-2025 raw data defects and row-level audit counts
- docs/methodology.md — Pipeline architecture, Q1-Q3 design, and explicit assumptions
- docs/reproduction.md — Step-by-step setup, execution, and verification commands
