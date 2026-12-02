"""Hash-chained append-only audit writer."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from django.db import transaction

from audit.models import AuditAccessEvent, AuditEvent

GENESIS_HASH = "0" * 64


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def _hash_chain(prev_hash: str, body: dict[str, Any]) -> str:
    material = f"{prev_hash}|{_canonical(body)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def redact_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Strip common PII keys from audit payloads."""
    if not payload:
        return {}
    blocked = {
        "full_name",
        "name",
        "hall_ticket",
        "hall_ticket_number",
        "dob",
        "date_of_birth",
        "email",
        "phone",
        "address",
        "password",
        "ssn",
        "aadhaar",
    }
    redacted: dict[str, Any] = {}
    for key, value in payload.items():
        if key.lower() in blocked:
            redacted[key] = "[REDACTED]"
        elif isinstance(value, dict):
            redacted[key] = redact_payload(value)
        else:
            redacted[key] = value
    return redacted


@transaction.atomic
def append_audit_event(
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    resource_type: str = "",
    resource_id: str = "",
    payload: dict[str, Any] | None = None,
) -> AuditEvent:
    last = AuditEvent.objects.select_for_update().order_by("-sequence").first()
    prev_hash = last.event_hash if last else GENESIS_HASH
    redacted = redact_payload(payload)
    body = {
        "actor_type": actor_type,
        "actor_id": actor_id,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "payload_redacted": redacted,
        "prev_hash": prev_hash,
    }
    event_hash = _hash_chain(prev_hash, body)
    return AuditEvent.objects.create(
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload_redacted=redacted,
        prev_hash=prev_hash,
        event_hash=event_hash,
    )


def record_audit_access(*, actor_id: str, query: dict[str, Any], result_count: int) -> AuditAccessEvent:
    return AuditAccessEvent.objects.create(
        actor_id=actor_id,
        query=redact_payload(query),
        result_count=result_count,
    )


def verify_chain(limit: int | None = None) -> tuple[bool, str]:
    qs = AuditEvent.objects.order_by("sequence")
    if limit:
        qs = qs[:limit]
    prev = GENESIS_HASH
    for event in qs:
        body = {
            "actor_type": event.actor_type,
            "actor_id": event.actor_id,
            "action": event.action,
            "resource_type": event.resource_type,
            "resource_id": event.resource_id,
            "payload_redacted": event.payload_redacted,
            "prev_hash": event.prev_hash,
        }
        expected = _hash_chain(prev, body)
        if event.prev_hash != prev or event.event_hash != expected:
            return False, f"Chain break at sequence={event.sequence}"
        prev = event.event_hash
    return True, "ok"
