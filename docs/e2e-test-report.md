# End-to-end test report

## Scope

Standalone verification workflow with **mocked** portal/LLM/email. Live portal automation is not enabled.

## Cases executed (pytest)

**Result: 14 passed** (local scaffold DB `eduagent_dev.sqlite3`, no `CREATE DATABASE` / `test_*`).

| Case | Result |
|------|--------|
| Encryption round-trip + rotation | Pass |
| Audit hash chain + append-only enforcement | Pass |
| LLM fake provider structured/tool validation | Pass |
| Browser allowlist / private IP block / cleanup | Pass |
| Validator VERIFIED / MISMATCH / PORTAL_ERROR email policy | Pass |
| Full verification job (fake LLM, mock browser) → VERIFIED + evidence | Pass |
| Institutional email blocked for PORTAL_ERROR | Pass |
| API candidate + verification create | Pass |
| Mock outbound backend | Pass |

## Error classifications covered

- `VERIFIED`, `MISMATCH`, `PORTAL_ERROR`, `BLOCKED_ACCESS_CONTROL`, `NOT_FOUND`→`NEEDS_INSTITUTION_CONTACT`, `INVALID_INPUT`, `EXTRACTION_FAILED`, `INSUFFICIENT_DATA`

## Browser cleanup

Mock and live executor paths call `cleanup()` in `finally`, closing page/context/browser and releasing the concurrency semaphore.

## Restrictions

- `ALLOW_LIVE_PORTAL=false` in CI/default
- No unrestricted automated portal access
- No automatic `CREATE DATABASE` / `test_*` databases
