# Environment configuration

Copy `.env.example` to `.env` and set production secrets.

## Required secrets

| Variable | Purpose |
|----------|---------|
| `DJANGO_SECRET_KEY` | Django signing key |
| `ENCRYPTION_MASTER_KEY` | Base64 32-byte KEK for envelope encryption |
| `POSTGRES_PASSWORD` | Database password (Compose prod) |
| `LLM_API_KEY` | Provider API key when not using `fake` |
| `EMAIL_SMTP_PASSWORD` / SES keys | Outbound mail credentials |

## Feature flags

| Variable | Default | Notes |
|----------|---------|-------|
| `ALLOW_LIVE_PORTAL` | `false` | Live TG-CHE automation |
| `PORTAL_TERMS_CONFIRMED` | `false` | Must be true with live portal; robots.txt ≠ authorization |
| `LLM_PROVIDER` | `fake` | `fake`, `openai_compatible`, `anthropic`, `azure_openai` |
| `EMAIL_OUTBOUND_BACKEND` | `mock` | `mock` or `smtp` |
| `EMAIL_INBOUND_BACKEND` | `mock` | mock / IMAP (production) |

## Database policy

Never set Django to auto-create `test_*` databases. Provision an isolated schema or environment and set `TEST_DB_SCHEMA` / `DATABASE_URL` explicitly.
