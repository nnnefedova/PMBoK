from src.public_market_2026 import load_public_offers,coverage_50,load_regional_course_evidence,local_course_evaluation

def test_50_combinations_and_no_invented_regional_medians():
    m=coverage_50(load_public_offers())
    assert len(m)==50
    assert m[['market_id','program_id']].drop_duplicates().shape[0]==50
    assert m.local_median_per_45min.isna().all()
    assert m.preliminary_reference_price_per_45min.isna().all()
    assert (m['paid_course_demand_verified']==False).all()

def test_all_five_programs_have_primary_evidence():
    e=load_regional_course_evidence()
    assert set(e.program_id)=={'python','ds','ml','ai','linux'}
    assert len(e)>=50
    assert all(x.startswith('https://') for x in e.source_url)

def test_single_city_provider_rate_and_national_exclusion():
    spb=local_course_evaluation('spb','ml')
    assert spb['local_qualified_count']==0
    assert spb['local_observed_price_per_45m'] is None
    assert (spb['offers']['reference_price_per_45m'].round(2)==round(50000/108,2)).any()
    a=local_course_evaluation('astana','ml')
    assert a['local_qualified_count']==0
    assert (a['offers']['locality_evidence']=='NATIONAL_KZ').any()

def test_no_incorrect_conversion_from_unknown_hour_unit():
    ek=local_course_evaluation('ekaterinburg','ml')
    assert ek['local_qualified_count']==0
    assert ek['offers'].iloc[0].qualification=='HOUR_UNIT_UNCONFIRMED'
