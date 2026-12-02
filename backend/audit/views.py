from __future__ import annotations

from rest_framework import generics
from rest_framework.serializers import ModelSerializer

from accounts.permissions import IsAuditorOrAdmin
from audit.models import AuditEvent
from audit.services import record_audit_access


class AuditEventSerializer(ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = (
            "sequence",
            "created_at",
            "actor_type",
            "actor_id",
            "action",
            "resource_type",
            "resource_id",
            "payload_redacted",
            "prev_hash",
            "event_hash",
        )


class AuditEventListView(generics.ListAPIView):
    permission_classes = [IsAuditorOrAdmin]
    serializer_class = AuditEventSerializer
    queryset = AuditEvent.objects.all().order_by("-sequence")

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        data = response.data
        if isinstance(data, dict):
            count = data.get("count", len(data.get("results", [])))
        else:
            count = len(data)
        user = request.user
        record_audit_access(
            actor_id=str(user.pk) if getattr(user, "is_authenticated", False) else "open",
            query={"path": request.path, "params": dict(request.query_params)},
            result_count=int(count) if isinstance(count, int) else 0,
        )
        return response
