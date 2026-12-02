"""Verification classification taxonomy — deterministic layer owns final status."""

from __future__ import annotations

from django.db import models


class VerificationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    RUNNING = "RUNNING", "Running"
    NOT_FOUND = "NOT_FOUND", "Not Found"
    PORTAL_ERROR = "PORTAL_ERROR", "Portal Error"
    BLOCKED_ACCESS_CONTROL = "BLOCKED_ACCESS_CONTROL", "Blocked Access Control"
    INVALID_INPUT = "INVALID_INPUT", "Invalid Input"
    EXTRACTION_FAILED = "EXTRACTION_FAILED", "Extraction Failed"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA", "Insufficient Data"
    MISMATCH = "MISMATCH", "Mismatch"
    VERIFIED = "VERIFIED", "Verified"
    SIMULATED_VERIFIED = "SIMULATED_VERIFIED", "Simulated Verified"
    NEEDS_INSTITUTION_CONTACT = "NEEDS_INSTITUTION_CONTACT", "Needs Institution Contact"


# Statuses that may trigger institutional email (still require consent + verified recipient)
EMAIL_ELIGIBLE_STATUSES = frozenset(
    {
        VerificationStatus.NOT_FOUND,
        VerificationStatus.NEEDS_INSTITUTION_CONTACT,
    }
)

# Technical / access / simulated outcomes — never send institutional email
EMAIL_FORBIDDEN_STATUSES = frozenset(
    {
        VerificationStatus.PORTAL_ERROR,
        VerificationStatus.BLOCKED_ACCESS_CONTROL,
        VerificationStatus.INVALID_INPUT,
        VerificationStatus.EXTRACTION_FAILED,
        VerificationStatus.INSUFFICIENT_DATA,
        VerificationStatus.MISMATCH,
        VerificationStatus.VERIFIED,
        VerificationStatus.SIMULATED_VERIFIED,
        VerificationStatus.PENDING,
        VerificationStatus.RUNNING,
    }
)


def may_send_institutional_email(status: str) -> bool:
    return status in EMAIL_ELIGIBLE_STATUSES


def is_production_verified(status: str) -> bool:
    """Only live VERIFIED counts as production verification evidence."""
    return status == VerificationStatus.VERIFIED


def label_for_execution_mode(*, status: str, simulated: bool) -> str:
    """
    Mock/simulated matches must never be stored as VERIFIED.
    Live portal matches keep VERIFIED.
    """
    if simulated and status == VerificationStatus.VERIFIED:
        return VerificationStatus.SIMULATED_VERIFIED
    return status
