"""Merge refined market prices with the PSA CPI (NCR) and sanity-check the join.

Pipeline: refined daily prices -> monthly mean per (month, market, commodity)
-> join commodity to a CPI code via a committed mapping -> join CPI on (month, cpi_code).
Every join is many-to-one and checked: row count unchanged, unmapped commodities,
(month, code) pairs missing from the CPI, and key uniqueness.
"""
import logging

logger = logging.getLogger(__name__)

MAPPING_COLUMNS = ["commodity", "cpi_code", "analysis_group"]


class MergeCheckError(Exception):
    """A join check failed (row count, unmatched keys or cardinality)."""
