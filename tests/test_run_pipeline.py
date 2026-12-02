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


def run_args(tmp_path: Path, data_dir: Path, skip_merge: bool = True) -> list[str]:
    """Command-line arguments that keep every output inside ``tmp_path``.

    The CPI merge is skipped unless ``skip_merge`` is False.
    """
    args = ["--data-dir", str(data_dir),
            "--out-dir", str(tmp_path / "out"),
            "--log-file", str(tmp_path / "logs" / "run.log")]
    if skip_merge:
        args.append("--skip-merge")
    return args


def fake_clean(raw):
    """Stand-in for clean_markets: returns the data and a one-row report."""
    report = pd.DataFrame({"step": ["load"], "rows_after": [len(raw)]})
    return raw, report


# --- parse_args ------------------------------------------------------------

def test_parse_args_defaults():
    args = run_pipeline.parse_args([])
    assert args.data_dir == "data/raw"
    assert args.out_dir == "data"
    assert args.log_file == "logs/run.log"
    assert args.cpi_file == "data/raw/psa_cpi_ncr.xlsx"
    assert args.mapping_file == "data/mapping/commodity_to_cpi.csv"
    assert args.skip_merge is False


def test_parse_args_overrides():
    args = run_pipeline.parse_args(
        ["--data-dir", "in", "--out-dir", "out", "--log-file", "x.log",
         "--cpi-file", "c.xlsx", "--mapping-file", "m.csv", "--skip-merge"])
    assert (args.data_dir, args.out_dir, args.log_file) == ("in", "out", "x.log")
    assert (args.cpi_file, args.mapping_file) == ("c.xlsx", "m.csv")
    assert args.skip_merge is True


# --- main: loading ---------------------------------------------------------

def test_main_returns_1_and_reports_error_when_loading_fails(tmp_path, capsys):
    code = run_pipeline.main(run_args(tmp_path, tmp_path / "no_such_dir"))
    assert code == 1
    assert "ERROR" in capsys.readouterr().err


def test_main_creates_output_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    write_year_files(tmp_path)
    run_pipeline.main(run_args(tmp_path, tmp_path))
    assert (tmp_path / "out").is_dir()


# --- main: saving ----------------------------------------------------------

def test_main_saves_clean_data_and_report(tmp_path, monkeypatch):
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    write_year_files(tmp_path)
    code = run_pipeline.main(run_args(tmp_path, tmp_path))
    assert code == 0
    clean = pd.read_csv(tmp_path / "out" / "clean_markets.csv")
    report = pd.read_csv(tmp_path / "out" / "cleaning_report.csv")
    assert len(clean) == len(loading.MARKET_FILES)
    assert report.loc[0, "step"] == "load"


def test_main_does_not_clean_or_save_when_loading_fails(tmp_path, monkeypatch):
    def boom(raw):
        raise AssertionError("clean_markets must not run after a load failure")
    monkeypatch.setattr(run_pipeline, "clean_markets", boom)
    code = run_pipeline.main(run_args(tmp_path, tmp_path / "no_such_dir"))
    assert code == 1
    assert not (tmp_path / "out" / "clean_markets.csv").exists()


# --- main: refine stage ----------------------------------------------------

def test_main_writes_refine_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    write_year_files(tmp_path)
    code = run_pipeline.main(run_args(tmp_path, tmp_path))
    assert code == 0
    out = tmp_path / "out"
    for name in ("clean_markets_v2.csv", "refine_report.csv", "market_coverage.csv"):
        assert (out / name).exists(), name
    assert not (out / "merged_monthly.csv").exists()


def test_main_returns_1_when_refine_fails(tmp_path, monkeypatch, capsys):
    def boom(**kwargs):
        raise loading.DataLoadError("refine boom")
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_refine", boom)
    write_year_files(tmp_path)
    code = run_pipeline.main(run_args(tmp_path, tmp_path))
    assert code == 1
    assert "refine boom" in capsys.readouterr().err


# --- main: console summary -------------------------------------------------

def test_main_prints_report_and_output_paths(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    write_year_files(tmp_path)
    run_pipeline.main(run_args(tmp_path, tmp_path))
    out = capsys.readouterr().out
    assert "rows_after" in out
    assert "Saved:" in out
    assert "clean_markets.csv" in out
    assert "cleaning_report.csv" in out
    assert "clean_markets_v2.csv" in out


# --- command line entry point ----------------------------------------------

def test_script_exits_with_status_1_on_load_failure(tmp_path):
    project_root = Path(run_pipeline.__file__).parent
    result = subprocess.run(
        [sys.executable, "run_pipeline.py",
         *run_args(tmp_path, tmp_path / "no_such_dir")],
        cwd=project_root, capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert "ERROR" in result.stderr
