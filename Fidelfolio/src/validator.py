"""
Validation Layer
----------------
Validates each row before passing it to the compliance guardrail.
Handles NaN, None, and type-coercion edge cases from the dataset.
"""

import re
from datetime import datetime

VALID_CATEGORIES = [
    "Performance Update",
    "Research Insight",
    "Product Communication",
    "Marketing"
]


def _safe_str(value) -> str:
    """Convert any value to a clean string, treating NaN/None/float as empty."""
    if value is None:
        return ""
    try:
        import math
        if isinstance(value, float) and math.isnan(value):
            return ""
    except Exception:
        pass
    return str(value).strip()


def validate_row(row: dict) -> tuple[bool, str]:
    """
    Validates a single dataset row.

    Returns:
        (True, "Valid")                 — row passes all checks
        (False, "<Reason>")             — row fails validation
    """

    # --- Mobile validation ---
    mobile = _safe_str(row.get("Mobile", ""))
    if not re.match(r"^[6-9]\d{9}$", mobile):
        return False, "Invalid Mobile"

    # --- Message validation ---
    message = _safe_str(row.get("Message", ""))
    if not message:
        return False, "Empty Message"

    # --- Schedule validation ---
    schedule_str = _safe_str(row.get("Schedule", ""))
    if not schedule_str:
        return False, "Missing Schedule"

    # Support multiple date formats (dataset uses M/D/YYYY H:MM)
    DATETIME_FORMATS = [
        "%m/%d/%Y %H:%M",   # 3/8/2026 1:35  (dataset format)
        "%m/%d/%Y %I:%M",   # 3/8/2026 1:35  (12-hr no AM/PM)
        "%Y-%m-%d %H:%M",   # 2026-03-08 01:35 (spec format)
        "%Y-%m-%d %H:%M:%S",
    ]

    schedule_dt = None
    for fmt in DATETIME_FORMATS:
        try:
            schedule_dt = datetime.strptime(schedule_str, fmt)
            break
        except ValueError:
            continue

    if schedule_dt is None:
        return False, "Invalid Datetime Format"

    if schedule_dt < datetime.now():
        return False, "Past Schedule"


    # --- Category validation ---
    category = _safe_str(row.get("Category", ""))
    if category not in VALID_CATEGORIES:
        return False, f"Invalid Category: '{category}'"

    return True, "Valid"