"""Вывод чисел в русскоязычных отчётах EDUTECH."""
import pandas as pd


def number(value):
    if pd.isna(value):
        return 'Недостаточно данных'
    return f'{value:,.2f}'.rstrip('0').rstrip('.').replace(',', ' ').replace('.', ',')
