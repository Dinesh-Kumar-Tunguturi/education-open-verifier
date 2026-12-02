from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from candidates.models import Candidate, ConsentRecord, EducationClaim


class EducationClaimSerializer(serializers.ModelSerializer):
    hall_ticket = serializers.CharField(write_only=True)

    class Meta:
        model = EducationClaim
        fields = (
            "id",
            "university_name",
            "university_code",
            "degree",
            "branch",
            "hall_ticket",
            "passed_out_year",
            "additional_fields",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def create(self, validated_data):
        hall = validated_data.pop("hall_ticket")
        return EducationClaim.objects.create(hall_ticket_encrypted=hall, **validated_data)


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsentRecord
        fields = ("id", "purpose", "granted", "granted_at", "evidence_note", "created_at")
        read_only_fields = ("id", "granted_at", "created_at")


class CandidateSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(write_only=True)
    email = serializers.EmailField(write_only=True, required=False, allow_blank=True)
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    education_claims = EducationClaimSerializer(many=True, required=False)
    consents = ConsentSerializer(many=True, read_only=True)
    consent_granted = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = Candidate
        fields = (
            "id",
            "external_ref",
            "full_name",
            "email",
            "phone",
            "education_claims",
            "consents",
            "consent_granted",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "consents", "created_at", "updated_at")

    def create(self, validated_data):
        claims = validated_data.pop("education_claims", [])
        consent_granted = validated_data.pop("consent_granted", False)
        full_name = validated_data.pop("full_name")
        email = validated_data.pop("email", "")
        phone = validated_data.pop("phone", "")
        user = self.context["request"].user
        candidate = Candidate.objects.create(
            full_name_encrypted=full_name,
            email_encrypted=email,
            phone_encrypted=phone,
            created_by=user if user.is_authenticated else None,
            **validated_data,
        )
        for claim in claims:
            hall = claim.pop("hall_ticket")
            EducationClaim.objects.create(candidate=candidate, hall_ticket_encrypted=hall, **claim)
        if consent_granted:
            ConsentRecord.objects.create(
                candidate=candidate,
                granted=True,
                granted_at=timezone.now(),
                recorded_by=user if user.is_authenticated else None,
                evidence_note="attested_on_create",
            )
        return candidate

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Operators see masked identifiers only in list/detail by default
        data["display_name_masked"] = "***"
        data["has_consent"] = instance.consents.filter(granted=True).exists()
        return data
