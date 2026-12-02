"""
Mock portal "Your search Output" tables.

Values simulate what each university website returns after a successful
hall-ticket search. Never copied from the client request payload.
"""

from __future__ import annotations

from typing import Any

# Canonical demo hall ticket (matches real local profile used by ApplyWizz)
DEMO_HALL_TICKET = "603920468200"
DEMO_STUDENT_NAME = "Dinesh"
DEMO_FATHER_NAME = "TUNGUTURI BIKSHAPATHI"
DEMO_COURSE = "B.Sc"
DEMO_BRANCH = "computer science"
DEMO_PERCENTAGE = "85.5"
DEMO_YEAR = 2023


def normalize_hall_ticket(value: Any) -> str:
    return "".join(ch for ch in str(value or "").strip().upper() if ch.isalnum())


def _campus_key(university_name: str) -> str:
    key = (university_name or "").lower()
    if "jntu" in key:
        return "jntu"
    if "kakatiya" in key:
        return "kakatiya"
    if "telangana" in key:
        return "telangana"
    if "mahatma" in key or "mgu" in key:
        return "mgu"
    if "osmania" in key:
        return "osmania"
    return "default"


def lookup_portal_record(*, hall_ticket: str, university_name: str = "") -> dict[str, Any] | None:
    """Return portal result-table fields for a hall ticket, or None if no record."""
    key = normalize_hall_ticket(hall_ticket)
    if key != normalize_hall_ticket(DEMO_HALL_TICKET):
        return None

    uni = university_name.strip() or "Osmania University"
    _ = _campus_key(university_name)  # campus reserved for future per-uni table variants

    return {
        "hall_ticket": DEMO_HALL_TICKET,
        "full_name": DEMO_STUDENT_NAME,
        "father_name": DEMO_FATHER_NAME,
        "course": DEMO_COURSE,
        "degree": DEMO_COURSE,
        "branch": DEMO_BRANCH,
        "passed_out_year": DEMO_YEAR,
        "passed_month_year": f"JUN-{DEMO_YEAR}",
        "university_name": uni,
        "part_1_cgpa": "8.55",
        "part_2_cgpa": "8.55",
        "overall_cgpa": "8.55",
        "percentage": DEMO_PERCENTAGE,
        "result": "PASS",
    }
