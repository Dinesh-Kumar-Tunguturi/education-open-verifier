# Phase 1 — Implementation Audit and Readiness Review

**Product:** `applywizz-education-agent` (standalone)  
**Audit date:** 2026-12-02  
**Scope:** Source inspection, mock workflow execution, failure scenarios, security & DB/test config.  
**Out of scope (not started):** Live TG-CHE automation, live email delivery, university-specific hardcoded scripts.

**Method:** Features marked COMPLETE only when verified in source **and** exercised by tests/API during this audit. Documentation claims alone are not sufficient.

---

## Executive summary

| Area | Verdict |
|------|---------|
| Standalone Django + React product | **COMPLETE** (verified) |
| Auth / JWT / RBAC | **COMPLETE** (verified; role-matrix tests still thin) |
| Candidate / claim / consent | **COMPLETE** (verified) |
| Encryption | **PARTIAL** (field + envelope work; key metadata underused) |
| Append-only audit + hash chain | **COMPLETE** at app layer; **PARTIAL** DB triggers (Postgres only) |
| LLM abstraction + tool validation | **COMPLETE** (verified) |
| Browser action executor + headless/allowlist | **COMPLETE** for mock + policy unit tests |
| Discovery / orchestration / validation | **COMPLETE** (mock path verified) |
| Evidence encryption + checksums | **COMPLETE** (verified) |
| Email outbound/inbound interfaces | **PARTIAL** (mock + SMTP/IMAP stubs; live not enabled) |
| Docker Compose + health checks | **COMPLETE** in repo; Compose stack **not** fully run in this audit |
| Mock vs production VERIFIED confusion | **DEFECT FOUND → FIXED** (`SIMULATED_VERIFIED`) |

**pytest this audit:** **36 passed**  
**Live API mock job:** status `SIMULATED_VERIFIED`, `is_simulated=true`, `is_production_verified=false`

---

## 1. Feature verification matrix

### 1.1 Independent Django backend and React frontend

| Status | **COMPLETE** |
|--------|--------------|
| Source | `backend/` (`config/`, apps), `frontend/` (`src/App.jsx`, Vite) |
| APIs | `/api/v1/*`, `/api/docs/` |
| Tests | Frontend build succeeded earlier; backend API e2e tests |
| Notes | No dependency on main ApplyWizz codebase (verified by empty/greenfield layout). |

### 1.2 Authentication, JWT, RBAC

| Status | **COMPLETE** (with gap) |
|--------|-------------------------|
| Source | `accounts/models.py` (`Role`, `User`), `accounts/permissions.py`, `accounts/views.py`, `config/settings.py` (`SIMPLE_JWT`, DRF auth) |
| APIs | `POST /api/v1/auth/token/`, `refresh`, `GET /auth/me/`, `POST /auth/register/` (admin) |
| Tests | Used in API e2e; **no dedicated per-role denial matrix test file** |
| Gap | Auditor/operator/api_client permission boundaries not exhaustively tested. |

### 1.3 Candidate and education claim management

| Status | **COMPLETE** |
|--------|--------------|
| Source | `candidates/models.py`, `serializers.py`, `views.py` |
| APIs | `GET/POST /api/v1/candidates/`, nested claims on create |
| Tests | `verification/tests/test_e2e_mock.py::test_api_create_candidate_and_job` + live API audit call |

### 1.4 Consent creation and enforcement

| Status | **COMPLETE** |
|--------|--------------|
| Source | `ConsentRecord` model; create flag `consent_granted`; `POST .../consent/`; serializer + orchestrator checks |
| APIs | Candidate create + `/candidates/{id}/consent/`; verification rejects missing consent |
| Tests | `test_missing_consent_blocks_job_create` |

### 1.5 Field-level encryption and key management

| Status | **PARTIAL** |
|--------|-------------|
| Source | `crypto/service.py` (envelope AES-GCM), `crypto/fields.py` (`EncryptedTextField`), `crypto/models.py` (`EncryptionKeyMetadata`) |
| Tests | `crypto/tests/test_encryption.py`, failure key-length test |
| Verified | Encrypt/decrypt, rotation re-encrypt, PII fields on Candidate/Claim |
| Gap | `EncryptionKeyMetadata` not actively written on each encrypt; secrets via env only; no HSM/secret-manager adapter. |

