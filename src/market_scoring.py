"""Explainable, provisional weighted opportunity score, NOT a success probability."""
from __future__ import annotations
import pandas as pd

FACTORS = ("demand", "purchasing_power", "industry_relevance", "education_spending")
WEIGHTS = {
    "Школьники": {"demand": .45, "purchasing_power": .30, "industry_relevance": .05, "education_spending": .20},
    "Студенты и взрослые": {"demand": .40, "purchasing_power": .25, "industry_relevance": .15, "education_spending": .20},
    "Компании": {"demand": .35, "purchasing_power": .05, "industry_relevance": .35, "education_spending": .25},
}


def score_market(factors: pd.DataFrame, audience: str) -> dict:
    if audience not in WEIGHTS:
        raise ValueError(f"Unknown audience {audience}")
    missing = [f for f in FACTORS if f not in set(factors["factor"]) ] if not factors.empty else list(FACTORS)
    if missing:
        return {"score": None, "missing_factors": missing, "weights": WEIGHTS[audience], "details": []}
    if factors.duplicated("factor").any():
        raise ValueError("Duplicate market factor; expected one observation per factor")
    weights = WEIGHTS[audience]
    score = 0.0
    details = []
    for factor in FACTORS:
        row = factors.loc[factors["factor"] == factor].iloc[0]
        value = float(row["score_0_100"])
        if not 0 <= value <= 100: raise ValueError("Factor score outside 0..100")
        contribution = weights[factor] * value
        details.append({"factor": factor, "score": value, "weight": weights[factor], "weighted": contribution, "indicator": str(row["observed_value"]), "unit": str(row["unit"]), "method": str(row["scoring_method"]), "source_url": str(row["source_url"]) if pd.notna(row["source_url"]) else ""})
        score += contribution
    return {"score": round(score, 2), "missing_factors": [], "weights": weights, "details": details}
