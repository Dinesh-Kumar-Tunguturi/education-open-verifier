from django.contrib import admin

from email_outbound.models import InstitutionContact, OutboundMessage


@admin.register(InstitutionContact)
class InstitutionContactAdmin(admin.ModelAdmin):
    list_display = ("institution_name", "email", "verified", "source")


@admin.register(OutboundMessage)
class OutboundMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "contact", "sent_at", "idempotency_key")
    readonly_fields = ("idempotency_key", "provider_message_id")
