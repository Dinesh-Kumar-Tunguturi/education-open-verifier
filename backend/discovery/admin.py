from django.contrib import admin

from discovery.models import DiscoveredForm, FormField, FormOption, UniversityPortal


class FormFieldInline(admin.TabularInline):
    model = FormField
    extra = 0


@admin.register(UniversityPortal)
class UniversityPortalAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "source_portal", "is_active", "discovered_at")
    search_fields = ("name", "code", "entry_url")


@admin.register(DiscoveredForm)
class DiscoveredFormAdmin(admin.ModelAdmin):
    list_display = ("university", "form_url", "form_method", "updated_at")
    inlines = [FormFieldInline]


@admin.register(FormOption)
class FormOptionAdmin(admin.ModelAdmin):
    list_display = ("field", "value", "label")
