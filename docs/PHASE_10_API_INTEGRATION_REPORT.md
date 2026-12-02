# Phase 10 — ApplyWizz API Integration and Product Launch Report

**Status:** STANDALONE API READY; external ApplyWizz coupling remains optional  
**Date:** 2026-12-02

## Public API (versioned)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/v1/auth/token/` | JWT for operators/API clients |
| POST | `/api/v1/verifications/` | Create verification (consent required) |
| GET | `/api/v1/verifications/{id}/` | Details |
| GET | `/api/v1/verifications/{id}/status/` | Status |
| GET | `/api/v1/verifications/{id}/report/` | Structured verification report |
| GET | `/api/v1/evidence/{id}/download/` | Authorized evidence |
| GET | `/api/v1/universities/` | Discovered universities |
| GET | `/api/v1/healthz` | Liveness |
| GET | `/api/v1/readyz` | Readiness |

OpenAPI: `/api/docs/`

## Integration rules

- No shared DB/auth with main ApplyWizz.  
- Use `api_client` role or operator JWT.  
- Webhook signing helper: `verification.integration.sign_webhook_payload` (delivery wiring env-specific).  

## Launch checklist (partial)

- [x] Independent deployable Compose stack files  
- [x] API docs  
- [ ] Live portal authorization (Phase 8)  
- [ ] Production secrets manager  
- [ ] Backup/restore drill on provisioned Postgres  

Product remains independently runnable without ApplyWizz.
