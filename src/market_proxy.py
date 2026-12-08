"""Exploratory MVP benchmarks. No paid-enrolment model or regional price claims.

All observations have source URLs. Proxy rules are separate from strict V6.
"""
from __future__ import annotations
from pathlib import Path
from statistics import median
import math
import pandas as pd
from src.public_market_2026 import (MARKETS, PROGRAMS, RUS_MARKETS, DATA_ROOT,
    load_public_offers, load_regional_course_evidence, local_course_evaluation)

PROXY_DATA = DATA_ROOT / 'market_proxy'

def _read(name):
    return pd.read_csv(PROXY_DATA / name, encoding='utf-8-sig', keep_default_na=False)

def _number(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError):
        return None

def load_proxy_data(public=None, regional=None):
    data = dict(public=load_public_offers() if public is None else public,
        regional=load_regional_course_evidence() if regional is None else regional,
        city=_read('city_context.csv'), skill=_read('skill_context.csv'),
        city_skill=_read('city_skill_context.csv'), selection=_read('price_selection.csv'), supplemental=_read('supplemental_price_offers.csv'))
    for key, fields in [('city',['market_id']),('skill',['country','program_id']),('city_skill',['market_id','program_id']),('selection',['offer_id']),('supplemental',['offer_id'])]:
        if data[key].duplicated(fields).any(): raise ValueError(f'Повтор ключа: {key}')
    if set(data['city'].market_id)!=set(MARKETS): raise ValueError('Неполный список городов')
    if set(zip(data['skill'].country,data['skill'].program_id))!={(c,p) for c in ('RU','KZ') for p in PROGRAMS}: raise ValueError('Неполный список навыков')
    if (pd.to_numeric(data['city'].population)<=0).any(): raise ValueError('Неверная численность')
    if not data['selection'].source_table.isin(['PUBLIC','REGIONAL','SUPPLEMENTAL']).all(): raise ValueError('Неверная таблица источников')
    for r in data['selection'].itertuples(index=False):
        table,id_col={'PUBLIC':(data['public'],'offer_id'),'REGIONAL':(data['regional'],'evidence_id'),'SUPPLEMENTAL':(data['supplemental'],'offer_id')}[r.source_table]
        match=table.loc[table[id_col].eq(r.offer_id)]
        if len(match)!=1 or match.iloc[0].program_id!=r.program_id: raise ValueError(f'Нет источника {r.offer_id}')
        if r.source_table!='PUBLIC' and match.iloc[0].market_id!=r.market_id: raise ValueError(f'Неверный город {r.offer_id}')
    return data

def _price_observations(data,market,program):
    currency='RUB' if market in RUS_MARKETS else 'KZT'
    sel=data['selection'].loc[data['selection'].program_id.eq(program)]
    local=[]; national=[]; scenarios=[]
    for row in sel.itertuples(index=False):
        if row.source_table=='SUPPLEMENTAL':
            if row.market_id!=market: continue
            r=data['supplemental'].loc[data['supplemental'].offer_id.eq(row.offer_id)].iloc[0]
            if not (r.currency==currency and r.delivery_mode=='ONLINE' and r.scope=='CITY_AFFILIATED_ONLINE'):continue
            h=_number(r.published_hours); price=_number(r.listed_price); minutes=_number(r.minutes_per_hour)
            if not(h and price and minutes and h>0 and price>0 and minutes>0):continue
            rate=round(price/h*45/minutes,2)
            local.append(dict(id=row.offer_id,provider=r.provider,key=r.provider_key,price=rate,low=rate,high=rate,academic_hours=h*minutes/45,segment=row.segment,url=r.source_url,course=r.course,scope=r.scope,observed=r.observed_at,notes=r.notes,rate_basis=r.rate_basis,additional_source=r.additional_source))
        elif row.source_table=='REGIONAL':
            if row.market_id!=market: continue
            r=data['regional'].loc[data['regional'].evidence_id.eq(row.offer_id)].iloc[0]
            if not (r.currency==currency and r.delivery_mode=='ONLINE' and r.evidence_status=='DIRECT_HTML' and r.qualification=='LOCAL_PRICE_NOT_DISTINCT_FROM_NATIONAL_ONLINE'): continue
            rate=_number(r.reference_price_per_45m); minutes=_number(r.minutes_per_hour); hours=_number(r.published_hours)
            if not(rate and minutes and hours and math.isclose(rate,float(r.listed_price)/hours*45/minutes,abs_tol=.02)): continue
            local.append(dict(id=row.offer_id,provider=r.provider,key=r.provider_key,price=rate,low=rate,high=rate,academic_hours=hours*minutes/45,segment=row.segment,url=r.source_url,course=r.course,scope='CITY_AFFILIATED_ONLINE',observed=r.observed_at))
        else:
            r=data['public'].loc[data['public'].offer_id.eq(row.offer_id)].iloc[0]
            if not (r.currency==currency and market in str(r.market_scope).split('|') and r.benchmark_match=='DIRECT' and r['format']=='Онлайн'): continue
            rate=_number(r.price_per_45m)
            record=dict(id=row.offer_id,provider=r.provider,key=r.provider,segment=row.segment,url=r.source_url,course=r.course,scope='NATIONAL_ONLINE',observed=r.verified_at)
            if rate and row.selection_note=='NATIONAL_REFERENCE': national.append(dict(record,price=rate,low=rate,high=rate,academic_hours=r.equivalent_45m_hours))
            elif row.selection_note=='SCENARIO_HOUR_UNIT' and rate is None:
                h=_number(r.published_hours); price=_number(r.listed_price)
                if h and price and h>0 and price>0:
                    lo=price/h*45/60; hi=price/h
                    # Explicit midpoint of two assumptions, not an observed price.
                    scenarios.append(dict(record,price=(lo+hi)/2,low=lo,high=hi,scope='CONDITIONAL_45_60_MIN'))
    return local,national,scenarios

