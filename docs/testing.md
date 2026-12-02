# Testing strategy

## Rules

- Prefer mocked unit/integration tests.
- **Do not** run flows that execute `CREATE DATABASE` or create `test_*` databases.
- PostgreSQL-specific tests must use an explicitly provisioned database or schema (`TEST_DB_SCHEMA`).

## Local (SQLite scaffold DB)

```bash
cd backend
../.venv/Scripts/python -m pytest
```

`conftest.py` overrides `django_db_setup` to migrate the configured database in place (default: `eduagent_dev.sqlite3`) instead of creating a sibling test database.

## What is covered

- Encryption envelope round-trip and rotation
- Audit hash chain + append-only guards
- LLM provider registry / structured output / tool schema validation
- Browser allowlist + private network blocks + mock cleanup
- Deterministic validator + email eligibility matrix
- End-to-end mocked verification job (no live portal)
- Outbound email blocked for `PORTAL_ERROR`

## Live portal

Disabled by default. Requires `ALLOW_LIVE_PORTAL=true` **and** `PORTAL_TERMS_CONFIRMED=true`.
