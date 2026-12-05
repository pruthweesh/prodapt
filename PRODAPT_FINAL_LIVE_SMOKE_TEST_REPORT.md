# PRODAPT — Final Post-Hardening Live Smoke Test Report

**Project Root:** `C:\dev\prodapt`  
**Execution Date:** `2026-12-04`  
**Mode:** Verification only (no source code, configuration, or database schema modified; no Git staging/commits; zero secrets printed).

---

## Summary Table

| # | Smoke Check | Status | Exact Command / Endpoint Tested | Sanitized Observed Result | Notes / Limitations |
| --- | --- | --- | --- | --- | --- |
| 1 | Docker PostgreSQL & Redis containers healthy | **PASS** | `docker compose -f C:\dev\prodapt\docker-compose.yml ps` | `prodapt_db` (`postgis/postgis:16-3.4`, `127.0.0.1:5432->5432/tcp`) `Up 4 minutes (healthy)`; `prodapt_redis` (`redis:7-alpine`, `127.0.0.1:6379->6379/tcp`) `Up 3 minutes (healthy)` | Loopback-only host port bindings verified |
| 2 | PostgreSQL connectivity & PostGIS availability | **PASS** | `SELECT version()` & `SELECT PostGIS_Version()` via SQLAlchemy `DATABASE_URL` | `PostgreSQL 16.4 (Debian 16.4-1.pgdg110+2) on x86_64-pc-linux-gnu...`; `PostGIS 3.4 USE_GEOS=1 USE_PROJ=1 USE_STATS=1` | Credentials kept sanitized; never printed |
| 3 | Alembic current schema revision | **PASS** | `cd C:\dev\prodapt\backend; .\.venv\Scripts\alembic.exe current` | `20261203_0007 (head)` | Single linear head verified on live DB |
| 4 | Redis `PING` & persistence configuration | **PASS** | `r.ping()` & `r.config_get('appendonly')` via `REDIS_URL` | `redis_ping: True`; `redis_appendonly: {'appendonly': 'yes'}` | `prodapt_redis` recreated with AOF persistence cleanly |
| 5 | FastAPI startup & health/readiness endpoints | **PASS** | `uvicorn.exe main:app --host 127.0.0.1 --port 8000` + `GET /api/health`, `GET /api/ready`, `GET /api/health/services` | `/api/health` → `200 {'status': 'ok'}`; `/api/ready` → `200 {'status': 'ready', 'database': 'ok'}`; `/api/health/services` → `200 {'database': 'ok', 'redis': 'ok', 'celery_registered_tasks': ['prodapt.execute_pipeline', 'prodapt.rerun_pipeline_agents']}` | Application startup complete with zero errors |
| 6 | Celery Windows worker connectivity & task registration | **PASS** | `.\.venv\Scripts\celery.exe -A app.celery_app.celery worker --pool=solo --loglevel=info` + `celery.control.inspect().ping()` & `.registered()` | `celery@weezh v5.7.0` ready, connected to masked broker (`redis://:**@localhost:6379/0`); `inspect().ping()` → `{'celery@weezh': {'ok': 'pong'}}`; `registered()` → `['prodapt.execute_pipeline', 'prodapt.rerun_pipeline_agents']` | Per rules, did not execute full AI pipeline / consume LLM quota (`NOT TESTED` for new pipeline run post-hardening) |
| 7 | Production config validation rejects unsafe settings | **PASS** | Isolated subprocess running `main._app_lifespan` with `ENVIRONMENT=production`, `AUTH_SECRET_KEY=CHANGE_ME_DEV_ONLY`, placeholder `DATABASE_URL`, `CORS_ORIGINS=*` | `RuntimeError: Invalid production configuration: AUTH_SECRET_KEY must be set to a random secret (>= 32 chars) in production. DATABASE_URL must be configured with real database credentials in production. CORS_ORIGINS cannot contain wildcard '*' when credentialed cookies are enabled in production.` | Rejected insecure boot cleanly without printing secret values |
| 8 | Security headers, CSRF & rate limiting | **PASS** | `GET /api/health` headers; `POST /api/public/contact` with dummy cookie + `Sec-Fetch-Site: cross-site`; burst `POST /api/public/contact` | Headers: `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: strict-origin-when-cross-origin`, `permissions-policy: geolocation=(), microphone=(), camera=()`; CSRF → `403 {'detail': 'Cross-site request blocked by CSRF policy.'}`; Rate limit (`20/60s`): 19 additional `202` requests + triggered `429` with `Retry-After: 60` | Notice `Strict-Transport-Security` applies only when `ENVIRONMENT=production` (tested in unit/dev check cleanly) |
| 9 | Normal development configuration startup | **PASS** | Uvicorn `main:app` started with workspace `ENVIRONMENT=development` | `Application startup complete.` HTTP `200` across health endpoints | Zero regressions to normal local development |
| 10 | Process cleanup | **PASS** | Stopped Celery worker, Uvicorn server, `docker compose stop`, and Docker Desktop wrapper | Cleanly stopped only processes started for this smoke test | All Postgres & Redis Docker volumes preserved untouched |

---

## Limitations & Notes

- **LLM Pipeline / External Quotas:** Intentionally **NOT TESTED** in this smoke test per instructions ("Do not run the full AI pipeline or consume unnecessary LLM quota"). Full 10-agent live execution was verified earlier in [PRODAPT_END_TO_END_ACCEPTANCE_REPORT.md](file:///C:/dev/prodapt/PRODAPT_END_TO_END_ACCEPTANCE_REPORT.md).
- **Remote Cloud Deployment / TLS Proxy / SMTP:** **BLOCKED** locally (no remote cloud host, TLS reverse proxy, or SMTP relay server configured in this workspace).
- **Conclusion:** All live infrastructure, configuration fail-safes, security headers, CSRF blocking, rate limiting, FastAPI endpoints, and Celery Windows worker registration passed cleanly after hardening.
