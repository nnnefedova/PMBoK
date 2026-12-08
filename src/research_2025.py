"""Read-only preliminary market research collected for the 2025 archive.

These rows deliberately do not enter :mod:`src.recommendation`: a research
record can be useful to show a user while still lacking the evidence needed
for a decision-grade comparison.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.price_normalization import offer_price_per_academic_hour


ROOT = Path(__file__).resolve().parents[1]
COURSE_PRICES = ROOT / "data" / "research_2025" / "course_prices_2025.csv"
REQUIRED_COLUMNS = {
    "market_id", "program_id", "audience", "format", "provider", "course_title",
    "listed_price_2025", "price_basis", "academic_hours", "academic_hour_minutes",
    "currency", "source_url", "source_period", "evidence_quality", "app_eligible",
    "exclusion_reason",
}


def load_preliminary_offers(
    market_id: str, program_id: str, audience: str, delivery: str,
) -> pd.DataFrame:
    """Return matching 2025 research rows with a safe optional 45-minute rate.

    A blank rate means the published information cannot be normalised without
    making an assumption (for example, about the duration of an academic hour).
    """
    if not COURSE_PRICES.exists():
        raise ValueError(f"Missing 2025 research file: {COURSE_PRICES}")
    frame = pd.read_csv(COURSE_PRICES, encoding="utf-8-sig")
    missing = REQUIRED_COLUMNS.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing columns in course_prices_2025.csv: {', '.join(sorted(missing))}")
    selected = frame.loc[
        (frame["market_id"] == market_id)
        & (frame["program_id"] == program_id)
        & (frame["audience"] == audience)
        & (frame["format"] == delivery)
    ].copy()
    if selected.empty:
        return selected

    def normalised_price(row: pd.Series) -> float | None:
        # Avoid displaying non-verified candidate rates as confirmed 45-min prices.
        if str(row.get("app_eligible", "")).upper() != "YES":
            return None
        try:
            return round(offer_price_per_academic_hour({
                "listed_price": row["listed_price_2025"],
                "price_basis": row["price_basis"],
                "academic_hours": row["academic_hours"],
                "academic_hour_minutes": row["academic_hour_minutes"],
                "billing_periods": 1,
            }), 2)
        except (TypeError, ValueError):
            return None

    selected["price_per_45m"] = selected.apply(normalised_price, axis=1)
    return selected
