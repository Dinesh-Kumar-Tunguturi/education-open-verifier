# Architecture

Standalone Django + React education verification service.

Flow: Dashboard/API → Verification job → Celery → AI orchestrator → LLM (propose actions) → Browser executor (headless Chromium) → Extract → Deterministic validator → Evidence + Audit → optional Email.

Modes: mock, fixture (`127.0.0.1`), live (gated).
