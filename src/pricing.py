"""Independent financial assessment of one market/course/audience/format.

B2C price is per person per 45-min academic hour; B2B is per group per hour.
"""
from __future__ import annotations
from math import ceil
from typing import Optional


def calculate_finance(profile: dict, market_median_per_hour: Optional[float]) -> dict:
    n = float(profile["expected_students"])
    hours = float(profile["academic_hours"]) * float(profile["academic_hour_minutes"]) / 45
    fixed = float(profile["fixed_costs"])
    variable = float(profile["variable_cost_per_student"])
    target = float(profile["target_margin"])
    if n <= 0 or hours <= 0 or fixed < 0 or variable < 0 or not 0 <= target < 1:
        raise ValueError("Invalid financial assumptions")
    b2b = str(profile["audience"]) == "Компании"
    total_cost = fixed + variable * n
    denominator = hours if b2b else hours * n
    required_per_hour = total_cost / (denominator * (1-target))
    ceiling_raw = profile.get("price_ceiling_per_hour")
    ceiling = None
    if ceiling_raw is not None:
        try:
            if str(ceiling_raw).strip() and str(ceiling_raw).lower() != "nan":
                ceiling = float(ceiling_raw)
                if ceiling <= 0: raise ValueError("Price ceiling must be positive")
        except (TypeError, ValueError):
            raise ValueError("Invalid price ceiling")
    # No verified competitor -> no market-facing price recommendation.
    raw_recommended = max(required_per_hour, market_median_per_hour) if market_median_per_hour is not None else None
    recommended = min(raw_recommended, ceiling) if raw_recommended is not None and ceiling is not None else raw_recommended
    revenue = recommended * denominator if recommended is not None else None
    profit = revenue - total_cost if revenue is not None else None
    margin = profit / revenue if revenue and revenue > 0 else None
    if recommended is None:
        break_even = None
    elif b2b:
        break_even = 1 if revenue is not None and revenue >= total_cost else None
    else:
        contribution = recommended * hours - variable
        break_even = ceil(fixed / contribution) if contribution > 0 else None
    target_achievable = ceiling is None or required_per_hour <= ceiling
    return {
        "basis": "GROUP" if b2b else "PERSON", "academic_hours_45min": hours,
        "expected_students": n, "fixed_costs": fixed,
        "variable_cost_total": variable * n, "total_cost": total_cost,
        "required_per_hour": required_per_hour,
        "market_median_per_hour": market_median_per_hour,
        "price_ceiling_per_hour": ceiling, "recommended_per_hour": recommended,
        "full_course_price": recommended * hours if recommended is not None else None,
        "revenue": revenue, "profit": profit, "margin": margin,
        "break_even_students": break_even if not b2b else None,
        "group_contract_break_even": break_even if b2b else None,
        "target_margin": target, "target_achievable": target_achievable,
        "meets_target_margin": margin is not None and margin + 1e-10 >= target,
    }
