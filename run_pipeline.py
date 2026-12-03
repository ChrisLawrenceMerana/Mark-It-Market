"""Run everything end to end: load, clean, refine, merge with CPI, diagnostics, Q1-Q3.

Usage (from the project root):
    python run_pipeline.py
    python run_pipeline.py --data-dir data/raw --out-dir data --log-file logs/run.log
    python run_pipeline.py --skip-merge        # skip the CPI merge (no CPI file needed)
    python run_pipeline.py --skip-analysis     # stop after the data stages (1-3)

Stages:
    1. load + clean   (src.loading, src.cleaning)
    2. refine         (src.refine)
    3. merge with CPI (src.merge)
    4. diagnostics    (src.diagnostics, src.plots_coverage)
    5. analysis       (src.q1_volatility, q2_prices, q3_robustness and their plots)

Outputs (all under <out-dir>):
    clean_markets.csv      phase 1: cleaned market-level prices
    cleaning_report.csv    phase 1: before/after row counts for every step
    clean_markets_v2.csv   phase 2: refined prices (flags, midpoint, series id)
    refine_report.csv      phase 2: rows affected by every step
    market_coverage.csv    phase 2: priced days per market
    merged_monthly.csv     phase 3: monthly prices joined to CPI
    merge_checks.csv       phase 3: row-count, unmatched and cardinality checks
    cpi_validity.csv       phase 3: price vs CPI month-on-month correlations
    diag_*.csv, p4_*.png   phase 4: missingness, market quality, audit summary, figures
    q1_*.csv, suspect_dates_review.csv, q2_market_summary.csv, q3_*.csv,
    q3_*.png               phase 5: analysis tables (and Q3 figures)
    <figures-dir>/q1_volatility.png, q2_markets.png   phase 5: Q1 and Q2 figures
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.cleaning import clean_markets
from src.diagnostics import run_diagnostics
from src.loading import DataLoadError, SchemaError, load_markets, setup_logging
from src.merge import MergeCheckError, run_merge
from src.plots_coverage import run_coverage_plots
from src.plots_q1 import plot_q1
from src.plots_q2 import plot_q2
from src.plots_q3 import run_plots as run_q3_plots
from src.q1_volatility import run_q1
from src.q2_prices import run_q2
from src.q3_robustness import run_q3
from src.refine import run_refine

logger = logging.getLogger("run_pipeline")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options.

    Args:
        argv: Argument list; defaults to ``sys.argv[1:]``.

    Returns:
        Parsed options (``data_dir``, ``out_dir``, ``log_file``, ``cpi_file``,
        ``mapping_file``, ``figures_dir``, ``skip_merge``, ``skip_analysis``).
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data-dir", default="data/raw",
                        help="folder with the raw CSVs (default: data/raw)")
    parser.add_argument("--out-dir", default="data",
                        help="folder for outputs (default: data)")
    parser.add_argument("--log-file", default="logs/run.log",
                        help="log file path (default: logs/run.log)")
    parser.add_argument("--cpi-file", default="data/raw/psa_cpi_ncr.xlsx",
                        help="PSA CPI export (default: data/raw/psa_cpi_ncr.xlsx)")
    parser.add_argument("--mapping-file", default="data/mapping/commodity_to_cpi.csv",
                        help="commodity-to-CPI mapping "
                             "(default: data/mapping/commodity_to_cpi.csv)")
    parser.add_argument("--figures-dir", default="figures",
                        help="folder for the Q1 and Q2 figures (default: figures)")
    parser.add_argument("--skip-merge", action="store_true",
                        help="skip the CPI merge (phase 3)")
    parser.add_argument("--skip-analysis", action="store_true",
                        help="stop after the data stages: skips diagnostics and Q1-Q3")
    return parser.parse_args(argv)


def run_analysis(refined_path: Path, out_dir: Path, figures_dir: Path,
                 mapping_path: str) -> None:
    """Run the diagnostics and the Q1-Q3 analyses with their figures.

    Args:
        refined_path: ``clean_markets_v2.csv`` from phase 2.
        out_dir: Folder for tables (and the Q3 / coverage figures).
        figures_dir: Folder for the Q1 and Q2 figures.
        mapping_path: Commodity-to-CPI mapping (Q3 uses it for analysis groups).

    Raises:
        DataLoadError, SchemaError: If an input is missing or invalid.
    """
    # ---- Phase 4: diagnostics ----
    run_diagnostics(refined_path, out_dir)
    run_coverage_plots(out_dir, out_dir)
    print(f"Saved: diagnostics tables and figures in {out_dir}")

    # ---- Phase 5: Q1-Q3 ----
    figures_dir.mkdir(parents=True, exist_ok=True)
    run_q1(refined_path, out_dir)
    fig = plot_q1(pd.read_csv(out_dir / "q1_volatility.csv"))
    fig.savefig(figures_dir / "q1_volatility.png", dpi=200)
    plt.close(fig)

    q2_path = out_dir / "q2_market_summary.csv"
    run_q2(refined_path, q2_path)
    fig = plot_q2(pd.read_csv(q2_path))
    fig.savefig(figures_dir / "q2_markets.png", dpi=200)
    plt.close(fig)

    comparisons, _, _ = run_q3(refined_path, mapping_path, out_dir)
    run_q3_plots(out_dir, out_dir)
    print("\n" + comparisons.round(3).to_string(index=False))
    print(f"\nSaved: Q1-Q3 tables in {out_dir}, Q1/Q2 figures in {figures_dir}")


def main(argv: list[str] | None = None) -> int:
    """Run all pipeline stages and save their outputs.

    Args:
        argv: Optional argument list (used by tests).

    Returns:
        0 on success, 1 if any stage failed (the error is logged and printed).
    """
    args = parse_args(argv)
    setup_logging(log_file=args.log_file)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---- Phase 1: load and clean ----
    try:
        raw = load_markets(args.data_dir)
    except DataLoadError as exc:
        logger.error("Loading failed: %s", exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    clean, report = clean_markets(raw)

    clean_path = out_dir / "clean_markets.csv"
    report_path = out_dir / "cleaning_report.csv"
    clean.to_csv(clean_path, index=False)
    report.to_csv(report_path, index=False)
    logger.info("Saved %s (%d rows) and %s", clean_path, len(clean), report_path)
    print(report.to_string(index=False))
    print(f"\nSaved: {clean_path}\nSaved: {report_path}")

    # ---- Phase 2: refine ----
    refined_path = out_dir / "clean_markets_v2.csv"
    try:
        _, refine_report, _ = run_refine(
            input_path=clean_path,
            output_path=refined_path,
            report_path=out_dir / "refine_report.csv",
            coverage_path=out_dir / "market_coverage.csv",
        )
    except (DataLoadError, SchemaError) as exc:
        logger.error("Refinement failed: %s", exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print("\n" + refine_report.to_string(index=False))
    print(f"\nSaved: {refined_path}")

    # ---- Phase 3: merge with CPI ----
    if args.skip_merge:
        logger.info("Skipping CPI merge (--skip-merge)")
    else:
        try:
            _, merge_checks, _ = run_merge(
                refined_path=refined_path,
                cpi_path=args.cpi_file,
                mapping_path=args.mapping_file,
                out_dir=out_dir,
            )
        except (DataLoadError, SchemaError, MergeCheckError) as exc:
            logger.error("CPI merge failed: %s", exc)
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print("\n" + merge_checks.to_string(index=False))
        print(f"\nSaved: {out_dir / 'merged_monthly.csv'}")

    # ---- Phases 4-5: diagnostics and analysis ----
    if args.skip_analysis:
        logger.info("Skipping diagnostics and Q1-Q3 (--skip-analysis)")
    else:
        try:
            run_analysis(refined_path, out_dir, Path(args.figures_dir), args.mapping_file)
        except (DataLoadError, SchemaError) as exc:
            logger.error("Analysis failed: %s", exc)
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    print(f"Log:   {args.log_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
