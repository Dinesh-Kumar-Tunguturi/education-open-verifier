"""Append-only audit events with hash chaining."""

from __future__ import annotations

from django.db import models


class AuditEvent(models.Model):
    """Immutable audit record. Application must only INSERT; DB triggers enforce."""

    sequence = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor_type = models.CharField(max_length=32)
    actor_id = models.CharField(max_length=128, blank=True, default="")
    action = models.CharField(max_length=128, db_index=True)
    resource_type = models.CharField(max_length=64, blank=True, default="")
    resource_id = models.CharField(max_length=128, blank=True, default="")
    payload_redacted = models.JSONField(default=dict, blank=True)
    prev_hash = models.CharField(max_length=64)
    event_hash = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ["sequence"]
        verbose_name = "audit event"
        verbose_name_plural = "audit events"
        permissions = [
            ("view_audittrail", "Can view audit trail"),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None and not self._state.adding:
            raise RuntimeError("AuditEvent is append-only; updates are forbidden")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("AuditEvent is append-only; deletes are forbidden")


class AuditAccessEvent(models.Model):
    """Who accessed the audit trail."""

    id = models.BigAutoField(primary_key=True)
    accessed_at = models.DateTimeField(auto_now_add=True)
    actor_id = models.CharField(max_length=128)
    query = models.JSONField(default=dict, blank=True)
    result_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-accessed_at"]

    def save(self, *args, **kwargs):
        if self.pk is not None and not self._state.adding:
            raise RuntimeError("AuditAccessEvent is append-only")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("AuditAccessEvent is append-only")
