from django.contrib import admin

from verification.models import (
    EvidenceArtifact,
    ExtractedRecord,
    ValidationResult,
    VerificationJob,
    VerificationRun,
)


class RunInline(admin.TabularInline):
    model = VerificationRun
    extra = 0
    readonly_fields = ("status", "started_at", "finished_at", "error_code")


@admin.register(VerificationJob)
class VerificationJobAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "candidate", "created_at")
    list_filter = ("status",)
    inlines = [RunInline]


admin.site.register(EvidenceArtifact)
admin.site.register(ExtractedRecord)
admin.site.register(ValidationResult)
