"""Read-only verified HISTORICAL context from official 2025 publications.

This file is NOT part of the price, demand or recommendation evidence. It must not
be passed into `src.market_data.load_evidence` or converted to factor scores without
an explicit scoring methodology and review of geography and observation period.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional
import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "verified_2025" / "region_metrics_2025.csv"
REQUIRED = {
    "market_id", "city", "geography_level", "metric_code", "metric_name_ru",
    "value", "unit", "reference_period", "data_year", "collection_scope",
    "source_organization", "source_url", "status", "verified_at", "limitation",
}


def load_regional_stats(market_id: Optional[str] = None, *, path: Optional[Path] = None) -> pd.DataFrame:
    """Load audited statistical context; never compute market attractiveness here."""
    source = path if path is not None else DATA_PATH
    table = pd.read_csv(source, encoding="utf-8-sig", dtype={"market_id": "string", "metric_code": "string"})
    missing = REQUIRED.difference(table.columns)
    if missing:
        raise ValueError(f"Missing columns in regional 2025 data: {', '.join(sorted(missing))}")
    if table[list(REQUIRED)].isnull().any().any():
        raise ValueError("Regional 2025 data contain missing required values")
    if not (table["data_year"] == 2025).all():
        raise ValueError("Only reference_year=2025 belongs in the 2025 dataset")
    if not (table["status"] == "VERIFIED_HISTORICAL").all():
        raise ValueError("Historical verification status mismatch")
    if not table["source_url"].str.startswith("https://").all():
        raise ValueError("Some historical observations lack direct HTTPS sources")
    if not (pd.to_numeric(table["value"], errors="coerce") >= 0).all():
        raise ValueError("Historical observations must have non-negative numeric values")
    if table.duplicated(["market_id", "metric_code", "reference_period", "geography_level"]).any():
        raise ValueError("Duplicate market/metric/period/geography combination")
    if market_id is not None:
        table = table.loc[table["market_id"] == market_id]
    return table.reset_index(drop=True)
