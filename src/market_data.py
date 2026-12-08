"""Load evidence without silently promoting workbook assumptions to verified facts.

Current data live in ``data/evidence`` and historical snapshots in year subdirectories.
Examples remain strictly DEMO.
The workbook remains the catalogue of 10 selected markets and 24 course concepts.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "data" / "evidence"
EXAMPLES = ROOT / "examples"
ALLOWED_STATUSES = {"VERIFIED", "DEMO", "UNVERIFIED"}
AUDIENCES = {"Школьники", "Студенты и взрослые", "Компании"}
FORMATS = {"Онлайн", "Очно"}
PRICE_BASES = {"COURSE_PER_PERSON", "MONTH_PER_PERSON", "HOUR_PER_PERSON", "COURSE_PER_GROUP", "HOUR_PER_GROUP"}
FACTOR_NAMES = {"demand", "purchasing_power", "industry_relevance", "education_spending"}

PRICE_COLUMNS = ["offer_id", "market_id", "program_id", "audience", "format", "provider", "listed_price", "price_basis", "academic_hours", "academic_hour_minutes", "billing_periods", "currency", "source_url", "observed_at", "status"]
COST_COLUMNS = ["market_id", "program_id", "audience", "format", "academic_hours", "academic_hour_minutes", "expected_students", "group_capacity", "fixed_costs", "variable_cost_per_student", "target_margin", "currency", "price_ceiling_per_hour", "source_ref", "observed_at", "status"]
FACTOR_COLUMNS = ["market_id", "program_id", "audience", "format", "factor", "observed_value", "unit", "score_0_100", "scoring_method", "source_url", "source_ref", "observed_at", "status"]
FILES = {"offers": ("price_offers.csv", PRICE_COLUMNS), "costs": ("cost_profiles.csv", COST_COLUMNS), "factors": ("market_factors.csv", FACTOR_COLUMNS)}


def _get(name: str, directory: Path) -> pd.DataFrame:
    if name not in FILES:
        raise ValueError(f"Unknown evidence type: {name}")
    filename, columns = FILES[name]
    path = directory / filename
    if not path.exists():
        raise ValueError(f"Missing evidence file: {path}")
    frame = pd.read_csv(path, dtype={"market_id": "string", "program_id": "string", "status": "string"})
    missing = [c for c in columns if c not in frame.columns]
    if missing:
        raise ValueError(f"Missing columns in {filename}: {', '.join(missing)}")
    return frame


def _valid_source(value: object) -> bool:
    return isinstance(value, str) and value.startswith(("https://", "http://")) and len(value) > 11


def _within_days(value: object, max_age_days: int, today: Optional[date] = None) -> bool:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return False
    today = today or date.today()
    days = (today - parsed.date()).days
    return 0 <= days <= max_age_days


def _number(value: object) -> Optional[float]:
    try:
        result = float(value)
        if pd.isna(result) or not __import__("math").isfinite(result):
            return None
        return result
    except (TypeError, ValueError):
        return None


def load_evidence(name: str, *, demo: bool = False, today: Optional[date] = None,
                  max_age_days: int = 365, analysis_year: Optional[int] = None) -> tuple[pd.DataFrame, list[str]]:
    """Only include supported rows; report rejected records rather than silently using them."""
    today = today or date.today()
    directory = EXAMPLES if demo else EVIDENCE
    if analysis_year is not None:
        if demo or type(analysis_year) is not int or not 1 <= analysis_year < today.year:
            raise ValueError("Historical analysis requires a completed calendar year and VERIFIED data")
        directory = EVIDENCE / str(analysis_year)
    raw = _get(name, directory)
    columns = FILES[name][1]
    good = []
    rejected: list[str] = []
    for i, row in raw.iterrows():
        ident = f"{name} row {i+2}"
        issues = []
        status = str(row.get("status", ""))
        if status not in ALLOWED_STATUSES:
            issues.append("invalid status")
        if status != ("DEMO" if demo else "VERIFIED"):
            issues.append("not eligible for current mode")
        for c in ("market_id", "program_id", "audience", "format"):
            if pd.isna(row[c]) or str(row[c]).strip() == "":
                issues.append(f"missing {c}")
        if str(row["audience"]) not in AUDIENCES or str(row["format"]) not in FORMATS:
            issues.append("invalid audience/format")
        if analysis_year is not None:
            observed = pd.to_datetime(row.get("observed_at"), errors="coerce")
            if pd.isna(observed) or observed.year != analysis_year:
                issues.append("observed_at outside historical analysis year")
        elif not demo and not _within_days(row.get("observed_at"), max_age_days, today):
            issues.append("missing/stale observed_at")
        if name == "offers":
            if pd.isna(row["provider"]) or not str(row["provider"]).strip():
                issues.append("missing provider")
            if str(row["price_basis"]) not in PRICE_BASES:
                issues.append("invalid price_basis")
            price, mins = _number(row["listed_price"]), _number(row["academic_hour_minutes"])
            if price is None or price <= 0 or mins is None or mins <= 0:
                issues.append("invalid price/academic_hour_minutes")
            if str(row["price_basis"]).startswith("MONTH_"):
                hours, periods = _number(row["academic_hours"]), _number(row["billing_periods"])
                if hours is None or hours <= 0 or periods is None or periods <= 0:
                    issues.append("MONTH requires academic_hours and billing_periods")
            if str(row["price_basis"]).startswith("COURSE_") and (_number(row["academic_hours"]) is None or _number(row["academic_hours"]) <= 0):
                issues.append("COURSE requires academic_hours")
            if str(row["audience"]) == "Компании" and not str(row["price_basis"]).endswith("GROUP"):
                issues.append("B2B comparison requires price per group")
            if str(row["audience"]) != "Компании" and not str(row["price_basis"]).endswith("PERSON"):
                issues.append("B2C comparison requires price per person")
            if not demo and not _valid_source(row.get("source_url")):
                issues.append("missing public source_url")
        elif name == "costs":
            for col in ("academic_hours", "academic_hour_minutes", "expected_students", "group_capacity", "fixed_costs", "variable_cost_per_student", "target_margin"):
                v = _number(row[col]);
                if v is None or (v <= 0 if col in ("academic_hours", "academic_hour_minutes", "expected_students", "group_capacity") else v < 0):
                    issues.append(f"invalid {col}")
            margin = _number(row["target_margin"])
            if margin is not None and margin >= 1: issues.append("target margin must be < 1")
            n, cap = _number(row["expected_students"]), _number(row["group_capacity"])
            if n is not None and cap is not None and n > cap: issues.append("students > capacity")
            ceiling = _number(row["price_ceiling_per_hour"])
            if pd.notna(row["price_ceiling_per_hour"]) and (ceiling is None or ceiling <= 0): issues.append("invalid ceiling")
            if not demo and (pd.isna(row["source_ref"]) or not str(row["source_ref"]).strip()):
                issues.append("approved internal source_ref required")
        else:
            if str(row["factor"]) not in FACTOR_NAMES:
                issues.append("unknown factor")
            score = _number(row["score_0_100"])
            if score is None or not 0 <= score <= 100:
                issues.append("score must be 0..100")
            if pd.isna(row["scoring_method"]) or not str(row["scoring_method"]).strip():
                issues.append("missing scoring_method")
            if not demo and not (_valid_source(row.get("source_url")) or (pd.notna(row["source_ref"]) and str(row["source_ref"]).strip())):
                issues.append("missing evidence source_url/source_ref")
        if issues:
            rejected.append(f"{ident}: {', '.join(issues)}")
        else:
            good.append(row.to_dict())
    return pd.DataFrame(good, columns=columns), rejected


def scoped(frame: pd.DataFrame, market_id: str, program_id: str, audience: str, delivery: str) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()
    return frame.loc[(frame["market_id"] == market_id) & (frame["program_id"] == program_id) & (frame["audience"] == audience) & (frame["format"] == delivery)].copy()
