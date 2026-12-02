"""Inbound email threads and messages."""

from __future__ import annotations

import uuid

from django.db import models

from email_outbound.models import OutboundMessage
from verification.models import VerificationJob


class EmailThread(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(VerificationJob, on_delete=models.CASCADE, related_name="email_threads")
    outbound = models.ForeignKey(
        OutboundMessage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="threads",
    )
    subject = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class InboundMessage(models.Model):
    class Classification(models.TextChoices):
        CONFIRM = "confirm", "Confirm"
        DENY = "deny", "Deny"
        NEED_INFO = "need_info", "Need Info"
        UNRELATED = "unrelated", "Unrelated"
        BOUNCE = "bounce", "Bounce"
        UNKNOWN = "unknown", "Unknown"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    thread = models.ForeignKey(EmailThread, on_delete=models.CASCADE, related_name="messages")
    message_id = models.CharField(max_length=255, unique=True)
    in_reply_to = models.CharField(max_length=255, blank=True, default="")
    from_email = models.EmailField()
    received_at = models.DateTimeField(auto_now_add=True)
    classification = models.CharField(
        max_length=32,
        choices=Classification.choices,
        default=Classification.UNKNOWN,
    )
    extracted_fields = models.JSONField(default=dict, blank=True)
    body_redacted = models.TextField(blank=True, default="")
    evidence_artifact_id = models.UUIDField(null=True, blank=True)
