"""Verification jobs, runs, evidence, and validation results."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from candidates.models import Candidate, EducationClaim
from discovery.models import UniversityPortal
from verification.statuses import VerificationStatus


class VerificationJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="verification_jobs")
    claim = models.ForeignKey(EducationClaim, on_delete=models.CASCADE, related_name="verification_jobs")
    university = models.ForeignKey(
        UniversityPortal,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verification_jobs",
    )
    status = models.CharField(
        max_length=64,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    consent_attested = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")
    execution_mode = models.CharField(
        max_length=32,
        default="simulated",
        help_text="simulated | live — simulated results are never production VERIFIED",
    )
    is_simulated = models.BooleanField(
        default=True,
        help_text="True when browser/LLM ran in mock/simulated mode",
    )

    class Meta:
        ordering = ["-created_at"]


class VerificationRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(VerificationJob, on_delete=models.CASCADE, related_name="runs")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=64, choices=VerificationStatus.choices, default=VerificationStatus.RUNNING)
    agent_reasoning = models.JSONField(default=list, blank=True)
    diagnostics = models.JSONField(default=dict, blank=True)
    error_code = models.CharField(max_length=64, blank=True, default="")
    execution_mode = models.CharField(max_length=32, default="simulated")
    is_simulated = models.BooleanField(default=True)

    class Meta:
        ordering = ["-started_at"]


class ExtractedRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(VerificationRun, on_delete=models.CASCADE, related_name="extracted_records")
    fields = models.JSONField(default=dict, blank=True)
    raw_text_redacted = models.TextField(blank=True, default="")
    provenance = models.JSONField(default=dict, blank=True)
    extracted_at = models.DateTimeField(auto_now_add=True)


class ValidationResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.OneToOneField(VerificationRun, on_delete=models.CASCADE, related_name="validation_result")
    status = models.CharField(max_length=64, choices=VerificationStatus.choices)
    field_comparisons = models.JSONField(default=list, blank=True)
    decided_at = models.DateTimeField(auto_now_add=True)
    decision_source = models.CharField(max_length=64, default="deterministic_validator")


class EvidenceArtifact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(VerificationRun, on_delete=models.CASCADE, related_name="evidence")
    kind = models.CharField(max_length=64, default="screenshot")
    storage_backend = models.CharField(max_length=32, default="local")
    storage_path = models.CharField(max_length=1024)
    checksum_sha256 = models.CharField(max_length=64)
    encryption_key_id = models.CharField(max_length=64)
    content_type = models.CharField(max_length=128, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    provenance = models.JSONField(default=dict, blank=True)


class AgentSession(models.Model):
    """Interactive agent flow: university → portal questions → answers → JSON result."""

    class Step(models.TextChoices):
        AWAITING_UNIVERSITY = "awaiting_university", "Awaiting University"
        AWAITING_ANSWERS = "awaiting_answers", "Awaiting Answers"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="agent_sessions",
    )
    step = models.CharField(max_length=32, choices=Step.choices, default=Step.AWAITING_UNIVERSITY)
    university_name = models.CharField(max_length=255, blank=True, default="")
    university_id = models.UUIDField(null=True, blank=True)
    form_id = models.UUIDField(null=True, blank=True)
    questions = models.JSONField(default=list, blank=True)
    answers = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error = models.CharField(max_length=255, blank=True, default="")
    mode = models.CharField(max_length=16, default="mock")
    verification_job_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

