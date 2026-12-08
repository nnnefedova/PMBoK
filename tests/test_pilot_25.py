"""Regression and integrity tests for the five-market pilot."""
from __future__ import annotations

import math
import pytest
from dataclasses import replace

from src.pilot_25 import (
    load_pilot_data, market_catalog, program_catalog, benchmark, selection,
    coverage_25, research_offers, demand_observations,
)
from src.scenario_finance import ScenarioInputs, calculate_scenario


@pytest.fixture(scope='module')
def d():
    return load_pilot_data()


def test_exactly_25_combinations(d):
    out=coverage_25(d)
    assert len(out)==25
    assert len(market_catalog(d))==5
    assert len(program_catalog(d))==5
    assert out[['market_id','program_id']].drop_duplicates().shape[0]==25
    assert (out.audience=='Студенты и взрослые').all()
    assert (out['format']=='Онлайн').all()
    assert (out.historical_year==2025).all()


def test_moscow_python_two_rates_no_median(d):
    b=benchmark(d,'moscow','python')
    assert b['currency']=='RUB'
    assert b['count']==2
    assert b['min_rate']==pytest.approx(944.44,abs=0.01)
    assert b['max_rate']==pytest.approx(1237.5,abs=0.01)
    assert b['median_rate'] is None
    assert b['mean_rate'] is None


@pytest.mark.parametrize('market', ['moscow','kazan','omsk','krasnoyarsk'])
@pytest.mark.parametrize('program,expected', [('python',2),('ds',1),('ml',1),('ai',1),('linux',0)])
def test_four_russian_city_coverage(d,market,program,expected):
    b=benchmark(d,market,program)
    assert b['count']==expected
    assert b['currency']=='RUB'


@pytest.mark.parametrize('program', ['python','ds','ml','ai','linux'])
def test_astana_no_rub_leakage(d,program):
    b=benchmark(d,'astana',program)
    assert b['currency']=='KZT'
    assert b['count']==0
    assert b['median_rate'] is None


def test_2026_price_never_counted_as_2025(d):
    research=research_offers(d,'moscow','python')
    assert '2026' in set(research.tariff_year.dropna().astype(str).str.replace('.0','',regex=False))
    b=benchmark(d,'moscow','python')
    assert all(v in {'o01','o02'} for v in b['rows'].offer_id.tolist())


def test_all_demand_missing_does_not_create_fake_score(d):
    out=coverage_25(d)
    assert (out.demand_observations==0).all()
    assert (out.confirmed_recommendation=='Нет').all()
    assert demand_observations(d,'moscow','python').empty


def base_inputs():
    return ScenarioInputs(academic_hours=40,students=12,capacity=15,instructor_rate_per_hour=3000,
                          instructor_hours=40,other_fixed_costs=20000,marketing_costs=15000,
                          variable_cost_per_student=1000,target_margin=.3,price_per_hour_per_person=1000)


def test_scenario_calculation_formula():
    result=calculate_scenario(base_inputs())
    assert result['instructor_cost']==120000
    assert result['fixed_costs_total']==155000
    assert result['total_cost']==167000
    assert result['revenue']==480000
    assert result['profit']==313000
    assert result['margin']==pytest.approx(313000/480000)
    assert result['required_price_for_target_margin']==pytest.approx(167000/(40*12*.7))
    assert result['break_even_students']==4
    assert result['is_sales_forecast'] is False
    assert result['status']=='SCENARIO_ONLY'


def test_scenario_below_target_without_invented_recommendation():
    result=calculate_scenario(replace(base_inputs(),price_per_hour_per_person=300))
    assert result['meets_target_margin'] is False
    assert result['is_sales_forecast'] is False


def test_zero_price_and_impossible_break_even():
    result=calculate_scenario(replace(base_inputs(),price_per_hour_per_person=0))
    assert result['margin'] is None
    assert result['break_even_students'] is None
    assert result['profit']<0


@pytest.mark.parametrize('change',[{'students':0},{'students':16},{'academic_hours':0},{'instructor_hours':-1},{'teacher':1},
                                  {'target_margin':1},{'variable_cost_per_student':-1},{'price_per_hour_per_person':float('nan')}])
def test_bad_scenario_rejected(change):
    if 'teacher' in change:
        change={'instructor_rate_per_hour':-1}
    with pytest.raises(ValueError):
        calculate_scenario(replace(base_inputs(),**change))