def estimate_price(data,market,program):
    if market not in MARKETS or program not in PROGRAMS: raise KeyError((market,program))
    strict=local_course_evaluation(market,program,data['regional'])
    local,national,scenarios=_price_observations(data,market,program)
    q=strict['qualified']
    if strict['local_qualified_count']:
        rows=[dict(id=r.evidence_id,provider=r.provider,key=r.provider,price=float(r.price_per_45m),academic_hours=r.published_hours*r.minutes_per_hour/45,low=float(r.price_per_45m),high=float(r.price_per_45m),segment=r.segment,url=r.source_url,course=r.course,scope='CITY_TARIFF',observed=r.observed_at) for r in q.itertuples(index=False)]
        status='LOCAL_MEDIAN' if len(rows)>=3 else 'LOCAL_SMALL_SAMPLE'
    elif local: rows=local; status='CITY_PROVIDER_REFERENCE'
    elif national: rows=national; status='NATIONAL_ONLINE_REFERENCE'
    elif scenarios: rows=scenarios; status='CONDITIONAL_HOUR_UNIT'
    else: rows=[]; status='NO_REFERENCE'
    # Do not silently combine distinct segments or count one provider twice.
    if len({r['segment'] for r in rows})>1: raise ValueError('Несколько продуктовых сегментов в одном ориентире')
    dedup={}
    for r in rows: dedup.setdefault(r['key'],r)
    rows=list(dedup.values()); n=len(rows)
    price=round(median([r['price'] for r in rows]),2) if n else None
    lower=round(min(r['low'] for r in rows),2) if n else None
    upper=round(max(r['high'] for r in rows),2) if n else None
    quality=('CONDITIONAL' if status=='CONDITIONAL_HOUR_UNIT' else 'NO_DATA' if not n else 'LIMITED' if n<3 or status!='LOCAL_MEDIAN' else 'LOCAL_SAMPLE_3_PLUS')
    notes={'LOCAL_MEDIAN':'Медиана независимых местных тарифов одного сегмента; не оптимальная цена продаж.',
      'LOCAL_SMALL_SAMPLE':'Одна/две местные ставки; ориентир, не репрезентативная медиана.',
      'CITY_PROVIDER_REFERENCE':'Цена городского провайдера, доступная онлайн; не доказательство отдельной городской цены.',
      'NATIONAL_ONLINE_REFERENCE':'Общестрановая онлайн-выборка; применимость к конкретному покупателю требует проверки.',
      'CONDITIONAL_HOUR_UNIT':'Длительность опубликованного часа неизвестна. Диапазон при 45–60 мин, точка — середина сценарного диапазона. Не подтверждённая цена за 45 мин.',
      'NO_REFERENCE':'Нет подходящих наблюдений.'}[status]
    return dict(market_id=market,program_id=program,currency='RUB' if market in RUS_MARKETS else 'KZT',
        estimated_price_per_45m=price,price_low=lower,price_high=upper,price_basis=status,price_quality=quality,
        price_sample_n=n,price_segment=rows[0]['segment'] if rows else '',price_limitations=notes,
        price_ids='|'.join(r['id'] for r in rows),price_sources='|'.join(r['url'] for r in rows),
        price_observations=rows,local_qualified_count=strict['local_qualified_count'])

def market_size_index(population, maximum):
    if pd.isna(population) or pd.isna(maximum) or population <= 0 or maximum <= 0:
        return None
    return round(100 * population / maximum, 2)


