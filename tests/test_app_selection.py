from pathlib import Path

import pytest
pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest


def test_analysis_updates_for_selected_market_and_course():
    app_path = Path(__file__).resolve().parents[1] / 'app.py'
    app = AppTest.from_file(str(app_path)).run()

    assert not app.exception
    assert all(field.value is None for field in app.selectbox)
    assert app.button[0].disabled
    assert not app.metric and not app.tabs and not app.dataframe
    assert not app.get('download_button')

    app.selectbox[0].set_value('ekaterinburg').run()
    assert app.button[0].disabled and not app.metric
    app.selectbox[1].set_value('linux').run()
    assert not app.button[0].disabled
    assert not app.metric and not app.tabs
    app.button[0].click().run()

    assert not app.exception
    assert app.session_state['segment'] == ('ekaterinburg', 'linux')
    assert any(m.label == 'По какой цене' for m in app.metric)
    assert any(m.label == 'Относительный размер рынка' for m in app.metric)
    assert any(m.label == 'Результаты поиска HH.ru' for m in app.metric)
    assert [tab.label for tab in app.tabs] == [
        'Анализ рынка',
        'Сравнение городов и курсов',
        'Источники и методика',
    ]
    app.run()
    assert app.metric
    for field, other in [(0, 'kazan'), (1, 'python')]:
        previous = app.selectbox[field].value
        app.selectbox[field].set_value(other).run()
        assert not app.metric and not app.tabs and not app.success
        app.selectbox[field].set_value(previous).run()
        assert not app.metric and not app.get('download_button')
        app.button[0].click().run()
        assert app.metric


def test_check_button_reloads_selected_market(monkeypatch):
    from src import market_proxy

    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=20).run()
    app.selectbox[0].set_value('kazan')
    app.selectbox[1].set_value('ds')
    app.run()
    assert app.button[0].label == 'Проверить'
    app.button[0].click().run()
    assert 'Проверка завершена. Казань · Data Science' in app.success[0].value
    app.button[0].click().run()
    assert 'Решение подтверждено. Казань · Data Science' in app.success[0].value

    load_evidence = market_proxy.v8_evidence

    def missing_snapshot(**kwargs):
        web, vacancies = load_evidence(**kwargs)
        keep = ~(vacancies.market_id.eq('kazan') & vacancies.program_id.eq('ds'))
        return web, vacancies.loc[keep]

    with monkeypatch.context() as patch:
        patch.setattr(market_proxy, 'v8_evidence', missing_snapshot)
        app.button[0].click().run()
        assert not app.exception
        assert 'Решение изменилось. Казань · Data Science — Недостаточно данных' in app.success[0].value
    app.button[0].click().run()
    assert app.session_state['displayed_decision'] == 'LOW_PRIORITY'


def test_v9_all_selections_comparisons_and_download():
    import pandas as pd
    from src.decision_model import DECISIONS
    from src.market_analysis import EXPORT

    matrix = pd.read_csv(EXPORT)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=20).run()
    for row in matrix.itertuples():
        app.selectbox[0].set_value(row.market_id)
        app.selectbox[1].set_value(row.program_id)
        app.run()
        app.button[0].click().run()
        assert not app.exception
        metrics = {m.label: m.value for m in app.metric}
        assert metrics['Что запускать'] == row.course and metrics['Где запускать'] == row.city
        assert '₽' in metrics['По какой цене']
        expected_count = 'Недостаточно данных' if pd.isna(row.vacancy_count) else f'{int(row.vacancy_count):,}'.replace(',', ' ')
        assert metrics['Результаты поиска HH.ru'] == expected_count
        assert any(DECISIONS[row.decision_status] in m.value and 'class="verdict"' in m.value for m in app.markdown)
        cities, courses = [t.value for t in app.tabs[1].dataframe]
        assert len(cities) == len(courses) == 5
        assert row.city in set(cities['Город']) and row.course in set(courses['Направление'])
        assert 'Результатов HH.ru' not in courses
        assert any(b.label == 'Скачать 25 управленческих решений' for b in app.get('download_button'))
