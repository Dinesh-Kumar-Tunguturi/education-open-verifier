# Production deployment guide

## Architecture

React (nginx) → Django/gunicorn → PostgreSQL + Redis + Celery worker (Playwright image) + Celery beat

## Steps

1. Provision a Linux host with Docker and Docker Compose.
2. Copy `.env.example` → `.env` and set secrets (`DJANGO_SECRET_KEY`, `ENCRYPTION_MASTER_KEY`, `POSTGRES_PASSWORD`, etc.).
3. Keep `ALLOW_LIVE_PORTAL=false` until portal terms/permission are confirmed.
4. Place TLS certs in `docker/certs/` (`fullchain.pem`, `privkey.pem`) and enable TLS server block (or terminate TLS at a load balancer).
5. Build and start:

```bash
docker compose -f docker-compose.prod.yml up --build -d
```

6. Create an admin user:

```bash
docker compose -f docker-compose.prod.yml exec api python manage.py createsuperuser
```

7. Verify health:

- `GET http(s)://<host>/api/v1/healthz`
- `GET http(s)://<host>/api/v1/readyz`

## Backups

- PostgreSQL: `pg_dump` on a schedule; encrypt dumps at rest.
- Evidence volume: file-level encrypted artifacts; back up `/data/evidence`.
- Audit table: include in DB dump; verify hash chain after restore with management checks.

## Restore

1. Stop writers (`api`, `worker`, `beat`).
2. Restore Postgres dump into the provisioned database (do not `CREATE DATABASE` from app code).
3. Restore evidence volume.
4. Start services and hit `/readyz`.

## Browser engine

The worker image is based on Playwright’s official Python image with Chromium. The application **always** launches headless and refuses headed mode.
