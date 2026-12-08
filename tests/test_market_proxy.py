import math
import pandas as pd
import pytest
from src.market_proxy import load_proxy_data, estimate_price, estimate_demand, proxy_matrix, PROXY_DATA

@pytest.fixture(scope='module')
def data():return load_proxy_data()

def test_50_pairs_all_exploratory_with_sources(data):
    m=proxy_matrix(data)
    assert len(m)==50 and not m.duplicated(['market_id','program_id']).any()
    assert m.estimated_price_per_45m.notna().all()
    assert m.price_sources.str.startswith('https://').all()
    assert m.price_low.le(m.estimated_price_per_45m).all() and m.price_high.ge(m.estimated_price_per_45m).all()
    assert m.population_source.str.startswith('https://').all() and m.skill_source.str.startswith('https://').all()
    assert not m.paid_demand_verified.any()
    assert set(m.demand_quality)=={'EXPLORATORY_NOT_VALIDATED'}
    assert m.local_qualified_count.eq(0).all()
    assert m.loc[m.market_id.isin(['astana','almaty']),'currency'].eq('KZT').all()
    assert m.loc[~m.market_id.isin(['astana','almaty']),'currency'].eq('RUB').all()

def test_local_reference_priority_and_national_fallback(data):
    p=estimate_price(data,'nizhny_novgorod','python')
    assert p['estimated_price_per_45m']==625 and p['price_basis']=='CITY_PROVIDER_REFERENCE'
    assert p['local_qualified_count']==0
    a=estimate_price(data,'omsk','python'); b=estimate_price(data,'krasnoyarsk','python')
    assert a['price_basis']==b['price_basis']=='NATIONAL_ONLINE_REFERENCE'
    assert a['estimated_price_per_45m']==b['estimated_price_per_45m']==1442.72
    assert a['price_sample_n']==2

def test_no_incompatible_segments_and_conditional_hours(data):
    assert estimate_price(data,'omsk','ds')['price_ids']=='PUB26-DS-01'
    assert estimate_price(data,'omsk','ai')['price_ids']=='PUB26-AI-01'
    l=estimate_price(data,'astana','linux')
    assert l['price_basis']=='CONDITIONAL_HOUR_UNIT' and l['price_quality']=='CONDITIONAL'
    assert l['price_low']==9487.5 and l['price_high']==12650 and l['estimated_price_per_45m']==11068.75
    assert l['local_qualified_count']==0

def test_demographic_assumption_and_course_signals(data):
    m=estimate_demand(data,'moscow','python'); o=estimate_demand(data,'omsk','python')
    assert m['potential_index']==100 and o['potential_index']==round(1101400/13274300*100,2)
    assert m['city_skill_value']==64 and o['city_skill_value'] is None
    assert estimate_demand(data,'moscow','linux')['skill_value']==20000
    assert estimate_demand(data,'omsk','ml')['skill_value']==1.8
    k=estimate_demand(data,'kazan','ml'); assert k['city_skill_value']==66 and k['city_skill_scope']=='REGION_PROXY'
    a=estimate_demand(data,'astana','python'); assert a['conditional_city_role_share']==round(28.1*20.1/100,3)
    assert estimate_demand(data,'almaty','ai')['city_skill_value']==12

def test_export_reproducibility(data):
    saved=pd.read_csv(PROXY_DATA/'mvp_market_matrix_50.csv',encoding='utf-8-sig')
    actual=proxy_matrix(data)
    assert list(saved.columns)==list(actual.columns)
    for key in ['estimated_price_per_45m','potential_index','price_basis','demand_basis']:
        assert saved[key].tolist()==actual[key].tolist()


def test_supplemental_prices_are_references(data):
    m=estimate_price(data,'moscow','python'); e=estimate_price(data,'ekaterinburg','python')
    assert m['estimated_price_per_45m']==1049.75 and e['estimated_price_per_45m']==1029.95
    assert m['price_basis']==e['price_basis']=='CITY_PROVIDER_REFERENCE'
    assert m['price_observations'][0]['rate_basis']=='CONTACT_HOURS_ONLY'
    assert m['local_qualified_count']==e['local_qualified_count']==0
