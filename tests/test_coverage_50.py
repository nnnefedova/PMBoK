from src.public_market_2026 import load_public_offers,coverage_50

def test_coverage_50_no_fabricated_demand():
    a=coverage_50(load_public_offers())
    assert len(a)==50
    assert a.market_id.nunique()==10
    assert a.program_id.nunique()==5
    assert not a.duplicated(['market_id','program_id']).any()
    assert not a.paid_course_demand_verified.any()
    assert set(a.launch_recommendation)=={'NOT_AVAILABLE'}
    assert a.loc[a.comparable_45min_offers<3,'preliminary_reference_price_per_45min'].isna().all()

def test_kazakh_prices_not_converted_to_rubles():
    a=coverage_50(load_public_offers())
    assert set(a.loc[a.market_id.isin(['almaty','astana']),'currency'])=={'KZT'}
    assert set(a.loc[~a.market_id.isin(['almaty','astana']),'currency'])=={'RUB'}
