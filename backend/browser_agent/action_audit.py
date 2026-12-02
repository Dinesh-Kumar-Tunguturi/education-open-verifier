"""Record browser action attempts without PII."""

from __future__ import annotations

import logging
import os
from typing import Any

from browser_agent.actions import AgentAction

logger = logging.getLogger(__name__)


def record_browser_action(
    *,
    job_id: str = "",
    run_id: str = "",
    action: AgentAction,
    accepted: bool,
    outcome: dict[str, Any] | None = None,
    failure_reason: str = "",
    url: str = "",
    page_class: str = "",
    evidence_id: str = "",
) -> None:
    """Best-effort audit. Never interrupts browser execution."""
    payload = {
        "job_id": job_id,
        "run_id": run_id,
        "action": action.action,
        "accepted": accepted,
        "url": url[:256],
        "page_class": page_class,
        "evidence_id": evidence_id,
        "failure_reason": failure_reason[:256],
        "outcome_keys": sorted((outcome or {}).keys()),
    }
    try:
        # Playwright sync API runs inside greenlets; Django may treat that as async.
        os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        from audit.services import append_audit_event

        append_audit_event(
            actor_type="browser_executor",
            actor_id=run_id or "browser",
            action=f"browser.{action.action}.{'ok' if accepted else 'rejected'}",
            resource_type="verification_run",
            resource_id=run_id,
            payload=payload,
        )
    except Exception:  # noqa: BLE001
        logger.debug("browser action audit skipped", exc_info=True)
