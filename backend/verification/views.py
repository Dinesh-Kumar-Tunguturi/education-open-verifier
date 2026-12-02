from __future__ import annotations

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from rest_framework.permissions import BasePermission

from accounts.models import Role
from accounts.permissions import IsOperatorOrAdmin
from audit.services import append_audit_event
from verification.models import VerificationJob
from verification.serializers import VerificationJobSerializer
from verification.statuses import VerificationStatus, may_send_institutional_email
from verification.tasks import run_verification_job


class IsOperatorAdminOrApiClient(BasePermission):
    def has_permission(self, request, view) -> bool:  # noqa: ANN001
        from django.conf import settings

        if getattr(settings, "OPEN_MODE", False):
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.role == Role.ADMIN:
            return True
        return user.role in {Role.OPERATOR, Role.API_CLIENT}


class VerificationJobViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOperatorAdminOrApiClient]
    serializer_class = VerificationJobSerializer
    queryset = VerificationJob.objects.select_related("candidate", "claim").prefetch_related("runs__evidence")
    http_method_names = ["get", "post", "head", "options"]

    def perform_create(self, serializer):
        job = serializer.save()
        user = self.request.user
        append_audit_event(
            actor_type="user" if getattr(user, "is_authenticated", False) else "anonymous",
            actor_id=str(user.pk) if getattr(user, "is_authenticated", False) else "open",
            action="verification.job_created",
            resource_type="verification_job",
            resource_id=str(job.id),
            payload={"consent_attested": job.consent_attested},
        )
        run_verification_job.delay(str(job.id))

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        job = self.get_object()
        if job.status == VerificationStatus.RUNNING:
            return Response({"detail": "Job already running"}, status=status.HTTP_409_CONFLICT)
        job.status = VerificationStatus.PENDING
        job.save(update_fields=["status", "updated_at"])
        run_verification_job.delay(str(job.id))
        return Response({"detail": "queued", "id": str(job.id)})

    @action(detail=True, methods=["get"])
    def email_eligibility(self, request, pk=None):
        job = self.get_object()
        return Response(
            {
                "status": job.status,
                "may_send_institutional_email": may_send_institutional_email(job.status),
            }
        )

    @action(detail=True, methods=["get"])
    def status(self, request, pk=None):
        job = self.get_object()
        return Response(
            {
                "id": str(job.id),
                "status": job.status,
                "execution_mode": job.execution_mode,
                "is_simulated": job.is_simulated,
                "is_production_verified": job.status == VerificationStatus.VERIFIED and not job.is_simulated,
                "updated_at": job.updated_at,
            }
        )

    @action(detail=True, methods=["get"])
    def report(self, request, pk=None):
        from verification.integration import build_verification_report

        job = self.get_object()
        return Response(build_verification_report(job))
