"""Independent authentication and RBAC."""

from __future__ import annotations

from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Admin"
    OPERATOR = "operator", "Operator"
    AUDITOR = "auditor", "Auditor"
    API_CLIENT = "api_client", "API Client"


class User(AbstractUser):
    role = models.CharField(max_length=32, choices=Role.choices, default=Role.OPERATOR)
    is_api_client = models.BooleanField(default=False)
    api_client_name = models.CharField(max_length=128, blank=True, default="")

    class Meta:
        ordering = ["username"]

    def has_role(self, *roles: str) -> bool:
        if self.is_superuser or self.role == Role.ADMIN:
            return True
        return self.role in roles
