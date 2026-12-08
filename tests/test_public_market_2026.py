from pathlib import Path
import pandas as pd
import pytest
from src.public_market_2026 import load_public_offers, public_price_evaluation, coverage_25


def data():return load_public_offers()


def test_coverage_25():
    m=coverage_25(data())
    assert len(m)==25
    assert m[['market_id','program_id']].drop_duplicates().shape[0]==25
    assert m['launch_recommendation'].eq('NOT_AVAILABLE').all()


def test_russian_python_2026_rates():
    x=public_price_evaluation(data(),'moscow','python')
    assert x['comparable_count']==2
    assert abs(x['min_price']-41195/40)<.05
    assert abs(x['max_price']-83500/45)<.05
    assert x['median_price'] is None


def test_astana_known_lesson_duration():
    x=public_price_evaluation(data(),'astana','python')
    assert x['currency']=='KZT'
    assert x['comparable_count']==1
    assert x['min_price']==468.75


def test_no_invented_45_min_rates():
    d=data()
    # Courses with unknown length of an 'hour' MUST keep price/45m absent.
    k=d[(d['market_scope']=='astana') & (d['provider']=='HGK Kazakhstan')]
    assert k['price_per_45m'].isna().all()
    # A distinct AI course explicitly publishes 5 academic hours and may be priced.
    assert public_price_evaluation(d,'astana','ai')['comparable_count']==1
    assert public_price_evaluation(d,'astana','ai')['min_price']==17000.0
    assert public_price_evaluation(d,'astana','linux')['comparable_count']==0


def test_no_currency_mixing():
    assert public_price_evaluation(data(),'moscow','ml')['currency']=='RUB'
    assert public_price_evaluation(data(),'astana','ml')['currency']=='KZT'


def test_no_paid_course_demand_claims():
    for r in coverage_25(data()).itertuples(index=False):
        assert r.paid_course_demand_verified == False
        assert r.launch_recommendation == 'NOT_AVAILABLE'


def test_undocumented_rate_rejected(tmp_path):
    d=data(); r=d.iloc[0].copy()
    r['offer_id']='madeup1';r['minutes_per_published_hour']='';r['price_per_45m']=100.0
    d=pd.concat([d,pd.DataFrame([r])],ignore_index=True)
    f=tmp_path/'offers.csv';d.to_csv(f,index=False)
    with pytest.raises(ValueError,match='Нет подтверждённой продолжительности часа'):
        load_public_offers(f)
