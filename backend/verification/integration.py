"""Optional ApplyWizz / external integration helpers (Phase 10)."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from django.conf import settings


def build_verification_report(job) -> dict[str, Any]:
    run = job.runs.order_by("-started_at").first()
    validation = getattr(run, "validation_result", None) if run else None
    return {
        "verification_id": str(job.id),
        "candidate_id": str(job.candidate_id),
        "university": job.claim.university_name,
        "qualification": job.claim.degree,
        "status": job.status,
        "execution_mode": job.execution_mode,
        "is_simulated": job.is_simulated,
        "is_production_verified": job.status == "VERIFIED" and not job.is_simulated,
        "field_comparisons": validation.field_comparisons if validation else [],
        "decision_source": validation.decision_source if validation else None,
        "evidence": [
            {
                "id": str(e.id),
                "kind": e.kind,
                "checksum_sha256": e.checksum_sha256,
                "download": f"/api/v1/evidence/{e.id}/download/",
            }
            for e in (run.evidence.all() if run else [])
        ],
        "diagnostics": run.diagnostics if run else {},
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
    }


def sign_webhook_payload(payload: dict[str, Any], secret: str | None = None) -> str:
    key = (secret or getattr(settings, "EMAIL_INBOUND_WEBHOOK_SECRET", "") or "dev-webhook").encode()
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(key, body, hashlib.sha256).hexdigest()
