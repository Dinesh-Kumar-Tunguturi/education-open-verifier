"""Deterministic validation — factual comparisons only; AI does not decide status."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from verification.statuses import VerificationStatus


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_year(value: Any) -> str:
    text = normalize_text(value)
    match = re.search(r"(19|20)\d{2}", text)
    return match.group(0) if match else text


@dataclass
class FieldComparison:
    field: str
    submitted: str
    extracted: str
    matched: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "submitted": self.submitted,
            "extracted": self.extracted,
            "matched": self.matched,
        }


@dataclass
class ValidationOutcome:
    status: str
    comparisons: list[FieldComparison]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "comparisons": [c.to_dict() for c in self.comparisons],
            "reason": self.reason,
        }


class DeterministicValidator:
    """Compare submitted claim fields against extracted portal fields."""

    REQUIRED_FOR_VERIFY = ("hall_ticket", "full_name")

    def validate(
        self,
        *,
        submitted: dict[str, Any],
        extracted: dict[str, Any] | None,
        page_class: str | None = None,
    ) -> ValidationOutcome:
        if page_class == "blocked_access_control":
            return ValidationOutcome(
                VerificationStatus.BLOCKED_ACCESS_CONTROL,
                [],
                "Access control blocked automation",
            )
        if page_class in {"portal_error", "portal_timeout"}:
            return ValidationOutcome(
                VerificationStatus.PORTAL_ERROR,
                [],
                "Portal returned an error" if page_class == "portal_error" else "Portal timed out",
            )
        if page_class == "no_record":
            return ValidationOutcome(
                VerificationStatus.NOT_FOUND,
                [],
                "Portal indicated no matching record",
            )

        if not submitted.get("hall_ticket"):
            return ValidationOutcome(
                VerificationStatus.INVALID_INPUT,
                [],
                "Hall ticket is required",
            )

        if extracted is None:
            return ValidationOutcome(
                VerificationStatus.EXTRACTION_FAILED,
                [],
                "No extracted record available",
            )

        if not extracted:
            return ValidationOutcome(
                VerificationStatus.INSUFFICIENT_DATA,
                [],
                "Extracted record is empty",
            )

        comparisons: list[FieldComparison] = []
        mapping = {
            "hall_ticket": ("hall_ticket", "hall_ticket_number", "htno"),
            "full_name": ("full_name", "name", "student_name"),
            "degree": ("degree", "course"),
            "branch": ("branch", "specialization"),
            "passed_out_year": (
                "passed_out_year",
                "year",
                "passout_year",
                "passed_month_year",
                "passing_year",
            ),
            "university_name": ("university_name", "university", "college"),
        }

        for logical, keys in mapping.items():
            submitted_raw = submitted.get(logical, "")
            if logical == "passed_out_year":
                submitted_norm = normalize_year(submitted_raw)
            else:
                submitted_norm = normalize_text(submitted_raw)
            if not submitted_norm:
                continue
            extracted_raw = ""
            for key in keys:
                if key in extracted and extracted[key] not in (None, ""):
                    extracted_raw = extracted[key]
                    break
            if logical == "passed_out_year":
                extracted_norm = normalize_year(extracted_raw)
            else:
                extracted_norm = normalize_text(extracted_raw)
            if not extracted_norm:
                comparisons.append(
                    FieldComparison(logical, submitted_norm, "", False)
                )
                continue
            matched = submitted_norm == extracted_norm
            comparisons.append(FieldComparison(logical, submitted_norm, extracted_norm, matched))

        if not comparisons:
            return ValidationOutcome(
                VerificationStatus.INSUFFICIENT_DATA,
                comparisons,
                "No comparable fields",
            )

        required_ok = all(
            any(c.field == req and c.matched for c in comparisons) for req in self.REQUIRED_FOR_VERIFY if submitted.get(req)
        )
        # hall_ticket always required if present in submitted
        hall = next((c for c in comparisons if c.field == "hall_ticket"), None)
        name = next((c for c in comparisons if c.field == "full_name"), None)

        if hall and not hall.matched:
            return ValidationOutcome(VerificationStatus.MISMATCH, comparisons, "Hall ticket mismatch")
        if name and submitted.get("full_name") and not name.matched:
            return ValidationOutcome(VerificationStatus.MISMATCH, comparisons, "Name mismatch")
        university = next((c for c in comparisons if c.field == "university_name"), None)
        if university and submitted.get("university_name") and university.extracted and not university.matched:
            return ValidationOutcome(VerificationStatus.MISMATCH, comparisons, "University mismatch")
        year = next((c for c in comparisons if c.field == "passed_out_year"), None)
        if year and submitted.get("passed_out_year") not in (None, "") and year.extracted and not year.matched:
            return ValidationOutcome(VerificationStatus.MISMATCH, comparisons, "Passing year mismatch")

        mismatches = [c for c in comparisons if not c.matched and c.extracted]
        if mismatches:
            return ValidationOutcome(VerificationStatus.MISMATCH, comparisons, "One or more fields mismatch")

        missing_extracted = [c for c in comparisons if not c.extracted]
        if missing_extracted and not (hall and hall.matched and name and name.matched):
            return ValidationOutcome(
                VerificationStatus.INSUFFICIENT_DATA,
                comparisons,
                "Missing extracted fields for decision",
            )

        if hall and hall.matched and (not submitted.get("full_name") or (name and name.matched)):
            return ValidationOutcome(VerificationStatus.VERIFIED, comparisons, "Fields match with evidence")

        if required_ok:
            return ValidationOutcome(VerificationStatus.VERIFIED, comparisons, "Required fields match")

        return ValidationOutcome(
            VerificationStatus.INSUFFICIENT_DATA,
            comparisons,
            "Unable to confirm verification",
        )
