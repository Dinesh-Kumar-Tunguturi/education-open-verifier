"""Encryption key metadata — never store raw key material."""

from __future__ import annotations

from django.db import models


class EncryptionKeyMetadata(models.Model):
    key_id = models.CharField(max_length=64, unique=True)
    version = models.PositiveIntegerField(default=1)
    algorithm = models.CharField(max_length=64, default="AES-256-GCM-envelope")
    created_at = models.DateTimeField(auto_now_add=True)
    rotated_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.key_id} v{self.version}"