### 1.6 Append-only audit events and hash-chain verification

| Status | **COMPLETE** (app) / **PARTIAL** (DB) |
|--------|--------------------------------------|
| Source | `audit/models.py`, `audit/services.py` (`append_audit_event`, `verify_chain`), `audit/db_hardening.py`, `docker/postgres/init-audit.sql` |
| APIs | `GET /api/v1/audit/events/` (auditor/admin; access logged) |
| Tests | `audit/tests/test_audit.py` |
| Verified | Hash chain + Python save/delete guards; PII redaction keys |
| Gap | Triggers install only on PostgreSQL migrate; **not exercised on Postgres in this audit** (SQLite skips triggers). |

### 1.7 LLM provider abstraction and structured tool validation

| Status | **COMPLETE** |
|--------|--------------|
| Source | `llm/base.py`, `llm/adapters.py`, `llm/registry.py` |
| Tests | `llm/tests/test_llm.py`, invalid tool rejection in failure suite |
| Verified | Fake/OpenAI-compatible/Anthropic/Azure registry; structured + tool schema validation; retries |

### 1.8 Fixed browser action executor

| Status | **COMPLETE** |
|--------|--------------|
| Source | `browser_agent/actions.py` (catalog), `browser_agent/executor.py` |
| Tests | `browser_agent/tests/test_security.py`, orchestrated e2e |
| Verified | Only named actions; invalid action names fail Pydantic validation |

### 1.9 Headless-only browser enforcement

| Status | **COMPLETE** |
|--------|--------------|
| Source | `settings.BROWSER_HEADLESS = True` (hardcoded); `assert_live_portal_allowed`; executor launches `headless=True` |
| Tests | Policy/unit path; live launch not run (gated off) |

### 1.10 Domain allowlisting and network security

| Status | **COMPLETE** (unit-verified) |
|--------|------------------------------|
| Source | `browser_agent/security.py` |
| Tests | allowlist, localhost, private IP blocks |
| Gap | Redirect chain against real Playwright not run (live disabled). |

### 1.11 Dynamic university and form discovery

| Status | **COMPLETE** (mock-verified) |
|--------|------------------------------|
| Source | `discovery/models.py`, `discovery/service.py`; orchestrator persists links/forms |
| APIs | `GET /api/v1/universities/`, `discovered-forms/` |
| Tests | E2E creates OU/JNTUH/KU; live API job attached university |
| Note | Seed URLs are fixtures for offline discovery memory — **not** Osmania-only form hardcoding for all universities. |

### 1.12 Verification orchestration and deterministic validation

| Status | **COMPLETE** |
|--------|--------------|
| Source | `ai_orchestrator/service.py`, `verification/validator.py`, `verification/tasks.py`, `verification/statuses.py` |
| Tests | E2E + `test_failure_scenarios.py` |
| Verified | LLM suggests actions; validator owns status; simulated match → `SIMULATED_VERIFIED` |

### 1.13 Evidence encryption, storage, integrity hashes

| Status | **COMPLETE** |
|--------|--------------|
| Source | `verification/evidence.py`, `EvidenceArtifact` model |
| Tests | E2E evidence exists; ciphertext file excludes plaintext bytes |
| Gap | No object-store ACL / signed URL layer yet (`local` backend). |

### 1.14 Outbound and inbound email interfaces

| Status | **PARTIAL** |
|--------|-------------|
| Source | `email_outbound/service.py` (mock + SMTP), `email_inbound/service.py` (mock ingest/classify) |
| APIs | `/email/contacts/`, `/email/send/`, `/email/inbound/webhook/`, `/poll/` |
| Tests | Dedup, unverified recipient blocked, portal_error blocks send |
| Gap | No SES adapter class; IMAP poll is stub returning mock backend; live send disabled by design. |

### 1.15 Docker Compose services and health checks

| Status | **COMPLETE** in repo / **UNVERIFIED** runtime this audit |
|--------|----------------------------------------------------------|
| Source | `docker-compose.yml`, `docker-compose.prod.yml`, `docker/Dockerfile.*`, `accounts/views.py` (`/healthz`, `/readyz`) |
| Health | `GET /api/v1/healthz` returned `ok` against local runserver |
| Gap | Full Compose multi-container bring-up not executed during this audit. |

