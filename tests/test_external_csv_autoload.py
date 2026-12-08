from pathlib import Path
import pandas as pd
from src import public_market_2026 as m


def test_user_sources_file_is_loaded_from_data(monkeypatch, tmp_path):
    user_file=tmp_path / 'EDUTECH_REGIONAL_RESEARCH_SOURCES.csv'
    original=m.DATA / 'regional_course_evidence_2026.csv'
    frame=pd.read_csv(original,encoding='utf-8-sig',keep_default_na=False)
    selected=frame.iloc[:1].copy()
    selected.to_csv(user_file,index=False,encoding='utf-8-sig')
    monkeypatch.setattr(m,'EXTERNAL_EVIDENCE',user_file)
    assert len(m.load_regional_course_evidence())==1
    assert m.evidence_file_status()['external_sources_active']


def test_coverage_csv_is_not_input():
    assert 'EDUTECH_REGIONAL_RESEARCH_50_COVERAGE.csv' not in m.load_regional_course_evidence.__code__.co_consts
