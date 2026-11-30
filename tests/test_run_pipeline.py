"""Tests for run_pipeline.py.

Tests use tiny synthetic CSVs in ``tmp_path``. Cleaning is stubbed out so these
tests only check the wiring of the runner, not the cleaning rules.
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import run_pipeline
from src import loading

HEADER = "date,market,commodity,unit,price_low,price_high,source_file"


def write_year_files(folder: Path) -> None:
    """Write one tiny valid CSV for every year in ``MARKET_FILES``."""
    for filename in loading.MARKET_FILES.values():
        (folder / filename).write_text(
            HEADER + "\n2022-01-03,Agora,Rice,PHP/kg,40,45,x.pdf\n",
            encoding="utf-8",
        )


def run_args(tmp_path: Path, data_dir: Path) -> list[str]:
    """Command-line arguments that keep every output inside ``tmp_path``."""
    return ["--data-dir", str(data_dir),
            "--out-dir", str(tmp_path / "out"),
            "--log-file", str(tmp_path / "logs" / "run.log")]


# --- parse_args ------------------------------------------------------------

def test_parse_args_defaults():
    args = run_pipeline.parse_args([])
    assert args.data_dir == "data/raw"
    assert args.out_dir == "data"
    assert args.log_file == "logs/run.log"


def test_parse_args_overrides():
    args = run_pipeline.parse_args(
        ["--data-dir", "in", "--out-dir", "out", "--log-file", "x.log"])
    assert (args.data_dir, args.out_dir, args.log_file) == ("in", "out", "x.log")


# --- main: loading ---------------------------------------------------------

def test_main_returns_1_and_reports_error_when_loading_fails(tmp_path, capsys):
    code = run_pipeline.main(run_args(tmp_path, tmp_path / "no_such_dir"))
    assert code == 1
    assert "ERROR" in capsys.readouterr().err


def test_main_creates_output_folder(tmp_path):
    write_year_files(tmp_path)
    run_pipeline.main(run_args(tmp_path, tmp_path))
    assert (tmp_path / "out").is_dir()
