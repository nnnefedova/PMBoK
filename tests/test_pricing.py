import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from src.pricing import calculate_finance


def profile(**kwargs):
    base=dict(audience='Школьники',academic_hours=32,academic_hour_minutes=45,expected_students=12,group_capacity=15,fixed_costs=150000,variable_cost_per_student=2000,target_margin=.3,price_ceiling_per_hour=None)
    base.update(kwargs)
    return base


def test_b2c_price_per_person_per_hour():
    r=calculate_finance(profile(),1000)
    assert r['basis']=='PERSON'
    assert r['recommended_per_hour']==1000
    assert r['full_course_price']==32000
    assert r['revenue']==384000
    assert r['total_cost']==174000
    assert r['profit']==210000
    assert r['break_even_students']==5


def test_b2b_price_per_group_per_hour():
    r=calculate_finance(profile(audience='Компании',academic_hours=24,expected_students=20,fixed_costs=450000,variable_cost_per_student=10000,target_margin=.4),60000)
    assert r['basis']=='GROUP'
    assert r['full_course_price']==1440000
    assert r['revenue']==1440000
    assert r['total_cost']==650000
    assert r['break_even_students'] is None


def test_no_comparable_market_price_no_recommendation():
    r=calculate_finance(profile(), None)
    assert r['required_per_hour'] is not None
    assert r['recommended_per_hour'] is None
    assert r['revenue'] is None


def test_price_cap_lower_than_required_is_flagged():
    r=calculate_finance(profile(fixed_costs=320000,price_ceiling_per_hour=700),900)
    assert r['target_achievable'] is False
    assert r['recommended_per_hour']==700
    assert r['meets_target_margin'] is False


def test_bad_margin_rejected():
    with pytest.raises(ValueError):
        calculate_finance(profile(target_margin=1.0),900)
