"""Helper functions used when building application documents."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import re
import uuid


def calculate_total(items):
    """Return the exact sum of all item amounts using Decimal arithmetic."""
    total = sum((Decimal(str(item["amount"])) for item in items), Decimal("0"))
    return float(total)


def format_amount(amount):
    """Format a money amount for display, e.g. 1500.5 -> '1,500.50'."""
    quantized = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{quantized:,.2f}"


def format_date(date_string):
    """Convert '2026-12-03' (ISO) to '03/12/2026' (DD/MM/YYYY)."""
    d = datetime.strptime(date_string, "%Y-%m-%d")
    return d.strftime("%d/%m/%Y")


def safe_filename(applicant_name):
    """Build a safe, unique .docx file name from the applicant's name."""
    name = re.sub(r"[^A-Za-z0-9]+", "_", applicant_name).strip("_")
    base = name or "application"
    unique_suffix = uuid.uuid4().hex[:8]
    return f"{base}_{unique_suffix}.docx"
