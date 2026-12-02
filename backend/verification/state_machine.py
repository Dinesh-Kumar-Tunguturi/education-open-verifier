"""Documented verification status transitions — deterministic ownership."""

from __future__ import annotations

from verification.statuses import VerificationStatus

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    VerificationStatus.PENDING: {VerificationStatus.RUNNING, VerificationStatus.INVALID_INPUT},
    VerificationStatus.RUNNING: {
        VerificationStatus.VERIFIED,
        VerificationStatus.SIMULATED_VERIFIED,
        VerificationStatus.MISMATCH,
        VerificationStatus.NOT_FOUND,
        VerificationStatus.NEEDS_INSTITUTION_CONTACT,
        VerificationStatus.PORTAL_ERROR,
        VerificationStatus.BLOCKED_ACCESS_CONTROL,
        VerificationStatus.INVALID_INPUT,
        VerificationStatus.EXTRACTION_FAILED,
        VerificationStatus.INSUFFICIENT_DATA,
    },
    VerificationStatus.NOT_FOUND: {VerificationStatus.NEEDS_INSTITUTION_CONTACT},
    # Terminal-ish statuses may retry via PENDING
    VerificationStatus.VERIFIED: {VerificationStatus.PENDING},
    VerificationStatus.SIMULATED_VERIFIED: {VerificationStatus.PENDING},
    VerificationStatus.MISMATCH: {VerificationStatus.PENDING},
    VerificationStatus.NEEDS_INSTITUTION_CONTACT: {VerificationStatus.PENDING},
    VerificationStatus.PORTAL_ERROR: {VerificationStatus.PENDING},
    VerificationStatus.BLOCKED_ACCESS_CONTROL: {VerificationStatus.PENDING},
    VerificationStatus.INVALID_INPUT: {VerificationStatus.PENDING},
    VerificationStatus.EXTRACTION_FAILED: {VerificationStatus.PENDING},
    VerificationStatus.INSUFFICIENT_DATA: {VerificationStatus.PENDING},
}


def can_transition(current: str, new: str) -> bool:
    if current == new:
        return True
    return new in ALLOWED_TRANSITIONS.get(current, set())


def assert_transition(current: str, new: str) -> None:
    if not can_transition(current, new):
        raise ValueError(f"Illegal status transition {current} -> {new}")
