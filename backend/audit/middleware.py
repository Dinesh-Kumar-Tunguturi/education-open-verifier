"""Lightweight request audit for mutating API calls (no PII)."""

from __future__ import annotations

from audit.services import append_audit_event


class RequestAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.path.startswith("/api/"):
            # Skip auth token noise and health
            if "auth/token" in request.path or request.path.endswith(("healthz", "readyz")):
                return response
            user = getattr(request, "user", None)
            actor_id = str(getattr(user, "pk", "")) if user and user.is_authenticated else "anonymous"
            try:
                append_audit_event(
                    actor_type="user" if actor_id != "anonymous" else "anonymous",
                    actor_id=actor_id,
                    action=f"http.{request.method.lower()}",
                    resource_type="http",
                    resource_id=request.path[:128],
                    payload={"status_code": response.status_code},
                )
            except Exception:  # noqa: BLE001
                # Never break requests due to audit
                pass
        return response
