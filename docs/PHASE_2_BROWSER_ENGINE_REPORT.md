# Phase 2 — Real Headless Browser Engine Report

**Status:** ACCEPTANCE PASSED (fixture Chromium; live TG-CHE still disabled)  
**Date:** 2026-12-02  
**pytest:** full suite green after Phase 2 changes (includes real Chromium fixture tests)

---

## 1. Implementation plan (executed)

1. Inspect existing `browser_agent` mock executor and security policy.  
2. Add local HTML fixture sites (13 scenarios).  
3. Add `BROWSER_FIXTURE_MODE` — real headless Chromium against `127.0.0.1` only; production allowlist unchanged.  
4. Extend action catalog with `inspect_page`; validate actions before execution.  
5. Implement fixture HTTP server + Playwright session lifecycle/cleanup.  
6. Close Phase 1 gaps: RBAC matrix tests, evidence download auth, encryption key metadata hooks.  
7. Test and document.

---

## 2. Files created / modified

### Created
- `backend/browser_agent/fixtures/pages/01_…13_*.html` (13 fixtures)
- `backend/browser_agent/fixtures/server.py`
- `backend/browser_agent/action_audit.py`
- `backend/browser_agent/tests/test_fixture_engine.py`
- `backend/accounts/tests/test_rbac_matrix.py`
- `backend/verification/evidence_views.py`
- `backend/verification/tests/test_evidence_download.py`
- `docs/PHASE_2_BROWSER_ENGINE_REPORT.md`

### Modified
- `backend/browser_agent/executor.py` — mock | fixture | live modes; real Chromium; inspect/extract
- `backend/browser_agent/actions.py` — `inspect_page` + `validate_agent_action`
- `backend/browser_agent/security.py` — fixture loopback exception (IP only, not LAN)
- `backend/config/settings.py` — `BROWSER_FIXTURE_MODE`
- `.env.example`
- `backend/crypto/service.py` — `ensure_key_metadata` on encrypt
- `backend/verification/urls.py` — evidence download route
- `backend/browser_agent/tests/test_security.py`

### Migrations
- None new for Phase 2 (uses existing models). Encryption metadata writes to existing `EncryptionKeyMetadata`.

---

## 3. Browser modes

| Mode | Chromium | Network | Gate |
|------|----------|---------|------|
| `mock` | No | In-memory | Default when fixture/live off |
| `fixture` | Yes, headless | `127.0.0.1` fixtures only | `BROWSER_FIXTURE_MODE=true`, live off |
| `live` | Yes, headless | Domain allowlist | `ALLOW_LIVE_PORTAL` + `PORTAL_TERMS_CONFIRMED` |

Fixture mode does **not** allow `localhost` hostname, RFC1918, or link-local hosts.

---

## 4. Fixtures covered

1. University selection  
2. Simple hall-ticket form  
3. Course/branch dropdown form  
4. Dependent dropdown form  
5. Passing-year form  
6. Qualification / exam-type form  
7. Results table  
8. Plain-text result  
9. No-record  
10. Portal error  
11. Slow-loading  
12. Malformed form  
13. Unapproved external link (blocked navigation tested)

---

## 5. Tests executed

| Suite | Result |
|-------|--------|
| Fixture Chromium engine tests | Pass |
| Browser security unit tests | Pass |
| RBAC matrix | Pass |
| Evidence download auth | Pass |
| Existing mock / validator / encryption / audit / e2e | Pass |

**Live TG-CHE:** not enabled; not tested (by design).

---

## 6. Phase 1 gaps closed in Phase 2

| Gap | Status |
|-----|--------|
| RBAC permission matrix tests | Done (`accounts/tests/test_rbac_matrix.py`) |
| Evidence download authorization | Done `GET /api/v1/evidence/{id}/download/` |
| Encryption key metadata on encrypt | Done (`ensure_key_metadata`) |
| PostgreSQL migrations + audit triggers | **Deferred** — require provisioned Postgres; documented for Phase 7/CI |
| Docker Compose smoke | **Deferred** to Phase 7 hardening |

---

## 7. Security notes

- Headless-only enforced.  
- Downloads denied by default.  
- Context isolation per session.  
- Cleanup on success and failure.  
- Action audit is best-effort and must not break browser runs.  
- Unapproved external navigation rejected.

---

## 8. Known limitations

- Fixture mode must be explicitly enabled for Chromium tests.  
- Meta-refresh auto-redirects to external hosts are avoided in fixtures; external `navigate` is blocked by policy.  
- Postgres trigger verification still pending a provisioned DB.  
- Live portal remains disabled.

---

## 9. Acceptance criteria

| Criterion | Met? |
|-----------|------|
| Real Chromium launches headlessly | Yes (fixture) |
| All required fixtures inspected | Yes |
| Different forms discovered | Yes |
| Fields filled/submitted | Yes |
| Results extracted | Yes |
| Unauthorized redirects/nav blocked | Yes |
| Contexts isolated + cleanup | Yes |
| Evidence encrypted | Yes (existing + download auth) |
| Audit events recorded | Yes (best-effort) |
| Existing mock tests still pass | Yes |
| Unrestricted live TG-CHE disabled | Yes |

**Phase 2 acceptance: PASSED.**

## 10. Next phase

**Phase 3 — AI-powered university discovery** against fixtures (and schema versioning), still without unrestricted live TG-CHE.
