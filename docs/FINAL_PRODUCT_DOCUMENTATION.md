# ApplyWizz Education Verification Agent — Final Product Documentation

Standalone AI-assisted education verification platform.

## What it does

Receives consented candidate claims → discovers university portals/forms dynamically → executes controlled headless browser actions → extracts records → deterministically validates → stores encrypted evidence → optional institutional email → append-only audit → operator dashboard + integration APIs.

## Architecture separation

AI reasoning ≠ browser execution ≠ deterministic verification ≠ email ≠ evidence ≠ audit.

## Execution modes

- **simulated / mock** — default safe demo (`SIMULATED_VERIFIED`)  
- **fixture** — real Chromium vs local HTML (`BROWSER_FIXTURE_MODE`)  
- **live** — gated (`ALLOW_LIVE_PORTAL` + terms confirmation)

## Key docs

- Phase reports: `docs/PHASE_2_…` through `docs/PHASE_10_…`  
- Phase 1 audit: `docs/PHASE_1_IMPLEMENTATION_AUDIT.md`  
- Deployment: `docs/PRODUCTION_DEPLOYMENT_GUIDE.md`  
- API: `/api/docs/` and `docs/api.md`

## Explicit limitations

- Live TG-CHE pilot requires human authorization (Phase 8).  
- Live email disabled by default.  
- MFA / external secret manager listed as Phase 7 follow-ons.
