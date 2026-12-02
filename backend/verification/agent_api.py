"""JSON API for interactive AI verification agent."""

from __future__ import annotations

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import append_audit_event
from verification.agent_session import (
    discover_questions_for_university,
    list_universities_json,
    run_session_with_answers,
    _resolve_mode,
)
from verification.autonomous import autonomous_verify
from verification.models import AgentSession
from verification.views import IsOperatorAdminOrApiClient


def _open() -> bool:
    return bool(getattr(settings, "OPEN_MODE", False))


class OpenOrOperatorMixin:
    """No auth in OPEN_MODE; otherwise operator/admin/api-client JWT."""

    def get_permissions(self):
        if _open():
            return [AllowAny()]
        return [IsOperatorAdminOrApiClient()]

    def get_authenticators(self):
        if _open():
            return []
        return super().get_authenticators()


def _actor_id(request) -> str:
    user = request.user
    if getattr(user, "is_authenticated", False):
        return str(user.pk)
    return "open"


class AgentUniversitiesView(OpenOrOperatorMixin, APIView):
    """Step 0: list universities the agent can work with."""

    def get(self, request):
        mode = request.query_params.get("mode") or _resolve_mode()
        universities = list_universities_json(mode=mode)
        return Response({"mode": mode, "universities": universities, "count": len(universities)})


