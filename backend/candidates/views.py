from __future__ import annotations

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone

from accounts.permissions import IsOperatorOrAdmin
from audit.services import append_audit_event
from candidates.models import Candidate, ConsentRecord
from candidates.serializers import CandidateSerializer, ConsentSerializer


class CandidateViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOperatorOrAdmin]
    serializer_class = CandidateSerializer
    queryset = Candidate.objects.prefetch_related("education_claims", "consents").all()

    def perform_create(self, serializer):
        candidate = serializer.save()
        user = self.request.user
        append_audit_event(
            actor_type="user" if getattr(user, "is_authenticated", False) else "anonymous",
            actor_id=str(user.pk) if getattr(user, "is_authenticated", False) else "open",
            action="candidates.created",
            resource_type="candidate",
            resource_id=str(candidate.id),
            payload={"external_ref": candidate.external_ref},
        )

    @action(detail=True, methods=["post"])
    def consent(self, request, pk=None):
        candidate = self.get_object()
        granted = bool(request.data.get("granted", True))
        user = request.user if getattr(request.user, "is_authenticated", False) else None
        record = ConsentRecord.objects.create(
            candidate=candidate,
            granted=granted,
            granted_at=timezone.now() if granted else None,
            evidence_note=request.data.get("evidence_note", ""),
            recorded_by=user,
        )
        append_audit_event(
            actor_type="user" if user else "anonymous",
            actor_id=str(user.pk) if user else "open",
            action="candidates.consent_recorded",
            resource_type="candidate",
            resource_id=str(candidate.id),
            payload={"granted": granted},
        )
        return Response(ConsentSerializer(record).data)
