"""AI-assisted university/form discovery using controlled browser actions."""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from browser_agent.actions import AgentAction
from browser_agent.executor import BrowserExecutor
from discovery.schema_diff import fingerprint_form
from discovery.semantics import annotate_fields
from discovery.service import persist_form_schema_versioned, upsert_university


class DiscoveryAgent:
    """Discover universities and forms dynamically via the action catalog."""

    def __init__(self, *, mode: str = "fixture", executor: BrowserExecutor | None = None):
        self.mode = mode
        self.executor = executor or BrowserExecutor(mode=mode if mode in {"mock", "fixture", "live"} else "mock")

    def discover_universities_from_select_page(self, select_url: str) -> list[dict[str, Any]]:
        # Browser work first; persist after session to avoid SQLite/Playwright lock issues.
        raw_links: list[dict[str, str]] = []
        with self.executor.session():
            self.executor.execute(AgentAction(action="navigate", args={"url": select_url}))
            self.executor.execute(AgentAction(action="inspect_page", args={}))
            links = self.executor.execute(AgentAction(action="list_links", args={})).get("links", [])
            for link in links:
                if link.get("blocked"):
                    continue
                name = (link.get("text") or "").strip()
                href = link.get("href") or ""
                if name and href:
                    raw_links.append({"name": name, "href": href})

        results: list[dict[str, Any]] = []
        for link in raw_links:
            uni = upsert_university(
                name=link["name"],
                entry_url=link["href"],
                metadata={
                    "discovery_source": "select_page_links",
                    "discovery_confidence": 0.85,
                    "last_checked_at": timezone.now().isoformat(),
                    "availability_status": "discovered",
                },
            )
            results.append({"id": str(uni.id), "name": uni.name, "entry_url": uni.entry_url})
        return results

    def discover_form_for_university(self, *, name: str, entry_url: str) -> dict[str, Any]:
        observed: dict[str, Any] = {}
        with self.executor.session():
            self.executor.execute(AgentAction(action="navigate", args={"url": entry_url}))
            observed["page"] = self.executor.execute(AgentAction(action="inspect_page", args={}))
            observed["page_class"] = self.executor.execute(AgentAction(action="classify_page", args={}))["page_class"]
            observed["raw_form"] = self.executor.execute(AgentAction(action="inspect_form", args={})).get("form")

        uni = upsert_university(name=name, entry_url=entry_url)
        raw_form = observed.get("raw_form")
        if not raw_form:
            return {
                "university_id": str(uni.id),
                "understood": False,
                "page_class": observed.get("page_class"),
                "reason": "no_form_found",
                "page": observed.get("page"),
            }
        annotated = dict(raw_form)
        annotated["fields"] = annotate_fields(raw_form.get("fields") or [])
        fp = fingerprint_form(annotated)
        form, created_version, diff = persist_form_schema_versioned(
            university=uni,
            form_data=annotated,
            page_fingerprint=fp,
        )
        return {
            "university_id": str(uni.id),
            "understood": True,
            "page_class": observed.get("page_class"),
            "form_id": str(form.id),
            "schema_version": form.schema_version,
            "new_version": created_version,
            "diff": diff,
            "fingerprint": fp,
            "fields": annotated["fields"],
        }
