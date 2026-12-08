import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import pytest
from src.price_normalization import offer_price_per_academic_hour, market_prices


def sample(**updates):
    row=dict(listed_price=28800,price_basis='COURSE_PER_PERSON',academic_hours=32,academic_hour_minutes=45,billing_periods=1,currency='RUB')
    row.update(updates)
    return row


def test_course_32_academic_hours():
    assert offer_price_per_academic_hour(sample()) == pytest.approx(900)


def test_convert_60_minute_hour_to_45_minute_standard():
    assert offer_price_per_academic_hour(sample(academic_hours=24,academic_hour_minutes=60)) == pytest.approx(900)


def test_monthly_price_requires_explicit_billing_periods():
    assert offer_price_per_academic_hour(sample(listed_price=7200,price_basis='MONTH_PER_PERSON',billing_periods=4)) == pytest.approx(900)


def test_per_hour_group_price_basis_is_kept_group_based():
    assert offer_price_per_academic_hour(sample(listed_price=60000,price_basis='HOUR_PER_GROUP',academic_hour_minutes=45)) == pytest.approx(60000)


def test_currency_filtering():
    fr=pd.DataFrame([sample(currency='RUB'),sample(currency='KZT',listed_price=400000)])
    summary=market_prices(fr,'RUB')
    assert summary['comparable_count']==1
    assert summary['currency_mismatch_count']==1
    assert summary['median_per_hour']==pytest.approx(900)
