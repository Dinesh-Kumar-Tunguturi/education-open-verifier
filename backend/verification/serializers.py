from __future__ import annotations

from rest_framework import serializers

from candidates.models import EducationClaim
from verification.models import EvidenceArtifact, VerificationJob, VerificationRun
from verification.statuses import VerificationStatus


class EvidenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = EvidenceArtifact
        fields = (
            "id",
            "kind",
            "storage_backend",
            "checksum_sha256",
            "encryption_key_id",
            "content_type",
            "created_at",
            "provenance",
        )


class VerificationRunSerializer(serializers.ModelSerializer):
    evidence = EvidenceSerializer(many=True, read_only=True)

    class Meta:
        model = VerificationRun
        fields = (
            "id",
            "started_at",
            "finished_at",
            "status",
            "error_code",
            "diagnostics",
            "execution_mode",
            "is_simulated",
            "evidence",
        )


class VerificationJobSerializer(serializers.ModelSerializer):
    runs = VerificationRunSerializer(many=True, read_only=True)
    claim_id = serializers.UUIDField(write_only=True)
    is_production_verified = serializers.SerializerMethodField()

    class Meta:
        model = VerificationJob
        fields = (
            "id",
            "candidate",
            "claim",
            "claim_id",
            "university",
            "status",
            "consent_attested",
            "notes",
            "execution_mode",
            "is_simulated",
            "is_production_verified",
            "created_at",
            "updated_at",
            "runs",
        )
        read_only_fields = (
            "id",
            "candidate",
            "claim",
            "status",
            "execution_mode",
            "is_simulated",
            "is_production_verified",
            "created_at",
            "updated_at",
            "runs",
        )

    def get_is_production_verified(self, obj) -> bool:
        return obj.status == VerificationStatus.VERIFIED and not obj.is_simulated

    def validate(self, attrs):
        claim = EducationClaim.objects.select_related("candidate").get(pk=attrs["claim_id"])
        attrs["claim"] = claim
        attrs["candidate"] = claim.candidate
        if not attrs.get("consent_attested") and not claim.candidate.consents.filter(granted=True).exists():
            raise serializers.ValidationError("Candidate consent is required before verification")
        return attrs

    def create(self, validated_data):
        validated_data.pop("claim_id", None)
        claim = validated_data["claim"]
        user = self.context["request"].user
        return VerificationJob.objects.create(
            candidate=claim.candidate,
            claim=claim,
            university=validated_data.get("university"),
            consent_attested=True,
            notes=validated_data.get("notes", ""),
            created_by=user,
            status=VerificationStatus.PENDING,
        )
