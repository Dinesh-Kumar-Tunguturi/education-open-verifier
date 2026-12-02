"""Inbound email: IMAP/webhook with mocks, thread matching, classification."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from django.conf import settings

from email_inbound.models import EmailThread, InboundMessage
from email_outbound.models import OutboundMessage
from verification.models import VerificationJob


@dataclass
class RawInbound:
    message_id: str
    in_reply_to: str
    from_email: str
    subject: str
    body: str


class InboundBackend(Protocol):
    def fetch(self) -> list[RawInbound]:
        ...


class MockInboundBackend:
    def __init__(self, messages: list[RawInbound] | None = None):
        self.messages = messages or []

    def fetch(self) -> list[RawInbound]:
        return list(self.messages)


def get_inbound_backend() -> InboundBackend:
    # IMAP real implementation reserved for production config; default mock
    return MockInboundBackend()


def classify_response(body: str) -> str:
    text = body.lower()
    if "undeliverable" in text or "delivery failure" in text:
        return InboundMessage.Classification.BOUNCE
    if any(w in text for w in ("confirm", "verified", "records match", "genuine")):
        return InboundMessage.Classification.CONFIRM
    if any(w in text for w in ("deny", "does not match", "not a student", "fabricated")):
        return InboundMessage.Classification.DENY
    if any(w in text for w in ("need more", "additional", "please provide")):
        return InboundMessage.Classification.NEED_INFO
    return InboundMessage.Classification.UNKNOWN


def extract_confirmation_fields(body: str) -> dict:
    fields: dict = {}
    year = re.search(r"(19|20)\d{2}", body)
    if year:
        fields["mentioned_year"] = year.group(0)
    return fields


def match_thread(*, job: VerificationJob | None, in_reply_to: str, subject: str) -> EmailThread | None:
    if in_reply_to:
        outbound = OutboundMessage.objects.filter(provider_message_id=in_reply_to).first()
        if outbound:
            thread, _ = EmailThread.objects.get_or_create(
                job=outbound.job,
                outbound=outbound,
                defaults={"subject": subject},
            )
            return thread
    if job:
        thread, _ = EmailThread.objects.get_or_create(job=job, defaults={"subject": subject})
        return thread
    return None


def ingest_inbound(raw: RawInbound, *, job: VerificationJob | None = None) -> InboundMessage | None:
    if InboundMessage.objects.filter(message_id=raw.message_id).exists():
        return InboundMessage.objects.get(message_id=raw.message_id)
    thread = match_thread(job=job, in_reply_to=raw.in_reply_to, subject=raw.subject)
    if thread is None:
        return None
    classification = classify_response(raw.body)
    extracted = extract_confirmation_fields(raw.body)
    return InboundMessage.objects.create(
        thread=thread,
        message_id=raw.message_id,
        in_reply_to=raw.in_reply_to,
        from_email=raw.from_email,
        classification=classification,
        extracted_fields=extracted,
        body_redacted="[REDACTED]",
    )


def poll_inbound(*, backend: InboundBackend | None = None) -> int:
    backend = backend or get_inbound_backend()
    count = 0
    for raw in backend.fetch():
        if ingest_inbound(raw):
            count += 1
    return count
