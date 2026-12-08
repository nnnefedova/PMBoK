"""Рабочие допущения пилота. Их чувствительность проверяет tests/test_decisions_v9.py."""
from dataclasses import dataclass

from src.recommendation import MIN_COMPARABLE_OFFERS


@dataclass(frozen=True)
class DecisionPolicy:
    min_peer_cities: int = 3  # большинство пяти городов
    high_quality_providers: int = MIN_COMPARABLE_OFFERS  # правило независимости V8


DEFAULT_POLICY = DecisionPolicy()
