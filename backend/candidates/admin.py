from django.contrib import admin

from candidates.models import Candidate, ConsentRecord, EducationClaim


class EducationClaimInline(admin.TabularInline):
    model = EducationClaim
    extra = 0


class ConsentInline(admin.TabularInline):
    model = ConsentRecord
    extra = 0


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("id", "external_ref", "created_at")
    inlines = [EducationClaimInline, ConsentInline]
