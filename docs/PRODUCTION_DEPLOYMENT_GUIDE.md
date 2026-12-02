# Production Deployment Guide

See also `docs/deployment.md`.

## Quick production bring-up

1. Copy `.env.example` → `.env` and set strong secrets (`DJANGO_SECRET_KEY`, `ENCRYPTION_MASTER_KEY`, DB password).  
2. Keep `ALLOW_LIVE_PORTAL=false` and email backends `mock` until authorized.  
3. `docker compose -f docker-compose.prod.yml up --build -d`  
4. `docker compose -f docker-compose.prod.yml exec api python manage.py createsuperuser`  
5. Verify `/api/v1/healthz` and `/api/v1/readyz`.  
6. Mount TLS certs or terminate TLS at the load balancer.

## Backups

- `pg_dump` encrypted offsite  
- Evidence volume backups  
- Verify audit hash chain after restore  

## Rollback

Deploy previous image tags; restore DB dump if schema incompatible.
