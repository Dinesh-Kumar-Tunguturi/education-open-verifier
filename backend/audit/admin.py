from django.contrib import admin

from audit.models import AuditAccessEvent, AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("sequence", "created_at", "action", "actor_type", "actor_id", "resource_type")
    readonly_fields = [f.name for f in AuditEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditAccessEvent)
class AuditAccessEventAdmin(admin.ModelAdmin):
    list_display = ("id", "accessed_at", "actor_id", "result_count")
    readonly_fields = [f.name for f in AuditAccessEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
