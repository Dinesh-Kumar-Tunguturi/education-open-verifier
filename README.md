# ApplyWizz Education Verification Agent

Standalone AI-powered education verification system. Independently discovers university portals, retrieves academic records, validates candidate claims, and contacts institutions when needed.

## Stack

- **Backend:** Django + DRF + Celery + Redis + PostgreSQL
- **Frontend:** React (Vite) admin dashboard
- **Browser:** Headless Playwright Chromium (Phase 2+)
- **LLM:** Provider-independent abstraction layer
- **Email:** Split outbound (SMTP/SES) and inbound (IMAP/webhook)

## Quick start (local)

```bash
cp .env.example .env
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend
python manage.py migrate
python manage.py bootstrap_admin
python manage.py runserver
```

In another shell:

```bash
cd frontend && npm install && npm run dev
```

Default bootstrap admin: `admin` / `admin-change-me-now` (change immediately).

## Docker

```bash
docker compose up --build
```

Production: `docker compose -f docker-compose.prod.yml up --build -d`  
See [docs/deployment.md](docs/deployment.md).

## Phase constraints

- Phase 1: no browser automation
- Live portal access requires `ALLOW_LIVE_PORTAL=true` and confirmed portal terms/permission
- Tests must not auto-create databases (`CREATE DATABASE` / `test_*` forbidden)

## Documentation

- [API](docs/api.md)
- [Testing](docs/testing.md)
- [Security](docs/security.md)
- [Deployment](docs/deployment.md)
- [Environment](docs/environment.md)