---

## 2. Mock verification workflow (executed)

### Steps performed

1. Create candidate (API)  
2. Create education claim (nested)  
3. Record consent (`consent_granted: true`)  
4. Create verification job  
5. Fake LLM action script ran  
6. Mock browser actions executed  
7. Mock academic fields extracted  
8. Deterministic validation ran  
9. Evidence stored (encrypted + sha256)  
10. Audit events written (login/create/run path)  
11. Final API result retrieved  

### API result (verified live against running server)

```json
{
  "status": "SIMULATED_VERIFIED",
  "execution_mode": "simulated",
  "is_simulated": true,
  "is_production_verified": false,
  "runs": [{
    "diagnostics": {
      "simulation_label": "SIMULATED — not production verification evidence",
      "is_production_verified": false
    }
  }]
}
```

### Simulation labelling

| Check | Result |
|-------|--------|
| Mock success returns `VERIFIED`? | **No** (was a defect; fixed) |
| Mock success returns `SIMULATED_VERIFIED`? | **Yes** |
| `is_production_verified` false? | **Yes** |
| Can be confused with live `VERIFIED`? | **No** after fix |

---

## 3. Failure scenarios

| Scenario | Expected | Result | Coverage |
|----------|----------|--------|----------|
| Matching records (validator) | `VERIFIED` then labeled if simulated | Pass | unit + e2e → `SIMULATED_VERIFIED` |
| Mismatched name | `MISMATCH` | Pass | unit + orchestrated |
| Mismatched hall ticket | `MISMATCH` | Pass | unit |
| Wrong university | `MISMATCH` | Pass | unit (comparison added) |
| Wrong passing year | `MISMATCH` | Pass | unit |
| No record found | `NOT_FOUND` → job `NEEDS_INSTITUTION_CONTACT` | Pass | unit + orchestrated |
| Empty portal result | `INSUFFICIENT_DATA` | Pass | unit |
| Portal timeout | `PORTAL_ERROR` | Pass | unit (`page_class=portal_timeout`) |
| Portal error | `PORTAL_ERROR` | Pass | unit + orchestrated |
| Blocked access | `BLOCKED_ACCESS_CONTROL` | Pass | unit + orchestrated |
| Invalid candidate input | `INVALID_INPUT` | Pass | unit |
| Incomplete extracted data | `INSUFFICIENT_DATA` or `MISMATCH` | Pass | unit |
| Missing consent | HTTP 400 | Pass | API test |
| Invalid LLM action | Rejected / safe stop | Pass | Pydantic + tool schema |
| Unapproved domain | `BrowserSecurityError` | Pass | unit |
| Duplicate email | Same message id returned | Pass | DB test |
| Encryption failure | `EncryptionError` | Pass | unit |
| Evidence storage | Ciphertext without plaintext | Pass | DB test |

**Assumption (not live-tested):** Playwright timeout exception path under real Chromium — only classified via `page_class` / mock diagnostics today.

---

## 4. Security inspection

| Control | Finding |
|---------|---------|
| No arbitrary LLM code execution | **Verified** — fixed action catalog + schema validation only |
| No headed-browser fallback | **Verified** — `BROWSER_HEADLESS` forced `True` in settings; live assert rejects headed |
| No unauthorized domain navigation | **Verified** in unit tests |
| No private-network / unsafe redirects | **Verified** private/localhost block; redirect validator present |
| No candidate data leakage between browser contexts | **Partial** — isolation coded for live contexts; mock mode has no real browser; **not live-proven** |
| No plaintext PII in ordinary logs | **Verified** pattern — audit redaction; fill uses `[REDACTED]` in fake script; **cannot prove all future log statements** |
| No unauthorized audit modification/deletion | **Verified** at model layer; Postgres triggers **not** proven in this audit |
| No unprotected evidence files | **Partial** — content encrypted + checksum; filesystem OS perms / authz download API not implemented |
| No email to unverified contacts | **Verified** |
| Correct API permissions per role | **Partial** — classes exist; exhaustive role matrix tests missing |

