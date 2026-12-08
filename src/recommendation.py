"""Decision gate: no real recommendation without sufficient traceable evidence."""
from __future__ import annotations
from datetime import date
from typing import Optional

from src.market_data import load_evidence, scoped
from src.market_scoring import score_market
from src.price_normalization import market_prices
from src.pricing import calculate_finance

MIN_COMPARABLE_OFFERS = 3


def assess(market_id: str, program_id: str, audience: str, delivery: str, currency: str,
           *, demo: bool = False, today: Optional[date] = None, analysis_year: Optional[int] = None) -> dict:
    frames = {}
    rejections = []
    for kind in ("offers", "costs", "factors"):
        frames[kind], problems = load_evidence(kind, demo=demo, today=today, analysis_year=analysis_year)
        rejections.extend(problems)
    scoped_frames = {kind: scoped(frame, market_id, program_id, audience, delivery) for kind, frame in frames.items()}
    offers = scoped_frames["offers"]
    costs = scoped_frames["costs"]
    factors = scoped_frames["factors"]
    market = market_prices(offers, currency)
    factor_result = score_market(factors, audience)
    missing = []
    if market["provider_count"] < MIN_COMPARABLE_OFFERS:
        missing.append(f"Организаций с сопоставимыми ценами: {market['provider_count']} из {MIN_COMPARABLE_OFFERS}")
    if market["currency_mismatch_count"]: missing.append("Есть предложения в другой валюте без подтверждённого курса конвертации")
    if len(costs) != 1:
        missing.append("Нужен один проверенный расчёт затрат для выбранного сегмента" if len(costs) == 0 else "Найдено несколько профилей затрат — нужно разрешить конфликт")
    if factor_result["missing_factors"]:
        missing.append("Не хватает факторов: " + ", ".join(factor_result["missing_factors"]))
    financial = None
    if len(costs) == 1:
        profile = costs.iloc[0].to_dict()
        if str(profile["currency"]) != currency:
            missing.append("Валюта себестоимости не совпадает с валютой рынка")
        else:
            market_reference = market["median_per_hour"] if market["provider_count"] >= MIN_COMPARABLE_OFFERS else None
            financial = calculate_finance(profile, market_reference)
    score = factor_result["score"]
    if missing or financial is None or score is None:
        decision = "INSUFFICIENT_DATA"
    elif not financial["target_achievable"] or financial["margin"] is None or financial["margin"] < 0 or score < 40:
        decision = "NOT_RECOMMENDED"
    elif score >= 65 and financial["meets_target_margin"]:
        decision = "RECOMMENDED_FOR_PILOT"
    else:
        decision = "REVIEW"
    hypothetical = decision
    if demo:
        decision = "DEMO_ONLY"
    positives = []
    negatives = []
    if score is not None:
        (positives if score >= 65 else negatives).append(f"Экспертный рыночный индекс: {score:.1f}/100 (не вероятность продаж)")
    if financial is not None:
        if financial["recommended_per_hour"] is not None:
            note = f"Расчётная маржа при выбранной цене: {financial['margin']:.1%}" if financial["margin"] is not None else "Маржа не рассчитана"
            (positives if financial["meets_target_margin"] else negatives).append(note)
        if not financial["target_achievable"]:
            negatives.append("Ценовой потолок ниже цены для целевой маржи")
    reasons = positives + negatives + missing
    if demo: reasons.insert(0,"DEMO: показатели вымышленные; решение только для демонстрации алгоритма")
    elif decision == "INSUFFICIENT_DATA": reasons.insert(0, "Проверенных данных недостаточно для обоснованного решения")
    return {"decision": decision, "hypothetical_decision": hypothetical if demo else None,
            "score": factor_result, "financial": financial, "market": market, "missing": missing,
            "reasons": reasons, "offers": offers, "factors": factors, "costs": costs,
            "rejected": rejections, "demo": demo, "analysis_year": analysis_year}
