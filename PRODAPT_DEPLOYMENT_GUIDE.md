# PRODAPT — Production Deployment Guide

This guide documents reproducible staging and production deployment for **Prodapt** (`C:\dev\prodapt`), distinguishing **Windows development** workflows from **Linux production** deployments. Never store or print real credentials in scripts, logs, or version control.

---

## 1. System Architecture & Deployment Prerequisites

Prodapt consists of four core runtime components plus external AI/map providers:

1. **Web Frontend (`frontend/`):** React 19 + Vite production static bundle served by Nginx or CDN with SPA fallback (`try_files $uri /index.html;`).
2. **Backend API (`backend/main.py`):** FastAPI + Uvicorn ASGI service exposing `/api/*`, enforcing scrypt password hashing, HttpOnly JWT/refresh cookies, Origin/`Sec-Fetch-Site` CSRF controls, strict per-user `owner_id` authorization, public endpoint rate limiting, and sanitized `500` responses.
3. **Background Worker (`backend/app/workers/pipeline_tasks.py`):** Celery 5 worker running the **10-agent LangGraph pipeline** (`product_profiler` → `location_recommender` → `[cultural_analyst ∥ geo_intelligence]` → `success_analog_advisor` → `creative_modifier` → `visual_adaptation` → `[compliance_validator ∥ risk_simulator]` → `business_growth_optimizer`) and persisting Expansion Playbooks + ReportLab A4 PDFs.
4. **Stateful Data Stores:**
   - **PostgreSQL 16 + PostGIS 3.4** (`postgis/postgis:16-3.4`) — primary relational + spatial store.
   - **Redis 7** (`redis:7-alpine`, AOF enabled) — Celery broker and result backend.

**Prerequisites:**
- Docker Engine & Docker Compose v2 (or managed PostgreSQL 16+PostGIS 3.4 & managed Redis 7+).
- Python `3.11+` (`backend/requirements.txt`).
- Node.js `20+` LTS and npm (`frontend/package.json`).
- TLS termination / reverse proxy (Nginx, Caddy, Traefik, or cloud load balancer) for production HTTPS.

---

## 2. Environment Variables & Safe Examples

### A. Root Docker Compose (`C:\dev\prodapt\.env` from `.env.example`)
Used only by `docker-compose.yml` for infrastructure credentials:
- `POSTGRES_USER` *(optional in dev, default `prodapt`; required override in production Compose)*
- `POSTGRES_PASSWORD` *(optional in dev, default `prodapt`; **REQUIRED strong random secret** in production)*
- `POSTGRES_DB` *(optional in dev, default `prodapt`)*

### B. Backend (`backend/.env` from `backend/.env.example`)
Never commit `backend/.env`. Generate secrets safely, e.g.:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

| Variable | Classification | Safe Example / Production Rule |
| --- | --- | --- |
| `ENVIRONMENT` | **REQUIRED (Prod)** | `production` (disables `/docs` and `/redoc`, enables HSTS & fail-fast config check) |
| `DEBUG` | **REQUIRED (Prod)** | `false` (forced `false` when `ENVIRONMENT=production`) |
| `AUTH_SECRET_KEY` | **REQUIRED (Prod)** | `>= 32` char cryptographically random string; startup fails if missing or `CHANGE_ME*` |
| `DATABASE_URL` | **REQUIRED** | `postgresql+psycopg2://<user>:<strong-pass>@<db-host>:5432/<db>` (cannot be default/placeholder) |
| `REDIS_URL` | **REQUIRED (Async Workers)** | `redis://:<strong-pass>@<redis-host>:6379/0` (or `rediss://...` for TLS Redis) |
| `CELERY_BROKER_URL` | **REQUIRED (Async Workers)** | Match `REDIS_URL` |
| `CELERY_RESULT_BACKEND` | **REQUIRED (Async Workers)** | Match `REDIS_URL` |
| `CORS_ORIGINS` | **REQUIRED (Prod)** | `https://app.example.com` (comma-separated explicit origins; `*` is rejected in production) |
| `FRONTEND_ORIGIN` | **CONDITIONAL** | `https://app.example.com` (used when `CORS_ORIGINS` is unset) |
| `AUTH_COOKIE_SECURE` | **CONDITIONAL** | Leave unset (`None` auto-sets `true` in `production`) or set `true` behind HTTPS |
| `ALLOW_SYNC_PIPELINE_FALLBACK` | **REQUIRED false (Prod)** | `false` (production code path also enforces `503` if Redis is down) |
| `RATE_LIMIT_ENABLED` | Optional | `true` (default `true`; protects login, register, forgot/reset password, contact routes) |
| `GEMINI_API_KEY` | **CONDITIONAL** | API key for primary `gemini` LLM provider |
| `GROQ_API_KEY` | **CONDITIONAL** | API key for fallback `groq` LLM provider |
| `LLM_PRIMARY` / `LLM_FALLBACK` | Optional | `gemini` / `groq` |
| `LLM_MAX_CONCURRENCY` | Optional | `4` (bounded semaphore across concurrent requests) |
| `LLM_CACHE` | Optional | `0` in production |
| `KNOWLEDGE_STORAGE_DIR` | Required writable | `/var/lib/prodapt/storage/knowledge` (or `storage/knowledge`) |
| `PLAYBOOK_STORAGE_DIR` | Required writable | `/var/lib/prodapt/storage/playbooks` (or `storage/playbooks`) |
| `MAX_UPLOAD_SIZE_BYTES` | Optional | `10485760` (10 MiB hard upload cap) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM_EMAIL` | **CONDITIONAL** | Required for outbound password-reset email delivery |
| `SENTRY_DSN` | Optional | HTTPS Sentry DSN; leave blank to keep Sentry disabled |

### C. Frontend (`frontend/.env.local` / Build Env from `frontend/.env.example`)
Vite embeds `VITE_*` variables into static assets at **build time** — **NEVER place private backend keys here**:
- `VITE_API_BASE_URL` (**REQUIRED** for production build, e.g. `https://api.example.com`)
- `VITE_MAPBOX_ACCESS_TOKEN` *(optional public Mapbox token; map renders a structured fallback when omitted)*

