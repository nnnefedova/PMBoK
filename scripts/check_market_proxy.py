"""Recalculate the entire exploratory matrix from source data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.market_analysis import EXPORT, export_decisions
from src.market_proxy import proxy_matrix, active_proxy_matrix, PROXY_DATA

if __name__=='__main__':
    matrix=proxy_matrix()
    dest=PROXY_DATA/'mvp_market_matrix_50.csv'
    matrix.to_csv(dest,index=False,encoding='utf-8-sig')
    print(matrix.groupby('price_basis').size().to_string())
    print(matrix.groupby('demand_basis').size().to_string())
    print(f'Архив: {dest}')
    active=active_proxy_matrix()
    dest=PROXY_DATA/'mvp_market_matrix_25.csv'
    active.to_csv(dest,index=False,encoding='utf-8-sig')
    print(active.groupby('price_basis').size().to_string())
    print(f'Матрица V8: {dest}')
    decisions = export_decisions()
    print(decisions.decision_status.value_counts().to_string())
    print(f'Матрица решений V9: {EXPORT}')
