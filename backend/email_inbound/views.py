from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOperatorOrAdmin
from email_inbound.service import RawInbound, ingest_inbound, poll_inbound


class InboundWebhookView(APIView):
    permission_classes = [IsOperatorOrAdmin]

    def post(self, request):
        raw = RawInbound(
            message_id=request.data["message_id"],
            in_reply_to=request.data.get("in_reply_to", ""),
            from_email=request.data["from_email"],
            subject=request.data.get("subject", ""),
            body=request.data.get("body", ""),
        )
        msg = ingest_inbound(raw)
        if msg is None:
            return Response({"detail": "No matching thread"}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            {
                "id": str(msg.id),
                "classification": msg.classification,
                "extracted_fields": msg.extracted_fields,
            },
            status=status.HTTP_201_CREATED,
        )


class InboundPollView(APIView):
    permission_classes = [IsOperatorOrAdmin]

    def post(self, request):
        count = poll_inbound()
        return Response({"ingested": count})
