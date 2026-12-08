"""Public online-course price quotations observed in Dec 2026.

This is a supply-side benchmarking module, NOT a measure of demand or a
forecast of paid enrolments. Never infer prices for 45 minutes if duration of
one published 'hour' is unknown. Historical prices are stored separately.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from statistics import median, mean
import math
import pandas as pd

DATA_ROOT = Path(__file__).resolve().parents[1] / 'data'
DATA = DATA_ROOT / 'public_web_2026'
EXTERNAL_EVIDENCE = DATA_ROOT / 'EDUTECH_REGIONAL_RESEARCH_SOURCES.csv'
EXTERNAL_COVERAGE = DATA_ROOT / 'EDUTECH_REGIONAL_RESEARCH_50_COVERAGE.csv'
MARKETS = ('moscow','astana','kazan','krasnoyarsk','omsk','spb','novosibirsk','ekaterinburg','nizhny_novgorod','almaty')
PROGRAMS = ('python','ds','ml','ai','linux')
RUS_MARKETS = frozenset({'moscow','kazan','krasnoyarsk','omsk','spb','novosibirsk','ekaterinburg','nizhny_novgorod'})
EXPECTED_AUDIENCE = 'Студенты и взрослые'
EXPECTED_FORMAT = 'Онлайн'


def load_public_offers(path: Path | None = None) -> pd.DataFrame:
    """Validate published offers. Missing academic hour length stays missing."""
    path = path or (DATA / 'public_offers_2026.csv')
    frame = pd.read_csv(path, encoding='utf-8-sig', keep_default_na=False)
    required={'offer_id','market_scope','program_id','provider','course','audience','format',
              'listed_price','currency','published_hours','published_hour_unit',
              'minutes_per_published_hour','price_per_45m','benchmark_match',
              'source_url','period_status','verified_at','notes'}
    if diff:=required-set(frame.columns):
        raise ValueError(f'Нет колонок источников цен: {sorted(diff)}')
    if frame.offer_id.duplicated().any():
        raise ValueError('Повторяющийся offer_id')
    if not frame.source_url.astype(str).str.startswith(('https://','http://')).all():
        raise ValueError('У каждого предложения должен быть URL первоисточника')
    if not frame.program_id.isin(PROGRAMS).all():
        raise ValueError('Неверные ID программ')
    if not frame.audience.eq(EXPECTED_AUDIENCE).all() or not frame['format'].eq(EXPECTED_FORMAT).all():
        raise ValueError('В публичной выборке ожидаются только онлайн-курсы взрослых')
    for col in ('listed_price','published_hours','minutes_per_published_hour','equivalent_45m_hours','price_per_45m'):
        frame[col]=pd.to_numeric(frame[col],errors='coerce')
    if (frame.listed_price<=0).any() or (frame.published_hours<=0).any():
        raise ValueError('Цена и часы курсов должны быть положительными')
    for r in frame.itertuples(index=False):
        if r.minutes_per_published_hour == r.minutes_per_published_hour: # not nan
            expected=float(r.listed_price)/(float(r.published_hours)*float(r.minutes_per_published_hour)/45)
            if not math.isclose(expected,float(r.price_per_45m),abs_tol=0.02):
                raise ValueError(f'Неверная ставка за 45 минут: {r.offer_id}')
        elif r.price_per_45m == r.price_per_45m:
            raise ValueError(f'Нет подтверждённой продолжительности часа: {r.offer_id}')
    return frame


def available_offers(frame: pd.DataFrame, market_id: str, program_id: str) -> pd.DataFrame:
    if market_id not in MARKETS or program_id not in PROGRAMS:
        raise KeyError('Выбор не входит в матрицу 5×5')
    scope=frame.market_scope.astype(str).str.split('|').apply(lambda vs: market_id in vs)
    result=frame.loc[scope & frame.program_id.eq(program_id)].copy()
    return result.sort_values(['benchmark_match','provider','listed_price']).reset_index(drop=True)


def public_price_evaluation(frame: pd.DataFrame,market_id: str,program_id: str) -> dict:
    offers=available_offers(frame,market_id,program_id)
    valid=offers.loc[(offers.benchmark_match=='DIRECT') & offers.price_per_45m.notna()].copy()
    valid=valid.drop_duplicates('provider',keep='first')
    values=valid.price_per_45m.tolist()
    count=len(values)
    currencies=offers.currency.dropna().unique().tolist()
    expected='KZT' if market_id in {'astana','almaty'} else 'RUB'
    if any(c!=expected for c in currencies):
        raise ValueError('Смешаны валюты в одном рынке')
    if count>=3:
        readiness='PRICE_BENCHMARK_AVAILABLE'
        advice='Можно сравнить медиану опубликованных цен и запустить проверку спроса. Не рекомендация открытия курса.'
    elif count==2:
        readiness='TWO_PRICE_QUOTES'
        advice='Можно показать диапазон двух цен. Для медианы нужна третья сопоставимая школа; спрос не подтверждён.'
    elif count==1:
        readiness='ONE_PRICE_QUOTE'
        advice='Показана цена одного предложения. Это не средняя цена рынка; необходима независимая выборка и проверка спроса.'
    else:
        readiness='NO_45_MIN_PRICE'
        advice='Есть предложения без подтверждённых 45-минутных часов либо цен нет. Запросить объём обучения и тариф.'
    return dict(market_id=market_id,program_id=program_id,currency=expected,offers=offers,
                comparable=valid,comparable_count=count,published_count=len(offers),
                min_price=round(min(values),2) if values else None,
                max_price=round(max(values),2) if values else None,
                median_price=round(median(values),2) if count>=3 else None,
                mean_price=round(mean(values),2) if count>=3 else None,
                price_readiness=readiness,provisional_action=advice,
                confirmed_paid_course_demand=False,
                launch_recommendation=None, # hard block: no proof of paid demand or internal budgets
                data_period='PUBLIC_QUOTES_OBSERVED_2026')


def coverage_25(frame:pd.DataFrame, markets=None)->pd.DataFrame:
    region_labels={'moscow':'Москва','astana':'Астана','kazan':'Казань','krasnoyarsk':'Красноярск','omsk':'Омск','spb':'Санкт-Петербург','novosibirsk':'Новосибирск','ekaterinburg':'Екатеринбург','nizhny_novgorod':'Нижний Новгород','almaty':'Алматы'}
    program_labels={'python':'Python','ds':'Data Science','ml':'Machine Learning','ai':'Artificial Intelligence','linux':'Linux'}
    rows=[]
    for market in (markets if markets is not None else MARKETS[:5]):
        for program in PROGRAMS:
            x=public_price_evaluation(frame,market,program)
            rows.append(dict(market_id=market,region=region_labels[market],program_id=program,
                             program=program_labels[program],currency=x['currency'],published_offers=x['published_count'],
                             comparable_45min_offers=x['comparable_count'],observed_min_per_45min=x['min_price'],
                             observed_max_per_45min=x['max_price'],observed_median_per_45min=x['median_price'],
                             price_readiness=x['price_readiness'],paid_course_demand_verified=False,
                             launch_recommendation='NOT_AVAILABLE',provisional_next_step=x['provisional_action'],
                             observation_date='2026-12-07',notes='Федеральный / общестрановой онлайн-прайс, не локальная цена; нет проверки платного спроса и доступности по региону'))
    return pd.DataFrame(rows)


def coverage_50(frame: pd.DataFrame) -> pd.DataFrame:
    """Complete 10×5 matrix. Market prices are supply-side NATIONAL proxies, not local demand."""
    out=coverage_25(frame, MARKETS)
    if len(out)!=50 or out.duplicated(['market_id','program_id']).any():
        raise ValueError('Ожидалось ровно 50 уникальных комбинаций')
    out['price_geography']='NATIONAL_ONLINE_PROXY_NOT_LOCAL'
    out['demand_status']='MISSING_VERIFIED_PAID_DEMAND'
    out['price_recommendation_status']=out['price_readiness'].map(lambda x:'PRELIMINARY_BENCHMARK_ONLY' if x=='PRICE_BENCHMARK_AVAILABLE' else 'INSUFFICIENT_COMPARABLE_OFFERS')
    # A nationwide price is not a city-specific recommendation. The old
    # preliminary_reference_price_per_45min field is kept for compatibility
    # but is deliberately empty unless city-specific comparable evidence exists.
    # City-affiliated institution evidence. No regional multiplier or fictional local tariff.
    evidence=load_regional_course_evidence()
    local=[local_course_evaluation(m, prog, evidence) for m,prog in zip(out.market_id,out.program_id)]
    out['local_price_status']=[x['local_price_status'] for x in local]
    out['local_qualified_count']=[x['local_qualified_count'] for x in local]
    out['local_observed_price_per_45min']=[x['local_observed_price_per_45m'] for x in local]
    out['local_median_per_45min']=[x['local_median_per_45m'] for x in local]
    out['local_provider_offers_count']=[x['local_provider_offers_count'] for x in local]
    out['local_evidence_notes']=[x['limitations'] for x in local]
    out['national_online_median_per_45min']=out['observed_median_per_45min']
    out['preliminary_reference_price_per_45min']=out['local_median_per_45min']
    out['price_geography']='CITY_TARIFF_REQUIRES_VERIFICATION'
    out['price_recommendation_status']=out['local_qualified_count'].map(lambda n: 'PRICE_HYPOTHESIS_ONLY' if n>=3 else 'INSUFFICIENT_DATA')
    out['observation_date']='2026-12-08'
    out['new_research_candidates']=[x['new_research_candidates'] for x in local]
    out['forecast_status']='INSUFFICIENT_DATA'
    out['decision']='НЕ УСТАНОВЛЕНО — недостаточно проверенных данных о спросе и затратах'
    return out


def local_python_evaluation(market_id: str) -> dict:
    """Local provider evidence is DISTINCT from national online prices.

    Single local quote is not a market price. Do not normalize FROM-prices,
    unknown hour durations, or incommensurable course formats.
    """
    if market_id not in MARKETS:
        raise KeyError(market_id)
    rows=pd.read_csv(DATA / 'python_local_offers_2026.csv',encoding='utf-8-sig')
    items=rows.loc[rows.market_id.eq(market_id)].copy()
    def per_ac_hour(r):
        if r.benchmark_match != 'DIRECT' or pd.isna(r.published_hours) or pd.isna(r.minutes_per_hour):
            return float('nan')
        return round(float(r.listed_price) / (float(r.published_hours)*float(r.minutes_per_hour)/45),2)
    items['price_per_45m']=items.apply(per_ac_hour,axis=1)
    values=items.price_per_45m.dropna().tolist()
    return {'offers':items,'local_qualified_count':len(values),
            'local_observed_price_per_45m':values[0] if len(values)==1 else None,
            'local_median_per_45m':round(median(values),2) if len(values)>=3 else None,
            'local_min_per_45m':min(values) if values else None,
            'local_max_per_45m':max(values) if values else None,
            'local_price_status':('LOCAL_3_PLUS_QUOTES' if len(values)>=3 else
                'LOCAL_2_QUOTES' if len(values)==2 else 'ONE_LOCAL_QUOTE_ONLY' if len(values)==1 else 'MISSING_COMPARABLE_LOCAL_PRICE')}


def load_regional_course_evidence(path: Path | None = None) -> pd.DataFrame:
    """City-affiliated providers and explicit national proxies; not claimed city-only prices."""
    path = path or (EXTERNAL_EVIDENCE if EXTERNAL_EVIDENCE.exists() else DATA / 'regional_course_evidence_2026.csv')
    frame = pd.read_csv(path, encoding='utf-8-sig', keep_default_na=False)
    expected={'evidence_id','market_id','program_id','provider','course','listed_price','currency',
              'published_hours','minutes_per_hour','delivery_mode','locality_evidence',
              'qualification','price_per_45m','price_year','observed_at','source_url','notes'}
    if diff:=expected-set(frame.columns):
        raise ValueError(f'Отсутствуют колонки региональных предложений: {sorted(diff)}')
    if frame.evidence_id.duplicated().any():
        raise ValueError('Повторяющийся evidence_id')
    if not frame.market_id.isin(MARKETS).all() or not frame.program_id.isin(PROGRAMS).all():
        raise ValueError('Неверные города или направления')
    if not frame.source_url.str.startswith(('https://','http://')).all():
        raise ValueError('Недействительная ссылка на источник')
    for key in ('listed_price','published_hours','minutes_per_hour','price_per_45m','reference_price_per_45m'):
        if key not in frame: continue
        frame[key]=pd.to_numeric(frame[key],errors='coerce')
    for r in frame.itertuples(index=False):
        if r.qualification=='DIRECT':
            if not (pd.notna(r.listed_price) and r.listed_price>0 and
                    pd.notna(r.published_hours) and r.published_hours>0 and
                    pd.notna(r.minutes_per_hour) and r.minutes_per_hour>0 and
                    pd.notna(r.price_per_45m) and r.delivery_mode=='ONLINE'):
                raise ValueError(f'Необоснованная прямая ставка {r.evidence_id}')
            calc=r.listed_price/r.published_hours*45/r.minutes_per_hour
            if not math.isclose(calc,r.price_per_45m,abs_tol=0.02):
                raise ValueError(f'Неверная цена за 45 минут {r.evidence_id}')
        elif pd.notna(r.price_per_45m):
            raise ValueError(f'Нельзя нормализовать несопоставимое предложение {r.evidence_id}')
    return frame


def local_course_evaluation(market_id: str, program_id: str, frame: pd.DataFrame | None = None) -> dict:
    if market_id not in MARKETS or program_id not in PROGRAMS:
        raise KeyError((market_id,program_id))
    if frame is None:frame=load_regional_course_evidence()
    offers=frame.loc[frame.market_id.eq(market_id) & frame.program_id.eq(program_id)].copy()
    # Provider address alone is not evidence of local retail terms.
    local=offers.loc[offers.locality_evidence.isin(('LOCAL_PROVIDER','LOCAL_PROVIDER_NATIONAL_ONLINE','PROVIDER_LOCAL_OFFLINE_OR_UNKNOWN','CITY_SPECIFIC','LOCAL_CITY_TARIFF'))].copy()
    eligible=offers.get('city_median_eligible',pd.Series('NO',index=offers.index)).eq('YES')
    qual=offers.loc[eligible & offers.locality_evidence.isin(('CITY_SPECIFIC','LOCAL_CITY_TARIFF')) & offers.qualification.eq('DIRECT') & offers.price_per_45m.notna()].copy()
    # Never pool distinct course segments; ambiguous multi-segment samples are not a median.
    if not qual.empty:
        if 'segment' not in qual or qual.segment.nunique()!=1 or qual.segment.iloc[0] in ('','UNCONFIRMED'):
            qual=qual.iloc[0:0]
        else:
            qual=qual.drop_duplicates('provider_key' if 'provider_key' in qual else 'provider')
    values=qual.price_per_45m.tolist()
    n=len(values)
    status='LOCAL_3_PLUS_QUOTES' if n>=3 else ('LOCAL_2_QUOTES' if n==2 else ('ONE_LOCAL_QUOTE_ONLY' if n==1 else 'MISSING_COMPARABLE_LOCAL_PRICE'))
    limitation='Нет подтверждённых сопоставимых городских тарифов; справочные и прежние ставки не подставляются.' if n==0 else f'{n} независимых подтверждённых ставок одного сегмента; спрос не подтверждён.'
    return dict(offers=offers,qualified=qual,local_provider_offers_count=len(local),local_qualified_count=n,
                local_observed_price_per_45m=round(values[0],2) if n==1 else None,
                local_median_per_45m=round(median(values),2) if n>=3 else None,
                local_min_per_45m=min(values) if values else None,
                local_max_per_45m=max(values) if values else None,
                local_price_status=status,limitations=limitation,
                new_research_candidates=int(offers.evidence_id.str.startswith('WEB26-').sum()))


def evidence_file_status() -> dict:
    """Explain what local CSV inputs really drive the calculation."""
    src = EXTERNAL_EVIDENCE if EXTERNAL_EVIDENCE.exists() else DATA / 'regional_course_evidence_2026.csv'
    return {
        'source': str(src),
        'external_sources_active': EXTERNAL_EVIDENCE.exists(),
        'coverage_is_read_only': EXTERNAL_COVERAGE.exists(),
        'coverage_note': 'EDUTECH_REGIONAL_RESEARCH_50_COVERAGE.csv — рассчитанный отчёт; изменение строк не меняет цены. Источники цен — файл SOURCES.csv.'
    }
