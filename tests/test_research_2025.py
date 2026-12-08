from src.research_2025 import load_preliminary_offers


def test_preliminary_research_is_scoped_to_the_selected_segment():
    offers = load_preliminary_offers("RU-MOW", "P01", "Студенты и взрослые", "Онлайн")

    assert len(offers) == 3
    assert set(offers["audience"]) == {"Студенты и взрослые"}
    assert set(offers["app_eligible"]) == {"NO", "YES"}
    assert offers.loc[offers["app_eligible"] == "YES", "price_per_45m"].iloc[0] == 944.44
    assert offers.loc[offers["app_eligible"] == "NO", "price_per_45m"].isna().all()


def test_preliminary_research_does_not_mix_audiences_or_formats():
    school = load_preliminary_offers("RU-MOW", "P01", "Школьники", "Онлайн")
    offline = load_preliminary_offers("RU-MOW", "P01", "Школьники", "Очно")

    assert len(school) == 1
    assert offline.empty
