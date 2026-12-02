from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.permissions import IsAdmin
from accounts.serializers import RegisterSerializer, UserSerializer
from audit.services import append_audit_event

User = get_user_model()


class MeView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        if getattr(request.user, "is_authenticated", False):
            return Response(UserSerializer(request.user).data)
        return Response({"username": "open", "role": "OPERATOR", "open_mode": True})


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [IsAdmin]

    def perform_create(self, serializer):
        user = serializer.save()
        append_audit_event(
            actor_type="user",
            actor_id=str(self.request.user.pk),
            action="accounts.user_created",
            resource_type="user",
            resource_id=str(user.pk),
            payload={"username": user.username, "role": user.role},
        )


class HealthView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []

    def get(self, request):
        return Response({"status": "ok", "service": "eduagent-api"})


class ReadyView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []

    def get(self, request):
        from django.db import connection

        try:
            connection.ensure_connection()
            db_ok = True
        except Exception:  # noqa: BLE001
            db_ok = False
        code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response({"status": "ready" if db_ok else "not_ready", "database": db_ok}, status=code)


class AuditedTokenObtainPairView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            append_audit_event(
                actor_type="user",
                actor_id=request.data.get("username", ""),
                action="accounts.login",
                resource_type="session",
                resource_id="",
                payload={"result": "success"},
            )
        return response
