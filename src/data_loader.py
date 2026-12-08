"""Load and validate the datasets used by the Sprint 2 MVP."""

from pathlib import Path
from typing import Iterable

import pandas as pd


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
ALLOWED_DATA_STATUSES = {"DEMO", "VERIFIED"}
TOLERANCE = 1e-6

REGION_COLUMNS = [
    "region_id", "region_name", "average_salary", "population", "price_limit",
    "source", "updated_at", "data_status",
]
PROGRAM_COLUMNS = [
    "program_id", "program_name", "duration", "group_capacity",
    "expected_fill_rate", "variable_cost_per_student", "fixed_costs",
    "target_margin", "data_status",
]
COMPETITOR_COLUMNS = [
    "region_name", "program_name", "competitor_name", "price", "duration",
    "format", "source", "updated_at", "data_status",
]
HISTORICAL_COLUMNS = [
    "region_name", "program_name", "leads", "sales", "conversion_rate",
    "average_check", "cac", "revenue", "total_cost", "profit", "margin",
    "data_status",
]


def _row_number(index: int) -> int:
    """Return the human-readable CSV line number (including the header)."""
    return index + 2


def _validate_required_columns(
    frame: pd.DataFrame, filename: str, required_columns: Iterable[str]
) -> None:
    for column in required_columns:
        if column not in frame.columns:
            raise ValueError(f"Missing required column in {filename}: {column}")


def _validate_missing_values(
    frame: pd.DataFrame, filename: str, required_columns: Iterable[str]
) -> None:
    for column in required_columns:
        missing = frame[column].isna()
        if pd.api.types.is_object_dtype(frame[column]) or pd.api.types.is_string_dtype(frame[column]):
            missing = missing | frame[column].astype("string").str.strip().eq("")
        if missing.any():
            index = missing[missing].index[0]
            raise ValueError(
                f"Missing value in {filename}, column '{column}', row {_row_number(index)}"
            )


def _validate_numeric(
    frame: pd.DataFrame, filename: str, columns: Iterable[str]
) -> None:
    for column in columns:
        converted = pd.to_numeric(frame[column], errors="coerce")
        invalid = converted.isna()
        if invalid.any():
            index = invalid[invalid].index[0]
            raise ValueError(
                f"Invalid numeric value in {filename}, column '{column}', row {_row_number(index)}"
            )
        frame[column] = converted


def _validate_non_negative(
    frame: pd.DataFrame, filename: str, columns: Iterable[str]
) -> None:
    for column in columns:
        invalid = frame[column] < 0
        if invalid.any():
            index = invalid[invalid].index[0]
            raise ValueError(
                f"Negative value in {filename}, column '{column}', row {_row_number(index)}"
            )


def _validate_ratio(
    frame: pd.DataFrame,
    filename: str,
    column: str,
    *,
    upper_bound: float,
    upper_inclusive: bool = True,
) -> None:
    if upper_inclusive:
        invalid = (frame[column] < 0) | (frame[column] > upper_bound)
        range_text = f"0 <= {column} <= {upper_bound:g}"
    else:
        invalid = (frame[column] < 0) | (frame[column] >= upper_bound)
        range_text = f"0 <= {column} < {upper_bound:g}"
    if invalid.any():
        index = invalid[invalid].index[0]
        raise ValueError(
            f"Invalid ratio in {filename}, column '{column}', row {_row_number(index)}: "
            f"expected {range_text}"
        )


def _validate_data_status(frame: pd.DataFrame, filename: str) -> None:
    invalid = ~frame["data_status"].isin(ALLOWED_DATA_STATUSES)
    if invalid.any():
        index = invalid[invalid].index[0]
        value = frame.at[index, "data_status"]
        allowed = ", ".join(sorted(ALLOWED_DATA_STATUSES))
        raise ValueError(
            f"Invalid data_status in {filename}, row {_row_number(index)}: "
            f"'{value}'. Allowed values: {allowed}"
        )


