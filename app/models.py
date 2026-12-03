"""Pydantic request models with strict input validation."""

from datetime import date, datetime
import math
from typing import List, Optional

from pydantic import BaseModel

try:
    from pydantic import field_validator

    _PYDANTIC_V2 = True
except ImportError:  # pragma: no cover - fallback for Pydantic v1 environments
    from pydantic import validator

    _PYDANTIC_V2 = False


def _validate_non_empty(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must not be empty")
    return value.strip()


def _validate_positive_amount(value: float) -> float:
    if math.isnan(value) or math.isinf(value):
        raise ValueError("amount must be a finite number")
    if value <= 0:
        raise ValueError("amount must be greater than 0")
    return value


def _validate_application_date(value: str) -> str:
    if not isinstance(value, str) or len(value.strip()) != 10:
        raise ValueError("application_date must be a valid date in YYYY-MM-DD format")
    cleaned = value.strip()
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("application_date must be a real calendar date in YYYY-MM-DD format") from exc
    if parsed > date.today():
        raise ValueError("application_date cannot be in the future")
    return cleaned


def _validate_items_non_empty(value: List["Item"]) -> List["Item"]:
    if not value:
        raise ValueError("items must contain at least one item")
    return value


def _validate_currency(value: Optional[str]) -> str:
    if value is None:
        return "BDT"
    cleaned = value.strip().upper()
    if not cleaned:
        raise ValueError("currency must not be empty")
    if not cleaned.isalpha() or not (2 <= len(cleaned) <= 5):
        raise ValueError("currency must be a valid alphabetic currency code (e.g. BDT, USD)")
    return cleaned


class Item(BaseModel):
    description: str
    amount: float

    if _PYDANTIC_V2:

        @field_validator("description")
        @classmethod
        def check_description(cls, v: str) -> str:
            return _validate_non_empty(v, "description")

        @field_validator("amount")
        @classmethod
        def check_amount(cls, v: float) -> float:
            return _validate_positive_amount(v)

    else:

        @validator("description")
        def check_description(cls, v: str) -> str:
            return _validate_non_empty(v, "description")

        @validator("amount")
        def check_amount(cls, v: float) -> float:
            return _validate_positive_amount(v)


class ApplicationRequest(BaseModel):
    applicant_name: str
    address: Optional[str] = None
    application_date: str  # ISO format: YYYY-MM-DD
    is_priority: bool = False
    remarks: Optional[str] = None
    reference_number: Optional[str] = None
    currency: str = "BDT"
    items: List[Item]

    if _PYDANTIC_V2:

        @field_validator("applicant_name")
        @classmethod
        def check_applicant_name(cls, v: str) -> str:
            return _validate_non_empty(v, "applicant_name")

        @field_validator("application_date")
        @classmethod
        def check_application_date(cls, v: str) -> str:
            return _validate_application_date(v)

        @field_validator("items")
        @classmethod
        def check_items(cls, v: List[Item]) -> List[Item]:
            return _validate_items_non_empty(v)

        @field_validator("currency")
        @classmethod
        def check_currency(cls, v: Optional[str]) -> str:
            return _validate_currency(v)

    else:

        @validator("applicant_name")
        def check_applicant_name(cls, v: str) -> str:
            return _validate_non_empty(v, "applicant_name")

        @validator("application_date")
        def check_application_date(cls, v: str) -> str:
            return _validate_application_date(v)

        @validator("items")
        def check_items(cls, v: List[Item]) -> List[Item]:
            return _validate_items_non_empty(v)

        @validator("currency", pre=True, always=True)
        def check_currency(cls, v: Optional[str]) -> str:
            return _validate_currency(v)
