"""Outbound email: SMTP/SES with mocks, consent, dedupe, recipient validation."""

from __future__ import annotations

import hashlib
import re
import smtplib
from email.message import EmailMessage
from typing import Protocol

from django.conf import settings
from django.utils import timezone

from email_outbound.models import InstitutionContact, OutboundMessage
from verification.models import VerificationJob
from verification.statuses import may_send_institutional_email


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class OutboundBackend(Protocol):
    def send(self, *, to_email: str, subject: str, body: str) -> str:
        """Return provider message id."""


class MockOutboundBackend:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send(self, *, to_email: str, subject: str, body: str) -> str:
        msg_id = f"mock-{len(self.sent)+1}"
        self.sent.append({"to": to_email, "subject": subject, "body": body, "id": msg_id})
        return msg_id


class SMTPOutboundBackend:
    def send(self, *, to_email: str, subject: str, body: str) -> str:
        msg = EmailMessage()
        msg["From"] = settings.EMAIL_FROM_ADDRESS
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(settings.EMAIL_SMTP_HOST, settings.EMAIL_SMTP_PORT, timeout=30) as smtp:
            if settings.EMAIL_SMTP_USE_TLS:
                smtp.starttls()
            if settings.EMAIL_SMTP_USER:
                smtp.login(settings.EMAIL_SMTP_USER, settings.EMAIL_SMTP_PASSWORD)
            smtp.send_message(msg)
        return msg.get("Message-ID") or ""


def get_outbound_backend() -> OutboundBackend:
    if settings.EMAIL_OUTBOUND_BACKEND == "smtp":
        return SMTPOutboundBackend()
    return MockOutboundBackend()


def validate_recipient(contact: InstitutionContact) -> None:
    if not EMAIL_RE.match(contact.email):
        raise ValueError("Invalid recipient email")
    if not contact.verified:
        raise ValueError("Institution contact is not verified — never invent or use unverified emails")
    if not contact.source:
        raise ValueError("Institution contact missing trusted source")


def build_idempotency_key(job: VerificationJob, contact: InstitutionContact) -> str:
    material = f"{job.candidate_id}:{job.claim_id}:{contact.email}:{job.claim.university_name}"
    return hashlib.sha256(material.encode()).hexdigest()


def send_institutional_request(*, job: VerificationJob, contact: InstitutionContact, subject: str, body: str) -> OutboundMessage:
    if not may_send_institutional_email(job.status):
        return OutboundMessage.objects.create(
            job=job,
            candidate=job.candidate,
            contact=contact,
            idempotency_key=build_idempotency_key(job, contact) + ":blocked",
            subject=subject,
            body_redacted="[BLOCKED — status not eligible]",
            status=OutboundMessage.Status.BLOCKED,
            error=f"Status {job.status} may not trigger institutional email",
        )

    if not job.consent_attested and not job.candidate.consents.filter(granted=True).exists():
        raise PermissionError("Consent required")

    validate_recipient(contact)
    key = build_idempotency_key(job, contact)
    existing = OutboundMessage.objects.filter(idempotency_key=key).first()
    if existing:
        return existing

    message = OutboundMessage.objects.create(
        job=job,
        candidate=job.candidate,
        contact=contact,
        idempotency_key=key,
        subject=subject,
        body_redacted="[REDACTED BODY — no raw PII stored in audit logs]",
        status=OutboundMessage.Status.QUEUED,
    )
    backend = get_outbound_backend()
    try:
        provider_id = backend.send(to_email=contact.email, subject=subject, body=body)
        message.provider_message_id = provider_id
        message.status = OutboundMessage.Status.SENT
        message.sent_at = timezone.now()
        message.save()
    except Exception as exc:  # noqa: BLE001
        message.status = OutboundMessage.Status.FAILED
        message.error = type(exc).__name__
        message.save()
        raise
    return message
