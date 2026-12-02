"""Encrypted model fields for sensitive PII (passthrough when OPEN_MODE)."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from crypto.service import EncryptionError, get_encryption_service


def _encryption_disabled() -> bool:
    return bool(getattr(settings, "DISABLE_ENCRYPTION", False) or getattr(settings, "OPEN_MODE", False))


class EncryptedTextField(models.TextField):
    """Stores ciphertext in DB when encryption is on; plaintext in OPEN_MODE."""

    description = "AES-GCM encrypted text (or plaintext when encryption disabled)"

    def from_db_value(self, value, expression, connection):  # noqa: ANN001
        if value is None or value == "":
            return value
        if _encryption_disabled():
            # Still decrypt legacy ciphertext rows if present
            if isinstance(value, str) and value.startswith('{"key_id":'):
                try:
                    return get_encryption_service().decrypt_text(value)
                except EncryptionError:
                    return value
            return value
        return get_encryption_service().decrypt_text(value)

    def get_prep_value(self, value):  # noqa: ANN001
        if value is None or value == "":
            return value
        if isinstance(value, str) and value.startswith('{"key_id":'):
            return value
        if _encryption_disabled():
            return str(value)
        return get_encryption_service().encrypt_text(str(value), aad="field")

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        return name, path, args, kwargs