def estimate_demand(data,market,program):
    c=data['city'].loc[data['city'].market_id.eq(market)].iloc[0]
    s=data['skill'].loc[data['skill'].country.eq(c.country)&data['skill'].program_id.eq(program)].iloc[0]
    cs=data['city_skill'].loc[data['city_skill'].market_id.eq(market)&data['city_skill'].program_id.eq(program)]
    # Conditional scale under equal per-resident propensity for this course within the country.
    # It is NOT a course popularity score. No comparability across courses/countries.
    maximum=pd.to_numeric(data['city'].loc[data['city'].country.eq(c.country),'population'],errors='coerce').max()
    population=_number(c.population)
    index=market_size_index(population, maximum)
    direct=cs.iloc[0] if not cs.empty else None
    share=_number(c.it_vacancy_share)
    # Optional independent-marginal estimate in KZ: not observed joint city/role distribution.
    role_proxy=round(share*float(s.value)/100,3) if c.country=='KZ' and s.signal_type=='ROLE_PROXY' and share is not None else None
    level='Недостаточно данных' if index is None else 'Крупнейшая аудитория' if index>=50 else 'Меньший масштаб аудитории' if index<15 else 'Средний масштаб аудитории'
    return dict(market_id=market,program_id=program,potential_index=index,potential_scale=level,population=int(population) if population else None,
        population_date=c.population_date,population_source=c.population_source,population_source_type=c.population_source_type,
        skill_indicator=s.indicator,skill_value=_number(s.value),skill_unit=s.unit,skill_period=s.period,skill_source=s.source_url,
        skill_signal_type=s.signal_type,skill_limitations=s.limitations,city_it_share=share,city_it_scope=c.it_vacancy_scope,
        city_it_period=c.it_vacancy_period,city_it_source=c.it_vacancy_source,
        city_skill_indicator=direct.indicator if direct is not None else '',city_skill_value=float(direct.value) if direct is not None else None,
        city_skill_unit=direct.unit if direct is not None else '',city_skill_source=direct.source_url if direct is not None else '',
        city_skill_period=direct.period if direct is not None else '',city_skill_limitations=direct.limitations if direct is not None else '',
        city_skill_geography=direct.geography if direct is not None else '',city_skill_scope=direct.scope if direct is not None else '',
        conditional_city_role_share=role_proxy,demand_basis=('CITY_SKILL_AND_DEMOGRAPHY' if direct.scope=='CITY' else 'REGION_SKILL_PROXY_AND_DEMOGRAPHY') if direct is not None else 'DEMOGRAPHY_AND_NATIONAL_SKILL_PROXY',
        demand_quality='EXPLORATORY_NOT_VALIDATED',paid_demand_verified=False,
        action='Проверить спрос пилотным набором; не утверждать число оплат.',
        demand_limitations='Индекс = население города / максимум среди городов проекта в стране × 100. Условие равного интереса на жителя; не доля покупателей, не прогноз оплат и не рейтинг курсов.')

def proxy_matrix(data=None):
    data=load_proxy_data() if data is None else data
    rows=[]
    for m in MARKETS:
        for p in PROGRAMS:
            price=estimate_price(data,m,p);price.pop('price_observations')
            rows.append({**price,**estimate_demand(data,m,p)})
    out=pd.DataFrame(rows)
    assert len(out)==50 and not out.duplicated(['market_id','program_id']).any()
    return out

# Active V8 scope; preserve the complete V7 archive and strict 50-pair loader.
ACTIVE_MARKETS={'krasnoyarsk':'Красноярск','moscow':'Москва','spb':'Санкт-Петербург','kazan':'Казань','ekaterinburg':'Екатеринбург'}

def v8_evidence(*, require_complete=True):
    offers=_read('v8_web_offers.csv'); vacancies=_read('v8_vacancy_snapshots.csv')
    expected={(m,p) for m in ACTIVE_MARKETS for p in PROGRAMS}
    keys = set(zip(vacancies.market_id, vacancies.program_id))
    if not keys <= expected or vacancies.duplicated(['market_id', 'program_id']).any():
        raise ValueError('Неверные ключи матрицы вакансий V8')
    if require_complete and keys != expected:
        raise ValueError('Неполная матрица вакансий V8')
    if offers.offer_id.duplicated().any(): raise ValueError('Повторы карточек V8')
    return offers,vacancies

def active_proxy_matrix(data=None):
    data=load_proxy_data() if data is None else data
    out=proxy_matrix(data)
    out=out.loc[out.market_id.isin(ACTIVE_MARKETS)].copy()
    offers,v=v8_evidence()
    v=v.rename(columns={'source_url':'vacancy_source','status':'vacancy_status','notes':'vacancy_limitations','query':'vacancy_query','query_count':'vacancy_query_count','checked_at':'vacancy_checked_at','crawl_age':'vacancy_crawl_age','archived_count':'vacancy_archived_count'})
    out=out.merge(v,on=['market_id','program_id'],validate='one_to_one')
    out['vacancy_query_count']=pd.to_numeric(out['vacancy_query_count'],errors='coerce')
    out['vacancies_per_100k_residents']= (out.vacancy_query_count/out.population*100000).round(2)
    counts=offers.groupby(['market_id','program_id']).size().rename('v8_candidate_count').reset_index()
    out=out.merge(counts,how='left',on=['market_id','program_id'],validate='one_to_one')
    out['v8_candidate_count']=out['v8_candidate_count'].fillna(0).astype(int)
    out.insert(1,'city',out.market_id.map(ACTIVE_MARKETS))
    assert len(out)==25 and out.currency.eq('RUB').all()
    return out
