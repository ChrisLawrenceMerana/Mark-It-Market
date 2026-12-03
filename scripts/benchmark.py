"""Benchmark Q2: loop vs pandas vs NumPy.

All three start from the same prepared frame (file reading and filtering are not
timed) and return the same table, which is checked before timing. The NumPy
timing includes turning the frame into integer codes; the kernel-only row shows
the array maths without that step.

Usage (from the project root):
    python scripts/benchmark.py
    python scripts/benchmark.py --synthetic     # no real data needed
"""
from __future__ import annotations

import argparse
import platform
import sys
import timeit
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.q2_prices import encode, prepare, q2_kernel, q2_loop, q2_numpy, q2_pandas  # noqa: E402


def synthetic(n_dates=800, n_series=22, n_markets=30, seed=0) -> pd.DataFrame:
    """Random stand-in data (not real prices), only for timing."""
    rng = np.random.default_rng(seed)
    df = pd.MultiIndex.from_product(
        [pd.date_range("2022-01-01", periods=n_dates),
         [f"item{i}" for i in range(n_series)], [f"M{i:02d}" for i in range(n_markets)]],
        names=["date", "commodity_series", "market"]).to_frame(index=False)
    df = df[rng.random(len(df)) < 0.7]
    df["price_mid"] = rng.integers(80, 140, len(df)) * 0.5
    return df.reset_index(drop=True)


def interpret(t: pd.DataFrame) -> str:
    """Short reading of the results, built from the measured medians."""
    s = t.set_index("method")["median_s"]
    loop, pdv, npv, kern = s["loop"], s["pandas"], s["numpy"], s["numpy kernel only"]
    order = " < ".join(s.drop("numpy kernel only").sort_values().index)
    return (
        f"Fastest to slowest: {order}. NumPy is {loop / npv:.1f}x as fast as the loop and "
        f"{pdv / npv:.1f}x as fast as pandas (ratios below 1 mean slower). "
        f"The array kernel is {kern / npv:.0%} of the NumPy time; the rest is encoding "
        "keys as integers and building the output table. The loop does its work row by row "
        "in the interpreter. pandas runs compiled code but groups the cells several times, "
        "while the kernel sorts once and reuses that order for the median, minimum and "
        "maximum. Timings depend on the machine and data size.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Benchmark Q2 implementations")
    ap.add_argument("--input", default="data/clean_markets_v2.csv")
    ap.add_argument("--repeats", type=int, default=7)
    ap.add_argument("--output", default="data/q2_benchmark.md")
    ap.add_argument("--synthetic", action="store_true", help="time random stand-in data")
    a = ap.parse_args(argv)

    if a.synthetic:
        raw, source = synthetic(), "SYNTHETIC random data (not real prices)"
    elif Path(a.input).exists():
        raw, source = pd.read_csv(a.input, parse_dates=["date"], low_memory=False), a.input
    else:
        print(f"ERROR: {a.input} not found. Run run_pipeline.py first, or use --synthetic.",
              file=sys.stderr)
        return 1
    d = prepare(raw)

    reference = q2_loop(d)
    for func in (q2_pandas, q2_numpy):
        got = func(d)
        assert got["market"].tolist() == reference["market"].tolist()
        assert np.allclose(got.iloc[:, 1:].to_numpy(float), reference.iloc[:, 1:].to_numpy(float))

    cell, market, price, names = encode(d)
    runs = {
        "loop": lambda: q2_loop(d),
        "pandas": lambda: q2_pandas(d),
        "numpy": lambda: q2_numpy(d),
        "numpy kernel only": lambda: q2_kernel(cell, market, price, len(names)),
    }
    rows = []
    for name, func in runs.items():
        times = timeit.repeat(func, number=1, repeat=a.repeats)
        rows.append({"method": name, "median_s": np.median(times),
                     "min_s": min(times), "max_s": max(times)})
    t = pd.DataFrame(rows)
    t["speedup_vs_loop"] = t.loc[0, "median_s"] / t["median_s"]

    head = "| " + " | ".join(t.columns) + " |\n|" + "---|" * len(t.columns)
    body = "\n".join(
        f"| {r.method} | {r.median_s:.4f} | {r.min_s:.4f} | {r.max_s:.4f} | {r.speedup_vs_loop:.1f}x |"
        for r in t.itertuples())
    report = (f"# Q2 benchmark\n\nData: {source}; {len(d):,} priced rows. "
              f"Median of {a.repeats} runs.\nPython {platform.python_version()}, "
              f"NumPy {np.__version__}, pandas {pd.__version__}, {platform.platform()}.\n\n"
              f"{head}\n{body}\n\n## Interpretation\n\n{interpret(t)}\n")
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    Path(a.output).write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
