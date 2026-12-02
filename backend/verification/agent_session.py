"""Interactive AI agent session: university → portal questions → answers → JSON result."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils import timezone

from browser_agent.fixtures import FixtureServer
from discovery.agent import DiscoveryAgent
from discovery.models import DiscoveredForm, UniversityPortal
from discovery.semantics import annotate_fields
from discovery.service import seed_mock_universities, upsert_university
from verification.models import AgentSession


# Fixture page map for common university names (dynamic discovery preferred)
_FIXTURE_FORMS = {
    "osmania": "02_hall_ticket_form.html",
    "jntu": "03_course_branch_form.html",
    "kakatiya": "04_dependent_dropdown.html",
    "telangana": "05_passing_year_form.html",
    "mahatma": "06_qualification_form.html",
    "mgu": "06_qualification_form.html",
}


def _resolve_mode() -> str:
    if settings.ALLOW_LIVE_PORTAL and settings.PORTAL_TERMS_CONFIRMED:
        return "live"
    if getattr(settings, "BROWSER_FIXTURE_MODE", False):
        return "fixture"
    return "mock"


def _question_from_field(field: dict[str, Any]) -> dict[str, Any] | None:
    name = field.get("name") or ""
    if not name or field.get("type") == "hidden":
        return None
    options = [
        {"value": o.get("value", ""), "label": o.get("label") or o.get("value", "")}
        for o in (field.get("options") or [])
        if (o.get("value") not in (None, "") or o.get("label"))
    ]
    # Drop empty placeholder-only option lists noise
    options = [o for o in options if o["value"] != "" or o["label"]]
    qtype = "select" if field.get("type") == "select" or options else field.get("type") or "text"
    if field.get("type") == "radio":
        qtype = "radio"
    return {
        "id": name,
        "field_name": name,
        "label": field.get("label") or name,
        "type": qtype,
        "required": bool(field.get("required")),
        "semantic_role": field.get("semantic_role") or "",
        "options": options,
        "help": _help_for_role(field.get("semantic_role") or ""),
    }


def _help_for_role(role: str) -> str:
    return {
        "hall_ticket": "Enter hall ticket / roll / registration number exactly as on the marksheet.",
        "degree": "Select the course or degree shown on the portal.",
        "branch": "Select the branch / specialization if asked.",
        "passed_out_year": "Select the passing / examination year.",
        "qualification": "Select UG/PG or qualification if asked.",
        "full_name": "Enter the candidate name as registered.",
        "exam_type": "Select examination type if asked.",
        "semester": "Select semester if asked.",
    }.get(role, "Provide the value requested by the university portal.")


def list_universities_json(*, mode: str | None = None) -> list[dict[str, Any]]:
    mode = mode or _resolve_mode()
    if mode == "fixture":
        server = FixtureServer()
        base = server.start()
        try:
            agent = DiscoveryAgent(mode="fixture")
            return agent.discover_universities_from_select_page(f"{base}/01_university_select.html")
        finally:
            server.stop()
    # mock / default: use discovery memory + seeds
    seed_mock_universities()
    return [
        {"id": str(u.id), "name": u.name, "entry_url": u.entry_url}
        for u in UniversityPortal.objects.filter(is_active=True).order_by("name")
    ]


def _mock_questions_for_university(name: str) -> list[dict[str, Any]]:
    key = name.lower()
    if "jntu" in key:
        fields = [
            {"name": "hallticket", "label": "Hall Ticket / HT No.", "type": "text", "required": True},
            {
                "name": "course",
                "label": "Course / Degree",
                "type": "select",
                "required": True,
                "options": [
                    {"value": "BTECH", "label": "B.Tech"},
                    {"value": "B.Sc", "label": "B.Sc"},
                    {"value": "MTECH", "label": "M.Tech"},
                    {"value": "MBA", "label": "MBA"},
                ],
            },
            {
                "name": "branch",
                "label": "Branch",
                "type": "select",
                "required": True,
                "options": [
                    {"value": "CSE", "label": "Computer Science"},
                    {"value": "computer science", "label": "computer science"},
                    {"value": "ECE", "label": "Electronics"},
                    {"value": "ME", "label": "Mechanical"},
                ],
            },
        ]
    elif "kakatiya" in key:
        fields = [
            {"name": "regno", "label": "Registration Number", "type": "text", "required": True},
            {
                "name": "course",
                "label": "Course",
                "type": "select",
                "required": True,
                "options": [
                    {"value": "BTECH", "label": "B.Tech"},
                    {"value": "B.Sc", "label": "B.Sc"},
                    {"value": "MBA", "label": "MBA"},
                ],
            },
            {
                "name": "branch",
                "label": "Branch",
                "type": "select",
                "required": True,
                "options": [
                    {"value": "CSE", "label": "CSE"},
                    {"value": "computer science", "label": "computer science"},
                    {"value": "FIN", "label": "Finance"},
                ],
            },
        ]
    elif "telangana" in key:
        fields = [
            {"name": "rollno", "label": "Roll Number", "type": "text", "required": True},
            {
                "name": "year",
                "label": "Passed Out Year",
                "type": "select",
                "required": True,
                "options": [{"value": y, "label": y} for y in ("2019", "2020", "2021", "2022", "2023")],
            },
        ]
    elif "mahatma" in key or "mgu" in key:
        fields = [
            {"name": "student_name", "label": "Student Name", "type": "text", "required": False},
            {"name": "ht_no", "label": "Hall Ticket Number", "type": "text", "required": True},
            {
                "name": "qualification",
                "label": "Qualification",
                "type": "radio",
                "required": True,
                "options": [{"value": "UG", "label": "Undergraduate"}, {"value": "PG", "label": "Postgraduate"}],
            },
            {
                "name": "exam_type",
                "label": "Examination Type",
                "type": "select",
                "required": False,
                "options": [{"value": "REGULAR", "label": "Regular"}, {"value": "SUPPLY", "label": "Supplementary"}],
            },
        ]
    else:
        # Osmania-like / default simple hall ticket
        fields = [
            {"name": "htno", "label": "Hall Ticket Number", "type": "text", "required": True},
            {"name": "full_name", "label": "Candidate Full Name", "type": "text", "required": True},
            {
                "name": "passed_out_year",
                "label": "Passing Year",
                "type": "select",
                "required": False,
                "options": [{"value": y, "label": y} for y in ("2019", "2020", "2021", "2022", "2023")],
            },
        ]
    annotated = annotate_fields(fields)
    return [q for q in (_question_from_field(f) for f in annotated) if q]


def discover_questions_for_university(*, university_name: str, mode: str | None = None) -> dict[str, Any]:
    mode = mode or _resolve_mode()
    name = university_name.strip()
    if not name:
        raise ValueError("university is required")

    if mode == "fixture":
        server = FixtureServer()
        base = server.start()
        try:
            page = "02_hall_ticket_form.html"
            lower = name.lower()
            for key, fname in _FIXTURE_FORMS.items():
                if key in lower:
                    page = fname
                    break
            agent = DiscoveryAgent(mode="fixture")
            discovered = agent.discover_form_for_university(name=name, entry_url=f"{base}/{page}")
            if not discovered.get("understood"):
                questions = _mock_questions_for_university(name)
                uni = upsert_university(name=name, entry_url=f"{base}/{page}")
                return {
                    "university": {"id": str(uni.id), "name": uni.name, "entry_url": uni.entry_url},
                    "questions": questions,
                    "form_id": None,
                    "mode": mode,
                    "source": "fallback_mock_schema",
                }
            questions = [q for q in (_question_from_field(f) for f in discovered.get("fields") or []) if q]
            return {
                "university": {
                    "id": discovered["university_id"],
                    "name": name,
                    "entry_url": f"{base}/{page}",
                },
                "questions": questions,
                "form_id": discovered.get("form_id"),
                "schema_version": discovered.get("schema_version"),
                "mode": mode,
                "source": "ai_discovery",
            }
        finally:
            server.stop()

    # Exact university match first (avoid "Osmania" picking up unrelated schemas)
    uni = UniversityPortal.objects.filter(name__iexact=name, is_active=True).first()
    if uni is None:
        uni = UniversityPortal.objects.filter(name__icontains=name, is_active=True).first()
    if uni is None:
        uni = upsert_university(
            name=name,
            entry_url=f"https://single36.brinkster.com/asntsche/{name.lower().replace(' ', '_')}.asp",
        )

    # In mock mode, prefer university-specific inferred schema so each campus
    # gets different questions (hall ticket only vs branch/year/etc.) without
    # handwritten live scrapers. Use discovery_memory only when fingerprint matches.
    if mode == "mock":
        questions = _mock_questions_for_university(name)
        return {
            "university": {"id": str(uni.id), "name": uni.name, "entry_url": uni.entry_url},
            "questions": questions,
            "form_id": None,
            "mode": mode,
            "source": "ai_inferred_schema",
        }

    form = (
        DiscoveredForm.objects.filter(university=uni)
        .order_by("-schema_version", "-updated_at")
        .first()
    )
    if form and form.raw_schema.get("fields"):
        fields = annotate_fields(form.raw_schema.get("fields") or [])
        questions = [q for q in (_question_from_field(f) for f in fields) if q]
        if questions:
            return {
                "university": {"id": str(uni.id), "name": uni.name, "entry_url": uni.entry_url},
                "questions": questions,
                "form_id": str(form.id),
                "schema_version": form.schema_version,
                "mode": mode,
                "source": "discovery_memory",
            }

    questions = _mock_questions_for_university(name)
    return {
        "university": {"id": str(uni.id), "name": uni.name, "entry_url": uni.entry_url},
        "questions": questions,
        "form_id": None,
        "mode": mode,
        "source": "ai_inferred_schema",
    }


def _answers_to_claim(university_name: str, answers: dict[str, Any], questions: list[dict[str, Any]]) -> dict[str, Any]:
    role_values: dict[str, Any] = {}
    by_id = {q["id"]: q for q in questions}
    for key, value in answers.items():
        q = by_id.get(key) or {}
        role = q.get("semantic_role") or key
        role_values[role] = value
        role_values[key] = value

    hall = (
        role_values.get("hall_ticket")
        or role_values.get("htno")
        or role_values.get("hallticket")
        or role_values.get("regno")
        or role_values.get("rollno")
        or role_values.get("ht_no")
        or ""
    )
    name = role_values.get("full_name") or role_values.get("student_name") or answers.get("full_name") or "Candidate"
    year = role_values.get("passed_out_year") or role_values.get("year")
    try:
        year_int = int(year) if year not in (None, "") else None
    except (TypeError, ValueError):
        year_int = None
    return {
        "full_name": str(name),
        "university_name": university_name,
        "degree": str(role_values.get("degree") or role_values.get("course") or role_values.get("qualification") or ""),
        "branch": str(role_values.get("branch") or ""),
        "hall_ticket": str(hall),
        "passed_out_year": year_int,
        "additional_fields": answers,
    }


def run_session_with_answers(
    *,
    session: AgentSession,
    answers: dict[str, Any],
    consent: bool,
    user=None,
    email: str = "",
    external_ref: str = "",
) -> dict[str, Any]:
    from candidates.models import Candidate, ConsentRecord, EducationClaim
    from verification.models import VerificationJob
    from verification.statuses import VerificationStatus
    from verification.tasks import run_verification_job
    from verification.integration import build_verification_report

    if not consent:
        raise ValueError("consent must be true before the agent can verify")
    if session.step not in {AgentSession.Step.AWAITING_ANSWERS, AgentSession.Step.FAILED}:
        raise ValueError(f"session is not awaiting answers (step={session.step})")

    missing = [
        q["id"]
        for q in session.questions
        if q.get("required") and answers.get(q["id"]) in (None, "")
    ]
    if missing:
        raise ValueError(f"missing required answers: {', '.join(missing)}")

    claim_data = _answers_to_claim(session.university_name, answers, session.questions)
    if not claim_data["hall_ticket"]:
        raise ValueError("hall ticket / registration number is required")

    session.step = AgentSession.Step.RUNNING
    session.answers = answers
    session.save(update_fields=["step", "answers", "updated_at"])

    candidate = Candidate.objects.create(
        external_ref=external_ref or f"agent-{session.id}",
        full_name_encrypted=claim_data["full_name"],
        email_encrypted=email or "",
        created_by=user if user and getattr(user, "is_authenticated", False) else None,
    )
    ConsentRecord.objects.create(
        candidate=candidate,
        granted=True,
        granted_at=timezone.now(),
        recorded_by=user if user and getattr(user, "is_authenticated", False) else None,
        evidence_note="agent_session_consent",
    )
    claim = EducationClaim.objects.create(
        candidate=candidate,
        university_name=claim_data["university_name"],
        degree=claim_data["degree"],
        branch=claim_data["branch"],
        hall_ticket_encrypted=claim_data["hall_ticket"],
        passed_out_year=claim_data["passed_out_year"],
        additional_fields=claim_data["additional_fields"],
    )
    job = VerificationJob.objects.create(
        candidate=candidate,
        claim=claim,
        university_id=session.university_id,
        consent_attested=True,
        created_by=user if user and getattr(user, "is_authenticated", False) else None,
        status=VerificationStatus.PENDING,
        notes="",
        execution_mode="simulated" if session.mode != "live" else "live",
        is_simulated=session.mode != "live",
    )
    run_verification_job(str(job.id))
    job.refresh_from_db()
    report = build_verification_report(job)

    result = {
        "session_id": str(session.id),
        "step": "completed",
        "university": session.university_name,
        "status": job.status,
        "is_simulated": job.is_simulated,
        "is_production_verified": job.status == VerificationStatus.VERIFIED and not job.is_simulated,
        "verification_job_id": str(job.id),
        "candidate_id": str(candidate.id),
        "answers_received": answers,
        "report": report,
    }
    session.step = AgentSession.Step.COMPLETED
    session.result = result
    session.verification_job_id = job.id
    session.save(update_fields=["step", "result", "verification_job_id", "updated_at"])
    return result
