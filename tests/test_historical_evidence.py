from datetime import date

import pandas as pd
import pytest

from src import market_data
from src.recommendation import assess


PILOT = ('RU-OMS', 'P01', 'Школьники', 'Очно', 'RUB')
TODAY = date(2026, 12, 2)


@pytest.fixture
def historical_evidence(monkeypatch, tmp_path):
    """Use only the example fixture rows to exercise mode isolation."""
    historical = tmp_path / '2025'
    historical.mkdir()
    for name, (filename, columns) in market_data.FILES.items():
        frame, rejected = market_data.load_evidence(name, demo=True)
        assert not rejected
        frame = market_data.scoped(frame, *PILOT[:4])
        frame['status'] = 'VERIFIED'
        frame['observed_at'] = '2025-01-12'
        if name in ('offers', 'factors'):
            frame['source_url'] = 'https://example.org/historical-fixture'
        if name == 'costs':
            frame['source_ref'] = 'TEST-ONLY-APPROVED-PROFILE'
        frame.to_csv(historical / filename, index=False)
        pd.DataFrame(columns=columns).to_csv(tmp_path / filename, index=False)
    monkeypatch.setattr(market_data, 'EVIDENCE', tmp_path)
    return historical


def test_completed_historical_year_respects_sources_and_bypasses_rolling_age(historical_evidence):
    historical = assess(*PILOT, today=TODAY, analysis_year=2025)
    assert historical['analysis_year'] == 2025
    assert historical['decision'] == 'RECOMMENDED_FOR_PILOT'
    assert historical['market']['provider_count'] == 3
    assert historical['financial']['recommended_per_hour'] == pytest.approx(1000)
    assert not historical['rejected']

    current = assess(*PILOT, today=TODAY)
    assert current['decision'] == 'INSUFFICIENT_DATA'
    assert current['market']['provider_count'] == 0

    demo = assess(*PILOT, today=TODAY, demo=True)
    assert demo['decision'] == 'DEMO_ONLY'
    assert demo['analysis_year'] is None


def test_recent_archive_rows_do_not_enter_current_mode(historical_evidence):
    file = historical_evidence / 'price_offers.csv'
    offers = pd.read_csv(file)
    offers['observed_at'] = '2025-12-28'
    offers.to_csv(file, index=False)

    assert assess(*PILOT, today=TODAY)['market']['provider_count'] == 0
    assert assess(*PILOT, today=TODAY, analysis_year=2025)['market']['provider_count'] == 3


def test_historical_mode_rejects_wrong_year_and_missing_source(historical_evidence):
    file = historical_evidence / 'price_offers.csv'
    offers = pd.read_csv(file)
    offers.loc[0, 'observed_at'] = '2026-01-12'
    offers.loc[1, 'source_url'] = ''
    offers.to_csv(file, index=False)

    result = assess(*PILOT, today=TODAY, analysis_year=2025)
    assert result['decision'] == 'INSUFFICIENT_DATA'
    assert result['market']['provider_count'] == 1
    assert result['financial']['recommended_per_hour'] is None
    assert any('outside historical analysis year' in reason for reason in result['rejected'])
    assert any('missing public source_url' in reason for reason in result['rejected'])


def test_multiple_offers_from_same_provider_do_not_pass_gate(historical_evidence):
    file = historical_evidence / 'price_offers.csv'
    offers = pd.read_csv(file)
    offers['provider'] = ['Тестовая школа', ' тестовая  ШКОЛА ', 'Тестовая школа']
    offers.to_csv(file, index=False)

    result = assess(*PILOT, today=TODAY, analysis_year=2025)
    assert result['market']['comparable_count'] == 3
    assert result['market']['provider_count'] == 1
    assert result['decision'] == 'INSUFFICIENT_DATA'
    assert result['financial']['recommended_per_hour'] is None


@pytest.mark.parametrize('kwargs', [{'demo': True, 'analysis_year': 2025}, {'analysis_year': 2026}])
def test_historical_mode_requires_verified_data_for_closed_year(kwargs):
    with pytest.raises(ValueError, match='completed calendar year'):
        market_data.load_evidence('offers', today=TODAY, **kwargs)