class AgentAutonomousVerifyView(OpenOrOperatorMixin, APIView):
    """
    One-shot autonomous agent (no human portal interaction).

    OPEN_MODE (default): no authentication, no field encryption.

    Same endpoint for every university. Demo body (mock portal match):
    {
      "university": "Osmania University",
      "hall_ticket": "603920468200",
      "full_name": "Dinesh",
      "degree": "B.Sc",
      "branch": "computer science",
      "passed_out_year": 2023,
      "consent": true
    }
    """

    def post(self, request):
        data = request.data if hasattr(request.data, "get") else {}

        def pick(*keys: str) -> str:
            for key in keys:
                val = data.get(key)
                if val not in (None, ""):
                    return str(val).strip()
            return ""

        def pick_raw(*keys: str):
            for key in keys:
                if key in data and data.get(key) not in (None, ""):
                    return data.get(key)
            return None

        consent_raw = pick_raw("consent", "consent_granted", "consentGranted")
        if isinstance(consent_raw, str):
            consent = consent_raw.strip().lower() in {"1", "true", "yes", "y", "on"}
        else:
            consent = bool(consent_raw)

        try:
            result = autonomous_verify(
                university=pick("university", "university_name", "universityName"),
                hall_ticket=pick(
                    "hall_ticket",
                    "hall_ticket_number",
                    "hallTicket",
                    "hallTicketNumber",
                    "htno",
                    "ht_no",
                    "regno",
                    "rollno",
                ),
                full_name=pick("full_name", "fullName", "student_name", "studentName", "name"),
                degree=pick("degree", "course", "qualification"),
                branch=pick("branch", "specialization"),
                passed_out_year=pick_raw("passed_out_year", "passedOutYear", "year", "passing_year"),
                consent=consent,
                user=request.user if getattr(request.user, "is_authenticated", False) else None,
                email=pick("email"),
                external_ref=pick("external_ref", "externalRef", "reference"),
                extra_answers=data.get("extra_answers") or data.get("extraAnswers") or {},
                auto_email_on_not_found=bool(
                    pick_raw("auto_email_on_not_found", "autoEmailOnNotFound")
                    if pick_raw("auto_email_on_not_found", "autoEmailOnNotFound") is not None
                    else True
                ),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:  # noqa: BLE001
            return Response(
                {"detail": "Autonomous agent failed", "error_type": type(exc).__name__},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        code = status.HTTP_200_OK if result.get("ok") else status.HTTP_422_UNPROCESSABLE_ENTITY
        return Response(result, status=code)


class AgentSessionStartView(OpenOrOperatorMixin, APIView):
    """Step 1: accept university first. Body: { "university": "Osmania University" }"""

    def post(self, request):
        university = (request.data.get("university") or request.data.get("university_name") or "").strip()
        if not university:
            return Response(
                {"detail": "Provide university first, e.g. {\"university\": \"Osmania University\"}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        mode = (request.data.get("mode") or _resolve_mode()).strip()
        try:
            discovered = discover_questions_for_university(university_name=university, mode=mode)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:  # noqa: BLE001
            return Response(
                {"detail": "Agent could not inspect university portal", "error_type": type(exc).__name__},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        session = AgentSession.objects.create(
            created_by=request.user if getattr(request.user, "is_authenticated", False) else None,
            step=AgentSession.Step.AWAITING_ANSWERS,
            university_name=discovered["university"]["name"],
            university_id=discovered["university"]["id"],
            form_id=discovered.get("form_id"),
            questions=discovered["questions"],
            mode=discovered.get("mode") or mode,
        )
        append_audit_event(
            actor_type="user" if getattr(request.user, "is_authenticated", False) else "anonymous",
            actor_id=_actor_id(request),
            action="agent.session_started",
            resource_type="agent_session",
            resource_id=str(session.id),
            payload={"university": session.university_name, "question_count": len(session.questions)},
        )
        return Response(
            {
                "session_id": str(session.id),
                "step": session.step,
                "next_step": "POST /api/v1/agent/sessions/{session_id}/answer/ with answers",
                "university": discovered["university"],
                "questions": session.questions,
                "question_count": len(session.questions),
                "mode": session.mode,
                "source": discovered.get("source"),
                "schema_version": discovered.get("schema_version"),
                "instructions": (
                    "Answer each question using field id as key. "
                    "Required fields must be provided. Include consent=true."
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class AgentSessionDetailView(OpenOrOperatorMixin, APIView):
    def get(self, request, session_id):
        try:
            session = AgentSession.objects.get(pk=session_id)
        except AgentSession.DoesNotExist:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            {
                "session_id": str(session.id),
                "step": session.step,
                "university": session.university_name,
                "questions": session.questions,
                "answers": session.answers,
                "result": session.result,
                "error": session.error,
                "mode": session.mode,
                "verification_job_id": str(session.verification_job_id) if session.verification_job_id else None,
            }
        )


class AgentSessionAnswerView(OpenOrOperatorMixin, APIView):
    """Step 2+: submit answers to portal questions."""

    def post(self, request, session_id):
        try:
            session = AgentSession.objects.get(pk=session_id)
        except AgentSession.DoesNotExist:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        answers = request.data.get("answers") or {}
        if not isinstance(answers, dict) or not answers:
            return Response(
                {"detail": "answers must be a non-empty object keyed by question id"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        consent = bool(request.data.get("consent", False))
        try:
            result = run_session_with_answers(
                session=session,
                answers=answers,
                consent=consent,
                user=request.user if getattr(request.user, "is_authenticated", False) else None,
                email=str(request.data.get("email") or ""),
                external_ref=str(request.data.get("external_ref") or ""),
            )
        except ValueError as exc:
            session.step = AgentSession.Step.FAILED
            session.error = str(exc)[:255]
            session.save(update_fields=["step", "error", "updated_at"])
            return Response({"detail": str(exc), "session_id": str(session.id), "step": session.step}, status=400)
        except Exception as exc:  # noqa: BLE001
            session.step = AgentSession.Step.FAILED
            session.error = type(exc).__name__[:255]
            session.save(update_fields=["step", "error", "updated_at"])
            return Response(
                {"detail": "Agent verification failed", "error_type": type(exc).__name__, "session_id": str(session.id)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        append_audit_event(
            actor_type="user" if getattr(request.user, "is_authenticated", False) else "anonymous",
            actor_id=_actor_id(request),
            action="agent.session_completed",
            resource_type="agent_session",
            resource_id=str(session.id),
            payload={"status": result.get("status"), "job_id": (result.get("verification") or {}).get("job_id")},
        )
        return Response(result)
