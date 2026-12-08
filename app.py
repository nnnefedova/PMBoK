"""EDUTECH V9. Представление управленческих решений для образовательного пилота."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse
import pandas as pd
import streamlit as st

from src.pilot_25 import (
    load_pilot_data, region_facts, research_offers,
    supporting_context, demand_observations,
)
from src.public_market_2026 import (
    coverage_50, local_course_evaluation, evidence_file_status,
)
from src.market_proxy import (
    load_proxy_data, estimate_price, estimate_demand,
    ACTIVE_MARKETS, v8_evidence,
)

from src.decision_model import DECISIONS, MISSING
from src.market_analysis import COURSES, build_decisions, for_pair
from src.utils import number

st.set_page_config(page_title='EDUTECH — аналитика рынка', page_icon='📊', layout='wide')

PRICE_LABELS = {
    'LOCAL_MEDIAN': 'Местная медиана',
    'LOCAL_SMALL_SAMPLE': 'Местная цена (малая выборка)',
    'CITY_PROVIDER_REFERENCE': 'Цена городского провайдера',
    'NATIONAL_ONLINE_REFERENCE': 'Общероссийская цена',
    'CONDITIONAL_HOUR_UNIT': 'Условный расчёт',
    'NO_REFERENCE': 'Нет данных',
}
PRICE_EXPLANATIONS = {
    'LOCAL_MEDIAN': 'Медиана независимых сопоставимых местных тарифов.',
    'LOCAL_SMALL_SAMPLE': 'Найдено менее трёх местных ставок.',
    'CITY_PROVIDER_REFERENCE': 'Онлайн-цена организации из выбранного города; не обязательно отдельный городской тариф.',
    'NATIONAL_ONLINE_REFERENCE': 'Местной ставки нет: показан общероссийский онлайн-ориентир.',
    'CONDITIONAL_HOUR_UNIT': 'Длительность часа неизвестна; цена зависит от принятого допущения.',
    'NO_REFERENCE': 'Подходящих ценовых наблюдений нет.',
}
SCOPE_LABELS = {
    'CITY_TARIFF': 'Местный тариф', 'CITY_AFFILIATED_ONLINE': 'Городской провайдер',
    'NATIONAL_ONLINE': 'Общероссийский онлайн', 'CONDITIONAL_45_60_MIN': 'Условный расчёт',
}
HISTORICAL_MARKETS = {'moscow', 'astana', 'kazan', 'krasnoyarsk', 'omsk'}

STYLE = """
<style>
.block-container {max-width: 1200px; padding-top: 2.4rem; padding-bottom: 3rem;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stMetric"] {border: 1px solid rgba(123,139,160,.28); border-radius: 16px;
  padding: 1.15rem 1.25rem; min-height: 116px; background: rgba(130,150,185,.055);}
[data-testid="stMetricLabel"] p {font-size: .95rem; font-weight: 600;}
[data-testid="stMetricValue"] {font-size: clamp(1.65rem, 3.2vw, 2.65rem); font-weight: 700;
  letter-spacing: -.035em; font-variant-numeric: tabular-nums;}
