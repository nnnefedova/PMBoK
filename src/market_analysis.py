"""Матрица V9 из первичных таблиц проекта. Выпуск CSV: python -m src.market_analysis."""
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from src.decision_config import DEFAULT_POLICY
from src.decision_model import compare_labor, data_quality, pilot_decision
from src.market_proxy import ACTIVE_MARKETS, estimate_demand, estimate_price, load_proxy_data, market_size_index, v8_evidence
from src.public_market_2026 import DATA_ROOT, PROGRAMS
from src.recommendation_engine import explain

COURSES = dict(zip(PROGRAMS, ('Python', 'Data Science', 'Machine Learning', 'Artificial Intelligence', 'Linux')))
EXPORT = DATA_ROOT / 'market_decisions_25.csv'
ALIASES = {
    'университет итмо': 'итмо', 'казанский федеральный университет': 'кфу',
    'сфу (цифровая кафедра)': 'сфу', 'кипдо': 'кидпо', 'академия мапс': 'мапс',
    'avenue.school': 'avenue', 'мгту им. н. э. баумана': 'мгту им. баумана',
}
REGIONAL_STATUSES = {'DIRECT_HTML', 'ONLY_FROM_PRICE', 'FREE_OR_RESTRICTED', 'PROGRAM_ONLY_NO_RETAIL_PRICE'}


def links(values):
    return '|'.join(dict.fromkeys(url for url in values if isinstance(url, str)
                                  and url.startswith(('https://', 'http://'))))


def competition(web, regional, supplemental):
    """Coverage of cards attached to the city, including network and adjacent offers."""
    recent = web.loc[~web.status.isin({'HISTORICAL_ONLY', 'WRONG_AUDIENCE', 'SNIPPET_ONLY'})]
    checked = regional.loc[regional.evidence_status.isin(REGIONAL_STATUSES)]
    cards = pd.DataFrame.from_records(record for batch in (recent, checked, supplemental)
                                      for record in batch.to_dict('records'))
    if not cards.empty:
        cards = cards.reindex(columns=['currency', 'source_url', 'provider', 'course', 'listed_price',
                                       'status', 'evidence_status'])
        cards = cards.loc[cards.currency.eq('RUB') & cards.source_url.str.startswith(('https://', 'http://'))].copy()
    if cards.empty:
        return dict(detected_providers_count=None, paid_offers_count=None, free_alternatives_count=None,
                    competitor_sources='', free_sources='')
    cards['org'] = cards.provider.str.strip().str.casefold().replace(ALIASES)
    cards['page'] = cards.source_url.str.rstrip('/').str.replace('://www.', '://', regex=False)
    cards['title'] = cards.course.str.strip().str.casefold()
    # Within one city and course the newest V8 card precedes earlier regional checks.
    price = pd.to_numeric(cards.listed_price, errors='coerce')
    cards['paid'] = price.gt(0) | cards.status.eq('FROM_OR_MONTHLY_PRICE') | cards.evidence_status.eq('ONLY_FROM_PRICE')
    cards['free'] = price.eq(0) | cards.status.eq('FREE_RESTRICTED')
    unique = cards.drop_duplicates(['org', 'page']).drop_duplicates(['org', 'title'])
    return dict(detected_providers_count=unique.org.nunique(), paid_offers_count=int(unique.paid.sum()),
                free_alternatives_count=int(unique.free.sum()), competitor_sources=links(unique.source_url),
                free_sources=links(unique.loc[unique.free, 'source_url']))


def labor_observation(snapshot, population, population_source):
    count = pd.to_numeric(snapshot.query_count, errors='coerce')
    if (snapshot.status != 'RECENT_INDEXED_SNAPSHOT' or not links([snapshot.source_url])
            or pd.isna(pd.to_datetime(snapshot.checked_at, errors='coerce'))
            or not str(snapshot.query).strip() or pd.isna(count) or count < 0 or not float(count).is_integer()):
        return None, None
    density = count / population * 100000 if population and population > 0 and links([population_source]) else None
    return int(count), density


