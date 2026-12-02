"""
Fully autonomous education verification agent.

Caller provides university + hall ticket (+ optional name/branch/year) and consent.
The agent discovers that university's portal form (fields vary per university),
fills what it can, retrieves records, validates against user input, audits every
step, and triggers institutional email when the portal returns no record.
No per-university handwritten scripts. No human portal clicking.
"""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from audit.services import append_audit_event
from candidates.models import Candidate, ConsentRecord, EducationClaim
from email_outbound.models import InstitutionContact
from email_outbound.service import send_institutional_request
from email_outbound.templates import build_verification_request_email
from verification.agent_session import _resolve_mode, discover_questions_for_university
from verification.models import AgentSession, VerificationJob
from verification.response_compact import compact_verify_response
from verification.statuses import VerificationStatus, may_send_institutional_email
from verification.tasks import run_verification_job


def _map_inputs_to_answers(
    *,
    questions: list[dict[str, Any]],
    hall_ticket: str,
    full_name: str = "",
    degree: str = "",
    branch: str = "",
    passed_out_year: int | str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Map known user facts onto discovered portal field names (varies by university)."""
    extra = extra or {}
    answers: dict[str, Any] = dict(extra)
    role_source = {
        "hall_ticket": hall_ticket,
        "full_name": full_name,
        "degree": degree,
        "branch": branch,
        "passed_out_year": str(passed_out_year) if passed_out_year not in (None, "") else "",
        "qualification": degree,
    }
    for q in questions:
        qid = q["id"]
        if qid in answers and answers[qid] not in (None, ""):
            continue
        role = q.get("semantic_role") or ""
        if role in role_source and role_source[role] not in (None, ""):
            answers[qid] = role_source[role]
            continue
        # Name heuristics for portals like Osmania / JNTU / Kakatiya
        low = qid.lower()
        if low in {"htno", "hallticket", "ht_no", "regno", "rollno", "ht"} and hall_ticket:
            answers[qid] = hall_ticket
        elif low in {"student_name", "full_name", "name"} and full_name:
            answers[qid] = full_name
        elif low in {"course", "degree"} and degree:
            answers[qid] = degree
        elif low == "qualification":
            # MGU-style UG/PG radios — map degree codes onto qualification
            opts = {str(o.get("value", "")).upper() for o in (q.get("options") or [])}
            deg = (degree or "").strip().upper()
            if deg in opts:
                answers[qid] = deg
            elif deg in {"UG", "PG"}:
                answers[qid] = deg
            elif deg in {"MBA", "MTECH", "MCA", "PG"} and "PG" in opts:
                answers[qid] = "PG"
            elif deg and "UG" in opts:
                answers[qid] = "UG"
        elif low == "branch" and branch:
            answers[qid] = branch
        elif low in {"year", "passed_out_year"} and passed_out_year not in (None, ""):
            answers[qid] = str(passed_out_year)
        elif q.get("type") in {"select", "radio"} and q.get("options") and q.get("required"):
            # Prefer matching option by label/value containing provided degree/branch/year
            opts = q["options"]
            needle = str(degree or branch or passed_out_year or "").lower()
            picked = None
            if needle:
                for o in opts:
                    if needle and needle in f"{o.get('value','')} {o.get('label','')}".lower():
                        picked = o.get("value")
                        break
            if picked is not None:
                answers[qid] = picked
    return answers


def _missing_required(questions: list[dict[str, Any]], answers: dict[str, Any]) -> list[str]:
    missing = []
    for q in questions:
        if q.get("required") and answers.get(q["id"]) in (None, ""):
            missing.append(q["id"])
    return missing


def _maybe_send_institution_email(*, job: VerificationJob, university_name: str) -> dict[str, Any]:
    if not may_send_institutional_email(job.status):
        return {"sent": False, "reason": f"status_{job.status}_not_eligible"}
    contact = (
        InstitutionContact.objects.filter(
            institution_name__icontains=university_name.split()[0],
            verified=True,
        )
        .order_by("-created_at")
        .first()
    )
    if contact is None:
        return {
            "sent": False,
            "reason": "no_verified_institutional_contact",
            "action_required": (
                "Register a verified InstitutionContact for this university; "
                "agent will not invent email addresses."
            ),
        }
    subject, body = build_verification_request_email(
        reference=str(job.id),
        university=university_name,
        qualification=job.claim.degree or "",
        course=job.claim.degree or "",
        branch=job.claim.branch or "",
        year=str(job.claim.passed_out_year or ""),
        hall_ticket=job.claim.hall_ticket_encrypted,
        consent_ref=str(job.candidate_id),
    )
    msg = send_institutional_request(job=job, contact=contact, subject=subject, body=body)
    return {
        "sent": msg.status == "sent",
        "outbound_status": msg.status,
        "outbound_message_id": str(msg.id),
        "contact_email": contact.email,
    }


def autonomous_verify(
    *,
    university: str,
    hall_ticket: str,
    full_name: str = "",
    degree: str = "",
    branch: str = "",
    passed_out_year: int | str | None = None,
    consent: bool,
    user=None,
    email: str = "",
    external_ref: str = "",
    extra_answers: dict[str, Any] | None = None,
    auto_email_on_not_found: bool = True,
) -> dict[str, Any]:
    """
    End-to-end autonomous agent:
    1) Inspect/discover university form (fields differ per university)
    2) Map user inputs onto discovered fields
    3) Retrieve portal record via controlled browser/AI loop
    4) Deterministically validate vs user claim
    5) Email institution if no record (when verified contact exists)
    6) Audit every operation
    """
    operations: list[dict[str, Any]] = []

    def op(action: str, **payload: Any) -> None:
        operations.append({"action": action, "at": timezone.now().isoformat(), **payload})
        append_audit_event(
            actor_type="ai_agent",
            actor_id="autonomous_verify",
            action=f"agent.{action}",
            resource_type="autonomous_verify",
            resource_id=external_ref or university[:64],
            payload={k: v for k, v in payload.items() if k not in {"hall_ticket", "full_name"}},
        )

    if not consent:
        raise ValueError("consent must be true — agent will not verify without candidate consent")
    if not university.strip():
        raise ValueError("university is required")
    if not hall_ticket.strip():
        raise ValueError("hall_ticket is required")

    mode = _resolve_mode()
    op("start", university=university, mode=mode)

    # 1. Discover portal questions for this university (AI/browser inspection)
    discovered = discover_questions_for_university(university_name=university.strip(), mode=mode)
    questions = discovered.get("questions") or []
    op(
        "form_discovered",
        university=discovered["university"]["name"],
        source=discovered.get("source"),
        question_ids=[q["id"] for q in questions],
        schema_version=discovered.get("schema_version"),
    )

    # 2. Map user-provided facts onto whatever fields THIS university asks
    answers = _map_inputs_to_answers(
        questions=questions,
        hall_ticket=hall_ticket.strip(),
        full_name=full_name.strip(),
        degree=degree.strip(),
        branch=branch.strip(),
        passed_out_year=passed_out_year,
        extra=extra_answers,
    )
    missing = _missing_required(questions, answers)
    op("fields_mapped", mapped_fields=list(answers.keys()), missing_required=missing)
    if missing:
        # Still autonomous — returns structured insufficiency, no human portal work
        session = AgentSession.objects.create(
            created_by=user if user and getattr(user, "is_authenticated", False) else None,
            step=AgentSession.Step.FAILED,
            university_name=discovered["university"]["name"],
            university_id=discovered["university"]["id"],
            form_id=discovered.get("form_id"),
            questions=questions,
            answers=answers,
            mode=mode,
            error=f"missing_required:{','.join(missing)}",
            result={"status": VerificationStatus.INSUFFICIENT_DATA, "missing_required": missing},
        )
        return compact_verify_response(
            ok=False,
            session_id=str(session.id),
            status=VerificationStatus.INSUFFICIENT_DATA,
            is_simulated=mode != "live",
            is_production_verified=False,
            job_id=None,
            candidate_id=None,
            university_name=discovered["university"]["name"],
            execution_mode="simulated" if mode != "live" else "live",
            extracted=None,
            comparisons=None,
            evidence_list=None,
            institution_email={"sent": False, "reason": "not_attempted"},
            missing_required=missing,
            message=(
                "Portal requires additional fields the request did not include. "
                "Resubmit with those values — agent still performs discovery/fill/validate automatically."
            ),
        )

    # 3. Persist candidate + claim + consent, create job, run agent retrieval/validation
    candidate = Candidate.objects.create(
        external_ref=external_ref or f"auto-{timezone.now().strftime('%Y%m%d%H%M%S')}",
        full_name_encrypted=full_name.strip() or "Candidate",
        email_encrypted=email or "",
        created_by=user if user and getattr(user, "is_authenticated", False) else None,
    )
    ConsentRecord.objects.create(
        candidate=candidate,
        granted=True,
        granted_at=timezone.now(),
        recorded_by=user if user and getattr(user, "is_authenticated", False) else None,
        evidence_note="autonomous_agent_consent",
    )
    year_int = None
    if passed_out_year not in (None, ""):
        try:
            year_int = int(passed_out_year)
        except (TypeError, ValueError):
            year_int = None
    claim = EducationClaim.objects.create(
        candidate=candidate,
        university_name=discovered["university"]["name"],
        degree=degree or str(answers.get("course") or answers.get("degree") or ""),
        branch=branch or str(answers.get("branch") or ""),
        hall_ticket_encrypted=hall_ticket.strip(),
        passed_out_year=year_int,
        additional_fields=answers,
    )
    job = VerificationJob.objects.create(
        candidate=candidate,
        claim=claim,
        university_id=discovered["university"]["id"],
        consent_attested=True,
        created_by=user if user and getattr(user, "is_authenticated", False) else None,
        status=VerificationStatus.PENDING,
        execution_mode="simulated" if mode != "live" else "live",
        is_simulated=mode != "live",
    )
    op("verification_job_created", job_id=str(job.id), candidate_id=str(candidate.id))

    session = AgentSession.objects.create(
        created_by=user if user and getattr(user, "is_authenticated", False) else None,
        step=AgentSession.Step.RUNNING,
        university_name=discovered["university"]["name"],
        university_id=discovered["university"]["id"],
        form_id=discovered.get("form_id"),
        questions=questions,
        answers=answers,
        mode=mode,
        verification_job_id=job.id,
    )

    run_verification_job(str(job.id))
    job.refresh_from_db()
    op("verification_finished", job_id=str(job.id), status=job.status)

    email_result: dict[str, Any] = {"sent": False, "reason": "not_attempted"}
    if auto_email_on_not_found and job.status in {
        VerificationStatus.NOT_FOUND,
        VerificationStatus.NEEDS_INSTITUTION_CONTACT,
    }:
        email_result = _maybe_send_institution_email(job=job, university_name=discovered["university"]["name"])
        op("institution_email", **{k: v for k, v in email_result.items() if k != "contact_email"})

    run = job.runs.order_by("-started_at").first()
    validation = getattr(run, "validation_result", None) if run else None
    extracted_row = run.extracted_records.order_by("-extracted_at").first() if run else None
    extracted_fields = extracted_row.fields if extracted_row else None
    evidence_list = [
        {
            "id": str(e.id),
            "kind": e.kind,
            "checksum_sha256": e.checksum_sha256,
            "download": f"/api/v1/evidence/{e.id}/download/",
        }
        for e in (run.evidence.all() if run else [])
    ]
    if job.status in {
        VerificationStatus.NOT_FOUND,
        VerificationStatus.NEEDS_INSTITUTION_CONTACT,
    }:
        msg = (
            f"No portal record found for hall ticket '{hall_ticket.strip()}'. "
            "In mock mode use hall_ticket 603920468200 with full_name Dinesh, "
            "degree B.Sc, branch computer science. "
            "Institution email was attempted only if a verified contact exists."
        )
    elif job.is_simulated:
        msg = "Academic record extraction completed. This is simulated data, not production verification."
    else:
        msg = "Academic record extraction completed from the university portal."
    result = compact_verify_response(
        ok=True,
        session_id=str(session.id),
        status=job.status,
        is_simulated=job.is_simulated,
        is_production_verified=job.status == VerificationStatus.VERIFIED and not job.is_simulated,
        job_id=str(job.id),
        candidate_id=str(candidate.id),
        university_name=discovered["university"]["name"],
        execution_mode=job.execution_mode or ("simulated" if job.is_simulated else "live"),
        extracted=extracted_fields,
        comparisons=validation.field_comparisons if validation else [],
        evidence_list=evidence_list,
        institution_email=email_result,
        message=msg,
    )
    result["request_echo"] = {
        "university": university.strip(),
        "hall_ticket": hall_ticket.strip(),
        "full_name": full_name.strip(),
        "degree": degree.strip(),
        "branch": branch.strip(),
        "passed_out_year": passed_out_year,
    }
    # Keep full ops trail on the session for audit UI; not in API response
    session.step = AgentSession.Step.COMPLETED
    session.result = {**result, "operations": operations, "questions_discovered": questions}
    session.save(update_fields=["step", "result", "updated_at"])
    op("completed", status=job.status)
    return result
