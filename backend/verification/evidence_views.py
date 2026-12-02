"""Evidence download — open in OPEN_MODE; otherwise operators/admins/auditors only."""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from audit.services import append_audit_event
from crypto.service import EncryptedPayload, get_encryption_service
from verification.models import EvidenceArtifact


class CanDownloadEvidence(BasePermission):
    def has_permission(self, request, view) -> bool:  # noqa: ANN001
        if getattr(settings, "OPEN_MODE", False):
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.role == Role.ADMIN:
            return True
        return user.role in {Role.OPERATOR, Role.AUDITOR}


class EvidenceDownloadView(APIView):
    def get_permissions(self):
        if getattr(settings, "OPEN_MODE", False):
            return [AllowAny()]
        return [CanDownloadEvidence()]

    def get_authenticators(self):
        if getattr(settings, "OPEN_MODE", False):
            return []
        return super().get_authenticators()

    def get(self, request, evidence_id):
        try:
            art = EvidenceArtifact.objects.select_related("run", "run__job").get(pk=evidence_id)
        except EvidenceArtifact.DoesNotExist:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        path = Path(art.storage_path)
        if not path.exists():
            return Response({"detail": "Evidence missing"}, status=status.HTTP_404_NOT_FOUND)

        if art.encryption_key_id == "open-plaintext" or path.suffix == ".bin":
            data = path.read_bytes()
        else:
            raw = path.read_text().splitlines()
            if len(raw) < 3:
                return Response({"detail": "Corrupt evidence package"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            payload = EncryptedPayload(
                key_id=raw[2], ciphertext_b64=raw[0], nonce_b64=raw[1], aad=f"evidence:{art.run_id}"
            )
            try:
                data = get_encryption_service().decrypt_bytes(payload)
            except Exception:  # noqa: BLE001
                payload = EncryptedPayload(
                    key_id=raw[2], ciphertext_b64=raw[0], nonce_b64=raw[1], aad=f"evidence:{art.run.id}"
                )
                data = get_encryption_service().decrypt_bytes(payload)

        actor = request.user
        append_audit_event(
            actor_type="user" if getattr(actor, "is_authenticated", False) else "anonymous",
            actor_id=str(actor.pk) if getattr(actor, "is_authenticated", False) else "open",
            action="evidence.downloaded",
            resource_type="evidence",
            resource_id=str(art.id),
            payload={"job_id": str(art.run.job_id), "kind": art.kind},
        )
        content_type = art.content_type or "application/octet-stream"
        resp = HttpResponse(data, content_type=content_type)
        resp["Content-Disposition"] = f'attachment; filename="evidence-{art.id}.bin"'
        resp["X-Evidence-Checksum"] = art.checksum_sha256
        return resp
