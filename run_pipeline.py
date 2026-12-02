"""Run the loading and cleaning pipeline end to end.

Usage (from the project root):
    python run_pipeline.py
    python run_pipeline.py --data-dir data/raw --out-dir data --log-file logs/run.log

Outputs:
    <out-dir>/clean_markets.csv     cleaned market-level prices
    <out-dir>/cleaning_report.csv   before/after row counts for every step
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.cleaning import clean_markets
from src.loading import DataLoadError, SchemaError, load_markets, setup_logging
from src.merge import MergeCheckError, run_merge
from src.refine import run_refine

logger = logging.getLogger("run_pipeline")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options.

    Args:
        argv: Argument list; defaults to ``sys.argv[1:]``.

    Returns:
        Parsed options (``data_dir``, ``out_dir``, ``log_file``, ``cpi_file``,
        ``mapping_file``, ``skip_merge``).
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
    parser.add_argument("--skip-merge", action="store_true",
                        help="stop after phase 2 (skips the CPI merge)")
    return parser.parse_args(argv)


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

    print(f"Log:   {args.log_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
