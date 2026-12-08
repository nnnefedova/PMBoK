"""Transparent Region × Program financial calculations for the Sprint 2 MVP."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from math import ceil
from typing import Any

import pandas as pd

from src.data_loader import (
    load_competitors,
    load_historical,
    load_programs,
    load_regions,
)


LOW_CONFIDENCE_COMPETITOR_COUNT = 3


def _find_single_record(
    frame: pd.DataFrame, column: str, value: str, dataset_name: str
) -> pd.Series:
    """Return one record or explain why the requested input cannot be used."""
    matches = frame.loc[frame[column] == value]
    if matches.empty:
        raise ValueError(f"Unknown {dataset_name}: '{value}'")
    if len(matches) > 1:
        raise ValueError(f"Duplicate {dataset_name} found: '{value}'")
    return matches.iloc[0]


def calculate_expected_students(group_capacity: float, expected_fill_rate: float) -> int:
    """Return capacity × fill rate, rounded to the nearest whole student.

    ``ROUND_HALF_UP`` is used so that a result ending in .5 is always rounded up
    rather than using Python's banker's rounding.
    """
    value = Decimal(str(group_capacity)) * Decimal(str(expected_fill_rate))
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calculate_market_price(competitors: pd.DataFrame) -> dict[str, float | int | None]:
    """Summarise prices for the selected Region × Program competitor offers."""
    if competitors.empty:
        return {
            "mean_market_price": None,
            "median_market_price": None,
            "min_market_price": None,
            "max_market_price": None,
            "competitor_count": 0,
        }

    prices = competitors["price"]
    return {
        "mean_market_price": float(prices.mean()),
        "median_market_price": float(prices.median()),
        "min_market_price": float(prices.min()),
        "max_market_price": float(prices.max()),
        "competitor_count": int(prices.count()),
    }


def calculate_recommended_price(
    required_price: float | None,
    median_market_price: float | None,
    price_limit: float,
) -> float | None:
    """Recommend a transparent market-aware price without exceeding the limit.

    The price is the greater of the required price and market median, capped by
    the regional price limit. A missing market median returns ``None`` instead
    of inventing a market-based price.
    """
    if median_market_price is None:
        return None
    candidate = median_market_price if required_price is None else max(required_price, median_market_price)
    return float(min(candidate, price_limit))


def calculate_break_even_students(
    fixed_costs: float, recommended_price: float | None, variable_cost: float
) -> int | str:
    """Return break-even enrolment rounded up, or an explicit impossibility flag."""
    if recommended_price is None or recommended_price <= variable_cost:
        return "BREAK EVEN NOT POSSIBLE"
    return ceil(fixed_costs / (recommended_price - variable_cost))


def _result_data_status(*records: pd.Series, competitors: pd.DataFrame) -> str:
    statuses = {str(record["data_status"]) for record in records}
    statuses.update(competitors["data_status"].astype(str).unique())
    return "DEMO" if statuses == {"DEMO"} else ", ".join(sorted(statuses))


def calculate_financial_model(region_name: str, program_name: str) -> dict[str, Any]:
    """Calculate launch economics for one selected region and programme.

    The loader functions validate source datasets before the calculation starts.
    Historical data is loaded as an integrity gate for the complete Sprint 2
    data layer; it is not used to estimate or score the result.
    """
    regions = load_regions()
    programs = load_programs()
    competitors = load_competitors()
    load_historical()

    # Legacy Sprint 2 DEMO CSVs use English labels while older tests use Russian.
    legacy_region_aliases = {"Омск": "Omsk", "Казань": "Kazan", "Новосибирск": "Novosibirsk"}
    stored_region_name = legacy_region_aliases.get(region_name, region_name)
    region = _find_single_record(regions, "region_name", stored_region_name, "region")
    program = _find_single_record(programs, "program_name", program_name, "program")
    selected_competitors = competitors.loc[
        (competitors["region_name"] == stored_region_name)
        & (competitors["program_name"] == program_name)
    ]

    expected_students = calculate_expected_students(
        program["group_capacity"], program["expected_fill_rate"]
    )
    variable_costs = float(program["variable_cost_per_student"] * expected_students)
    total_cost = float(program["fixed_costs"] + variable_costs)
    cost_per_student = (
        float(total_cost / expected_students) if expected_students > 0 else None
    )

    market_price = calculate_market_price(selected_competitors)
    target_margin = float(program["target_margin"])
    # The data loader already enforces this; retain the guard for direct calls.
    if not 0 <= target_margin < 1:
        raise ValueError("target_margin must satisfy 0 <= target_margin < 1")
    required_price = (
        float(cost_per_student / (1 - target_margin))
        if cost_per_student is not None
        else None
    )
    price_limit = float(region["price_limit"])
    recommended_price = calculate_recommended_price(
        required_price, market_price["median_market_price"], price_limit
    )

    warnings: list[str] = []
    if market_price["competitor_count"] == 0:
        warnings.append("NO MARKET DATA")
    elif market_price["competitor_count"] < LOW_CONFIDENCE_COMPETITOR_COUNT:
        warnings.append("LOW MARKET DATA CONFIDENCE")

    revenue = (
        float(recommended_price * expected_students)
        if recommended_price is not None
        else 0.0
    )
    profit = float(revenue - total_cost)
    margin = float(profit / revenue) if revenue != 0 else None
    break_even_students = calculate_break_even_students(
        float(program["fixed_costs"]), recommended_price, float(program["variable_cost_per_student"])
    )

    if profit < 0:
        status = "LOSS"
    elif required_price is not None and required_price > price_limit:
        status = "TARGET MARGIN NOT ACHIEVABLE"
    elif margin is None or margin < target_margin:
        status = "TARGET MARGIN NOT REACHED"
    else:
        status = "PASS"

    return {
        "region": region_name,
        "program": program_name,
        "expected_students": expected_students,
        **market_price,
        "cost_per_student": cost_per_student,
        "required_price": required_price,
        "recommended_price": recommended_price,
        "revenue": revenue,
        "total_cost": total_cost,
        "profit": profit,
        "margin": margin,
        "target_margin": target_margin,
        "break_even_students": break_even_students,
        "status": status,
        "data_status": _result_data_status(
            region, program, competitors=selected_competitors
        ),
        "warnings": warnings,
    }
