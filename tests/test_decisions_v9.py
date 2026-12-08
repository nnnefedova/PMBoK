"""Проверка расчётов, политики, обоснований и воспроизводимости выпуска."""
from dataclasses import replace
from types import SimpleNamespace
import json

import pandas as pd
import pytest

from src.decision_config import DEFAULT_POLICY
from src.decision_model import DECISIONS, MISSING, compare_labor, data_quality, pilot_decision
from src.market_analysis import COURSES, EXPORT, build_decisions, competition, for_pair, labor_observation
from src.market_proxy import ACTIVE_MARKETS, load_proxy_data, v8_evidence


@pytest.fixture(scope='module')
def matrix():
    return build_decisions()


@pytest.fixture(scope='module')
def inputs():
    return load_proxy_data(), v8_evidence()


def test_export_and_argument_sources(matrix):
    assert set(zip(matrix.market_id, matrix.program_id)) == {(m, p) for m in ACTIVE_MARKETS for p in COURSES}
    assert len(matrix) == 25
    assert matrix.to_csv(index=False).encode('utf-8-sig') == EXPORT.read_bytes()
    assert set(matrix.decision_status) == set(DECISIONS)
    for r in matrix.itertuples():
        evidence = json.loads(r.argument_sources)
        assert r.recommendations and r.risks
        for section in (r.advantages, r.risks, r.recommendations):
            for argument in section.splitlines():
                assert evidence[argument]
                assert all(url in r.source_urls.split('|') or url.startswith('data/') for url in evidence[argument])
    assert matrix.price_per_academic_hour.between(matrix.min_price, matrix.max_price).all()
    assert matrix.min_academic_hours.gt(0).all()
    assert matrix.max_academic_hours.ge(matrix.min_academic_hours).all()


def test_scale_and_density(matrix):
    assert matrix.population.max() == for_pair(matrix, 'moscow', 'python').iloc[0].population
    assert matrix.market_size_index.equals((matrix.population / matrix.population.max() * 100).round(2))
    valid = matrix.dropna(subset='vacancy_count')
    assert len(valid) == 17
    expected = valid.vacancy_count.astype(float) * 100000 / valid.population
    assert expected.round(2).equals(valid.vacancies_per_100k)
    assert matrix.groupby('market_id').market_size_index.nunique().eq(1).all()


@pytest.mark.parametrize('market,program,decision', [
    ('moscow', 'python', 'PRIORITY_PILOT'), ('moscow', 'linux', 'CONDITIONAL_PILOT'),
    ('kazan', 'ds', 'LOW_PRIORITY'), ('krasnoyarsk', 'ml', 'INSUFFICIENT_DATA'),
    ('spb', 'ai', 'INSUFFICIENT_DATA'),
])
def test_real_decisions(matrix, market, program, decision):
    r = for_pair(matrix, market, program).iloc[0]
    assert r.decision_status == decision
    if decision == 'INSUFFICIENT_DATA':
        assert pd.isna(r.vacancy_count) and pd.isna(r.vacancies_per_100k) and pd.isna(r.labor_rank)
    if market == 'kazan':
        assert r.vacancy_count == r.vacancies_per_100k == 0
        assert 'пустую выдачу' in r.risks
    if program == 'linux':
        assert r.labor_rank == 1 and 'общероссийский' in r.risks


def test_competitor_coverage_and_aliases(inputs, matrix):
    data, (web, _) = inputs
    local = for_pair(web, 'kazan', 'python')
    earlier = for_pair(data['regional'], 'kazan', 'python')
    alternate = local.loc[local.status.eq('SELECTED_PROXY')].copy()
    alternate['provider'] = 'КФУ'
    alternate['source_url'] += '/'
    base = competition(local, earlier, data['supplemental'].iloc[:0])
    repeated = competition(pd.concat([local, alternate, local]), earlier, alternate)
    assert base == repeated
    assert base['detected_providers_count'] == 3  # КФУ, ИТ-парк, ТОП
    assert base['paid_offers_count'] == 3
    krs = for_pair(matrix, 'krasnoyarsk', 'ds').iloc[0]
    assert krs.free_alternatives_count == 1
    assert 'бесплатные' in krs.risks and 'условия доступа' in krs.recommendations
    missing = for_pair(matrix, 'ekaterinburg', 'ml').iloc[0]
    assert pd.isna(missing.detected_providers_count) and pd.isna(missing.free_alternatives_count)
    assert 'карточек' in missing.risks