---

## 3. Docker Setup (Database & Redis)

Copy root `.env.example` to `.env` and set strong credentials:
```bash
cp .env.example .env
docker compose config --quiet
docker compose up -d
docker compose ps
```
> **Security Note:** `docker-compose.yml` binds ports to `127.0.0.1` (`5432` and `6379`) so PostgreSQL and Redis are never exposed on public network interfaces.

---

## 4. PostgreSQL + PostGIS Initialization

When using `docker-compose.yml`, the `postgis/postgis:16-3.4` image initializes database `${POSTGRES_DB}` and enables PostGIS automatically.  
For external managed PostgreSQL 16 instances, verify the PostGIS extension exists on the target database before migrating:
```sql
CREATE EXTENSION IF NOT EXISTS postgis;
SELECT PostGIS_Version();
```

---

## 5. Alembic Migration Procedure (Non-Destructive)

Always run migrations **before** starting new application workers, after taking a backup:

**Windows (Development):**
```powershell
cd C:\dev\prodapt\backend
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\alembic.exe upgrade head
```

**Linux (Production):**
```bash
cd /opt/prodapt/backend
.venv/bin/alembic current
.venv/bin/alembic upgrade head
```
Expected head revision: `20261203_0007`.

---

## 6. Backend Startup

**Windows (Development):**
```powershell
cd C:\dev\prodapt\backend
.\.venv\Scripts\uvicorn.exe main:app --reload --host 127.0.0.1 --port 8000
```

**Linux (Production ASGI — multiple workers behind Nginx):**
```bash
cd /opt/prodapt/backend
ENVIRONMENT=production DEBUG=false .venv/bin/uvicorn main:app \
  --host 127.0.0.1 --port 8000 --workers 4 \
  --proxy-headers --forwarded-allow-ips="127.0.0.1"
```
On startup with `ENVIRONMENT=production`, FastAPI lifespan immediately validates `AUTH_SECRET_KEY`, `DATABASE_URL`, and `CORS_ORIGINS` (failing fast if invalid or insecure) and disables `/docs` and `/redoc`.

---

## 7. Frontend Build & Deployment

**Build static production bundle (no source maps generated by default):**
```bash
cd frontend
npm ci
VITE_API_BASE_URL=https://api.example.com npm run build
```
Output is written to `frontend/dist/`. Serve behind Nginx/Caddy with SPA history fallback:
```nginx
location / {
    root /var/www/prodapt-frontend/dist;
    try_files $uri $uri/ /index.html;
}
```

---

## 8. Celery Worker Startup

**Windows (Development — `--pool=solo` required on Windows):**
```powershell
cd C:\dev\prodapt\backend
.\.venv\Scripts\celery.exe -A app.celery_app.celery worker --pool=solo --loglevel=info
```

**Linux (Production — prefork pool):**
```bash
cd /opt/prodapt/backend
ENVIRONMENT=production .venv/bin/celery -A app.celery_app.celery worker \
  --pool=prefork --concurrency=4 --loglevel=info
```
Verify startup logs list both `prodapt.execute_pipeline` and `prodapt.rerun_pipeline_agents`.

---

## 9. Redis Configuration

- `docker-compose.yml` starts Redis 7 Alpine with `--appendonly yes` on persistent volume `redis_data:/data` bound strictly to `127.0.0.1:6379`.
- For multi-host production, require Redis TLS (`rediss://`) and `requirepass` / ACL authentication, firewall port `6379` inside the private VPC subnet, and never expose Redis publicly.
- Ensure `redis>=6.1.0,<7.0` is installed in the backend virtualenv (`6.4.0` verified).

---

## 10. Health & Readiness Checks

- **Liveness:** `GET /api/health` → `{"status": "ok"}`
- **Database Readiness:** `GET /api/ready` → `{"status": "ready", "database": "ok"}` (returns HTTP `503` when DB is unreachable)
- **Dependency Status (DB + Redis + Celery task registry):** `GET /api/health/services` → confirms `"database": "ok"`, `"redis": "ok"`, and both registered `prodapt.*` Celery tasks.

