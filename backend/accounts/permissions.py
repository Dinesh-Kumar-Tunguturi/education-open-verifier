"""RBAC helpers — all roles allowed when OPEN_MODE is on."""

from __future__ import annotations

from django.conf import settings
from rest_framework.permissions import BasePermission

from accounts.models import Role


class HasRole(BasePermission):
    allowed_roles: set[str] = set()

    def has_permission(self, request, view) -> bool:  # noqa: ANN001
        if getattr(settings, "OPEN_MODE", False):
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        return getattr(user, "role", None) in self.allowed_roles


class IsAdmin(HasRole):
    allowed_roles = {Role.ADMIN}


class IsOperatorOrAdmin(HasRole):
    allowed_roles = {Role.OPERATOR, Role.ADMIN}


class IsAuditorOrAdmin(HasRole):
    allowed_roles = {Role.AUDITOR, Role.ADMIN}