def for_pair(frame, market, program):
    return frame.loc[frame.market_id.eq(market) & frame.program_id.eq(program)]


def build_decisions(data=None, evidence=None, policy=DEFAULT_POLICY):
    data = load_proxy_data() if data is None else data
    web, vacancies = v8_evidence(require_complete=False) if evidence is None else evidence
    snapshots = vacancies.set_index(['market_id', 'program_id'], verify_integrity=True)
    pairs = pd.MultiIndex.from_product([ACTIVE_MARKETS, PROGRAMS], names=snapshots.index.names)
    snapshots = snapshots.reindex(pairs).fillna('')
    cities = data['city'].loc[data['city'].market_id.isin(ACTIVE_MARKETS)]
    population = pd.to_numeric(cities.population, errors='coerce')
    observed = population.where(cities.population_source.str.startswith(('https://', 'http://'), na=False))
    base = observed.max() if observed.loc[cities.market_id.eq('moscow')].notna().all() else None
    rows = []
    for market, city in ACTIVE_MARKETS.items():
        for program, course in COURSES.items():
            price = estimate_price(data, market, program)
            context = estimate_demand(data, market, program)
            snapshot = snapshots.loc[(market, program)]
            count, density = labor_observation(snapshot, context['population'], context['population_source'])
            observations = price['price_observations']
            durations = [o['academic_hours'] for o in observations if pd.notna(o.get('academic_hours'))]
            competitors = competition(*(for_pair(f, market, program) for f in
                                        (web, data['regional'], data['supplemental'])))
            index = market_size_index(context['population'], base) if links([context['population_source']]) else None
            rows.append(dict(
                market_id=market, program_id=program, city=city, course=course,
                price_per_academic_hour=price['estimated_price_per_45m'], min_price=price['price_low'],
                max_price=price['price_high'], price_basis=price['price_basis'],
                comparable_offers_count=price['price_sample_n'], price_segment=price['price_segment'],
                price_providers=', '.join(o['provider'] for o in observations),
                price_sources=links(url for o in observations for url in (o['url'], o.get('additional_source'))),
                min_academic_hours=min(durations, default=None), max_academic_hours=max(durations, default=None),
                **competitors, vacancy_count=count, vacancies_per_100k=density,
                vacancy_query=snapshot.query, vacancy_source=snapshot.source_url,
                vacancy_status=snapshot.status, observation_date=snapshot.checked_at,
                population=context['population'], market_size_index=index,
                **{k: context[k] for k in ('population_date', 'population_source', 'skill_indicator',
                                            'skill_value', 'skill_unit', 'skill_source', 'skill_period')},
            ))
    frame = compare_labor(pd.DataFrame(rows), policy)
    frame['data_quality'] = [data_quality(r, policy) for r in frame.itertuples()]
    frame['decision_status'] = [pilot_decision(r) for r in frame.itertuples()]
    frame = frame.join(pd.DataFrame([explain(r, policy) for r in frame.itertuples()]))
    frame['source_urls'] = [links('|'.join((r.price_sources, r.competitor_sources, r.vacancy_source,
                                            r.population_source, r.peer_sources, r.skill_source)).split('|'))
                            for r in frame.itertuples()]
    for field in ('vacancy_count', 'detected_providers_count', 'paid_offers_count', 'free_alternatives_count'):
        frame[field] = frame[field].astype('Int64')
    frame['vacancies_per_100k'] = frame.vacancies_per_100k.round(2)
    return frame


def export_decisions(path=EXPORT):
    matrix = build_decisions()
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temporary_path = Path(temp.name)
    try:
        matrix.to_csv(temporary_path, index=False, encoding='utf-8-sig')
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return matrix


if __name__ == '__main__':
    print(export_decisions().decision_status.value_counts().to_string())