[data-testid="stMetricValue"] > div {white-space: normal; overflow-wrap: anywhere;}
/* The three launch summary cards are above the analysis tabs. */
[data-testid="stMetricValue"]:not([data-testid="stTabs"] *) {
  font-size: clamp(1.125rem, 2vw, 1.5rem); line-height: 1.3; letter-spacing: normal;
}
[data-testid="stMetricValue"]:not([data-testid="stTabs"] *) :is(div, p) {
  font-size: inherit; line-height: inherit; white-space: normal;
  overflow-wrap: anywhere; overflow: visible; text-overflow: clip;
}
[data-testid="stTabs"] [role="tab"] {font-size: 1rem; font-weight: 600; padding: 0.65rem 0.9rem;}
[data-testid="stTabs"] [data-baseweb="tab-list"] {gap: .4rem;}
[data-testid="stExpander"] {border-radius: 12px;}
[data-testid="stSelectbox"] label p {font-size: 1rem; font-weight: 600;}
[data-testid="stDownloadButton"] button {border-radius: 9px;}
h1 {letter-spacing: -.045em; padding-bottom: .15rem !important;}
h1, h2, h3 {color: #173359; letter-spacing: -.025em;}
.verdict {padding: .8rem 1rem; border-radius: .65rem; font-weight: 650; font-size: 1.18rem;}
.edutech-lead {font-size: 1.06rem; line-height: 1.55; opacity: .8; margin: 0 0 .4rem;}
@media (max-width: 640px) {
  .block-container {padding: 1.3rem 1rem 2rem;}
  [data-testid="stMetric"] {min-height: 0; padding: .8rem 1rem;}
  [data-testid="stTabs"] [role="tab"] {padding: .5rem;}
}
</style>
"""

@st.cache_data(show_spinner=False, ttl=600)
def dataset():
    proxies = load_proxy_data()
    evidence = v8_evidence(require_complete=False)
    strict = coverage_50(proxies['public'])
    return load_pilot_data(), proxies, evidence, build_decisions(proxies, evidence), strict.loc[strict.market_id.isin(ACTIVE_MARKETS)]


def money(x, currency='RUB'):
    if x is None or pd.isna(x):
        return MISSING
    formatted = f'{float(x):,.2f}'.replace(',', ' ').replace('.', ',')
    if formatted.endswith(',00'):
        formatted = formatted[:-3]
    return formatted + (' ₽' if currency == 'RUB' else ' ₸')


def safe_frame(df, cols):
    names = [k for k in cols if k in df.columns]
    return df.loc[:, names].rename(columns={k: cols[k] for k in names})


def table(df, cols, empty='Нет данных для выбранного сочетания.'):
    if df.empty:
        st.write(empty)
        return
    show = safe_frame(df, cols)
    config = {}
    for col in show.columns:
        if 'Источник' in col or 'Первоисточник' in col:
            config[col] = st.column_config.LinkColumn(col, display_text='Открыть')
    st.dataframe(show, hide_index=True, use_container_width=True, column_config=config)


def csv_button(label, df, filename):
    st.download_button(label, df.to_csv(index=False).encode('utf-8-sig'),
                       file_name=filename, mime='text/csv')


def source_link(label, url):
    if isinstance(url, str) and url.startswith(('https://', 'http://')):
        st.markdown(f'[{label}]({url})')


def vacancy_value(row):
    if row is not None and row.status == 'RECENT_INDEXED_SNAPSHOT':
        x = pd.to_numeric(row.query_count, errors='coerce')
        if pd.notna(x):
            return f'{int(x):,}'.replace(',', ' ')
    return MISSING


def prices_panel(price, proxies, region, course, web_offers):
    st.subheader('Из чего складывается цена')
    st.write(PRICE_EXPLANATIONS.get(price['price_basis'], price['price_limitations']))
    if price['price_low'] is not None:
        low, high = price['price_low'], price['price_high']
        if low != high:
            st.write(f"**Диапазон:** {money(low, price['currency'])} — {money(high, price['currency'])} за ак. час")
        else:
            st.write('**В выборке одна ставка или совпадающие ставки.**')
    st.write(f"**Сегмент:** {price['price_segment']} · **Провайдеров:** {price['price_sample_n']}")
    obs = pd.DataFrame(price['price_observations'])
    if not obs.empty:
        obs = obs.copy()
        obs['scope'] = obs['scope'].map(SCOPE_LABELS).fillna(obs['scope'])
        table(obs, {'provider':'Провайдер', 'course':'Программа', 'price':'₽ за 45 минут',
                    'academic_hours':'Длительность, ак. ч.', 'scope':'География', 'observed':'Дата',
                    'rate_basis':'База часов', 'url':'Источник', 'additional_source':'Источник 2',
                    'notes':'Ограничения'})
        csv_button('Скачать ценовую выборку', obs, f'price_sample_{region}_{course}.csv')
    found = web_offers.loc[web_offers.market_id.eq(region) & web_offers.program_id.eq(course)]
    st.write(f'**Карточки исследования V8 ({len(found)})**')
    st.write('Включены и альтернативные программы, которые не используются в расчёте цены.')
    table(found, {'provider':'Провайдер','course':'Курс','listed_price':'Цена курса',
                  'published_hours':'Часы','price_per_45m':'Ставка / 45 мин',
                  'delivery_mode':'Формат','status':'Статус','source_url':'Источник'})
    if not found.empty:
        csv_button('Скачать все найденные предложения', found, f'competitors_{region}_{course}.csv')
    st.markdown('**Проверка местных тарифов**')
    loc = local_course_evaluation(region, course, proxies['regional'])
    n = loc['local_qualified_count']
    st.write(f'**Подтверждённых сопоставимых местных ставок: {n}**')
    if loc['local_median_per_45m'] is not None:
        st.write('Медиана: ' + money(loc['local_median_per_45m'], price['currency']))
    elif loc['local_observed_price_per_45m'] is not None:
        st.write('Наблюдаемая ставка: ' + money(loc['local_observed_price_per_45m'], price['currency']))
    elif n == 2:
        st.write(f"Диапазон: {money(loc['local_min_per_45m'], price['currency'])} — {money(loc['local_max_per_45m'], price['currency'])}")
    else:
        st.write('Местный тариф не подтверждён.')
    st.write(loc['limitations'])
    st.write('Онлайн-цена организации из города может быть одинаковой для всей страны.')
    local_offers = loc['offers']
    table(local_offers, {'provider':'Провайдер','course':'Программа','listed_price':'Полная цена',
                        'published_hours':'Часы','price_per_45m':'Местная ставка',
                        'reference_price_per_45m':'Справочная ставка','evidence_status':'Статус',
                        'qualification':'Сопоставимость','source_url':'Источник','notes':'Ограничения'})
    csv_button('Скачать региональные предложения', local_offers, f'regional_offers_2026_{region}_{course}.csv')


def demand_panel(potential, vr, history, region, course):
    st.subheader('Рынок труда и аудитория')
    a, b = st.columns(2)
    with a:
        st.metric('Население города', number(potential['population']))
        st.write(f"Данные: {potential['population_date']}")
        source_link('Источник численности населения', potential['population_source'])
    with b:
        st.metric('Вакансии по запросу hh.ru', vacancy_value(vr))
        if vr is not None:
            st.write(f'Запрос: {vr.query}')
            source_link('Открыть поиск вакансий', vr.source_url)
    st.write('**Востребованность навыка в России**')
    if pd.notna(potential['skill_value']):
        st.write(f"{potential['skill_indicator']}: **{potential['skill_value']:g} {potential['skill_unit']}** ({potential['skill_period']})")
    else:
        st.write(MISSING)
    source_link('Источник показателя', potential['skill_source'])
    if potential['city_skill_value'] is not None:
        st.write(f"**Территориальный показатель ({potential['city_skill_geography']}):** "
                 f"{potential['city_skill_indicator']} — {potential['city_skill_value']:g} {potential['city_skill_unit']} ({potential['city_skill_period']}).")
        source_link('Источник территориального показателя', potential['city_skill_source'])
    else:
        st.write('Отдельной статистики по навыку для города нет.')
    if potential['city_it_share'] is not None:
        st.write(f"Доля IT-вакансий города в выборке: {potential['city_it_share']:g}% ({potential['city_it_scope']}, {potential['city_it_period']}).")
        source_link('Источник регионального IT-показателя', potential['city_it_source'])
    st.caption(potential['skill_limitations'])
    if potential['city_skill_value'] is not None:
        st.caption(potential['city_skill_limitations'])
    st.markdown('**Дополнительная региональная статистика за 2025 год**')
    if region in HISTORICAL_MARKETS:
        for title, df in [('Региональные показатели', region_facts(history, region)),
                          ('IT-рынок', supporting_context(history, region, 'industry_indicators')),
                          ('Расходы на образование', supporting_context(history, region, 'education_spending'))]:
            st.write('**' + title + '**')
            table(df, {'indicator':'Показатель','value':'Значение','unit':'Единица',
                       'geography':'География','period':'Период','url':'Источник','interpretation':'Ограничение'})
        observed = demand_observations(history, region, course)
        if not observed.empty:
            st.dataframe(observed, hide_index=True, use_container_width=True)
    else:
        st.write('В исторической базе нет отдельных данных по этому городу.')


COLORS = {'PRIORITY_PILOT': ('#dbefdf', '#185734'), 'CONDITIONAL_PILOT': ('#fff1c4', '#694900'),
          'LOW_PRIORITY': ('#fbe1dc', '#842d24'), 'INSUFFICIENT_DATA': ('#e9edf1', '#394957')}


def comparison_table(rows, dimension):
    show = rows.copy()
    show['decision_status'] = show.decision_status.map(DECISIONS)
    show['price_basis'] = show.price_basis.map(PRICE_LABELS)
    cols = {dimension: 'Город' if dimension == 'city' else 'Направление',
            'decision_status': 'Решение', 'price_per_academic_hour': '₽ за 45 минут',
            'price_basis': 'География цены', 'data_quality': 'Качество данных'}
    if dimension == 'city':
        cols.update(labor_demand_status='Плотность относительно медианы', vacancies_per_100k='На 100 тыс. жителей',
                    vacancy_count='Результатов HH.ru', market_size_index='Относительный размер рынка')
    cols.update(advantages='Преимущества', risks='Риски')
    for field in ('price_per_academic_hour', 'vacancies_per_100k', 'vacancy_count', 'market_size_index'):
        if field in cols and show[field].isna().any():
            show[field] = show[field].map(number)
    table(show, cols)


def comparison_panel(matrix, region, course):
    cities = matrix.loc[matrix.program_id.eq(course)]
    programs = matrix.loc[matrix.market_id.eq(region)]
    st.subheader(f'Города для курса {cities.course.iloc[0]}')
    first = cities.loc[cities.decision_status.eq('PRIORITY_PILOT'), 'city']
    if not first.empty:
        st.write('Приоритетный пилот — ' + ', '.join(first) + '.')
    else:
        st.write('По имеющимся данным приоритетный город не выделен.')
    comparison_table(cities, 'city')
    comparable = cities.loc[cities.peer_count.notna(), ['city', 'vacancies_per_100k']]
    if not comparable.empty:
        st.write('Результаты одного запроса HH.ru на 100 тыс. жителей')
        st.bar_chart(comparable.rename(columns={'city': 'Город', 'vacancies_per_100k': 'На 100 тыс. жителей'}),
                     x='Город', y='На 100 тыс. жителей', color='#396785')
    else:
        st.caption('Для диаграммы недостаточно сопоставимых городских срезов.')
    st.subheader(f'Направления для города {programs.city.iloc[0]}')
    for code, label in [('PRIORITY_PILOT', 'Проверить в первую очередь'), ('CONDITIONAL_PILOT', 'Проверить после уточнения условий')]:
        names = programs.loc[programs.decision_status.eq(code), 'course']
        if not names.empty:
            st.write(f'{label} — {", ".join(names)}.')
    st.caption('У каждого направления свой поисковый запрос. Общий рейтинг профессий по числу вакансий построить нельзя.')
    comparison_table(programs, 'course')
    rates = programs.loc[programs.price_per_academic_hour.notna(), ['course', 'price_per_academic_hour']]
    if not rates.empty:
        st.write('Ценовые ориентиры по направлениям')
        st.bar_chart(rates.rename(columns={'course': 'Направление', 'price_per_academic_hour': '₽ за 45 минут'}),
                     x='Направление', y='₽ за 45 минут', color='#396785')
    csv_button('Скачать 25 управленческих решений', matrix, 'market_decisions_25.csv')


def decision_panel(row):
    st.subheader('Почему запускать')
    bg, fg = COLORS[row.decision_status]
    st.markdown(f'<p class="verdict" style="background:{bg};color:{fg}">{DECISIONS[row.decision_status]}</p>',
                unsafe_allow_html=True)
    for col, title, field in zip(st.columns(3), ('Преимущества', 'Риски', 'Следующие действия'),
                                 ('advantages', 'risks', 'recommendations')):
        with col:
            st.markdown(f'**{title}**')
            messages = row[field].splitlines()
            st.markdown('\n'.join(f'- {text}' for text in messages) or MISSING)


def evidence_panel(row):
    with st.expander('Основания выводов и ссылки'):
        for argument, sources in json.loads(row.argument_sources).items():
            st.write(argument)
            references = [f'[{urlparse(s).netloc}]({s})' if s.startswith('http') else f'`{s}`'
                          for s in sources]
            st.markdown(' · '.join(references))
    with st.expander('Правила расчёта и ограничения'):
        st.markdown((Path(__file__).parent / 'docs/decision_methodology.md').read_text(encoding='utf-8'))


def market_panel(row):
    st.subheader('Востребованность навыка')
    a, b, c = st.columns(3)
    a.metric('Результаты поиска HH.ru', number(row.vacancy_count))
    b.metric('Вакансии на 100 тыс. жителей', number(row.vacancies_per_100k))
    c.metric('Относительный размер рынка', number(row.market_size_index))
    if row.vacancy_query:
        st.write(f'Запрос «{row.vacancy_query}» · {row.observation_date}.')
    st.caption('База относительного размера рынка — Москва, 100.')
    st.write(f'Плотность относительно других городов — {row.labor_demand_status.lower()}.')
    st.caption('Вакансии характеризуют рынок труда. Готовность слушателей оплатить курс требует отдельной проверки.')
    st.subheader('Конкурентная среда')
    a, b, c = st.columns(3)
    a.metric('Обнаружено организаций', number(row.detected_providers_count))
    b.metric('Платные предложения', number(row.paid_offers_count))
    c.metric('Бесплатные альтернативы', number(row.free_alternatives_count))
    st.caption('Покрытие городских карточек исследования, включая сетевые предложения и смежные программы.')
    st.write(f'Сопоставимых онлайн-программ в ценовой выборке — {row.comparable_offers_count}. '
             f'Продолжительность в академических часах — {number(row.min_academic_hours)}'
             + (f'–{number(row.max_academic_hours)}' if row.min_academic_hours != row.max_academic_hours
                and pd.notna(row.max_academic_hours) else '') + '.')
    st.write(f'**Качество данных** · {row.data_quality}')


def main():
    st.markdown(STYLE, unsafe_allow_html=True)
    st.title('EDUTECH V9')
    st.write('Выбор рынка для пилотного онлайн-курса · Студенты и взрослые')
    a, b = st.columns(2)
    region = a.selectbox('Город', list(ACTIVE_MARKETS), index=None, placeholder='Выберите город',
                         format_func=ACTIVE_MARKETS.__getitem__, key='selected_city')
    course = b.selectbox('Курс', list(COURSES), index=None, placeholder='Выберите курс',
                         format_func=COURSES.__getitem__, key='selected_course')
    checked = st.button('Проверить', type='primary',
                        disabled=region is None or course is None,
                        help='Перечитать данные проекта и проверить рекомендацию для выбранного города и курса.')
    selection = (region, course)
    if st.session_state.get('segment') != selection:
        st.session_state.pop('segment', None)
        st.session_state.pop('displayed_decision', None)
    if not checked and 'segment' not in st.session_state:
        return
    if checked:
        dataset.clear()
    try:
        history, proxies, (web, vacancies), matrix, strict = dataset()
    except (OSError, ValueError, KeyError) as err:
        st.error(f'Не удалось загрузить исследование. {err}')
        return
    row = for_pair(matrix, region, course).iloc[0]
    if checked:
        previous = st.session_state.get('displayed_decision')
        message = 'Проверка завершена'
        if st.session_state.get('segment') == selection and previous is not None:
            message = 'Решение подтверждено' if previous == row.decision_status else 'Решение изменилось'
        st.success(f'{message}. {row.city} · {row.course} — {DECISIONS[row.decision_status]}.')
    st.session_state['segment'] = selection
    st.session_state['displayed_decision'] = row.decision_status
    a, b, c = st.columns(3)
    a.metric('Что запускать', row.course)
    b.metric('Где запускать', row.city)
    if pd.notna(row.labor_rank):
        b.caption(f'{row.labor_rank}-е место по плотности вакансий среди {row.peer_count} сопоставимых городов.')
    else:
        b.caption('Позиция среди городов не определена.')
    c.metric('По какой цене', money(row.price_per_academic_hour))
    c.caption(f'{PRICE_LABELS[row.price_basis]} · за 45 минут')
    if pd.notna(row.min_price):
        bounds = money(row.min_price) if row.min_price == row.max_price else f'{money(row.min_price)} – {money(row.max_price)}'
        c.write(f'Границы выборки · {bounds}')
        c.caption(row.price_providers)
    decision_panel(row)
    market, compare, sources = st.tabs(['Анализ рынка', 'Сравнение городов и курсов', 'Источники и методика'])
    with market:
        market_panel(row)
    with compare:
        comparison_panel(matrix, region, course)
    with sources:
        evidence_panel(row)
        with st.expander('Исследования навыков и демография'):
            snapshot = for_pair(vacancies, region, course)
            demand_panel(estimate_demand(proxies, region, course), None if snapshot.empty else snapshot.iloc[0],
                         history, region, course)
        with st.expander('Ценовые наблюдения и карточки конкурентов'):
            prices_panel(estimate_price(proxies, region, course), proxies, region, course, web)
        with st.expander('Исторические предложения и строгая проверка тарифов'):
            historical = research_offers(history, region, course) if region in HISTORICAL_MARKETS else pd.DataFrame()
            table(historical, {'organization':'Организация', 'course':'Курс', 'full_price':'Полная цена',
                               'tariff_year':'Год тарифа', 'verification_status':'Исходный статус', 'url':'Источник'})
            if not historical.empty:
                csv_button('Скачать историю 2025', historical, f'historical_2025_{region}_{course}.csv')
            csv_button('Скачать проверку местных тарифов', strict,
                       'coverage_local_offers_2026.csv')
            st.caption(evidence_file_status()['coverage_note'])


if __name__ == '__main__':
    main()
