# API documentation

OpenAPI schema: `GET /api/schema/`  
Swagger UI: `GET /api/docs/`

Base path: `/api/v1/`

## Auth

- `POST /auth/token/` — obtain JWT (`username`, `password`)
- `POST /auth/token/refresh/` — refresh access token
- `GET /auth/me/` — current user
- `POST /auth/register/` — admin-only user create

## Health

- `GET /healthz` — liveness
- `GET /readyz` — readiness (DB)

## Candidates

- `GET/POST /candidates/`
- `POST /candidates/{id}/consent/` — record consent

Consent is required before verification jobs.

## Autonomous AI agent (recommended — no human portal clicks)

`POST /api/v1/agent/verify/`

```json
{
  "university": "Osmania University",
  "hall_ticket": "HT12345",
  "full_name": "Ada Lovelace",
  "branch": "CSE",
  "passed_out_year": 2020,
  "consent": true,
  "external_ref": "APP-1"
}
```

Agent will:
1. Inspect/discover that university’s form (fields vary — hall ticket / branch / year / etc.)
2. Fill mapped fields and retrieve portal data
3. Validate against your input (deterministic)
4. If no record → attempt institutional email (only to verified contacts; never invents addresses)
5. Store every operation in the append-only audit trail
6. Return JSON (`status`, `report`, `operations`, `institution_email`, …)

Mock/fixture runs return `SIMULATED_VERIFIED`, not production `VERIFIED`.

## Interactive AI agent (optional step-by-step)

1. `GET /api/v1/agent/universities/`
2. `POST /api/v1/agent/sessions/` `{ "university": "Osmania University" }` → questions JSON
3. `POST /api/v1/agent/sessions/{id}/answer/` with answers + consent → result JSON
4. `GET /api/v1/agent/sessions/{id}/`

## Verifications (optional ApplyWizz integration surface)

- `POST /verifications/` — body: `{ "claim_id": "...", "consent_attested": true }`
- `GET /verifications/` / `GET /verifications/{id}/`
- `POST /verifications/{id}/retry/`
- `GET /verifications/{id}/email_eligibility/`

### Status taxonomy

`PENDING`, `RUNNING`, `NOT_FOUND`, `PORTAL_ERROR`, `BLOCKED_ACCESS_CONTROL`, `INVALID_INPUT`, `EXTRACTION_FAILED`, `INSUFFICIENT_DATA`, `MISMATCH`, `VERIFIED`, `NEEDS_INSTITUTION_CONTACT`

Institutional email is **not** sent for technical/access failures.

## Discovery

- `GET /universities/`
- `GET /discovered-forms/`

## Email

- `POST /email/contacts/` — verified institutional contacts only (require `source`)
- `POST /email/send/` — `{ job_id, contact_id, subject, body }`
- `POST /email/inbound/webhook/`
- `POST /email/inbound/poll/`

## Audit

- `GET /audit/events/` — auditor/admin; access is itself audited
