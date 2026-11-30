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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options.

    Args:
        argv: Argument list; defaults to ``sys.argv[1:]``.

    Returns:
        Parsed options (``data_dir``, ``out_dir``, ``log_file``).
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data-dir", default="data/raw",
                        help="folder with the raw CSVs (default: data/raw)")
    parser.add_argument("--out-dir", default="data",
                        help="folder for outputs (default: data)")
    parser.add_argument("--log-file", default="logs/run.log",
                        help="log file path (default: logs/run.log)")
    return parser.parse_args(argv)
