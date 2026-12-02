# Phase 8 — Live University Portal Pilot Report

**Status:** NOT STARTED / BLOCKED — authorization dependency  
**Date:** 2026-12-02

## Gate conditions (not satisfied)

Live TG-CHE automation requires **all** of:

1. Reviewed portal terms / applicable permission for automated access  
2. `ALLOW_LIVE_PORTAL=true`  
3. `PORTAL_TERMS_CONFIRMED=true`  
4. Domain allowlist limited to approved hosts  
5. Candidate consent on every job  
6. Live email remains disabled initially  

`robots.txt` and public accessibility are **not** treated as authorization.

## What is ready without going live

- Headless Chromium engine (fixture-proven)  
- Discovery agent + schema versioning  
- Deterministic validator + status taxonomy  
- Rate/concurrency/depth/timeout controls  

## Explicit non-claims

This report does **not** claim live university compatibility. Fixture success ≠ live portal success.

**Next:** Phase 9 scaling design can proceed independently of live access.
