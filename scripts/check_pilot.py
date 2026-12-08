"""Lightweight check of 25 market/course pairs without Streamlit dependency."""
from src.pilot_25 import load_pilot_data, coverage_25


def main():
    frames=load_pilot_data()
    coverage=coverage_25(frames)
    print('Пилот:', len(coverage), 'комбинаций')
    print('Есть хотя бы одна ставка:', (coverage.comparable_offers>=1).sum())
    print('По двум ставкам:', (coverage.comparable_offers==2).sum())
    print('По трём ставкам:', (coverage.comparable_offers>=3).sum())
    print('С поисковым спросом:', (coverage.demand_observations>0).sum())
    print('Подтверждённых рекомендаций: 0 (нет реальных продаж/смет)')
    print(coverage[['region','program','comparable_offers','currency']].to_string(index=False))

if __name__=='__main__':
    main()
