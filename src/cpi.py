"""Loader for the PSA OpenSTAT CPI (2018=100) NCR export, by commodity.

The export is an .xlsx with a title line, a two-row header (year row with merged
cells, then month row), one wide row per CPI series, and a footer. This module
reshapes it to a tidy long table and validates it. It does not join or aggregate.
"""
import logging
import re

logger = logging.getLogger(__name__)

CODE_RE = re.compile(r"^(?P<code>\d+(?:\.\d+)*)\s*-\s*(?P<label>.+?)\s*$")
MONTHS = {"Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"}
# Aggregates that sit outside the COICOP code hierarchy (e.g. NON-FOOD).
SPECIAL_AGGREGATES = {"02.900"}
