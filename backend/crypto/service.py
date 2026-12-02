"""Encryption service: envelope encryption, field-level PII, key rotation metadata."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings


class EncryptionError(Exception):
    """Raised when encryption or decryption fails."""


@dataclass(frozen=True)
class EncryptedPayload:
    key_id: str
    ciphertext_b64: str
    nonce_b64: str
    aad: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "key_id": self.key_id,
            "ciphertext_b64": self.ciphertext_b64,
            "nonce_b64": self.nonce_b64,
            "aad": self.aad,
        }

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> EncryptedPayload:
        return cls(
            key_id=data["key_id"],
            ciphertext_b64=data["ciphertext_b64"],
            nonce_b64=data["nonce_b64"],
            aad=data.get("aad", ""),
        )


class EncryptionService:
    """Envelope encryption using AES-256-GCM with versioned KEKs."""

    def __init__(
        self,
        master_key_b64: str | None = None,
        key_id: str | None = None,
        keyring: dict[str, bytes] | None = None,
    ) -> None:
        self.key_id = key_id or getattr(settings, "ENCRYPTION_KEY_ID", "kek-v1")
        self._keyring: dict[str, bytes] = keyring or {}
        raw = master_key_b64 if master_key_b64 is not None else getattr(settings, "ENCRYPTION_MASTER_KEY", "")
        if raw:
            self._keyring[self.key_id] = self._decode_key(raw)
        elif self.key_id not in self._keyring:
            # Dev fallback — deterministic from SECRET_KEY (not for production)
            derived = hashlib.sha256(
                f"eduagent-dev-kek:{settings.SECRET_KEY}".encode()
            ).digest()
            self._keyring[self.key_id] = derived

    @staticmethod
    def _decode_key(raw: str) -> bytes:
        try:
            key = base64.b64decode(raw)
        except Exception as exc:  # noqa: BLE001
            raise EncryptionError("Invalid ENCRYPTION_MASTER_KEY encoding") from exc
        if len(key) not in (16, 24, 32):
            raise EncryptionError("ENCRYPTION_MASTER_KEY must decode to 16/24/32 bytes")
        return key

    def _kek(self, key_id: str) -> bytes:
        if key_id not in self._keyring:
            raise EncryptionError(f"Unknown encryption key id: {key_id}")
        return self._keyring[key_id]

    def encrypt_bytes(self, plaintext: bytes, *, aad: str = "") -> EncryptedPayload:
        ensure_key_metadata(self.key_id)
        dek = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        aad_bytes = aad.encode()
        aes = AESGCM(dek)
        ciphertext = aes.encrypt(nonce, plaintext, aad_bytes)

        # Envelope: wrap DEK with KEK
        wrap_nonce = os.urandom(12)
        wrapped = AESGCM(self._kek(self.key_id)).encrypt(wrap_nonce, dek, aad_bytes)
        package = {
            "v": 1,
            "wrap_nonce": base64.b64encode(wrap_nonce).decode(),
            "wrapped_dek": base64.b64encode(wrapped).decode(),
            "data_nonce": base64.b64encode(nonce).decode(),
            "ciphertext": base64.b64encode(ciphertext).decode(),
        }
        blob = json.dumps(package, separators=(",", ":")).encode()
        return EncryptedPayload(
            key_id=self.key_id,
            ciphertext_b64=base64.b64encode(blob).decode(),
            nonce_b64=base64.b64encode(wrap_nonce).decode(),
            aad=aad,
        )

    def decrypt_bytes(self, payload: EncryptedPayload) -> bytes:
        try:
            package = json.loads(base64.b64decode(payload.ciphertext_b64))
            wrap_nonce = base64.b64decode(package["wrap_nonce"])
            wrapped_dek = base64.b64decode(package["wrapped_dek"])
            data_nonce = base64.b64decode(package["data_nonce"])
            ciphertext = base64.b64decode(package["ciphertext"])
            aad_bytes = payload.aad.encode()
            dek = AESGCM(self._kek(payload.key_id)).decrypt(wrap_nonce, wrapped_dek, aad_bytes)
            return AESGCM(dek).decrypt(data_nonce, ciphertext, aad_bytes)
        except EncryptionError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EncryptionError("Decryption failed") from exc

    def encrypt_text(self, plaintext: str, *, aad: str = "") -> str:
        payload = self.encrypt_bytes(plaintext.encode("utf-8"), aad=aad)
        return json.dumps(payload.to_dict(), separators=(",", ":"))

    def decrypt_text(self, serialized: str) -> str:
        payload = EncryptedPayload.from_dict(json.loads(serialized))
        return self.decrypt_bytes(payload).decode("utf-8")

    def encrypt_json(self, data: Any, *, aad: str = "") -> str:
        return self.encrypt_text(json.dumps(data, separators=(",", ":")), aad=aad)

    def decrypt_json(self, serialized: str) -> Any:
        return json.loads(self.decrypt_text(serialized))

    def rotate_keys(self, new_key_id: str, new_master_key_b64: str) -> None:
        self._keyring[new_key_id] = self._decode_key(new_master_key_b64)
        self.key_id = new_key_id

    def reencrypt(self, serialized: str, *, aad: str = "") -> str:
        plaintext = self.decrypt_text(serialized)
        return self.encrypt_text(plaintext, aad=aad or "")


_default_service: EncryptionService | None = None


def ensure_key_metadata(key_id: str, *, version: int = 1) -> None:
    """Persist encryption key metadata (never stores raw key material)."""
    try:
        from crypto.models import EncryptionKeyMetadata

        EncryptionKeyMetadata.objects.update_or_create(
            key_id=key_id,
            defaults={
                "version": version,
                "algorithm": "AES-256-GCM-envelope",
                "is_active": True,
                "notes": "managed_by_encryption_service",
            },
        )
    except Exception:  # noqa: BLE001
        # DB may be unavailable during early bootstrap/unit tests without apps.
        return


def get_encryption_service() -> EncryptionService:
    global _default_service
    if _default_service is None:
        _default_service = EncryptionService()
        try:
            ensure_key_metadata(_default_service.key_id)
        except Exception:  # noqa: BLE001
            pass
    return _default_service
