from src.workbook_loader import load_markets, load_programs, load_scenarios, selected_scenario


def test_supplied_workbook_has_expected_mvp_dimensions() -> None:
    assert len(load_markets()) == 11
    assert len(load_programs()) == 28
    assert len(load_scenarios()) == 552


def test_selected_scenario_connects_assumptions_and_finance() -> None:
    assumption, finance = selected_scenario("RU-MOW", "P01")

    assert assumption["city"] == "Москва"
    assert finance["направление"] == "Python"
    assert finance["статус"] == "DEMO — гипотетический запуск"