def _load_csv(filename: str, required_columns: list[str]) -> pd.DataFrame:
    path = DATA_DIR / filename
    try:
        frame = pd.read_csv(path)
    except FileNotFoundError as error:
        raise ValueError(f"Dataset file not found: {filename}") from error
    except (pd.errors.EmptyDataError, pd.errors.ParserError) as error:
        raise ValueError(f"Could not read {filename}: {error}") from error

    _validate_required_columns(frame, filename, required_columns)
    _validate_missing_values(frame, filename, required_columns)
    _validate_data_status(frame, filename)
    return frame


def load_regions() -> pd.DataFrame:
    """Load and validate region-level data."""
    frame = _load_csv("regions.csv", REGION_COLUMNS)
    numeric_columns = ["average_salary", "population", "price_limit"]
    _validate_numeric(frame, "regions.csv", numeric_columns)
    _validate_non_negative(frame, "regions.csv", numeric_columns)
    return frame


def load_programs() -> pd.DataFrame:
    """Load and validate program-level data."""
    frame = _load_csv("programs.csv", PROGRAM_COLUMNS)
    numeric_columns = [
        "group_capacity", "expected_fill_rate", "variable_cost_per_student",
        "fixed_costs", "target_margin",
    ]
    _validate_numeric(frame, "programs.csv", numeric_columns)
    _validate_non_negative(
        frame,
        "programs.csv",
        ["group_capacity", "variable_cost_per_student", "fixed_costs"],
    )
    _validate_ratio(frame, "programs.csv", "expected_fill_rate", upper_bound=1)
    _validate_ratio(
        frame, "programs.csv", "target_margin", upper_bound=1, upper_inclusive=False
    )
    return frame


def load_competitors() -> pd.DataFrame:
    """Load and validate competitor market-offer data."""
    frame = _load_csv("competitors.csv", COMPETITOR_COLUMNS)
    _validate_numeric(frame, "competitors.csv", ["price"])
    _validate_non_negative(frame, "competitors.csv", ["price"])
    return frame


def _validate_historical_consistency(frame: pd.DataFrame) -> None:
    filename = "historical.csv"
    for index, row in frame.iterrows():
        line = _row_number(index)
        if row["leads"] == 0:
            raise ValueError(
                f"Invalid historical data in {filename}, row {line}: leads must be greater than 0 "
                "to validate conversion_rate"
            )
        if row["revenue"] == 0:
            raise ValueError(
                f"Invalid historical data in {filename}, row {line}: revenue must be greater than 0 "
                "to validate margin"
            )
        checks = {
            "conversion_rate": (row["conversion_rate"], row["sales"] / row["leads"]),
            "revenue": (row["revenue"], row["sales"] * row["average_check"]),
            "profit": (row["profit"], row["revenue"] - row["total_cost"]),
            "margin": (row["margin"], row["profit"] / row["revenue"]),
        }
        for field, (actual, expected) in checks.items():
            if not abs(actual - expected) <= TOLERANCE:
                raise ValueError(
                    f"Inconsistent historical data in {filename}, row {line}: "
                    f"{field} is {actual}, expected approximately {expected}"
                )


def load_historical() -> pd.DataFrame:
    """Load and validate historical performance data and its calculations."""
    frame = _load_csv("historical.csv", HISTORICAL_COLUMNS)
    numeric_columns = [
        "leads", "sales", "conversion_rate", "average_check", "cac", "revenue",
        "total_cost", "profit", "margin",
    ]
    _validate_numeric(frame, "historical.csv", numeric_columns)
    _validate_non_negative(
        frame,
        "historical.csv",
        ["leads", "sales", "average_check", "cac", "revenue", "total_cost"],
    )
    _validate_ratio(frame, "historical.csv", "conversion_rate", upper_bound=1)
    _validate_historical_consistency(frame)
    return frame
