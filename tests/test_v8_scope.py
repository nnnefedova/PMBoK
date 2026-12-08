import pandas as pd
from src.market_proxy import ACTIVE_MARKETS, active_proxy_matrix, v8_evidence, PROXY_DATA, estimate_price, load_proxy_data

def test_active_scope_and_exports():
    m=active_proxy_matrix()
    assert len(m)==25 and set(m.market_id)==set(ACTIVE_MARKETS)
    assert m.currency.eq('RUB').all() and m.estimated_price_per_45m.notna().all()
    assert not m.paid_demand_verified.any()
    assert m.local_qualified_count.eq(0).all()
    saved=pd.read_csv(PROXY_DATA/'mvp_market_matrix_25.csv',encoding='utf-8-sig')
    assert saved[['market_id','program_id','estimated_price_per_45m']].equals(m[['market_id','program_id','estimated_price_per_45m']])

def test_vacancy_missing_and_zero_are_distinct():
    m=active_proxy_matrix()
    assert m.loc[m.vacancy_status.ne('RECENT_INDEXED_SNAPSHOT'),'vacancy_query_count'].isna().all()
    assert m.loc[m.vacancy_status.eq('RECENT_INDEXED_SNAPSHOT'),'vacancy_query_count'].notna().all()
    assert m.loc[m.market_id.eq('kazan')&m.program_id.eq('ds'),'vacancy_query_count'].iloc[0]==0
    assert m.loc[m.program_id.eq('ai'),'vacancy_query_count'].isna().all()

def test_new_references_not_strict_regional_prices():
    d=load_proxy_data(); offers,_=v8_evidence()
    for market,program,rate in [('kazan','python',617.28),('spb','ai',625),('moscow','ai',1250),('ekaterinburg','linux',1072.50)]:
        x=estimate_price(d,market,program)
        assert x['price_basis']=='CITY_PROVIDER_REFERENCE' and x['estimated_price_per_45m']==rate
        assert x['local_qualified_count']==0
    assert set(offers.loc[offers.status.eq('SELECTED_PROXY'),'offer_id'])<=set(d['selection'].offer_id)
    assert not set(offers.loc[offers.status.ne('SELECTED_PROXY'),'offer_id'])&set(d['selection'].offer_id)
