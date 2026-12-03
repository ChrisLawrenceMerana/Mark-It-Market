from __future__ import annotations

import argparse
import logging
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from src.loading import DataLoadError, SchemaError

logger = logging.getLogger(__name__)

CELL = ["date", "commodity_series"]
REQUIRED_COLUMNS = CELL + ["market", "price_mid"]
MIN_MARKETS = 10
RESULT_COLUMNS = [
    "market", "n_cells", "mean_ratio",
    "cheapest_share", "priciest_share", "expected_share",
    "cheapest_vs_expected", "priciest_vs_expected",
]