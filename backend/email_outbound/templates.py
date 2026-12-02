"""Institutional verification email templates — minimize sensitive data."""

from __future__ import annotations


def build_verification_request_email(*, reference: str, university: str, qualification: str, course: str, branch: str, year: str, hall_ticket: str, consent_ref: str) -> tuple[str, str]:
    subject = f"Academic verification request {reference}"
    body = (
        "Dear Examination / Registrar Office,\n\n"
        "We request verification of the following academic record under candidate consent "
        f"(consent ref: {consent_ref}).\n\n"
        f"University: {university}\n"
        f"Qualification: {qualification}\n"
        f"Course: {course}\n"
        f"Branch: {branch}\n"
        f"Passing year: {year}\n"
        f"Hall ticket / registration: {hall_ticket}\n"
        f"Request reference: {reference}\n\n"
        "Please confirm whether the record is genuine and matches your registers.\n\n"
        "Regards,\nApplyWizz Education Verification\n"
    )
    return subject, body
