import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datetime import date
import pandas as pd
import pytest
from src.market_data import load_evidence, scoped, PRICE_COLUMNS, FACTOR_COLUMNS, COST_COLUMNS
from src.recommendation import assess
from src.market_scoring import score_market


def test_empty_verified_data_never_produces_recommendation():
    r=assess('RU-OMS','P01','Школьники','Очно','RUB',demo=False)
    assert r['decision']=='INSUFFICIENT_DATA'
    assert r['market']['median_per_hour'] is None
    assert r['financial'] is None


def test_demonstration_data_is_never_represented_as_verified():
    r=assess('RU-OMS','P01','Школьники','Очно','RUB',demo=True)
    assert r['decision']=='DEMO_ONLY'
    assert r['hypothetical_decision']=='RECOMMENDED_FOR_PILOT'
    assert r['financial']['basis']=='PERSON'
    assert r['market']['comparable_count']==3
    assert r['score']['score']==pytest.approx(79.5)


def test_corporate_case_is_group_priced_and_demo_only():
    r=assess('KZ-ALA','P01','Компании','Онлайн','KZT',demo=True)
    assert r['decision']=='DEMO_ONLY'
    assert r['financial']['basis']=='GROUP'
    assert r['financial']['recommended_per_hour']==pytest.approx(60000)
    assert r['financial']['revenue']==pytest.approx(1440000)


def test_demo_price_cap_creates_negative_hypothesis():
    r=assess('RU-MOW','P02','Студенты и взрослые','Онлайн','RUB',demo=True)
    assert r['decision']=='DEMO_ONLY'
    assert r['hypothetical_decision']=='NOT_RECOMMENDED'


def test_absent_demo_combination_does_not_invent_data():
    r=assess('RU-OMS','P02','Школьники','Очно','RUB',demo=True)
    assert r['hypothetical_decision']=='INSUFFICIENT_DATA'
    assert r['financial'] is None


def test_missing_factors_does_not_create_spurious_score():
    df=pd.DataFrame([dict(factor='demand',score_0_100=90)])
    r=score_market(df,'Школьники')
    assert r['score'] is None
    assert len(r['missing_factors'])==3


def test_real_offer_without_url_is_rejected(monkeypatch, tmp_path):
    import src.market_data as md
    path=tmp_path/'price_offers.csv'
    row={col:'' for col in PRICE_COLUMNS}
    row.update(offer_id='1',market_id='RU-OMS',program_id='P01',audience='Школьники',format='Очно',provider='Test',listed_price=1000,price_basis='HOUR_PER_PERSON',academic_hours=32,academic_hour_minutes=45,billing_periods=1,currency='RUB',observed_at='2026-11-28',status='VERIFIED')
    pd.DataFrame([row]).to_csv(path,index=False)
    monkeypatch.setattr(md,'EVIDENCE',tmp_path)
    fr,rejected=load_evidence('offers',today=date(2026,12,1))
    assert fr.empty
    assert 'missing public source_url' in rejected[0]


def test_verified_evidence_is_rejected_if_expired(monkeypatch,tmp_path):
    import src.market_data as md
    row={col:'' for col in PRICE_COLUMNS}
    row.update(offer_id='1',market_id='RU-OMS',program_id='P01',audience='Школьники',format='Очно',provider='Test',listed_price=1000,price_basis='HOUR_PER_PERSON',academic_hours=32,academic_hour_minutes=45,billing_periods=1,currency='RUB',source_url='https://example.org/program',observed_at='2020-01-01',status='VERIFIED')
    pd.DataFrame([row]).to_csv(tmp_path/'price_offers.csv',index=False)
    monkeypatch.setattr(md,'EVIDENCE',tmp_path)
    fr,rejected=load_evidence('offers',today=date(2026,12,1))
    assert fr.empty
    assert 'stale' in rejected[0]


def test_verified_path_can_accept_sourced_data(monkeypatch, tmp_path):
    """Synthetic VERIFIED fixture exercises the engine; it is not real market evidence."""
    import src.market_data as md
    from datetime import date
    for name in ('offers','costs','factors'):
        frame, rejections=md.load_evidence(name,demo=True)
        assert not rejections
        frame=frame.loc[(frame['market_id']=='RU-OMS') & (frame['program_id']=='P01')].copy()
        frame['status']='VERIFIED'
        frame['observed_at']='2026-11-28'
        if name in ('offers','factors'):
            frame['source_url']='https://example.org/fixture-not-real'
        if name=='costs':
            frame['source_ref']='INTERNAL-SIMULATED-FIXTURE'
        frame.to_csv(tmp_path / md.FILES[name][0],index=False)
    monkeypatch.setattr(md,'EVIDENCE',tmp_path)
    result=assess('RU-OMS','P01','Школьники','Очно','RUB',demo=False,today=date(2026,12,1))
    assert result['decision']=='RECOMMENDED_FOR_PILOT'
    assert result['financial']['recommended_per_hour']==pytest.approx(1000)
