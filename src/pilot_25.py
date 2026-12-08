"""Read and summarize the five-market × five-course historical research dataset.

This module never fabricates market observations and deliberately keeps available
market-price evidence separate from paid demand and future sales forecasts.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
from statistics import median, mean

import pandas as pd

DATA_DIRECTORY = Path(__file__).resolve().parents[1] / 'data' / 'mvp_25'
FILES = (
    'coverage_25_combinations.csv', 'competitor_offers_2025_2026.csv',
    'offer_comparability_audit.csv', 'markets_2025.csv',
    'demand_indicators.csv', 'demand_monthly_2025.csv',
    'industry_indicators.csv', 'education_spending.csv',
    'source_register.csv', 'cost_inputs.csv', 'sales_history_2025.csv',
)


def load_pilot_data(directory: Path = DATA_DIRECTORY) -> dict[str, pd.DataFrame]:
    """Return source tables intact; reject missing/duplicated coverage keys."""
    frames: dict[str, pd.DataFrame] = {}
    for name in FILES:
        path = directory / name
        if not path.is_file():
            raise FileNotFoundError(f'Отсутствует {path}. Проверьте папку data/mvp_25.')
        frames[name.replace('.csv', '')] = pd.read_csv(path, encoding='utf-8-sig', low_memory=False)
    coverage = frames['coverage_25_combinations']
    if coverage.duplicated(['market_id','program_id']).any():
        raise ValueError('Повторяющиеся пары рынок × программа в coverage_25_combinations.csv')
    if len(coverage) != 25 or coverage.market_id.nunique() != 5 or coverage.program_id.nunique() != 5:
        raise ValueError('Каталог пилота должен содержать 5 рынков × 5 направлений = 25 комбинаций')
    return frames


def _flag(value: object) -> bool:
    return str(value).strip().lower() in {'true','yes','1'}


def _real_num(value: object) -> float | None:
    try:
        number=float(value)
        return number if math.isfinite(number) else None
    except (ValueError,TypeError):
        return None


def market_catalog(data: dict[str,pd.DataFrame]) -> pd.DataFrame:
    return (data['coverage_25_combinations'][['market_id','region']]
            .drop_duplicates().reset_index(drop=True))


def program_catalog(data: dict[str,pd.DataFrame]) -> pd.DataFrame:
    return (data['coverage_25_combinations'][['program_id','program']]
            .drop_duplicates().reset_index(drop=True))


def _currency(market_id: str) -> str:
    return 'KZT' if market_id == 'astana' else 'RUB'


def _benchmark_rows(data: dict[str,pd.DataFrame], market_id: str, program_id: str) -> pd.DataFrame:
    """Select 2025 online adult quotes flagged as comparable by supplied audit.

    One supplier is counted only once. Historical provenance is that of the
    supplied dataset; this routine is not a live check of the source URL.
    """
    audit=data['offer_comparability_audit']
    audit=audit.loc[(audit.market_id==market_id) & (audit.program_id==program_id)]
    audit=audit.loc[audit['eligible_for_hourly_benchmark'].map(_flag)]
    if audit.empty:
        return pd.DataFrame(columns=['offer_id','provider','course','rate_per_45m','currency','url','document_date','price_year_note','verification_status','tariff_year'])
    offers=data['competitor_offers_2025_2026']
    selected=audit.merge(offers,on='offer_id',suffixes=('_audit','_offer'))
    rows=[]
    seen=set()
    for _,r in selected.iterrows():
        provider=str(r.get('provider_key','')).strip().casefold()
        if not provider:provider=str(r['organization']).strip().casefold()
        if provider in seen:continue
        seen.add(provider)
        if str(r['verification_status_offer']).upper() != 'VERIFIED':continue
        if _real_num(r.get('tariff_year_offer')) != 2025:continue
        if str(r.get('format','')).strip()!='Онлайн' or str(r.get('audience','')).strip()!='Студенты и взрослые':continue
        if str(r.get('currency',''))!=_currency(market_id):continue
        price=_real_num(r.get('full_price'))
        hours=_real_num(r.get('reported_hours'))
        minutes=_real_num(r.get('minutes_per_hour'))
        if not all(x is not None and x>0 for x in (price,hours,minutes)):continue
        calculated=price/(hours*minutes/45.0)
        rate_from_audit=_real_num(r.get('verified_hour_rate'))
        if rate_from_audit is not None and abs(calculated-rate_from_audit)>max(1.0,calculated*0.02):
            continue
        url=str(r.get('url',''))
        if not url.startswith(('https://','http://')): continue
        doc_date=str(r.get('document_date','')).strip()
        rows.append(dict(offer_id=r['offer_id'],provider=r['organization'],course=r['course'],rate_per_45m=round(calculated,2),
                         listed_price=price,reported_hours=hours,minutes_per_hour=minutes,
                         currency=r['currency'],url=url,document_date=doc_date,
                         price_year_note='В исследовательском файле помечено VERIFIED; датированный прайс не указан' if not doc_date or doc_date=='nan' else 'Документ с датой',
                         verification_status='VERIFIED_IN_SUPPLIED_DATASET',tariff_year='2025'))
    return pd.DataFrame(rows)


def benchmark(data: dict[str,pd.DataFrame], market_id: str, program_id: str) -> dict:
    rows=_benchmark_rows(data,market_id,program_id)
    rates=rows.rate_per_45m.tolist() if not rows.empty else []
    n=len(rates)
    return dict(currency=_currency(market_id),count=n,rows=rows,
                single_rate=rates[0] if n==1 else None,
                min_rate=min(rates) if rates else None,
                max_rate=max(rates) if rates else None,
                median_rate=round(median(rates),2) if n>=3 else None,
                mean_rate=round(mean(rates),2) if n>=3 else None,
                confidence='NO_PRICE' if n==0 else 'ONE_OFFER' if n==1 else 'LIMITED_RANGE' if n==2 else 'THREE_PLUS')


def research_offers(data: dict[str,pd.DataFrame], market_id: str, program_id: str) -> pd.DataFrame:
    """All relevant research candidates, including incomplete and 2026 quotes."""
    frame=data['competitor_offers_2025_2026']
    return frame.loc[(frame['program_id']==program_id) & frame['market_scope'].astype(str).map(lambda s: market_id in s.split('|'))].copy()


def region_facts(data: dict[str,pd.DataFrame], market_id: str) -> pd.DataFrame:
    frame=data['markets_2025']
    return frame.loc[(frame.market_id==market_id) & (frame.verification_status=='VERIFIED')].copy()


def supporting_context(data: dict[str,pd.DataFrame], market_id: str, key: str) -> pd.DataFrame:
    if key not in ('industry_indicators','education_spending'):raise ValueError('Unknown context')
    return data[key].loc[data[key].market_id==market_id].copy()


def demand_observations(data: dict[str,pd.DataFrame], market_id: str, program_id: str) -> pd.DataFrame:
    """Only actual populated, verified 2025 month/query numeric observations."""
    raw=data['demand_monthly_2025']
    frame=raw.loc[(raw.market_id==market_id) & (raw.program_id==program_id)].copy()
    if frame.empty:return frame
    frame['absolute_search_count']=pd.to_numeric(frame['absolute_search_count'],errors='coerce')
    frame['relative_interest_index']=pd.to_numeric(frame['relative_interest_index'],errors='coerce')
    valid=(frame['verification_status'].eq('VERIFIED') &
           (frame['absolute_search_count'].notna() | frame['relative_interest_index'].notna()) &
           frame['month'].astype(str).str.startswith('2025-'))
    return frame.loc[valid].copy()


def selection(data: dict[str,pd.DataFrame], market_id: str, program_id: str) -> dict:
    coverage=data['coverage_25_combinations']
    matched=coverage.loc[(coverage.market_id==market_id)&(coverage.program_id==program_id)]
    if len(matched)!=1: raise KeyError('Выбранная пара не входит в матрицу 25 сценариев')
    row=matched.iloc[0]
    prices=benchmark(data,market_id,program_id)
    demand=demand_observations(data,market_id,program_id)
    facts=region_facts(data,market_id)
    missing=[]
    if prices['count']==0: missing.append('Нет сопоставимых цен за 2025 год с указанными часами')
    elif prices['count']<3:missing.append(f'Цены конкурентов: {prices["count"]} из 3 независимых организаций')
    if demand.empty:missing.append('Нет проверенной помесячной истории запросов за 2025 год')
    missing.extend(['Нет проверенных оплаченных заявок и конверсии','Нет утверждённой сметы запуска курса'])
    return dict(market_id=market_id,region=row.region,program_id=program_id,program=row.program,
                prices=prices,demand=demand,region_facts=facts,missing=missing,
                market_info_available=not facts.empty or prices['count']>0,
                verified_paid_demand=False,verified_internal_costs=False,
                confirmed_launch_recommendation=False)


def coverage_25(data: dict[str,pd.DataFrame]) -> pd.DataFrame:
    rows=[]
    for r in data['coverage_25_combinations'].itertuples(index=False):
        state=selection(data,r.market_id,r.program_id)
        price=state['prices']
        rows.append(dict(market_id=r.market_id,region=r.region,program_id=r.program_id,
                         program=r.program,audience='Студенты и взрослые',format='Онлайн',
                         historical_year=2025,currency=price['currency'],comparable_offers=price['count'],
                         observed_min_per_45m=price['min_rate'],observed_max_per_45m=price['max_rate'],
                         market_median_per_45m=price['median_rate'],
                         demand_observations=len(state['demand']),
                         regional_facts=len(state['region_facts']),
                         financial_cost_profile_verified=False,
                         market_information_available=state['market_info_available'],
                         evidence_level='Пока нет полной рыночной оценки',
                         confirmed_recommendation='Нет',missing='; '.join(state['missing'])))
    return pd.DataFrame(rows)
