# Phase 7 — Security and Production Hardening Report

**Status:** PARTIAL → core controls verified; production MFA/secret-manager adapters documented as follow-on  
**Date:** 2026-12-02

## Verified controls

| Control | Evidence |
|---------|----------|
| JWT + RBAC | `accounts/*`, `test_rbac_matrix.py` |
| Rate limiting | DRF throttles in settings |
| Headless + allowlist + SSRF/private block | `browser_agent/security.py` + tests |
| Envelope encryption + key metadata | `crypto/service.py` |
| Evidence encrypted + auth download + audit | `evidence_views.py` |
| Append-only audit + hash chain | `audit/*` |
| Simulation vs production verified | `SIMULATED_VERIFIED` / `is_production_verified` |
| Secure headers / proxy SSL | settings |
| Docker prod compose + TLS example | `docker-compose.prod.yml`, `nginx.tls.conf.example` |

## Remaining before “production-ready” claim

- MFA for privileged users  
- Refresh token blacklist/rotation hardening  
- Provisioned PostgreSQL + trigger verification in CI  
- Secret manager adapter (AWS/GCP) beyond env  
- Signed short-lived evidence URLs for object storage  
- Full Compose smoke + restore drill automation  

Live email/portal remain disabled by default.

**Next:** Phase 8 live pilot — **blocked on authorization**; configuration ready but not enabled.
