# Phase 4 — Academic Record Extraction and Verification Report

**Status:** ACCEPTANCE PASSED (deterministic engine + simulated/fixture paths)  
**Date:** 2026-12-02

## Components

| Piece | Location |
|-------|----------|
| Deterministic validator | `verification/validator.py` |
| Status taxonomy + simulation labelling | `verification/statuses.py` |
| State machine | `verification/state_machine.py` |
| Claim→form mapping | `verification/mapping.py` |
| Orchestrator | `ai_orchestrator/service.py` |
| Evidence | `verification/evidence.py` + authorized download |
| Failure matrix tests | `verification/tests/test_failure_scenarios.py` |

## Rules enforced

- AI never sets final status.  
- Missing fields are not matches.  
- Hall-ticket-only is insufficient without identity when name submitted.  
- CAPTCHA/OTP → `BLOCKED_ACCESS_CONTROL` (never `NOT_FOUND`).  
- Portal errors/timeouts → `PORTAL_ERROR`.  
- Mock/fixture success → `SIMULATED_VERIFIED` (not production `VERIFIED`).  

## Live portal

Not enabled. Extraction proven on mock + Chromium fixtures (Phase 2/3).

**Next:** Phase 5 email automation (delivery remains mock by default).
