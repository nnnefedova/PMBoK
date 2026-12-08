"""Normalise verified competitors to a reference *45-minute* academic hour.

Currency conversion is intentionally not automated; only same-currency offers
are comparable. Corporate group prices never mix with per-person prices.
"""
from __future__ import annotations
from statistics import median
from typing import Optional
import pandas as pd

ACADEMIC_REFERENCE_MINUTES = 45


def offer_price_per_academic_hour(offer: dict | pd.Series) -> float:
    price = float(offer["listed_price"])
    minutes = float(offer["academic_hour_minutes"])
    basis = str(offer["price_basis"])
    if price <= 0 or minutes <= 0:
        raise ValueError("Invalid offer price or academic-hour duration")
    if basis.startswith("HOUR_"):
        result = price * ACADEMIC_REFERENCE_MINUTES / minutes
    else:
        hours = float(offer["academic_hours"])
        if hours <= 0:
            raise ValueError("Missing total academic hours")
        periods = float(offer["billing_periods"]) if basis.startswith("MONTH_") else 1
        if periods <= 0:
            raise ValueError("Invalid billing_periods")
        total_course_minutes = hours * minutes
        result = price * periods / (total_course_minutes / ACADEMIC_REFERENCE_MINUTES)
    return result


def market_prices(offers: pd.DataFrame, currency: str) -> dict:
    valid = offers.loc[offers["currency"].astype(str) == currency].copy() if not offers.empty else offers.copy()
    skipped = 0 if offers.empty else len(offers) - len(valid)
    prices = []
    providers = set()
    rejected = []
    for index, row in valid.iterrows():
        try:
            prices.append(offer_price_per_academic_hour(row))
            provider = row.get("provider")
            if pd.notna(provider) and str(provider).strip():
                providers.add(" ".join(str(provider).casefold().split()))
        except (ValueError, KeyError, TypeError) as error:
            rejected.append(f"offer {index}: {error}")
    return {"prices": prices, "median_per_hour": float(median(prices)) if prices else None,
            "min_per_hour": min(prices) if prices else None,
            "max_per_hour": max(prices) if prices else None,
            "comparable_count": len(prices), "provider_count": len(providers),
            "currency_mismatch_count": skipped, "rejected": rejected}
