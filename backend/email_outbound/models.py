"""Outbound institutional email tracking."""

from __future__ import annotations

import uuid

from django.db import models

from candidates.models import Candidate
from verification.models import VerificationJob


class InstitutionContact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution_name = models.CharField(max_length=255)
    email = models.EmailField()
    source = models.CharField(max_length=255, help_text="Trusted source URL or document ref")
    verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("institution_name", "email")


class OutboundMessage(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        BLOCKED = "blocked", "Blocked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(VerificationJob, on_delete=models.CASCADE, related_name="outbound_messages")
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="outbound_messages")
    contact = models.ForeignKey(InstitutionContact, on_delete=models.PROTECT, related_name="outbound_messages")
    idempotency_key = models.CharField(max_length=128, unique=True)
    subject = models.CharField(max_length=255)
    body_redacted = models.TextField()
    provider_message_id = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.QUEUED)
    error = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
