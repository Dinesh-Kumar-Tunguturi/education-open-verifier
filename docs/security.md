# Security review checklist

## Authentication & RBAC

- [x] Independent JWT auth
- [x] Roles: admin, operator, auditor, api_client
- [x] Rate limiting via DRF throttles

## Browser

- [x] Headless Chromium only (`BROWSER_HEADLESS` forced true in settings)
- [x] Domain allowlist, redirect validation, localhost/private block
- [x] Max depth / duration / concurrency
- [x] Downloads denied by default
- [x] Context cleanup in `finally`
- [x] Live portal gated; robots.txt not treated as authorization

## LLM

- [x] Provider abstraction (no discovery coupling to one vendor)
- [x] Tool-call schema validation
- [x] No arbitrary code execution — fixed action catalog only

## Data protection

- [x] Envelope encryption + field-level PII fields
- [x] Encrypted evidence artifacts with checksum + key id
- [x] Audit payloads redacted
- [x] Append-only audit + hash chain; Postgres triggers on migrate

## Email

- [x] Split outbound/inbound
- [x] Consent + verified recipient + dedupe
- [x] No institutional email for technical/access failures
- [x] Mock backends for CI

## Secrets

- [x] `.env.example` only in git; no keys committed
- [x] HTTPS termination via nginx in production compose
