"""Evidence storage helpers (encrypted or plaintext in OPEN_MODE)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from django.conf import settings

from crypto.service import get_encryption_service
from verification.models import EvidenceArtifact, VerificationRun


def _open_storage() -> bool:
    return bool(getattr(settings, "DISABLE_ENCRYPTION", False) or getattr(settings, "OPEN_MODE", False))


def store_evidence_bytes(
    *,
    run: VerificationRun,
    data: bytes,
    kind: str = "screenshot",
    content_type: str = "application/octet-stream",
    provenance: dict | None = None,
) -> EvidenceArtifact:
    checksum = hashlib.sha256(data).hexdigest()
    root = Path(settings.EVIDENCE_LOCAL_PATH)
    root.mkdir(parents=True, exist_ok=True)

    if _open_storage():
        filename = f"{run.id}_{kind}_{checksum[:12]}.bin"
        path = root / filename
        path.write_bytes(data)
        key_id = "open-plaintext"
    else:
        enc = get_encryption_service()
        payload = enc.encrypt_bytes(data, aad=f"evidence:{run.id}")
        filename = f"{run.id}_{kind}_{checksum[:12]}.enc"
        path = root / filename
        path.write_text(payload.ciphertext_b64 + "\n" + payload.nonce_b64 + "\n" + payload.key_id)
        key_id = payload.key_id

    return EvidenceArtifact.objects.create(
        run=run,
        kind=kind,
        storage_backend=settings.EVIDENCE_STORAGE_BACKEND,
        storage_path=str(path),
        checksum_sha256=checksum,
        encryption_key_id=key_id,
        content_type=content_type,
        provenance=provenance or {},
    )