---

## 11. Gemini / Groq Configuration & Quota Limitations

- `app/llm.py` routes structured/streaming calls to `LLM_PRIMARY` (`gemini`, default `gemini-4-hydrogen`) and automatically cools down and fails over to `LLM_FALLBACK` (`groq`) on `429 RESOURCE_EXHAUSTED` or transient errors (`max_retries=0` on Groq SDK avoids blocking thread stalls).
- **Important Quota Note:** Free-tier Gemini keys enforce strict caps (observed live: `20` generation requests/day on `gemini-4-hydrogen`); a single full 10-agent pipeline consumes `10+` LLM calls. When both providers hit free-tier/TPM caps, agents degrade cleanly to `DETERMINISTIC_FALLBACK` (`llm_used: false`) instead of crashing. Provision **paid production API tiers** on Gemini and/or Groq before public launch.

---

## 12. File Storage Requirements

- Mount persistent writable storage for:
  - `KNOWLEDGE_STORAGE_DIR` (uploaded KB-A / KB-B PDF, DOCX, TXT originals)
  - `PLAYBOOK_STORAGE_DIR` (generated ReportLab PDF playbooks)
- Enforce OS directory permissions (`0750` owned by service account) and include both paths in snapshot/volume backups. Upload size is capped by `MAX_UPLOAD_SIZE_BYTES` (default `10485760`).

---

## 13. Backup & Restore Instructions

**PostgreSQL Logical Backup (Linux / Docker):**
```bash
docker exec -t prodapt_db pg_dump -U "$POSTGRES_USER" -Fc -d "$POSTGRES_DB" > "prodapt_db_$(date +%Y%m%d_%H%M%S).dump"
```

**PostgreSQL Restore (to a fresh/target DB):**
```bash
docker exec -i prodapt_db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < prodapt_db_backup.dump
```
Also back up `KNOWLEDGE_STORAGE_DIR` and `PLAYBOOK_STORAGE_DIR` alongside DB dumps so DB file references remain consistent.

---

## 14. HTTPS & Reverse-Proxy Recommendations

Deploy Nginx / Caddy / Load Balancer in front of FastAPI (`:8000`) and static `frontend/dist/`:
- Terminate TLS 1.2/1.3 at the proxy (`https://app.example.com` and `https://api.example.com`).
- Set `AUTH_COOKIE_SECURE=true` (or leave unset with `ENVIRONMENT=production` so `Secure; HttpOnly; SameSite=Lax` cookies are issued automatically).
- If hosting frontend and API on separate subdomains (`app.example.com` and `api.example.com`), ensure both share the same parent registrable site so `SameSite=Lax` + CSRF `Origin` checks pass cleanly over HTTPS, and configure `CORS_ORIGINS=https://app.example.com`.
- Increase proxy read timeouts for Copilot SSE streaming (`/api/copilot/conversations/*/messages/stream`, e.g., `proxy_read_timeout 120s; proxy_buffering off;`).

---

## 15. Troubleshooting Common Deployment Errors

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| API exits on boot with `Invalid production configuration` | Missing/weak `AUTH_SECRET_KEY`, default `DATABASE_URL`, or `*` in `CORS_ORIGINS` | Set real 32+ char `AUTH_SECRET_KEY`, valid `DATABASE_URL`, and explicit HTTPS origin in `CORS_ORIGINS` |
| `/api/pipelines/` returns HTTP `503` | Redis unreachable or wrong `REDIS_URL` in production | Verify `prodapt_redis` health and `REDIS_URL`/`CELERY_BROKER_URL`; ensure Celery worker is running |
| Celery fails to start on Windows (`billiard` / `ValueError`) | Missing `--pool=solo` | Start Windows dev workers with `--pool=solo` |
| Browser login succeeds then immediately acts signed out | `AUTH_COOKIE_SECURE=true` accessed over plain `http://` | Use `https://` in production or set `AUTH_COOKIE_SECURE=false` strictly for local HTTP dev |
| Copilot SSE cuts off early behind Nginx | Proxy response buffering enabled | Set `proxy_buffering off;` and `proxy_read_timeout 120s;` on `/api/copilot/` |

---

## 16. Safe Shutdown & Restart Procedure

1. **Drain Frontend/API Traffic:** Stop accepting new API connections (or gracefully reload Uvicorn with `SIGTERM`, giving in-flight HTTP requests time to complete).
2. **Graceful Celery Worker Stop:** Send warm shutdown (`SIGTERM` once; do **not** `SIGKILL`) so active pipeline jobs finish persisting PostgreSQL state (`task_acks_late=True` preserves unacked jobs).
3. **Database & Redis:** Leave running across rolling app restarts, or stop cleanly via `docker compose stop`.
4. **Restart Order:** Start `db` & `redis` (wait healthy) → run `alembic upgrade head` (if needed) → start Celery worker → start Uvicorn → reload reverse proxy / verify `/api/ready` and `/api/health/services`.
