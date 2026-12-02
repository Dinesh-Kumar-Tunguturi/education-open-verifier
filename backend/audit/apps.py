from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "audit"

    def ready(self):
        from django.db.models.signals import post_migrate

        from audit.db_hardening import install_append_only_triggers

        post_migrate.connect(install_append_only_triggers, sender=self)
