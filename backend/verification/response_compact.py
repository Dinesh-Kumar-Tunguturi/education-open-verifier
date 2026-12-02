"""Compact API response for autonomous verification."""

from __future__ import annotations

from typing import Any


# Portal "Your search Output" table labels → stable academic_record keys
_ACADEMIC_ALIASES: dict[str, tuple[str, ...]] = {
    "course": ("course", "degree", "qualification", "programme", "program"),
    "hall_ticket_number": (
        "hall_ticket_number",
        "hall_ticket",
        "htno",
        "ht_no",
        "hallticket",
        "regno",
        "rollno",
    ),
    "student_name": ("student_name", "full_name", "name", "candidate_name"),
    "father_name": ("father_name", "father", "fathers_name", "parent_name"),
    "part_1_cgpa": ("part_1_cgpa", "part1_cgpa", "part_i_cgpa", "cgpa_part_1"),
    "part_2_cgpa": ("part_2_cgpa", "part2_cgpa", "part_ii_cgpa", "cgpa_part_2"),
    "overall_cgpa": ("overall_cgpa", "cgpa", "gpa", "cumulative_gpa", "final_cgpa"),
    "percentage": ("percentage", "percent", "overall_percentage", "aggregate_percentage"),
    "marks": ("marks", "total_marks", "obtained_marks", "final_marks"),
    "passed_month_year": (
        "passed_month_year",
        "month_year",
        "passed_out_year",
        "passing_year",
        "year_of_passing",
        "result_month_year",
    ),
    "result": ("result", "status", "pass_fail"),
    "branch": ("branch", "specialization"),
    "university": ("university", "university_name"),
}


_COMPARE_KEY_MAP = {
    "hall_ticket": "hall_ticket_number",
    "full_name": "student_name",
    "passed_out_year": "passing_year",
    "university_name": "university",
    "degree": "course",
    "branch": "branch",
}


def pick_field(fields: dict[str, Any], *keys: str) -> str | None:
    lower = {str(k).lower(): v for k, v in fields.items()}
    for key in keys:
        val = lower.get(key.lower())
        if val not in (None, ""):
            return str(val)
    return None


def build_academic_record(extracted: dict[str, Any] | None) -> dict[str, Any] | None:
    """Normalize portal result-table fields into academic_record."""
    if not extracted:
        return None
    record: dict[str, Any] = {}
    for out_key, aliases in _ACADEMIC_ALIASES.items():
        val = pick_field(extracted, *aliases)
        if val is not None:
            record[out_key] = val
    # Prefer a single overall score surface for consumers
    if "overall_cgpa" not in record:
        for fallback in ("percentage", "marks", "gpa"):
            if fallback in record:
                record["overall_score"] = record[fallback]
                record["overall_score_type"] = fallback
                break
    return record or None


def compact_field_comparisons(comparisons: list[dict[str, Any]] | None) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for row in comparisons or []:
        field = row.get("field") or ""
        key = _COMPARE_KEY_MAP.get(field, field)
        out[key] = bool(row.get("matched"))
    return out


def first_evidence(evidence_list: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    if not evidence_list:
        return None
    e = evidence_list[0]
    return {
        "type": e.get("kind") or "screenshot",
        "id": e.get("id"),
        "sha256": e.get("checksum_sha256"),
        "download": e.get("download"),
    }


def compact_verify_response(
    *,
    ok: bool,
    session_id: str,
    status: str,
    is_simulated: bool,
    is_production_verified: bool,
    job_id: str | None,
    candidate_id: str | None,
    university_name: str,
    execution_mode: str,
    extracted: dict[str, Any] | None,
    comparisons: list[dict[str, Any]] | None,
    evidence_list: list[dict[str, Any]] | None,
    institution_email: dict[str, Any] | None,
    message: str,
    missing_required: list[str] | None = None,
) -> dict[str, Any]:
    email = institution_email or {}
    payload: dict[str, Any] = {
        "ok": ok,
        "session_id": session_id,
        "status": status,
        "is_simulated": is_simulated,
        "is_production_verified": is_production_verified,
        "verification": {
            "job_id": job_id,
            "candidate_id": candidate_id,
            "university": university_name,
            "execution_mode": execution_mode,
        },
        "academic_record": build_academic_record(extracted),
        "field_comparisons": compact_field_comparisons(comparisons),
        "evidence": first_evidence(evidence_list),
        "institution_email": {"sent": bool(email.get("sent"))},
        "message": message,
    }
    if missing_required:
        payload["missing_required"] = missing_required
    if email.get("reason") and not email.get("sent"):
        payload["institution_email"]["reason"] = email.get("reason")
    if email.get("outbound_message_id"):
        payload["institution_email"]["outbound_message_id"] = email.get("outbound_message_id")
    return payload