@pytest.mark.parametrize('changes,expected', [
    ({}, 'Среднее качество'),
    ({'comparable_offers_count': 3}, 'Высокое качество'),
    ({'comparable_offers_count': 5, 'price_basis': 'NATIONAL_ONLINE_REFERENCE'}, 'Среднее качество'),
    ({'price_sources': ''}, 'Низкое качество'),
    ({'peer_count': None}, 'Низкое качество'),
    ({'price_per_academic_hour': None, 'vacancies_per_100k': None}, MISSING),
])
def test_quality_gates(changes, expected):
    values = dict(price_per_academic_hour=900, price_sources='https://example.org/offer',
                  comparable_offers_count=1, vacancies_per_100k=0, peer_count=4,
                  price_basis='CITY_PROVIDER_REFERENCE')
    assert data_quality(SimpleNamespace(**(values | changes))) == expected


@pytest.mark.parametrize('change', [
    {'status': 'STALE_EXCLUDED'}, {'query_count': ''}, {'query_count': -1},
    {'query_count': 'nan'}, {'query_count': 1.5}, {'source_url': ''},
    {'checked_at': ''}, {'query': ''},
])
def test_unusable_snapshot(change):
    original = dict(status='RECENT_INDEXED_SNAPSHOT', query_count=0, source_url='https://hh.ru/q',
                    checked_at='2026-12-08', query='Python')
    assert labor_observation(SimpleNamespace(**(original | change)), 100, 'https://example.org/pop') == (None, None)
    assert labor_observation(SimpleNamespace(**original), None, '') == (0, None)


def test_no_ranking_across_queries_periods_or_courses(matrix):
    peers = matrix.loc[matrix.program_id.eq('python')].copy()
    peers.loc[peers.market_id.eq('moscow'), 'observation_date'] = '2026-12-01'
    peers.loc[peers.market_id.eq('spb'), 'vacancy_query'] = 'Python developer'
    peers.loc[peers.market_id.eq('kazan'), 'program_id'] = 'linux'
    compared = compare_labor(peers)
    assert compared.labor_rank.isna().all()
    assert compared.labor_demand_status.eq(MISSING).all()


def test_ties_and_all_zero(matrix):
    peers = matrix.loc[matrix.program_id.eq('python')].copy()
    peers[['vacancies_per_100k', 'vacancy_count']] = 0
    eq = compare_labor(peers)
    assert eq.labor_rank.isna().all()
    assert all(pilot_decision(r) == 'INSUFFICIENT_DATA' for r in eq.itertuples())
    peers.loc[peers.market_id.isin(['moscow', 'spb']), 'vacancies_per_100k'] = 1
    ranked = compare_labor(peers)
    assert sorted(ranked.labor_rank) == [1, 1, 3, 3, 3]


@pytest.mark.parametrize('cities,providers,changed_decisions,changed_quality', [
    (2, 3, 0, 0), (4, 3, 3, 3), (3, 2, 0, 1), (3, 4, 0, 0),
])
def test_sensitivity(inputs, matrix, cities, providers, changed_decisions, changed_quality):
    data, evidence = inputs
    policy = replace(DEFAULT_POLICY, min_peer_cities=cities, high_quality_providers=providers)
    result = build_decisions(data, evidence, policy)
    assert matrix.decision_status.ne(result.decision_status).sum() == changed_decisions
    assert matrix.data_quality.ne(result.data_quality).sum() == changed_quality


def test_missing_price_and_missing_snapshot_keep_all_pairs(inputs):
    data, (web, vacancies) = inputs
    # In-memory gaps only. Preserve the source registers for the other tests.
    local = dict(data, selection=data['selection'].loc[data['selection'].program_id.ne('ai')])
    keep = ~(vacancies.market_id.eq('moscow') & vacancies.program_id.eq('ai'))
    matrix = build_decisions(local, (web, vacancies.loc[keep]))
    row = for_pair(matrix, 'moscow', 'ai').iloc[0]
    assert len(matrix) == 25
    assert row.data_quality == MISSING and row.decision_status == 'INSUFFICIENT_DATA'
    assert pd.isna(row.vacancy_count) and pd.isna(row.price_per_academic_hour)
    assert row.observation_date == '' and not row.price_sources
    assert 'полный тариф' in row.recommendations and 'HH.ru' in row.recommendations


def test_archived_city_population_cannot_change_active_scale(inputs):
    data, evidence = inputs
    cities = data['city'].copy()
    cities.loc[cities.market_id.eq('omsk'), 'population'] = 99999999
    result = build_decisions(dict(data, city=cities), evidence)
    assert result.loc[result.market_id.eq('moscow'), 'market_size_index'].eq(100).all()
