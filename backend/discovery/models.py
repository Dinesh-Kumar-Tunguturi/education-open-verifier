"""Persistent university and form discovery memory."""

from __future__ import annotations

import uuid

from django.db import models


class UniversityPortal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=64, blank=True, default="", db_index=True)
    entry_url = models.URLField(max_length=1024)
    source_portal = models.CharField(max_length=255, default="tg_che")
    is_active = models.BooleanField(default=True)
    discovered_at = models.DateTimeField(auto_now_add=True)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["name"]
        unique_together = ("source_portal", "entry_url")

    def __str__(self) -> str:
        return self.name


class DiscoveredForm(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    university = models.ForeignKey(UniversityPortal, on_delete=models.CASCADE, related_name="forms")
    form_url = models.URLField(max_length=1024)
    form_method = models.CharField(max_length=16, default="POST")
    form_action = models.CharField(max_length=1024, blank=True, default="")
    schema_version = models.PositiveIntegerField(default=1)
    raw_schema = models.JSONField(default=dict, blank=True)
    discovered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class FormField(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    form = models.ForeignKey(DiscoveredForm, on_delete=models.CASCADE, related_name="fields")
    name = models.CharField(max_length=128)
    label = models.CharField(max_length=255, blank=True, default="")
    field_type = models.CharField(max_length=64, default="text")
    required = models.BooleanField(default=False)
    semantic_role = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="hall_ticket, degree, branch, year, etc.",
    )
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        unique_together = ("form", "name")


class FormOption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    field = models.ForeignKey(FormField, on_delete=models.CASCADE, related_name="options")
    value = models.CharField(max_length=255)
    label = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        unique_together = ("field", "value")
