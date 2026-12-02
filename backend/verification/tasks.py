"""Celery tasks for verification runs."""

from __future__ import annotations

from celery import shared_task
from django.utils import timezone

from audit.services import append_audit_event
from verification.models import VerificationJob, VerificationRun
from verification.statuses import VerificationStatus


@shared_task(bind=True, max_retries=3)
def run_verification_job(self, job_id: str) -> dict:
    from ai_orchestrator.service import VerificationOrchestrator

    try:
        job = VerificationJob.objects.select_related("candidate", "claim").get(pk=job_id)
    except VerificationJob.DoesNotExist:
        return {"error": "job_not_found"}

    job.status = VerificationStatus.RUNNING
    job.save(update_fields=["status", "updated_at"])
    run = VerificationRun.objects.create(job=job, status=VerificationStatus.RUNNING)

    append_audit_event(
        actor_type="system",
        actor_id="celery",
        action="verification.run_started",
        resource_type="verification_job",
        resource_id=str(job.id),
        payload={"run_id": str(run.id)},
    )

    try:
        orchestrator = VerificationOrchestrator()
        outcome = orchestrator.execute(job=job, run=run)
        run.status = outcome["status"]
        run.agent_reasoning = outcome.get("reasoning", [])
        run.diagnostics = outcome.get("diagnostics", {})
        run.finished_at = timezone.now()
        run.save()
        job.status = outcome["status"]
        job.save(update_fields=["status", "updated_at"])
        append_audit_event(
            actor_type="system",
            actor_id="celery",
            action="verification.run_finished",
            resource_type="verification_job",
            resource_id=str(job.id),
            payload={"status": outcome["status"], "run_id": str(run.id)},
        )
        return {"job_id": job_id, "status": outcome["status"]}
    except Exception as exc:  # noqa: BLE001
        run.status = VerificationStatus.PORTAL_ERROR
        run.error_code = "unhandled_exception"
        run.diagnostics = {"error_type": type(exc).__name__}
        run.finished_at = timezone.now()
        run.save()
        job.status = VerificationStatus.PORTAL_ERROR
        job.save(update_fields=["status", "updated_at"])
        append_audit_event(
            actor_type="system",
            actor_id="celery",
            action="verification.run_failed",
            resource_type="verification_job",
            resource_id=str(job.id),
            payload={"error_type": type(exc).__name__},
        )
        raise
