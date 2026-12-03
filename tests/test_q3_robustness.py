"""Tests for src/q3_robustness.py and src/plots_q3.py (synthetic data)."""
import numpy as np
import pandas as pd
import pytest

from src import q3_robustness as Q3
from src.plots_q3 import run_plots


def make_refined(days=45):
    """12 markets, fixed price order, in 2021-2025. M00 is cheapest."""
    rng = np.random.default_rng(0)
    rows = []
    for year in range(2021, 2026):
        for date in pd.date_range(f"{year}-03-01", periods=days):
            for series in ("Tilapia", "Tomato", "Egg (Medium)"):
                for k in range(12):
                    price = (100 + 5 * k) * (1 + rng.uniform(-0.001, 0.001) * (k + 1))
                    rows.append((date, f"M{k:02d}", series, price))
    return pd.DataFrame(rows, columns=["date", "market", "commodity_series", "price_mid"])


def write_inputs(tmp_path):
    data, mapping = tmp_path / "refined.csv", tmp_path / "map.csv"
    make_refined().to_csv(data, index=False)
    pd.DataFrame({"commodity": ["Tilapia", "Tomato", "Egg (Medium)"],
                  "analysis_group": ["Fish", "Vegetables", "Livestock & Poultry"]}
                 ).to_csv(mapping, index=False)
    return data, mapping


def test_spearman_known_values_and_n():
    a = pd.Series([1, 2, 3, 4], index=list("abcd"))
    assert Q3.spearman(a, a ** 3) == (pytest.approx(1.0), 4)
    assert Q3.spearman(a, -a) == (pytest.approx(-1.0), 4)
    rho, n = Q3.spearman(a, pd.Series([1, 2, np.nan], index=list("abz")))
    assert np.isnan(rho) and n == 2
    assert np.isnan(Q3.spearman(a, a * 0)[0])


def test_run_q3_and_plots(tmp_path):
    comparisons, heat, days = Q3.run_q3(*write_inputs(tmp_path), out_dir=tmp_path)
    years = comparisons[comparisons["dimension"] == "year"]
    assert "2021" not in set(years["slice_b"])
    q2 = years[years["question"] == "Q2"]
    assert np.allclose(q2["spearman"], 1.0) and (q2["n"] == 12).all()
    assert heat.shape == (12, 3) and (days == 4 * 45).all().all()
    run_plots(tmp_path, tmp_path)
    assert (tmp_path / "q3_heatmap.png").stat().st_size > 0
    assert (tmp_path / "q3_rank_correlation.png").stat().st_size > 0


def test_heatmap_masks_cells_under_30_days():
    data = make_refined().assign(analysis_group="Fish")
    data = data[data["commodity_series"] == "Tilapia"]
    late = data["date"] >= pd.Timestamp("2022-03-01") + pd.Timedelta(days=29)
    data = data[~((data["market"] == "M00") & (late | (data["date"].dt.year != 2022)))]
    heat, days = Q3.heatmap_table(data)
    assert days.loc["M00", "Fish"] == 29 and np.isnan(heat.loc["M00", "Fish"])
    assert heat.loc["M01":, "Fish"].notna().all()
