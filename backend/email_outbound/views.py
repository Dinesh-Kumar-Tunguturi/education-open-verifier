from __future__ import annotations

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOperatorOrAdmin
from audit.services import append_audit_event
from email_outbound.models import InstitutionContact
from email_outbound.service import send_institutional_request
from verification.models import VerificationJob


class InstitutionContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = InstitutionContact
        fields = ("id", "institution_name", "email", "source", "verified", "created_at")
        read_only_fields = ("id", "created_at")


class SendInstitutionEmailView(APIView):
    permission_classes = [IsOperatorOrAdmin]

    def post(self, request):
        job_id = request.data.get("job_id")
        contact_id = request.data.get("contact_id")
        subject = request.data.get("subject", "Education verification request")
        body = request.data.get("body", "Please confirm the academic record. Details provided securely.")
        job = VerificationJob.objects.get(pk=job_id)
        contact = InstitutionContact.objects.get(pk=contact_id)
        try:
            message = send_institutional_request(job=job, contact=contact, subject=subject, body=body)
        except (ValueError, PermissionError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        append_audit_event(
            actor_type="user" if getattr(user, "is_authenticated", False) else "anonymous",
            actor_id=str(user.pk) if getattr(user, "is_authenticated", False) else "open",
            action="email.outbound_attempt",
            resource_type="outbound_message",
            resource_id=str(message.id),
            payload={"status": message.status},
        )
        return Response(
            {"id": str(message.id), "status": message.status, "provider_message_id": message.provider_message_id}
        )


class InstitutionContactCreateView(APIView):
    permission_classes = [IsOperatorOrAdmin]

    def post(self, request):
        ser = InstitutionContactSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        # Never invent — require explicit source + verified flag from operator
        contact = ser.save()
        return Response(InstitutionContactSerializer(contact).data, status=status.HTTP_201_CREATED)
