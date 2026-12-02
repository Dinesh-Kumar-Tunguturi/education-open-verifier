"""Candidate records, consent, and education claims."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from crypto.fields import EncryptedTextField


class Candidate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    external_ref = models.CharField(max_length=128, blank=True, default="", db_index=True)
    full_name_encrypted = EncryptedTextField()
    email_encrypted = EncryptedTextField(blank=True, default="")
    phone_encrypted = EncryptedTextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="candidates_created",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Candidate({self.id})"


class ConsentRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="consents")
    purpose = models.CharField(max_length=128, default="education_verification")
    granted = models.BooleanField(default=False)
    granted_at = models.DateTimeField(null=True, blank=True)
    evidence_note = models.CharField(max_length=255, blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class EducationClaim(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="education_claims")
    university_name = models.CharField(max_length=255)
    university_code = models.CharField(max_length=64, blank=True, default="")
    degree = models.CharField(max_length=128, blank=True, default="")
    branch = models.CharField(max_length=128, blank=True, default="")
    hall_ticket_encrypted = EncryptedTextField()
    passed_out_year = models.PositiveIntegerField(null=True, blank=True)
    additional_fields = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
