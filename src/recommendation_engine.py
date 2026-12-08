"""Объяснения и ссылки для конкретной строки решения."""
import json

import pandas as pd

from src.decision_model import LOCAL_BASES, MISSING
from src.utils import number


def explain(row, policy):
    sections = {key: [] for key in ('advantages', 'risks', 'recommendations')}
    evidence = {}

    def add(section, text, *sources):
        sections[section].append(text)
        evidence[text] = list(dict.fromkeys(link for group in sources
                                            for link in group.split('|') if link))

    price = row.price_sources
    labor = row.peer_sources or row.vacancy_source
    if pd.notna(row.price_per_academic_hour):
        if row.price_basis in LOCAL_BASES:
            add('advantages', f'Цену публикует {row.price_providers}.' if row.comparable_offers_count == 1
                else f'Цены публикуют организации города ({row.comparable_offers_count}).', price)
        else:
            add('risks', 'Для города доступен только общероссийский ценовой ориентир.', price,
                'data/market_proxy/price_selection.csv')
            add('recommendations', 'Запросить у провайдеров города ставки для того же формата и объёма обучения.', price)
        if row.comparable_offers_count == 1:
            add('risks', 'Цена основана на предложении одной организации.', price)
        elif row.min_price < row.max_price:
            add('risks', f'Наблюдаемые ставки различаются от {number(row.min_price)} до {number(row.max_price)} ₽ за 45 минут.', price)
    else:
        add('risks', 'Нет сопоставимой ставки за 45 минут.', 'data/market_proxy/price_selection.csv')
        add('recommendations', 'Уточнить полный тариф и продолжительность занятий.', 'data/market_proxy/price_selection.csv')

    if pd.isna(row.vacancy_count):
        query = f' «{row.vacancy_query}»' if row.vacancy_query else ''
        add('risks', f'В срезе нет свежего результата городского запроса{query}.',
            row.vacancy_source, 'data/market_proxy/v8_vacancy_snapshots.csv')
        add('recommendations', 'Повторить запрос HH.ru в тех же городах в один период.',
            row.vacancy_source, 'data/market_proxy/v8_vacancy_snapshots.csv')
    elif row.labor_demand_status == MISSING:
        add('risks', 'Сопоставимого ряда плотностей для сравнения городов недостаточно.', labor,
            'data/market_proxy/v8_vacancy_snapshots.csv')
        add('recommendations', 'Сверить запросы, даты и численность населения сравниваемых городов.', labor)
    else:
        section = 'risks' if row.labor_demand_status == 'Ниже медианы' else 'advantages'
        if row.vacancy_count > 0 or section == 'risks':
            position = f' Место по плотности — {int(row.labor_rank)}.' if pd.notna(row.labor_rank) else ''
            add(section, f'Плотность выдачи — {number(row.vacancies_per_100k)} на 100 тыс. жителей. '
                f'{row.labor_demand_status} среди {row.peer_count} городов для этого запроса.{position}', labor)
        if row.peer_count == policy.min_peer_cities and row.peer_count < 5:
            add('risks', f'Сопоставимы только {row.peer_count} города из пяти. Это минимальный охват по правилам пилота.',
                labor, 'data/market_proxy/v8_vacancy_snapshots.csv')
        if row.vacancy_count == 0:
            add('risks', f'На дату среза запрос «{row.vacancy_query}» дал пустую выдачу.', row.vacancy_source)
            add('recommendations', 'Проверить устойчивость пустой выдачи повторным наблюдением.', row.vacancy_source)

    if pd.notna(row.free_alternatives_count) and row.free_alternatives_count > 0:
        add('risks', f'В выборке есть бесплатные альтернативы ({int(row.free_alternatives_count)}).', row.free_sources)
        add('recommendations', 'Сверить условия доступа и предложить практику, за которую аудитория готова платить.', row.free_sources)
    if pd.isna(row.detected_providers_count):
        add('risks', 'В активном реестре нет подходящих карточек конкурентов по городу.', 'data/market_proxy/v8_web_offers.csv', 'data/EDUTECH_REGIONAL_RESEARCH_SOURCES.csv')
        add('recommendations', 'Дополнить подборку предложениями городских провайдеров.', 'data/market_proxy/v8_web_offers.csv')
    if row.skill_source and pd.notna(row.skill_value) and row.skill_value > 0:
        unit = 'раза' if row.skill_unit == 'раз' and row.skill_value % 1 else row.skill_unit
        add('advantages', f'Россия, {row.skill_period}. {row.skill_indicator} — {number(row.skill_value)} {unit}.', row.skill_source)
    if row.decision_status in {'PRIORITY_PILOT', 'CONDITIONAL_PILOT'}:
        action = 'Провести пилотный набор' if row.decision_status == 'PRIORITY_PILOT' else 'Проверить готовность платить на пробной регистрации'
        add('recommendations', f'{action} с ориентиром {number(row.price_per_academic_hour)} ₽ за академический час.', price, labor)
    elif row.decision_status == 'LOW_PRIORITY':
        add('recommendations', 'Перед вложениями проверить интерес к программе интервью с местными работодателями.', labor)
    return {**{k: '\n'.join(v) for k, v in sections.items()},
            'argument_sources': json.dumps(evidence, ensure_ascii=False)}
