"""Правила оценки одного среза исследования. Качество и приоритет независимы."""
import pandas as pd

from src.decision_config import DEFAULT_POLICY

DECISIONS = {
    'PRIORITY_PILOT': 'Рекомендован приоритетный пилот',
    'CONDITIONAL_PILOT': 'Условно перспективный рынок',
    'LOW_PRIORITY': 'Низкий приоритет пилотного запуска',
    'INSUFFICIENT_DATA': 'Недостаточно данных для оценки',
}
LOCAL_BASES = {'LOCAL_MEDIAN', 'LOCAL_SMALL_SAMPLE', 'CITY_PROVIDER_REFERENCE'}
MISSING = 'Недостаточно данных'


def compare_labor(frame, policy=DEFAULT_POLICY):
    """Rank unrounded densities only in an identifiable, comparable city cohort."""
    out = frame.copy()
    out['labor_rank'] = pd.Series(pd.NA, index=out.index, dtype='Int64')
    out['peer_count'] = pd.Series(pd.NA, index=out.index, dtype='Int64')
    out['labor_demand_status'] = MISSING
    out['peer_sources'] = ''
    valid = out.loc[out.vacancies_per_100k.notna() & out.vacancy_query.ne('')
                    & out.observation_date.notna() & out.observation_date.ne('')]
    for _, course in valid.groupby('program_id'):
        cohorts = [g for _, g in course.groupby(['vacancy_query', 'observation_date'])
                   if g.market_id.nunique() >= policy.min_peer_cities]
        if len(cohorts) != 1:
            continue
        peers = cohorts[0]
        density = peers.vacancies_per_100k
        midpoint = density.median()
        status = pd.Series('На медиане', index=peers.index)
        status[density.gt(midpoint)] = 'Выше медианы'
        status[density.lt(midpoint)] = 'Ниже медианы'
        out.loc[peers.index, 'labor_demand_status'] = status
        out.loc[peers.index, 'peer_count'] = len(peers)
        out.loc[peers.index, 'peer_sources'] = '|'.join(dict.fromkeys(
            [*peers.vacancy_source, *peers.population_source]))
        if density.nunique() > 1:
            out.loc[peers.index, 'labor_rank'] = density.rank(method='min', ascending=False).astype(int)
    return out


def data_quality(row, policy=DEFAULT_POLICY):
    price = (pd.notna(row.price_per_academic_hour) and bool(row.price_sources)
             and row.comparable_offers_count > 0)
    labor = pd.notna(row.vacancies_per_100k)
    if not price and not labor:
        return MISSING
    if not price or not labor or pd.isna(row.peer_count):
        return 'Низкое качество'
    if row.price_basis in LOCAL_BASES and row.comparable_offers_count >= policy.high_quality_providers:
        return 'Высокое качество'
    return 'Среднее качество'


def pilot_decision(row):
    if row.data_quality in {MISSING, 'Низкое качество'}:
        return 'INSUFFICIENT_DATA'
    if row.labor_demand_status == 'Ниже медианы':
        return 'LOW_PRIORITY'
    if row.vacancy_count == 0:
        return 'INSUFFICIENT_DATA'  # равные нули не выделяют рынок
    if (row.labor_demand_status == 'Выше медианы' and row.labor_rank == 1
            and row.price_basis in LOCAL_BASES):
        return 'PRIORITY_PILOT'
    return 'CONDITIONAL_PILOT'
