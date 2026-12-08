from src.regional_stats import load_regional_stats
from src.recommendation import assess


def test_2025_regions_have_referenced_official_metrics():
    data = load_regional_stats()
    assert len(data) == 22
    assert set(data["market_id"].unique()) == {"RU-MOW", "RU-SPB", "RU-KZN", "RU-KRS", "RU-NSK", "RU-OMS", "KZ-ALA", "KG-BSK"}
    assert all(data["source_url"].str.startswith("https://"))
    assert all(data["status"] == "VERIFIED_HISTORICAL")


def test_2025_moscow_salary_and_almaty_income_are_not_mixed():
    data = load_regional_stats()
    moscow_salary = data.loc[(data.market_id == "RU-MOW") & (data.metric_code == "mean_monthly_wage_2025")].iloc[0]
    almaty_income = data.loc[(data.market_id == "KZ-ALA") & (data.metric_code == "per_capita_income_2025")].iloc[0]
    assert float(moscow_salary["value"]) == 181776.8
    assert float(almaty_income["value"]) == 380637
    assert moscow_salary["unit"] == "RUB/месяц"
    assert almaty_income["unit"] == "KZT/человек/месяц"


def test_verified_population_does_not_override_missing_course_evidence():
    result = assess("RU-MOW", "P001", "Школьники", "Онлайн", "RUB", demo=False)
    assert result["decision"] == "INSUFFICIENT_DATA"
