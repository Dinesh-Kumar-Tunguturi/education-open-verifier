from django.urls import path
from rest_framework.routers import DefaultRouter

from verification.agent_api import (
    AgentAutonomousVerifyView,
    AgentSessionAnswerView,
    AgentSessionDetailView,
    AgentSessionStartView,
    AgentUniversitiesView,
)
from verification.evidence_views import EvidenceDownloadView
from verification.views import VerificationJobViewSet

router = DefaultRouter()
router.register(r"verifications", VerificationJobViewSet, basename="verification")

urlpatterns = router.urls + [
    path("evidence/<uuid:evidence_id>/download/", EvidenceDownloadView.as_view(), name="evidence-download"),
    path("agent/universities/", AgentUniversitiesView.as_view(), name="agent-universities"),
    path("agent/verify/", AgentAutonomousVerifyView.as_view(), name="agent-autonomous-verify"),
    path("agent/sessions/", AgentSessionStartView.as_view(), name="agent-session-start"),
    path("agent/sessions/<uuid:session_id>/", AgentSessionDetailView.as_view(), name="agent-session-detail"),
    path("agent/sessions/<uuid:session_id>/answer/", AgentSessionAnswerView.as_view(), name="agent-session-answer"),
]