Live portal and live email remained **disabled** during audit.

---

## 5. Database and test configuration

| Requirement | Finding |
|-------------|---------|
| No automatic `CREATE DATABASE` | **Verified** — `conftest.django_db_setup` migrates configured DB only |
| No `test_*` database creation | **Verified** — `DATABASES['default']['TEST']['NAME']` points at same `eduagent_dev.sqlite3` / provisioned name |
| Explicit provisioned DB/schema | **Documented** via `TEST_DB_SCHEMA` / `DATABASE_URL`; local audit used SQLite file `eduagent_dev.sqlite3` |
| PostgreSQL migrations | **Present** (`0001`, `0002`); **not executed against Postgres in this audit** |
| SQLite concealing PG issues | **Risk acknowledged** — audit triggers & PG roles only activate on PostgreSQL vendor |

---

## 6. Bugs discovered and fixes applied (Phase 1 scope)

| Bug | Severity | Fix |
|-----|----------|-----|
| Mock workflow returned production-looking `VERIFIED` | **High** | Added `SIMULATED_VERIFIED`, `execution_mode`, `is_simulated`, `is_production_verified`; mock matches cannot equal live `VERIFIED` |
| Audit list 500 when unpaginated (`ReturnList.get`) | Medium | Fixed earlier in `audit/views.py` |
| University / year mismatches weak | Medium | Explicit comparisons in `DeterministicValidator` |
| Portal timeout not classified | Low | `page_class=portal_timeout` → `PORTAL_ERROR` |
| Invalid LLM actions could raise uncaught | Low | Safe `stop` with `invalid_llm_action` reason |

### Files changed in this audit pass

- `verification/statuses.py`, `models.py`, `serializers.py`, `validator.py`
- `verification/migrations/0002_simulated_execution_mode.py`
- `ai_orchestrator/service.py`
- `verification/tests/test_e2e_mock.py`
- `verification/tests/test_failure_scenarios.py` (new)
- `frontend/src/App.jsx`, `frontend/src/styles.css`
- `docs/PHASE_1_IMPLEMENTATION_AUDIT.md` (this file)

---

## 7. Remaining gaps / required follow-ups

1. Add **role permission matrix** tests (operator vs auditor vs api_client).  
2. Run migrations + audit trigger install against **provisioned PostgreSQL**.  
3. Evidence **download authorization** + stricter filesystem controls.  
4. Wire `EncryptionKeyMetadata` on encrypt operations.  
5. Optional SES/IMAP production adapters (still mocked by default).  
6. Operator UI form to create candidates/jobs without PowerShell.  
7. Compose smoke test in CI (`healthz`/`readyz` across services).

---

## 8. Recommended next phase

**Phase 2 — Headless browser hardening against fixture HTML (still no unrestricted live TG-CHE):**

- Serve recorded/sanitized portal HTML fixtures through the Playwright executor.  
- Prove allowlist, redirect, cleanup, and concurrency under real Chromium headless.  
- Keep `ALLOW_LIVE_PORTAL=false` until terms/permission are confirmed.  
- Add Postgres schema CI job without `CREATE DATABASE`.  
- Expand RBAC tests and evidence access API.

Do **not** enable live TG-CHE or live email until Phase 2 acceptance + security sign-off.

---

## 9. Distinction: verified vs assumed

| Claim | Classification |
|-------|----------------|
| Mock API job → `SIMULATED_VERIFIED` with evidence + diagnostics | **Verified** (executed) |
| 36 pytest tests pass | **Verified** |
| Docker Compose production stack works on this machine | **Assumed / unverified this audit** |
| Postgres append-only triggers enforce immutability | **Assumed until PG run** |
| Live Chromium isolation prevents cross-job PII leaks | **Assumed** (code present, live off) |
| No PII ever appears in any log line in production | **Assumed** (controls exist; not exhaustively proven) |

---

## 10. Phase 1 readiness verdict

**Phase 1 mock-agent readiness: YES**, after simulation-labelling fix.

The standalone product can be demoed and regression-tested safely without live portal/email. Production verification claims must use live mode and status `VERIFIED` with `is_simulated=false` / `is_production_verified=true` only.
