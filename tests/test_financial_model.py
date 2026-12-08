import sys
from pathlib import Path

import pandas as pd
import pytest

# Make the repository package importable when pytest is run as ``pytest -v``.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import data_loader
from src import financial_model
from src.financial_model import calculate_break_even_students, calculate_financial_model


def test_omsk_python_pass() -> None:
    result = calculate_financial_model("Омск", "Python")

    assert result["status"] == "PASS"
    assert result["expected_students"] == 15
    assert result["margin"] == pytest.approx(0.30)


@pytest.mark.parametrize(
    ("region", "program"),
    [("Казань", "AI / ML"), ("Новосибирск", "Unity")],
)
def test_target_margin_not_achievable(region: str, program: str) -> None:
    result = calculate_financial_model(region, program)

    assert result["required_price"] > result["recommended_price"]
    assert result["status"] == "TARGET MARGIN NOT ACHIEVABLE"


def test_market_price_statistics() -> None:
    result = calculate_financial_model("Омск", "Python")

    assert result["mean_market_price"] == pytest.approx(27000)
    assert result["median_market_price"] == pytest.approx(27000)
    assert result["min_market_price"] == pytest.approx(25000)
    assert result["max_market_price"] == pytest.approx(29000)
    assert result["competitor_count"] == 3


def test_zero_students_does_not_raise_zero_division(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_model_data(monkeypatch, group_capacity=0, fill_rate=0, variable_cost=12000)

    result = calculate_financial_model("Test Region", "Test Program")

    assert result["expected_students"] == 0
    assert result["cost_per_student"] is None
    assert result["margin"] is None
    assert result["status"] == "LOSS"


@pytest.mark.parametrize(
    ("frame", "loader", "message"),
    [
        (
            pd.DataFrame([{"program_id": "P100", "program_name": "Test Program", "duration": "1 week", "group_capacity": 10, "expected_fill_rate": 0.5, "variable_cost_per_student": -1, "fixed_costs": 100, "target_margin": 0.3, "data_status": "DEMO"}]),
            data_loader.load_programs,
            "Negative value in programs.csv, column 'variable_cost_per_student', row 2",
        ),
        (
            pd.DataFrame([{"program_id": "P100", "program_name": "Test Program", "duration": "1 week", "group_capacity": 10, "expected_fill_rate": 1.1, "variable_cost_per_student": 100, "fixed_costs": 100, "target_margin": 0.3, "data_status": "DEMO"}]),
            data_loader.load_programs,
            "Invalid ratio in programs.csv, column 'expected_fill_rate', row 2",
        ),
        (
            pd.DataFrame([{"program_id": "P100", "program_name": "Test Program", "duration": "1 week", "group_capacity": 10, "expected_fill_rate": 0.5, "variable_cost_per_student": 100, "fixed_costs": 100, "target_margin": 1.0, "data_status": "DEMO"}]),
            data_loader.load_programs,
            "Invalid ratio in programs.csv, column 'target_margin', row 2",
        ),
        (
            pd.DataFrame([{"region_name": "Test Region", "program_name": "Test Program", "competitor_name": "Demo Competitor 1", "price": -1, "duration": "1 week", "format": "Online", "source": "DEMO", "updated_at": "2026-11-10", "data_status": "DEMO"}]),
            data_loader.load_competitors,
            "Negative value in competitors.csv, column 'price', row 2",
        ),
    ],
)
def test_invalid_data_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    frame: pd.DataFrame,
    loader: object,
    message: str,
) -> None:
    monkeypatch.setattr(data_loader.pd, "read_csv", lambda _: frame.copy())

    with pytest.raises(ValueError, match=message):
        loader()


def test_break_even_is_positive_integer_for_normal_case() -> None:
    result = calculate_financial_model("Омск", "Python")

    assert isinstance(result["break_even_students"], int)
    assert result["break_even_students"] > 0


def test_break_even_not_possible_when_price_is_not_above_variable_cost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_model_data(monkeypatch, group_capacity=1, fill_rate=1, variable_cost=200)

    result = calculate_financial_model("Test Region", "Test Program")

    assert result["recommended_price"] <= 200
    assert result["break_even_students"] == "BREAK EVEN NOT POSSIBLE"


def test_break_even_helper_handles_equal_price_and_variable_cost() -> None:
    assert calculate_break_even_students(100, 200, 200) == "BREAK EVEN NOT POSSIBLE"


def _program_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "program_id": "P100",
        "program_name": "Test Program",
        "duration": "1 week",
        "group_capacity": 10,
        "expected_fill_rate": 0.5,
        "variable_cost_per_student": 100,
        "fixed_costs": 100,
        "target_margin": 0.3,
        "data_status": "DEMO",
    }
    row.update(overrides)
    return row


def _competitor_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "region_name": "Test Region",
        "program_name": "Test Program",
        "competitor_name": "Demo Competitor 1",
        "price": 100,
        "duration": "1 week",
        "format": "Online",
        "source": "DEMO",
        "updated_at": "2026-11-10",
        "data_status": "DEMO",
    }
    row.update(overrides)
    return row


def _patch_model_data(
    monkeypatch: pytest.MonkeyPatch,
    *,
    group_capacity: int,
    fill_rate: float,
    variable_cost: int,
) -> None:
    regions = pd.DataFrame(
        [
            {
                "region_id": "R100",
                "region_name": "Test Region",
                "average_salary": 1,
                "population": 1,
                "price_limit": 100,
                "source": "DEMO",
                "updated_at": "2026-11-10",
                "data_status": "DEMO",
            }
        ]
    )
    programs = pd.DataFrame(
        [
            _program_row(
                group_capacity=group_capacity,
                expected_fill_rate=fill_rate,
                variable_cost_per_student=variable_cost,
            )
        ]
    )
    competitors = pd.DataFrame([_competitor_row()])

    monkeypatch.setattr(financial_model, "load_regions", lambda: regions)
    monkeypatch.setattr(financial_model, "load_programs", lambda: programs)
    monkeypatch.setattr(financial_model, "load_competitors", lambda: competitors)
    monkeypatch.setattr(financial_model, "load_historical", lambda: pd.DataFrame())
