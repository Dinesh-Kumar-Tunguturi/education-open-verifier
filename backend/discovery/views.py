from __future__ import annotations

from rest_framework import serializers, viewsets

from accounts.permissions import IsOperatorOrAdmin
from discovery.models import DiscoveredForm, UniversityPortal


class UniversitySerializer(serializers.ModelSerializer):
    class Meta:
        model = UniversityPortal
        fields = (
            "id",
            "name",
            "code",
            "entry_url",
            "source_portal",
            "is_active",
            "discovered_at",
            "last_verified_at",
            "metadata",
        )


class DiscoveredFormSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiscoveredForm
        fields = (
            "id",
            "university",
            "form_url",
            "form_method",
            "form_action",
            "schema_version",
            "raw_schema",
            "discovered_at",
            "updated_at",
        )


class UniversityViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsOperatorOrAdmin]
    serializer_class = UniversitySerializer
    queryset = UniversityPortal.objects.filter(is_active=True)


class DiscoveredFormViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsOperatorOrAdmin]
    serializer_class = DiscoveredFormSerializer
    queryset = DiscoveredForm.objects.select_related("university").all()
