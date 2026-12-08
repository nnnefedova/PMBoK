"""End-to-end historical evidence smoke checks, no synthetic forecasts."""

from pathlib import Path
import csv
import pytest
from src.market_data import load_evidence
from src.recommendation import assess
from src.workbook_loader import load_markets, load_programs


def test_2025_single_python_offer_is_admitted_but_not_sufficient():
    offers, rejected = load_evidence("offers", analysis_year=2025)
    assert len(offers) == 1, rejected
    value = offers.iloc[0]
    assert value["market_id"] == "RU-MOW"
    assert value["program_id"] == "P01"
    assert float(value["listed_price"]) == pytest.approx(51000)
    result = assess("RU-MOW", "P01", "Студенты и взрослые", "Онлайн", "RUB", analysis_year=2025)
    assert result["market"]["provider_count"] == 1
    assert result["decision"] == "INSUFFICIENT_DATA"
    assert any("Организаций" in note for note in result["missing"])


def test_catalog_includes_extension_and_krasnoyarsk():
    assert "RU-KRS" in set(load_markets()["market_id"])
    assert {"P01", "P25", "P26", "P27", "P28"}.issubset(set(load_programs()["program_id"]))


def test_2025_forecast_matrix_has_no_fabricated_recommendations():
    path = Path(__file__).resolve().parents[1] / "data/research_2025/preliminary_forecast_inputs_2025.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 240
    assert all(row["forecast_status"] == "INSUFFICIENT_DATA" for row in rows)
    assert all(not row["recommended_price_per_45m"] and not row["expected_students_forecast"] for row in rows)
