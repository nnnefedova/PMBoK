from pathlib import Path
import pandas as pd
from src.public_market_2026 import load_regional_course_evidence, coverage_50, load_public_offers, local_course_evaluation

def test_new_research_and_geography():
    e=load_regional_course_evidence()
    new=e[e.evidence_id.str.startswith('WEB26-')]
    assert len(new)==41 and len(e)==127
    assert new[['market_id','program_id']].drop_duplicates().shape[0]==32
    assert new.price_per_45m.isna().all()
    assert new.loc[new.evidence_id.eq('WEB26-013'),'listed_price'].item()==60000
    assert new.loc[new.evidence_id.eq('WEB26-033'),'market_id'].item()=='astana'
    assert new.loc[new.evidence_id.eq('WEB26-029'),'reference_price_per_45m'].item()==625
    c=coverage_50(load_public_offers())
    assert c.new_research_candidates.sum()==41 and c.local_qualified_count.sum()==0
    assert c.forecast_status.eq('INSUFFICIENT_DATA').all()

def test_national_excluded_even_with_eligible_flag():
    e=load_regional_course_evidence(); r=e.loc[e.evidence_id.eq('WEB26-006')].copy()
    r['city_median_eligible']='YES'; r['qualification']='DIRECT'; r['price_per_45m']=500
    assert local_course_evaluation('spb','python',r)['local_qualified_count']==0
    r['locality_evidence']='CITY_SPECIFIC'
    assert local_course_evaluation('spb','python',r)['local_qualified_count']==1

def test_forecast_missing_not_zero():
    p=Path(__file__).resolve().parents[1]/'outputs/regional_forecast/forecast_50.csv'
    f=pd.read_csv(p); assert len(f)==50 and f.base_paid_students.isna().all()
    assert f.forecast_status.eq('INSUFFICIENT_DATA').all()
