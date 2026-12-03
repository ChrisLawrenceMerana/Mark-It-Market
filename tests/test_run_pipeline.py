"""Tests for run_pipeline.py.

Tests use tiny synthetic CSVs in ``tmp_path``. Cleaning is stubbed out so these
tests only check the wiring of the runner, not the cleaning rules. The CPI merge
is skipped by default (``run_args``) so these tests never depend on the real CPI
file or mapping; the merge stage is tested with a stand-in ``run_merge``.
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import run_pipeline
from src import loading
from src.merge import MergeCheckError

HEADER = "date,market,commodity,unit,price_low,price_high,source_file"


def write_year_files(folder: Path) -> None:
    """Write one tiny valid CSV for every year in ``MARKET_FILES``."""
    for filename in loading.MARKET_FILES.values():
        (folder / filename).write_text(
            HEADER + "\n2022-01-03,Agora,Rice,PHP/kg,40,45,x.pdf\n",
            encoding="utf-8",
        )


def run_args(tmp_path: Path, data_dir: Path, skip_merge: bool = True,
             skip_analysis: bool = True) -> list[str]:
    """Command-line arguments that keep every output inside ``tmp_path``.

    The CPI merge and the diagnostics/Q1-Q3 stages are skipped unless
    ``skip_merge`` / ``skip_analysis`` are False.
    """
    args = ["--data-dir", str(data_dir),
            "--out-dir", str(tmp_path / "out"),
            "--figures-dir", str(tmp_path / "figures"),
            "--log-file", str(tmp_path / "logs" / "run.log")]
    if skip_analysis:
        args.append("--skip-analysis")
    if skip_merge:
        args.append("--skip-merge")
    return args


def fake_clean(raw):
    """Stand-in for clean_markets: returns the data and a one-row report."""
    report = pd.DataFrame({"step": ["load"], "rows_after": [len(raw)]})
    return raw, report


def fake_merge_result():
    """Stand-in return value for run_merge: (merged, checks, validity)."""
    checks = pd.DataFrame({"check": ["rows_before_merge"], "value": [0]})
    return pd.DataFrame(), checks, pd.DataFrame()


# --- parse_args ------------------------------------------------------------

def test_parse_args_defaults():
    args = run_pipeline.parse_args([])
    assert args.data_dir == "data/raw"
    assert args.out_dir == "data"
    assert args.log_file == "logs/run.log"
    assert args.cpi_file == "data/raw/psa_cpi_ncr.xlsx"
    assert args.mapping_file == "data/mapping/commodity_to_cpi.csv"
    assert args.skip_merge is False
    assert args.skip_analysis is False
    assert args.figures_dir == "figures"


def test_parse_args_overrides():
    args = run_pipeline.parse_args(
        ["--data-dir", "in", "--out-dir", "out", "--log-file", "x.log",
         "--cpi-file", "c.xlsx", "--mapping-file", "m.csv", "--skip-merge", "--skip-analysis",
         "--figures-dir", "figs"])
    assert (args.data_dir, args.out_dir, args.log_file) == ("in", "out", "x.log")
    assert (args.cpi_file, args.mapping_file) == ("c.xlsx", "m.csv")
    assert args.skip_merge is True
    assert args.skip_analysis is True
    assert args.figures_dir == "figs"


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
    monkeypatch.setattr(run_pipeline, "run_merge",
                        lambda **kw: pytest.fail("merge must not run after a refine failure"))
    write_year_files(tmp_path)
    code = run_pipeline.main(run_args(tmp_path, tmp_path, skip_merge=False))
    assert code == 1
    assert "refine boom" in capsys.readouterr().err


# --- main: CPI merge stage -------------------------------------------------

def test_main_skip_merge_does_not_call_merge(tmp_path, monkeypatch):
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_merge",
                        lambda **kw: pytest.fail("merge must be skipped"))
    write_year_files(tmp_path)
    assert run_pipeline.main(run_args(tmp_path, tmp_path)) == 0


def test_main_passes_paths_to_merge(tmp_path, monkeypatch):
    calls = {}

    def fake_merge(**kwargs):
        calls.update(kwargs)
        return fake_merge_result()

    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_merge", fake_merge)
    write_year_files(tmp_path)
    argv = run_args(tmp_path, tmp_path, skip_merge=False) + [
        "--cpi-file", "c.xlsx", "--mapping-file", "m.csv"]
    assert run_pipeline.main(argv) == 0
    assert calls["cpi_path"] == "c.xlsx"
    assert calls["mapping_path"] == "m.csv"
    assert Path(calls["refined_path"]) == tmp_path / "out" / "clean_markets_v2.csv"
    assert Path(calls["out_dir"]) == tmp_path / "out"


def test_main_returns_1_when_merge_check_fails(tmp_path, monkeypatch, capsys):
    def boom(**kwargs):
        raise MergeCheckError("merge boom")
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_merge", boom)
    write_year_files(tmp_path)
    code = run_pipeline.main(run_args(tmp_path, tmp_path, skip_merge=False))
    assert code == 1
    assert "merge boom" in capsys.readouterr().err


def test_main_returns_1_when_cpi_file_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    write_year_files(tmp_path)
    argv = run_args(tmp_path, tmp_path, skip_merge=False) + [
        "--cpi-file", str(tmp_path / "nope.xlsx")]
    assert run_pipeline.main(argv) == 1
    assert "CPI file not found" in capsys.readouterr().err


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


# --- analysis stages ---------------------------------------------------------

def test_main_runs_analysis_after_the_data_stages(tmp_path, monkeypatch):
    calls = {}

    def fake_analysis(refined_path, out_dir, figures_dir, mapping_path):
        calls.update(refined=refined_path, out=out_dir, figs=figures_dir, mapping=mapping_path)

    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_analysis", fake_analysis)
    write_year_files(tmp_path)
    argv = run_args(tmp_path, tmp_path, skip_analysis=False) + ["--mapping-file", "m.csv"]
    assert run_pipeline.main(argv) == 0
    assert calls["refined"] == tmp_path / "out" / "clean_markets_v2.csv"
    assert calls["out"] == tmp_path / "out"
    assert calls["figs"] == tmp_path / "figures"
    assert calls["mapping"] == "m.csv"


def test_main_skip_analysis_does_not_run_analysis(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("analysis should be skipped")

    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_analysis", boom)
    write_year_files(tmp_path)
    assert run_pipeline.main(run_args(tmp_path, tmp_path)) == 0


def test_main_returns_1_when_analysis_fails(tmp_path, monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise loading.DataLoadError("analysis boom")

    monkeypatch.setattr(run_pipeline, "clean_markets", fake_clean)
    monkeypatch.setattr(run_pipeline, "run_analysis", boom)
    write_year_files(tmp_path)
    assert run_pipeline.main(run_args(tmp_path, tmp_path, skip_analysis=False)) == 1
    assert "analysis boom" in capsys.readouterr().err
