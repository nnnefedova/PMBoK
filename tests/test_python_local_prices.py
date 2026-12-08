from src.public_market_2026 import load_public_offers, coverage_50, local_python_evaluation

def test_local_not_federal():
    m=coverage_50(load_public_offers())
    py=m[m.program_id=='python']
    assert len(py)==10
    assert py.preliminary_reference_price_per_45min.isna().all()
    assert py.local_median_per_45min.isna().all()
    assert py[py.market_id=='moscow'].iloc[0].local_qualified_count==0
    assert py[py.market_id=='spb'].iloc[0].local_qualified_count==0
    assert py[py.market_id=='ekaterinburg'].iloc[0].local_qualified_count==0
    assert py[py.market_id=='omsk'].iloc[0].local_qualified_count==0
    assert py[py.market_id=='astana'].iloc[0].local_qualified_count==0

def test_unknown_hours_not_converted():
    assert local_python_evaluation('almaty')['local_qualified_count']==0
    assert local_python_evaluation('nizhny_novgorod')['local_qualified_count']==0
