"""AI orchestrator — LLM proposes actions; deterministic layers decide outcomes."""

from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.utils import timezone

from browser_agent.actions import ACTION_TOOLS_SCHEMA, AgentAction
from browser_agent.executor import BrowserExecutor
from browser_agent.security import BrowserSecurityError
from discovery.service import persist_form_schema, seed_mock_universities, upsert_university
from llm.base import LLMMessage
from llm.registry import get_llm_provider
from verification.evidence import store_evidence_bytes
from verification.models import ExtractedRecord, ValidationResult, VerificationJob, VerificationRun
from verification.statuses import (
    VerificationStatus,
    label_for_execution_mode,
    may_send_institutional_email,
)
from verification.validator import DeterministicValidator


class VerificationOrchestrator:
    """Runs a controlled action loop for a verification job."""

    MAX_STEPS = 15

    def __init__(self) -> None:
        self.llm = get_llm_provider()
        self.validator = DeterministicValidator()

    def execute(self, *, job: VerificationJob, run: VerificationRun) -> dict[str, Any]:
        reasoning: list[dict[str, Any]] = []
        simulated = not (settings.ALLOW_LIVE_PORTAL and settings.PORTAL_TERMS_CONFIRMED)
        execution_mode = "simulated" if simulated else "live"
        diagnostics: dict[str, Any] = {
            "mock_mode": simulated,
            "execution_mode": execution_mode,
            "is_simulated": simulated,
            "simulation_label": "SIMULATED — not production verification evidence" if simulated else None,
        }

        job.execution_mode = execution_mode
        job.is_simulated = simulated
        job.save(update_fields=["execution_mode", "is_simulated", "updated_at"])
        run.execution_mode = execution_mode
        run.is_simulated = simulated
        run.diagnostics = {**run.diagnostics, **diagnostics}
        run.save(update_fields=["execution_mode", "is_simulated", "diagnostics"])

        if not job.consent_attested and not job.candidate.consents.filter(granted=True).exists():
            return {
                "status": VerificationStatus.INVALID_INPUT,
                "reasoning": reasoning,
                "diagnostics": {**diagnostics, "error": "consent_required"},
            }

        submitted = {
            "hall_ticket": job.claim.hall_ticket_encrypted,
            "full_name": job.candidate.full_name_encrypted,
            "degree": job.claim.degree,
            "branch": job.claim.branch,
            "passed_out_year": job.claim.passed_out_year,
            "university_name": job.claim.university_name,
        }

        mock_state = self._default_mock_state(job, submitted)
        executor = BrowserExecutor(mock_mode=simulated)

        extracted: dict[str, Any] | None = None
        page_class: str | None = None

        with executor.session():
            # Ensure discovery memory has entries in mock/dev
            if executor.mock_mode:
                universities = seed_mock_universities()
                diagnostics["discovered_universities"] = [u.name for u in universities]
                # Match university by name if possible
                match = next(
                    (u for u in universities if u.name.lower() in job.claim.university_name.lower()
                     or job.claim.university_name.lower() in u.name.lower()),
                    universities[0],
                )
                job.university = match
                job.save(update_fields=["university", "updated_at"])

            for step in range(self.MAX_STEPS):
                messages = [
                    LLMMessage(
                        role="system",
                        content=(
                            "You are an education verification agent. "
                            "Propose exactly one tool call from the allowed action catalog. "
                            "Never invent emails or bypass access controls."
                        ),
                    ),
                    LLMMessage(
                        role="user",
                        content=json.dumps(
                            {
                                "step": step,
                                "university": job.claim.university_name,
                                "has_form": bool(mock_state.get("form")),
                                "submitted_keys": list(submitted.keys()),
                                "last": reasoning[-1] if reasoning else None,
                            }
                        ),
                    ),
                ]
                action = self._next_action(messages, step, mock_state, job)
                try:
                    result = executor.execute(action, mock_state=mock_state)
                except BrowserSecurityError as exc:
                    reasoning.append({"action": action.model_dump(), "error": str(exc)})
                    page_class = "blocked_access_control" if "allowlist" in str(exc).lower() or "private" in str(exc).lower() else "portal_error"
                    status = (
                        VerificationStatus.BLOCKED_ACCESS_CONTROL
                        if page_class == "blocked_access_control"
                        else VerificationStatus.PORTAL_ERROR
                    )
                    if executor.last_screenshot:
                        store_evidence_bytes(run=run, data=executor.last_screenshot, kind="screenshot")
                    return {"status": status, "reasoning": reasoning, "diagnostics": diagnostics}

                reasoning.append({"action": action.model_dump(), "result_keys": list(result.keys())})

                if action.action == "list_links" and result.get("links"):
                    for link in result["links"]:
                        upsert_university(name=link.get("text") or link["href"], entry_url=link["href"])

                if action.action == "inspect_form" and result.get("form") and job.university:
                    persist_form_schema(university=job.university, form_data=result["form"])

                if action.action == "classify_page":
                    page_class = result.get("page_class")

                if action.action == "extract_result":
                    extracted = result.get("fields") or mock_state.get("result_fields")
                    page_class = result.get("page_class") or page_class or mock_state.get("page_class")

                if action.action == "screenshot" and executor.last_screenshot:
                    store_evidence_bytes(
                        run=run,
                        data=executor.last_screenshot,
                        kind="screenshot",
                        content_type="image/png",
                        provenance={"step": step},
                    )

                if action.action == "stop":
                    reason = str(action.args.get("reason", ""))
                    if reason.startswith("invalid_llm_action"):
                        diagnostics["error"] = reason
                        status = label_for_execution_mode(
                            status=VerificationStatus.EXTRACTION_FAILED,
                            simulated=simulated,
                        )
                        return {"status": status, "reasoning": reasoning, "diagnostics": diagnostics}
                    break

        if extracted is not None:
            ExtractedRecord.objects.create(
                run=run,
                fields={k: v for k, v in extracted.items()},
                provenance={"source": "orchestrator", "at": timezone.now().isoformat()},
            )

        outcome = self.validator.validate(submitted=submitted, extracted=extracted, page_class=page_class)
        # Promote NOT_FOUND to contact when policy says record unavailable
        status = outcome.status
        if status == VerificationStatus.NOT_FOUND:
            status = VerificationStatus.NEEDS_INSTITUTION_CONTACT
        status = label_for_execution_mode(status=status, simulated=simulated)

        ValidationResult.objects.create(
            run=run,
            status=status,
            field_comparisons=outcome.to_dict()["comparisons"],
            decision_source="deterministic_validator_simulated" if simulated else "deterministic_validator",
        )

        diagnostics["email_eligible"] = may_send_institutional_email(status)
        diagnostics["validator_reason"] = outcome.reason
        diagnostics["is_production_verified"] = status == VerificationStatus.VERIFIED
        return {"status": status, "reasoning": reasoning, "diagnostics": diagnostics}

    def _next_action(
        self,
        messages: list[LLMMessage],
        step: int,
        mock_state: dict[str, Any],
        job: VerificationJob,
    ) -> AgentAction:
        # Deterministic scaffold path when using fake provider — still goes through action schema
        if settings.LLM_PROVIDER == "fake":
            script = [
                AgentAction(action="navigate", args={"url": "https://single36.brinkster.com/asntsche/selectUniv.asp"}),
                AgentAction(action="list_links", args={}),
                AgentAction(action="navigate", args={"url": mock_state.get("university_url", "https://single36.brinkster.com/asntsche/ou.asp")}),
                AgentAction(action="inspect_form", args={}),
                AgentAction(action="fill_field", args={"name": "htno", "value": "[REDACTED]"}),
                AgentAction(action="submit", args={}),
                AgentAction(action="classify_page", args={}),
                AgentAction(action="extract_result", args={}),
                AgentAction(action="screenshot", args={}),
                AgentAction(action="stop", args={"reason": "complete"}),
            ]
            return script[min(step, len(script) - 1)]

        from pydantic import ValidationError

        try:
            calls = self.llm.tool_call(messages, ACTION_TOOLS_SCHEMA)
            if not calls:
                resp = self.llm.complete(messages)
                data = json.loads(resp.content)
                return AgentAction.model_validate(data)
            call = calls[0]
            return AgentAction(action=call.name, args=call.arguments)  # type: ignore[arg-type]
        except (ValidationError, ValueError, json.JSONDecodeError, TypeError) as exc:
            # Invalid LLM action — stop safely; caller maps to EXTRACTION_FAILED/PORTAL_ERROR via diagnostics
            return AgentAction(action="stop", args={"reason": f"invalid_llm_action:{type(exc).__name__}"})

    def _default_mock_state(self, job: VerificationJob, submitted: dict[str, Any]) -> dict[str, Any]:
        # Prefer explicit scenario overrides from job.notes JSON for failure testing
        overrides: dict[str, Any] = {}
        if job.notes and job.notes.strip().startswith("{"):
            try:
                overrides = json.loads(job.notes)
            except json.JSONDecodeError:
                overrides = {}

        from browser_agent.portal_mock_data import lookup_portal_record

        # academic_record MUST come from portal result table, never from request payload
        portal_row = lookup_portal_record(
            hall_ticket=str(submitted.get("hall_ticket") or ""),
            university_name=str(submitted.get("university_name") or ""),
        )
        if "result_fields" in overrides:
            result_fields = dict(overrides["result_fields"])
            page_class = overrides.get("page_class", "result")
        elif portal_row:
            result_fields = portal_row
            page_class = overrides.get("page_class", "result")
        else:
            result_fields = {}
            page_class = overrides.get("page_class", "no_record")

        return {
            "links": [
                {"text": "Osmania University", "href": "https://single36.brinkster.com/asntsche/ou.asp"},
                {"text": "JNTU Hyderabad", "href": "https://single36.brinkster.com/asntsche/jntuh.asp"},
                {"text": "Kakatiya University", "href": "https://single36.brinkster.com/asntsche/ku.asp"},
            ],
            "university_url": overrides.get(
                "university_url", "https://single36.brinkster.com/asntsche/ou.asp"
            ),
            "form": {
                "action": "https://single36.brinkster.com/asntsche/ou.asp",
                "method": "POST",
                "fields": [
                    {"name": "htno", "type": "text", "required": True, "options": [], "semantic_role": "hall_ticket"},
                    {
                        "name": "degree",
                        "type": "select",
                        "required": True,
                        "options": [{"value": "BTECH", "label": "B.Tech"}, {"value": "MBA", "label": "MBA"}],
                        "semantic_role": "degree",
                    },
                ],
            },
            "page_class": page_class,
            "result_fields": result_fields,
        }
