# Q2 benchmark

Data: data/clean_markets_v2.csv; 314,270 priced rows. Median of 7 runs.
Python 3.14.7, NumPy 2.5.5, pandas 3.1.1, Windows-11-10.0.26200-SP0.

| method | median_s | min_s | max_s | speedup_vs_loop |
|---|---|---|---|---|
| loop | 0.8215 | 0.7404 | 1.1126 | 1.0x |
| pandas | 0.2208 | 0.2017 | 0.2543 | 3.7x |
| numpy | 0.1746 | 0.1224 | 0.1859 | 4.7x |
| numpy kernel only | 0.0663 | 0.0483 | 0.1151 | 12.4x |

## Interpretation

Fastest to slowest: numpy < pandas < loop. NumPy is 4.7x as fast as the loop and 1.3x as fast as pandas (ratios below 1 mean slower). The array kernel is 38% of the NumPy time; the rest is encoding keys as integers and building the output table. The loop does its work row by row in the interpreter. pandas runs compiled code but groups the cells several times, while the kernel sorts once and reuses that order for the median, minimum and maximum. Timings depend on the machine and data size.
