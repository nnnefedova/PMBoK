"""Access the supplied Sprint 2 workbook as the MVP's source of truth."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


WORKBOOK_PATH = Path(__file__).resolve().parents[1] / "data" / "sprint_2_data.xlsx"
ALLOWED_MARKET_IDS = {
    "RU-MOW",
    "RU-OMS",
    "KZ-ALA",
    "RU-SPB",
    "RU-KZN",
    "RU-NSK",
    "RU-EKB",
    "RU-NNO",
    "RU-KRS",
    "KG-BSK",
    "UZ-TAS",
}


def _read(sheet_name: str) -> pd.DataFrame:
    """Read a named sheet and report an actionable error if it is unavailable."""
    if not WORKBOOK_PATH.exists():
        raise ValueError(f"Sprint 2 workbook was not found: {WORKBOOK_PATH.name}")
    try:
        return pd.read_excel(WORKBOOK_PATH, sheet_name=sheet_name)
    except ValueError as error:
        raise ValueError(f"Sheet '{sheet_name}' was not found in the Sprint 2 workbook") from error


def load_markets() -> pd.DataFrame:
    """Return Russian and CIS markets in one consistent selection table."""
    russian = _read("01_РФ_рынки").rename(columns={"город": "city", "страна": "country", "валюта": "currency"})
    cis = _read("02_СНГ_рынки").rename(columns={"город": "city", "страна": "country", "валюта": "currency"})
    markets = pd.concat([russian, cis], ignore_index=True, sort=False)
    markets = markets.loc[markets["market_id"].isin(ALLOWED_MARKET_IDS)]
    return markets.sort_values(["country", "city"], kind="stable").reset_index(drop=True)


def load_programs() -> pd.DataFrame:
    """Base catalogue plus four explicitly labelled 2025 pilot course CONCEPTS."""
    base = _read("03_Программы").rename(columns={"направление (переменное)": "program_name"})
    extension_path = WORKBOOK_PATH.parent / "program_catalog_extension_2025.csv"
    if not extension_path.exists():
        return base
    extension = pd.read_csv(extension_path, encoding="utf-8-sig")
    keep = extension.loc[~extension["program_id"].isin(base["program_id"])].copy()
    return pd.concat([base, keep], ignore_index=True, sort=False)


def load_scenarios() -> pd.DataFrame:
    return _read("09_Финмодель_DEMO")


def load_market_programs() -> pd.DataFrame:
    return _read("08_Рынок_x_курс").rename(columns={"город": "city", "направление": "program_name"})


def load_offers() -> pd.DataFrame:
    return _read("05_Цены_конкурентов")


def load_completeness() -> pd.DataFrame:
    return _read("10_Полнота_данных")


def selected_scenario(market_id: str, program_id: str) -> tuple[pd.Series, pd.Series]:
    """Return the assumptions and financial model record for one unique scenario."""
    scenario_id = f"{market_id}-{program_id}"
    assumption = load_market_programs().loc[lambda x: x["scenario_id"] == scenario_id]
    result = load_scenarios().loc[lambda x: x["scenario_id"] == scenario_id]
    if len(assumption) != 1 or len(result) != 1:
        raise ValueError(f"No complete financial scenario exists for {scenario_id}")
    return assumption.iloc[0], result.iloc[0]


def load_employers() -> pd.DataFrame:
    """Industry presence examples; NOT evidence of a willingness to pay."""
    return _read("04_Индустрия")
