# Peer reproduction record

- *Reproduced by:* Sheryl Jane E. Galleto (reviewed cpi.py; not the author of loading.py, cleaning.py, refine.py, cpi.py, merge.py, run_pipeline.py, Q1, Q2 or diagnostics; author of Q3 and the 2021 converters)
- *Date:* 2026-12-04
- *Machine / OS:* Windows 11 Home Single Language
- *Python:* 3.14.7
- *Commit tested:* df7014a77efd1c1959e6a1095717f4a448f5e205
- *Data source:* Drive snapshot; hashes matched: yes
- *run_pipeline.py:* passed, ~0.5 min (31 s)
- *pytest -q:* 197 passed, 0 failed, 27.87 s
- *Key numbers matched:* yes, checked against the authors' executed analysis.ipynb. Same results for loaded rows (383,838), cleaned rows (380,431), refined rows (380,403), midpoints (314,274), merged monthly rows (17,143, 9 CPI codes, 52 months), Q1 (224,490 pairs in total, 222,273 in the 34 ranked markets) and the Q1/Q2 market rankings. The Q3 Spearman ranges and medians and the CPI validity table also match.
- *Problems and fixes:* none. No errors or test failures. Only expected data-quality warnings were logged. The written report has two figures that differ from the code output: the Q1 pair count (222,273 is the ranked-markets count; the full count is 224,490) and the suspect-date rows (1,254 in the report; 1,253 in the code output). The report also says 193 tests, while the current suite has 197. These look like report-text issues, not pipeline differences.
- *Outcome:* reproduced