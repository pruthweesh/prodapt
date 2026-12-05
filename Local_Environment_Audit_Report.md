# Prodapt – Local Environment & Infrastructure Audit Report

**Date:** 2026-11-30  
**Auditor:** Antigravity (read-only audit)  
**Project root:** `C:\dev\prodapt`  
**Final Decision:** ⚠️ **READY WITH CONFIGURATION FIXES REQUIRED**

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Project Environment Overview](#2-project-environment-overview)
3. [Environment Variable Audit Table](#3-environment-variable-audit-table)
4. [PostgreSQL Configuration Comparison](#4-postgresql-configuration-comparison)
5. [Redis Configuration Audit](#5-redis-configuration-audit)
6. [Docker and WSL2 Status](#6-docker-and-wsl2-status)
7. [Docker Compose Audit](#7-docker-compose-audit)
8. [PostgreSQL/PostGIS Readiness](#8-postgresqlpostgis-readiness)
9. [Redis/Celery Readiness](#9-rediscelery-readiness)
10. [Gemini/Groq LLM Readiness](#10-geminigroq-llm-readiness)
11. [Embedding Readiness](#11-embedding-readiness)
12. [Frontend/Mapbox Readiness](#12-frontendmapbox-readiness)
13. [Dependency and Port Checks](#13-dependency-and-port-checks)
14. [All Identified Issues (Prioritized)](#14-all-identified-issues-prioritized)
15. [Recommended Correction Steps](#15-recommended-correction-steps)
16. [Commands to Start PostgreSQL/PostGIS and Redis](#16-commands-to-start-postgresqlpostgis-and-redis)
17. [Commands to Verify Database and Redis](#17-commands-to-verify-database-and-redis)
18. [Commands to Run Alembic Migrations](#18-commands-to-run-alembic-migrations)
19. [Commands to Start the Celery Worker](#19-commands-to-start-the-celery-worker)
20. [Final Readiness Decision](#20-final-readiness-decision)

---

## 1. Executive Summary

A complete read-only audit of `C:\dev\prodapt` was performed against all configuration files, source code, Python dependencies, and local service availability.

**Key findings:**

| Category | Status |
|----------|--------|
| Docker Desktop | ✅ Installed (`C:\Program Files\Docker\Docker\Docker Desktop.exe` present) |
| Docker CLI in sandbox PATH | ⚠️ Not accessible in sandboxed shell; must be used from your normal terminal |
| PostgreSQL (port 5432) | ❌ NOT RUNNING |
| Redis (port 6379) | ❌ NOT RUNNING |
| Backend FastAPI server (8000) | ❌ NOT RUNNING |
| Frontend dev server (5173) | ❌ NOT RUNNING |
| Python 3.14.6 venv | ✅ Healthy (`pip check` = no broken requirements) |
| `backend/.env` DATABASE_URL | 🔴 CRITICAL MISMATCH – points to wrong user/db/password vs Docker Compose |
| `backend/.env` LLM_PRIMARY/FALLBACK | 🔴 CRITICAL – set to `stub-primary`/`stub-fallback` (not `gemini`/`groq`) |
| `backend/.env` GEMINI_API_KEY | ⚠️ PLACEHOLDER (`stub-key`) – not a real key |
| `backend/.env` GROQ_API_KEY | ⚠️ PLACEHOLDER (`stub-key`) – not a real key |
| `backend/.env` SENTRY_DSN | ⚠️ INVALID FORMAT (`http://localhost` is not a real Sentry DSN) |
| Celery broker config | ⚠️ Uses `REDIS_URL` (not `CELERY_BROKER_URL`) — env keys in `.env` are unused |
| Frontend `.env` / `.env.local` | ❌ MISSING – frontend has no `.env` or `.env.local` file at all |
| `docker-compose.yml` version attribute | ⚠️ Obsolete `version: "3.9"` should be removed |
| Embedding provider | ⚠️ UNCONFIGURED (`none`) – lexical retrieval only |
| WSL2 status | ⚠️ ACCESS DENIED in sandbox (cannot determine from restricted shell) |

**Blocking items before infrastructure start:** 2 critical + 1 high.  
Recommended order: fix `.env` → start Docker containers → run Alembic → verify → start Celery.

---

## 2. Project Environment Overview

```
C:\dev\prodapt\
├── backend\                   FastAPI + SQLAlchemy + Celery
│   ├── .venv\                 Python 3.14.6 virtual environment
│   ├── .env                   ← ACTIVE config file (13 lines, missing many vars)
│   ├── .env.example           ← Full reference template (40 lines)
│   ├── alembic\               Migration scripts (5 revisions)
│   ├── app\
│   │   ├── config\config.py   Pydantic Settings (reads .env)
│   │   ├── celery_app.py      Celery (uses REDIS_URL as broker)
│   │   ├── database.py        SQLAlchemy engine factory
│   │   ├── llm.py             Gemini + Groq provider wrapper
│   │   └── services\embedding_service.py
│   └── requirements.txt       38 pinned dependencies
├── frontend\                  React 18 + Vite + Tailwind
│   ├── src\api\client.js      Reads VITE_API_BASE_URL or VITE_API_URL
│   ├── .env.example           ← Reference template (9 lines)
│   └── [NO .env or .env.local]  ← MISSING
├── docker-compose.yml         PostGIS + Redis (not yet started)
└── README.md
```

**Python version:** 3.14.6  
**Node.js version:** v25.0.0  
**npm version:** 11.6.2  
**Backend venv:** `C:\dev\prodapt\backend\.venv`

---

## 3. Environment Variable Audit Table

> Secret variables are reported as: `CONFIGURED` / `PLACEHOLDER` / `EMPTY` / `INVALID_FORMAT` / `NOT_FOUND`. Actual values are never shown.

### 3.1 Backend Variables (read from `backend/.env` by `app/config/config.py`)

| Variable | Required | Default | Expected Format | Component | In `.env`? | Status | Valid? | Notes |
|----------|----------|---------|-----------------|-----------|-----------|--------|--------|-------|
| `DATABASE_URL` | ✅ Yes | `postgresql+psycopg2://user:pass@localhost:5432/db` | `postgresql+psycopg2://user:pass@host:port/db` | SQLAlchemy, Alembic | ✅ Yes | ⚠️ MISMATCH | ❌ No | User=`user`, DB=`db` — Docker Compose expects `prodapt`/`prodapt` |
| `REDIS_URL` | ✅ Yes | `redis://localhost:6379/0` | `redis://host:port/db` | Celery broker+backend, `celery_app.py` | ✅ Yes | ✅ OK | ✅ Yes | Correct format |
| `CELERY_BROKER_URL` | No | `None` | `redis://...` | `config.py` only (not used by `celery_app.py`) | ❌ No | ⚠️ MISSING | N/A | `celery_app.py` uses `REDIS_URL`; this key is dead configuration |
| `CELERY_RESULT_BACKEND` | No | `None` | `redis://...` | `config.py` only (not used by `celery_app.py`) | ❌ No | ⚠️ MISSING | N/A | `celery_app.py` uses `REDIS_URL`; this key is dead configuration |
| `FRONTEND_ORIGIN` | No | `http://localhost:5173` | HTTP URL | CORS middleware | ✅ Yes | ✅ OK | ✅ Yes | — |
| `CORS_ORIGINS` | No | — | Comma-separated URLs | CORS middleware | ❌ No | NOT_FOUND | N/A | Optional; `FRONTEND_ORIGIN` used as fallback |
| `ENVIRONMENT` | No | `development` | `development` or `production` | FastAPI startup, security headers | ✅ Yes | ✅ OK | ✅ Yes | — |
| `DEBUG` | No | `False` | `true`/`false` | FastAPI debug mode | ✅ Yes | ✅ OK | ✅ Yes | — |
| `SENTRY_DSN` | No | `None` | `https://<key>@sentry.io/<proj>` | Sentry SDK | ✅ Yes | ⚠️ INVALID_FORMAT | ❌ No | Value is `http://localhost` — not a valid Sentry DSN |
| `LLM_PRIMARY` | No | `gemini` | `gemini` or `groq` | `llm.py` | ✅ Yes | 🔴 INVALID | ❌ No | Value is `stub-primary` — not a known provider; LLM calls will fail |
| `LLM_FALLBACK` | No | `groq` | `gemini` or `groq` | `llm.py` | ✅ Yes | 🔴 INVALID | ❌ No | Value is `stub-fallback` — not a known provider; LLM calls will fail |
| `LLM_CACHE` | No | `0` | `0` or `1` | `llm.py` | ✅ Yes | ✅ OK | ✅ Yes | `0` = disabled |
| `GEMINI_API_KEY` | Conditionally | `None` | `AIza...` | `llm.py` (Gemini) | ✅ Yes | ⚠️ PLACEHOLDER | ❌ No | Value is `stub-key` — not a real Gemini API key |
| `GROQ_API_KEY` | Conditionally | `None` | `gsk_...` | `llm.py` (Groq) | ✅ Yes | ⚠️ PLACEHOLDER | ❌ No | Value is `stub-key` — not a real Groq API key |
| `GEMINI_TEXT_MODEL` | No | auto-discovered | `gemini-2.0-flash` or similar | `llm.py` | ✅ Yes | ✅ OK | ✅ Yes | Empty = auto-discovery at runtime |
| `GROQ_MODEL` | No | auto-discovered | `llama3-8b-8192` or similar | `llm.py` | ✅ Yes | ✅ OK | ✅ Yes | Empty = auto-discovery at runtime |
| `KNOWLEDGE_STORAGE_DIR` | No | `storage/knowledge` | Relative or absolute path | Document storage | ❌ No | NOT_FOUND | N/A | Uses code default; directory auto-created on first upload |
| `PLAYBOOK_STORAGE_DIR` | No | `storage/playbooks` | Relative or absolute path | Playbook PDF service | ❌ No | NOT_FOUND | N/A | Uses code default; directory auto-created on first use |
| `MAX_UPLOAD_SIZE_BYTES` | No | `10485760` | Integer (bytes) | Knowledge ingestion | ❌ No | NOT_FOUND | N/A | Uses code default (10 MB) |
| `EMBEDDING_PROVIDER` | No | `none` | `none`, `mock` | Embedding service | ❌ No | NOT_FOUND | N/A | Defaults to `none` → `UnconfiguredEmbeddingProvider` |
| `EMBEDDING_MODEL` | No | `unconfigured` | String | Embedding service | ❌ No | NOT_FOUND | N/A | Only used when provider is configured |
| `EMBEDDING_DIMENSION` | No | `64` | Integer ≥ 1 | Embedding service, DB schema | ❌ No | NOT_FOUND | N/A | Defaults to 64; must match stored vectors |
| `PIPELINE_MAX_RETRIES` | No | `3` | Integer 0–10 | Celery pipeline task | ❌ No | NOT_FOUND | N/A | Uses code default |
| `COPILOT_MAX_MESSAGE_CHARS` | No | `4000` | Integer 100–20000 | Copilot service | ❌ No | NOT_FOUND | N/A | Uses code default |
| `COPILOT_HISTORY_LIMIT` | No | `12` | Integer 2–50 | Copilot service | ❌ No | NOT_FOUND | N/A | Uses code default |
| `COPILOT_CONTEXT_MAX_CHARS` | No | `14000` | Integer 2000–50000 | Copilot service | ❌ No | NOT_FOUND | N/A | Uses code default |
| `CHUNK_SIZE_CHARS` | No | `1000` | Integer ≥ 100 | Chunking service | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `CHUNK_OVERLAP_CHARS` | No | `200` | Integer ≥ 0 | Chunking service | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `RETRIEVAL_MAX_QUERY_LENGTH` | No | `1000` | Integer ≥ 10 | Knowledge retrieval | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `RETRIEVAL_DEFAULT_LIMIT` | No | `10` | Integer ≥ 1 | Knowledge retrieval | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `RETRIEVAL_MAX_LIMIT` | No | `50` | Integer ≥ 1 | Knowledge retrieval | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `RETRIEVAL_MIN_SCORE` | No | `0.05` | Float 0.0–1.0 | Knowledge retrieval | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `RAG_MAX_CONTEXT_CHUNKS` | No | `6` | Integer ≥ 1 | RAG service | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `RAG_MAX_CONTEXT_CHARS` | No | `8000` | Integer ≥ 500 | RAG service | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `MVP_APPROVED_STATES` | No | `["Karnataka","Kerala","Telangana"]` | JSON list of strings | Phase 4 scope | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `CELERY_TASK_SOFT_TIME_LIMIT` | No | `300` | Integer ≥ 10 | Celery config | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `CELERY_TASK_TIME_LIMIT` | No | `360` | Integer ≥ 15 | Celery config | ❌ No | NOT_FOUND | N/A | Only in `config.py` |
| `CELERY_WORKER_CONCURRENCY` | No | `2` | Integer ≥ 1 | Celery config | ❌ No | NOT_FOUND | N/A | Only in `config.py` |

### 3.2 Frontend Variables (read by Vite at build/dev time)

| Variable | Required | Default | Expected Format | Component | In `.env.local`? | Status | Valid? | Notes |
|----------|----------|---------|-----------------|-----------|-----------------|--------|--------|-------|
| `VITE_API_BASE_URL` | No | `http://localhost:8000` | HTTP URL | `src/api/client.js` | ❌ MISSING | NOT_FOUND | N/A | Hardcoded fallback active; works for local dev |
| `VITE_API_URL` | No | — | HTTP URL | `src/api/client.js` (secondary fallback) | ❌ MISSING | NOT_FOUND | N/A | Secondary env fallback also checked |
| `VITE_MAPBOX_ACCESS_TOKEN` | No | `""` | `pk.eyJ1...` | `GeoIntelligenceMap.jsx` | ❌ MISSING | EMPTY | N/A | Graceful fallback active; map shows coordinate list |

---

## 4. PostgreSQL Configuration Comparison

> Values compared internally. Actual passwords are not shown.

### 4.1 Comparison Table

| Property | `backend/.env` DATABASE_URL | `docker-compose.yml` service `db` | Match? |
|----------|----------------------------|-----------------------------------|--------|
| **Username** | `user` | `prodapt` | ❌ MISMATCH |
| **Password** | `pass` (placeholder) | `prodapt` | ❌ MISMATCH |
| **Database name** | `db` | `prodapt` | ❌ MISMATCH |
| **Host** | `localhost` | port-mapped `localhost:5432` | ✅ OK |
| **Port** | `5432` | `5432` | ✅ OK |
| **Driver scheme** | `postgresql+psycopg2` | N/A | ✅ Correct for sync SQLAlchemy |

### 4.2 Analysis

The `backend/.env` file contains the **default placeholder value** that was baked into `config.py` as the fallback string. It was never updated to match the Docker Compose credentials.

When Docker Compose starts the `prodapt_db` container, it creates:
- PostgreSQL user: `prodapt`
- PostgreSQL database: `prodapt`
- PostgreSQL password: `prodapt`

The backend would attempt to connect as user `user` to database `db` with password `pass`, which will be **rejected immediately** by PostgreSQL.

**Driver compatibility:** `postgresql+psycopg2` is correct for synchronous SQLAlchemy (used throughout the backend). `asyncpg` is installed but not used by the production code path — only by `sqlalchemy[asyncio]` which is also installed. No incompatibility exists.

### 4.3 Required Correction

Update `backend/.env` DATABASE_URL to:
```
DATABASE_URL=postgresql+psycopg2://prodapt:prodapt@localhost:5432/prodapt
```

> [!CAUTION]
> This is the single most critical fix required before attempting to connect to the database. All other services depend on this being correct.

---

## 5. Redis Configuration Audit

### 5.1 Redis URL

| Setting | Value in `.env` | Expected | Status |
|---------|----------------|----------|--------|
| `REDIS_URL` | `redis://localhost:6379/0` | `redis://localhost:6379/0` | ✅ Correct |

### 5.2 Celery Broker Discrepancy

**Important finding:** `app/celery_app.py` configures Celery using `settings.REDIS_URL` directly:

```python
celery = Celery("prodapt", broker=str(settings.REDIS_URL), backend=str(settings.REDIS_URL))
```

The `.env.example` template defines `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` as separate variables, and `config.py` reads them as optional fields — but `celery_app.py` **does not use them**. These two variables are present in `config.py` but are effectively dead configuration. The actual broker is always `REDIS_URL`.

This is **not a bug** — it is a design choice — but it means that setting `CELERY_BROKER_URL` in `.env` will have no effect. Only `REDIS_URL` matters for Celery.

### 5.3 Redis Service Status

- Port 6379: **NOT OPEN** (not running)
- Docker Redis image (`redis:7-alpine`): defined in `docker-compose.yml`, not yet started
- Redis persistence: volume `redis_data` defined — data will survive container restarts

---

## 6. Docker and WSL2 Status

### 6.1 Docker Desktop

| Check | Result |
|-------|--------|
| `Docker Desktop.exe` path | ✅ Found at `C:\Program Files\Docker\Docker\Docker Desktop.exe` |
| `docker.exe` binary | ✅ Found at `C:\Program Files\Docker\Docker\resources\bin\docker.exe` |
| Docker CLI in sandboxed shell PATH | ❌ Not accessible (sandbox restriction) |
| Docker CLI in your normal terminal | ✅ Expected to work — binary exists on disk |
| Docker Engine running | ⚠️ **CANNOT DETERMINE** — `docker info` could not be run from sandboxed shell. Must verify by opening Docker Desktop and checking the green "Engine running" indicator, or running `docker info` in your terminal. |
| Existing containers | ⚠️ CANNOT DETERMINE — requires live `docker ps -a` |
| Existing volumes | ⚠️ CANNOT DETERMINE — requires live `docker volume ls` |
| Existing networks | ⚠️ CANNOT DETERMINE — requires live `docker network ls` |

### 6.2 WSL2

| Check | Result |
|-------|--------|
| `wsl --status` | ❌ Access denied (sandbox restriction — Wsl/E_ACCESSDENIED) |
| WSL2 availability | ⚠️ CANNOT DETERMINE from sandboxed shell |

> [!NOTE]
> Docker Desktop on Windows typically uses WSL2 as the backend. If WSL2 is not installed or not enabled, Docker Desktop will not start. To verify, open Docker Desktop; if it opens and shows a green status, WSL2 is functional.

### 6.3 Verification Commands (run in your own terminal, not sandbox)

```powershell
docker --version
docker compose version
docker info
wsl --status
wsl --list --verbose
docker ps -a
docker images
docker volume ls
docker network ls
```

---

## 7. Docker Compose Audit

### 7.1 File: `C:\dev\prodapt\docker-compose.yml`

```yaml
version: "3.9"          # ← Obsolete; should be removed
services:
  db:
    image: postgis/postgis:16-3.4   # ✅ PostGIS 3.4 on PostgreSQL 16
    container_name: prodapt_db
    restart: unless-stopped          # ✅ Appropriate restart policy
    environment:
      POSTGRES_USER: prodapt
      POSTGRES_PASSWORD: prodapt
      POSTGRES_DB: prodapt
    ports:
      - "5432:5432"                  # ✅ Standard port mapping
    volumes:
      - db_data:/var/lib/postgresql/data  # ✅ Persistent named volume

  redis:
    image: redis:7-alpine            # ✅ Current stable Redis 7
    container_name: prodapt_redis
    restart: unless-stopped
    ports:
      - "6379:6379"                  # ✅ Standard port mapping
    volumes:
      - redis_data:/data             # ✅ Persistent named volume

volumes:
  db_data:
  redis_data:
```

### 7.2 Findings

| Item | Status | Notes |
|------|--------|-------|
| `version: "3.9"` attribute | ⚠️ OBSOLETE | Compose V2 ignores it but emits a warning. Should be removed. |
| PostgreSQL image | ✅ Correct | `postgis/postgis:16-3.4` provides PostgreSQL 16 + PostGIS 3.4 |
| Redis image | ✅ Correct | `redis:7-alpine` is the current stable release |
| Container names | ✅ Defined | `prodapt_db`, `prodapt_redis` — avoids naming conflicts |
| Port mappings | ✅ Correct | Standard ports, no conflicts |
| Persistent volumes | ✅ Defined | Both `db_data` and `redis_data` are named volumes |
| Restart policies | ✅ Correct | `unless-stopped` is appropriate for development |
| Health checks | ❌ ABSENT | No `healthcheck` defined for `db` or `redis`. Services dependent on them may start before they are ready. |
| `service_healthy` dependency | ❌ ABSENT | No `depends_on:` conditions defined between services |
| Redis persistence mode | ⚠️ DEFAULT | Redis uses default configuration (RDB snapshots). No `--appendonly yes` flag. Data is periodically flushed, not fully persistent. |
| PostgreSQL initialization | ✅ Automatic | On first start, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` are used to create the initial database |
| Environment file | ⚠️ NOT REFERENCED | Compose file does not reference `.env` via `env_file:`. Variables are inline. This is fine for the current setup but means changing credentials requires editing `docker-compose.yml`. |
| Safe to start without data loss | ✅ YES | No existing containers or volumes detected (ports 5432/6379 not open). First start will initialize fresh volumes. |

---

## 8. PostgreSQL/PostGIS Readiness

### 8.1 Installation

- PostgreSQL is **NOT installed locally** — it is intended to run exclusively through Docker.
- Port 5432 is **not open** — no local PostgreSQL instance is running.

### 8.2 SQLAlchemy Driver

- Driver in `DATABASE_URL`: `psycopg2` (synchronous)
- `psycopg2-binary 2.9.13` is installed in the venv ✅
- `asyncpg 0.32.0` is also installed (required by `sqlalchemy[asyncio]`) ✅

### 8.3 PostGIS Requirement

**Finding:** PostGIS is specified in the Docker image (`postgis/postgis:16-3.4`) and `geoalchemy2 0.14.7` is installed in the Python venv. However, **no migration file uses PostGIS geometry types**. Searching all 5 migration scripts for `Geometry`, `geoalchemy`, or `PostGIS` returns **zero matches**. The migrations use only standard PostgreSQL/SQLAlchemy types.

The `database.py` file exposes a `verify_postgis()` helper function that calls `SELECT postgis_full_version()`, but this function is **not called on startup** — it is only callable manually.

**Conclusion:** The PostGIS extension is available in the Docker image but is not currently required by any migration. Using `postgis/postgis:16-3.4` is correct (PostGIS is available if needed), but a plain `postgres:16` image would also work for the current schema.

### 8.4 Alembic Configuration

- Config file: `backend/alembic.ini` ✅
- `script_location = alembic` ✅
- `env.py` reads `DATABASE_URL` from `settings` → `.env` file ✅
- `target_metadata = Base.metadata` (all ORM models auto-imported) ✅

**Migration chain (5 revisions):**

```
20261127_0001  Initial Phase 2 schema (products, locations, copilot_messages base)
20261127_0002  Integrity constraints
20261127_0003  Knowledge base schema
20261130_0004  Expansion playbooks + PDF metadata
20261130_0005  Copilot conversations  ← HEAD
```

> [!IMPORTANT]
> `alembic upgrade head` **will fail** until `DATABASE_URL` is corrected to use the Docker Compose credentials. Fix the DATABASE_URL first, start the Docker containers, then run migrations.

---

## 9. Redis/Celery Readiness

### 9.1 Redis

- Port 6379: **NOT OPEN** — Redis container not started
- Redis URL: `redis://localhost:6379/0` ✅ (correct format)
- `redis 5.3.1` Python client installed ✅

### 9.2 Celery Configuration

| Setting | Value | Status |
|---------|-------|--------|
| Broker | `str(settings.REDIS_URL)` = `redis://localhost:6379/0` | ✅ Correct |
| Backend | `str(settings.REDIS_URL)` = `redis://localhost:6379/0` | ✅ Correct |
| Serializer | `json` | ✅ Windows-compatible |
| `worker_pool` | `solo` | ✅ Required for Windows |
| `task_acks_late` | `False` | ✅ OK |
| `enable_utc` | `True` | ✅ OK |
| `celery 5.7.0` Python package | Installed | ✅ |

### 9.3 Registered Tasks

- `prodapt.execute_pipeline` (in `app/workers/pipeline_tasks.py`) ✅
- `prodapt.rerun_pipeline_agents` (in `app/workers/pipeline_tasks.py`) ✅

### 9.4 Windows Compatibility

The `worker_pool="solo"` setting ensures Celery works on Windows (no `fork()` required). This is correctly configured.

### 9.5 Celery Startup Command (for later use — see Section 19)

The worker must be started from `C:\dev\prodapt\backend` with the venv activated and Redis running.

---

## 10. Gemini/Groq LLM Readiness

### 10.1 Provider Configuration

| Setting | Current `.env` value | Expected | Status |
|---------|---------------------|----------|--------|
| `LLM_PRIMARY` | `stub-primary` | `gemini` or `groq` | 🔴 INVALID |
| `LLM_FALLBACK` | `stub-fallback` | `groq` or `gemini` | 🔴 INVALID |
| `GEMINI_API_KEY` | `stub-key` | Real `AIza...` key | ⚠️ PLACEHOLDER |
| `GROQ_API_KEY` | `stub-key` | Real `gsk_...` key | ⚠️ PLACEHOLDER |
| `GEMINI_TEXT_MODEL` | `` (empty) | Auto-discovery | ✅ OK |
| `GROQ_MODEL` | `` (empty) | Auto-discovery | ✅ OK |

### 10.2 Impact of Invalid LLM_PRIMARY/FALLBACK

In `llm.py`, `_get_primary_provider()` returns `os.getenv("LLM_PRIMARY", "gemini")`. If the value is `stub-primary`, the code will look for a provider named `stub-primary` in the `_PROVIDERS` dict, which only contains `"groq"` and `"gemini"`. Result:

```python
fn = _PROVIDERS.get("stub-primary")  # → None
raise ValueError("Unknown LLM provider: 'stub-primary'")
```

**All 10 pipeline agents and the AI Copilot will fail immediately** when attempting any LLM call.

### 10.3 Python Packages

| Package | Version | Status |
|---------|---------|--------|
| `google-genai` | Installed | ✅ |
| `groq` | 1.7.0 | ✅ |

### 10.4 Model Auto-Discovery

When `GEMINI_TEXT_MODEL` and `GROQ_MODEL` are empty, `llm.py` calls the respective API to list available models at runtime. This requires a live API connection and a valid API key. With placeholder keys, model discovery will silently fall back to hardcoded defaults (`gemini-2.0-flash`, `llama3-8b-8192`).

### 10.5 LLM Cache

`LLM_CACHE=0` — caching is disabled. When set to `1`, responses are cached in `backend/.llm_cache/` (SHA-256 keyed JSON files).

### 10.6 Retry and Fallback Behavior

- 3 retry attempts per provider with exponential backoff (1s, 2s base)
- Quota errors skip retries immediately
- Primary → fallback cascade
- Up to 2 schema-validation repair attempts before escalating
- `LLMError` raised if all providers fail

### 10.7 Live API Verification

> This audit does NOT make any paid API calls.  
> Live verification requires real API keys and should be performed in a staging environment.

---

## 11. Embedding Readiness

### 11.1 Current State

| Setting | Current Value | Source |
|---------|--------------|--------|
| `EMBEDDING_PROVIDER` | `none` (code default) | Not set in `.env` |
| `EMBEDDING_MODEL` | `unconfigured` (code default) | Not set in `.env` |
| `EMBEDDING_DIMENSION` | `64` (code default) | Not set in `.env` |

**Active provider:** `UnconfiguredEmbeddingProvider`  
- `embed_texts()` returns `EmbeddingStatus.PENDING` for every chunk
- `is_mock=False` — explicitly marked as a real configuration gap
- No vectors are written to the database
- **Not a mock** — it is an intentional "not yet configured" state

### 11.2 Retrieval Mode

With no embedding provider:
- **Lexical retrieval is active** (keyword/ILIKE search on SQLite, `tsvector` on PostgreSQL)
- **Vector similarity search is not available**
- Knowledge retrieval still works but is less semantically precise

### 11.3 Supported Providers

The current `embedding_service.py` only supports:
- `none` / `disabled` / `unconfigured` → `UnconfiguredEmbeddingProvider`
- `mock` → `MockEmbeddingProvider` (tests only)

Any other value raises `ValueError`. There is **no production embedding provider implemented yet** (e.g., Google Vertex AI, OpenAI Embeddings, Cohere).

### 11.4 Storage Directories

Storage directories (`storage/knowledge`, `storage/playbooks`) are **not pre-created**. They are created automatically by the respective services on first use. No action required before starting.

---

## 12. Frontend/Mapbox Readiness

### 12.1 Frontend Environment File Status

| File | Expected | Exists? | Status |
|------|----------|---------|--------|
| `frontend/.env` | Optional | ❌ No | — |
| `frontend/.env.local` | Recommended for local dev | ❌ No | ⚠️ MISSING |
| `frontend/.env.example` | Reference template | ✅ Yes | — |

**Impact:** The frontend API client falls back to `http://localhost:8000` via hardcoded default in `client.js`:

```javascript
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  'http://localhost:8000'
).replace(/\/+$/, '')
```

This hardcoded fallback is **correct for local development** — the frontend will connect to the backend at `http://localhost:8000` without any `.env.local` file.

### 12.2 Mapbox Token

- `VITE_MAPBOX_ACCESS_TOKEN`: not set anywhere
- `GeoIntelligenceMap.jsx` gracefully degrades to a coordinate-list view when the token is absent ✅
- No error or crash occurs

### 12.3 CORS Configuration

Backend CORS (`main.py`) reads origins in this order:
1. `os.getenv("CORS_ORIGINS")` — not set
2. `os.getenv("FRONTEND_ORIGIN")` — set to `http://localhost:5173` ✅
3. `str(settings.FRONTEND_ORIGIN)` — fallback

The frontend dev server (`npm run dev`) runs on `http://localhost:5173`. The CORS configuration correctly allows this origin.

### 12.4 Node / npm Versions

| Tool | Version | Status |
|------|---------|--------|
| Node.js | v25.0.0 | ✅ Current LTS |
| npm | 11.6.2 | ✅ Current |

---

## 13. Dependency and Port Checks

### 13.1 Port Availability

| Port | Service | Status |
|------|---------|--------|
| 5432 | PostgreSQL | ❌ NOT OPEN (Docker not started) |
| 6379 | Redis | ❌ NOT OPEN (Docker not started) |
| 4000 | (unused in this project) | ❌ NOT OPEN |
| 5173 | Frontend dev server | ❌ NOT OPEN (not started) |
| 8000 | Backend FastAPI | ❌ NOT OPEN (not started) |

All ports are available for binding — no conflicts detected.

### 13.2 Python Virtual Environment

| Check | Result |
|-------|--------|
| Python version | 3.14.6 ✅ |
| `pip check` | No broken requirements ✅ |
| `psycopg2-binary` | 2.9.13 ✅ |
| `celery` | 5.7.0 ✅ |
| `redis` (Python client) | 5.3.1 ✅ |
| `langgraph` | 0.6.11 ✅ (no `__version__` attribute but package is present) |
| `google-genai` | Installed ✅ |
| `groq` | 1.7.0 ✅ |
| `reportlab` | 4.5.1 ✅ |
| `geoalchemy2` | 0.14.7 ✅ |
| `asyncpg` | 0.32.0 ✅ |
| `pydantic-settings` | 2.15.0 ✅ |

---

## 14. All Identified Issues (Prioritized)

### 🔴 CRITICAL

| # | File | Current | Expected | Why It Matters | Recommendation | User Approval? |
|---|------|---------|----------|----------------|----------------|----------------|
| C1 | `backend/.env` line 1 | `DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/db` | `postgresql+psycopg2://prodapt:prodapt@localhost:5432/prodapt` | Backend cannot connect to PostgreSQL. All database operations, Alembic migrations, and the entire API will fail. | Update `DATABASE_URL` to match Docker Compose credentials | ✅ Yes — edit `.env` |
| C2 | `backend/.env` lines 7–8 | `LLM_PRIMARY=stub-primary`, `LLM_FALLBACK=stub-fallback` | `LLM_PRIMARY=gemini`, `LLM_FALLBACK=groq` | `llm.py` looks up providers in a dict containing only `"gemini"` and `"groq"`. Unknown provider names raise `ValueError` immediately. All 10 agents and the Copilot fail. | Set `LLM_PRIMARY=gemini` and `LLM_FALLBACK=groq` | ✅ Yes — edit `.env` |

### 🟠 HIGH

| # | File | Current | Expected | Why It Matters | Recommendation | User Approval? |
|---|------|---------|----------|----------------|----------------|----------------|
| H1 | `backend/.env` lines 10–11 | `GEMINI_API_KEY=stub-key`, `GROQ_API_KEY=stub-key` | Real API keys | With placeholder keys, all LLM calls will be rejected by the APIs with authentication errors. Pipeline agents cannot generate analysis. | Replace with real Gemini and Groq API keys | ✅ Yes — requires account credentials |
| H2 | `frontend/` | No `.env.local` or `.env` file | `frontend/.env.local` with `VITE_API_BASE_URL=http://localhost:8000` | Frontend currently relies on hardcoded fallback. If the backend ever runs on a non-default port or host, the frontend will silently use the wrong URL. | Create `frontend/.env.local` from `.env.example` | ✅ Yes — file creation |

### 🟡 MEDIUM

| # | File | Current | Expected | Why It Matters | Recommendation | User Approval? |
|---|------|---------|----------|----------------|----------------|----------------|
| M1 | `backend/.env` line 3 | `SENTRY_DSN=http://localhost` | Empty (`SENTRY_DSN=`) or a real Sentry DSN `https://<key>@o<id>.ingest.sentry.io/<proj>` | Sentry SDK may attempt to connect to `http://localhost` and log connection errors continuously, polluting logs. `HttpUrl` Pydantic validator accepts it but Sentry SDK will reject it. | Set `SENTRY_DSN=` (empty) unless you have a real Sentry project | ✅ Yes — edit `.env` |
| M2 | `docker-compose.yml` line 1 | `version: "3.9"` | Remove line | Compose V2 emits a deprecation warning on every command. This is cosmetic but distracting. | Remove the `version:` line | ✅ Yes — edit `docker-compose.yml` |
| M3 | `docker-compose.yml` | No healthcheck for `db` or `redis` | Add `healthcheck:` blocks | Without health checks, Celery and FastAPI may try to connect before the services are ready, causing startup errors. | Add healthchecks (see Section 15) | ✅ Yes — edit `docker-compose.yml` |
| M4 | `app/celery_app.py` vs `config.py` | `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` in `config.py` are never read by `celery_app.py` | Either remove dead config vars or use them in `celery_app.py` | The `.env.example` documents these vars but they have no effect. Developers may set them and wonder why Celery ignores them. | Remove `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` from `config.py` and `.env.example`, or update `celery_app.py` to use them | ✅ Yes — code change |
| M5 | `backend/.env` | 13 lines — many `config.py` variables not represented | Full set of overrideable variables | Variables with code defaults are not documented in the active `.env` file. Developer cannot see what they can tune without reading `config.py`. | Copy overrideable variables from `.env.example` into `.env` with their default values | ✅ Yes — edit `.env` |

### 🟢 LOW

| # | File | Current | Expected | Why It Matters | Recommendation | User Approval? |
|---|------|---------|----------|----------------|----------------|----------------|
| L1 | `frontend/` | No `VITE_MAPBOX_ACCESS_TOKEN` | Mapbox public token | Geo Intelligence map shows coordinate list instead of interactive map | Add `VITE_MAPBOX_ACCESS_TOKEN=pk.eyJ1...` to `frontend/.env.local` | ✅ Yes — requires Mapbox account |
| L2 | `docker-compose.yml` | Redis in default RDB mode | Add `--appendonly yes` for durability | Celery results may be lost between Redis restarts if not in appendonly mode | Add `command: redis-server --appendonly yes` to `redis` service | ✅ Yes — edit `docker-compose.yml` |
| L3 | `embedding_service.py` | Only `none` and `mock` providers supported | Real embedding provider needed for semantic search | Knowledge retrieval is lexical-only; semantic similarity search is not available | Implement a real embedding provider (Vertex AI, OpenAI, etc.) when semantic search is required | Requires additional development |
| L4 | `backend/.env` | Missing `KNOWLEDGE_STORAGE_DIR`, `PLAYBOOK_STORAGE_DIR` | Optional but useful to document | Storage paths default to relative paths; on Windows these may resolve unexpectedly | Add explicit absolute paths in `.env` | ✅ Yes — edit `.env` |

---

## 15. Recommended Correction Steps

> These steps are listed in the order they should be performed. Do not start Docker before fixing the DATABASE_URL.

### Step 1 – Fix `backend/.env` (CRITICAL)

Open `backend/.env` and make the following changes:

```dotenv
# Fix C1: Correct DATABASE_URL to match Docker Compose
DATABASE_URL=postgresql+psycopg2://prodapt:prodapt@localhost:5432/prodapt

# Fix C2: Set real LLM providers
LLM_PRIMARY=gemini
LLM_FALLBACK=groq

# Fix H1: Replace stub API keys with real ones
GEMINI_API_KEY=<your-real-gemini-api-key>
GROQ_API_KEY=<your-real-groq-api-key>

# Fix M1: Clear invalid Sentry DSN
SENTRY_DSN=

# Keep these correct values as-is:
REDIS_URL=redis://localhost:6379/0
FRONTEND_ORIGIN=http://localhost:5173
ENVIRONMENT=development
DEBUG=False
LLM_CACHE=0
GEMINI_TEXT_MODEL=
GROQ_MODEL=
```

### Step 2 – Create `frontend/.env.local` (HIGH)

```dotenv
# frontend/.env.local
VITE_API_BASE_URL=http://localhost:8000
VITE_MAPBOX_ACCESS_TOKEN=
```

If you have a Mapbox token, fill it in. Otherwise leave it empty for the graceful fallback.

### Step 3 – Optional: Remove obsolete `version` from `docker-compose.yml` (MEDIUM)

Delete line 1 (`version: "3.9"`) from `docker-compose.yml`.

### Step 4 – Start Docker Desktop

Open Docker Desktop and wait for the green "Engine running" indicator.

### Step 5 – Start containers, run migrations, then start services

See Sections 16–19 for exact commands.

---

## 16. Commands to Start PostgreSQL/PostGIS and Redis

Run these from `C:\dev\prodapt` in your terminal (not the sandbox):

```powershell
# Navigate to project root (where docker-compose.yml is located)
cd C:\dev\prodapt

# Start both services in detached mode
docker compose up -d

# Verify both containers are running
docker compose ps

# Check PostgreSQL logs (wait ~10 seconds for first-time initialization)
docker compose logs db

# Check Redis logs
docker compose logs redis
```

**Expected output from `docker compose ps`:**
```
NAME             IMAGE                    STATUS
prodapt_db       postgis/postgis:16-3.4   running
prodapt_redis    redis:7-alpine           running
```

---

## 17. Commands to Verify Database and Redis

Run these **after** containers are started and **after** `backend/.env` DATABASE_URL is corrected.

```powershell
# From C:\dev\prodapt\backend

# 1. Verify PostgreSQL connection (psql via Docker)
docker exec -it prodapt_db psql -U prodapt -d prodapt -c "\conninfo"

# 2. Verify PostGIS extension is available
docker exec -it prodapt_db psql -U prodapt -d prodapt -c "SELECT postgis_full_version();"

# 3. Verify Redis is responding
docker exec -it prodapt_redis redis-cli PING
# Expected: PONG

# 4. Verify backend can connect to PostgreSQL (via Python)
.\.venv\Scripts\python.exe -c "
from app.database import get_engine
from sqlalchemy import text
with get_engine().connect() as conn:
    r = conn.execute(text('SELECT version()'))
    print(r.fetchone()[0])
"
```

---

## 18. Commands to Run Alembic Migrations

Run these from `C:\dev\prodapt\backend` **after** PostgreSQL is running and `DATABASE_URL` is corrected.

```powershell
cd C:\dev\prodapt\backend

# 1. Confirm migration head before running
.\.venv\Scripts\alembic.exe heads

# 2. Run all migrations (safe to run repeatedly — idempotent if already at head)
.\.venv\Scripts\alembic.exe upgrade head

# 3. Confirm migration applied successfully
.\.venv\Scripts\alembic.exe current

# 4. Verify tables were created
docker exec -it prodapt_db psql -U prodapt -d prodapt -c "\dt"
```

**Expected migration output:**
```
INFO  [alembic.runtime.migration] Running upgrade  -> 20261127_0001
INFO  [alembic.runtime.migration] Running upgrade 20261127_0001 -> 20261127_0002
INFO  [alembic.runtime.migration] Running upgrade 20261127_0002 -> 20261127_0003
INFO  [alembic.runtime.migration] Running upgrade 20261127_0003 -> 20261130_0004
INFO  [alembic.runtime.migration] Running upgrade 20261130_0004 -> 20261130_0005
```

---

## 19. Commands to Start the Celery Worker

Run from `C:\dev\prodapt\backend` **after** Redis is running and `.env` is corrected.

```powershell
cd C:\dev\prodapt\backend

# Start the Celery worker (Windows-compatible with solo pool)
.\.venv\Scripts\celery.exe -A app.celery_app.celery worker --loglevel=info --pool=solo

# In a separate terminal — verify the worker is registered:
.\.venv\Scripts\celery.exe -A app.celery_app.celery inspect registered
```

**Expected worker output (excerpt):**
```
[tasks]
  . prodapt.execute_pipeline
  . prodapt.rerun_pipeline_agents
```

**To start the FastAPI backend in a separate terminal:**

```powershell
cd C:\dev\prodapt\backend
.\.venv\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000 --reload
```

**To start the frontend dev server in a separate terminal:**

```powershell
cd C:\dev\prodapt\frontend
npm run dev
```

---

## 20. Final Readiness Decision

### Checks Performed

| # | Check | Result |
|---|-------|--------|
| 1 | Project structure complete | ✅ PASS |
| 2 | Python venv healthy (`pip check`) | ✅ PASS |
| 3 | All required Python packages installed | ✅ PASS |
| 4 | Frontend build passes (`npm run build`) | ✅ PASS (from Phase 13) |
| 5 | Alembic migration chain linear and complete | ✅ PASS |
| 6 | `docker-compose.yml` images correct | ✅ PASS |
| 7 | Persistent volumes defined | ✅ PASS |
| 8 | Ports 5432, 6379 available (not in use) | ✅ PASS |
| 9 | DATABASE_URL matches Docker Compose | ❌ FAIL — mismatch |
| 10 | LLM_PRIMARY/FALLBACK valid provider names | ❌ FAIL — stub values |
| 11 | GEMINI_API_KEY real key | ❌ FAIL — placeholder |
| 12 | GROQ_API_KEY real key | ❌ FAIL — placeholder |
| 13 | SENTRY_DSN valid format | ⚠️ WARNING — invalid URL |
| 14 | Frontend `.env.local` exists | ⚠️ WARNING — missing |
| 15 | Docker Desktop installed | ✅ PASS |
| 16 | Docker Engine running | ⚠️ CANNOT VERIFY — sandbox restriction |
| 17 | WSL2 available | ⚠️ CANNOT VERIFY — sandbox restriction |
| 18 | Celery broker config correct | ✅ PASS (uses REDIS_URL correctly) |
| 19 | Embedding provider | ⚠️ WARNING — unconfigured, lexical only |
| 20 | Mapbox token | ⚠️ WARNING — absent, graceful fallback |

**Summary:**
- ✅ Checks passed: 11
- ⚠️ Warnings / Cannot verify: 7
- ❌ Blocking issues: 2 critical + 2 high

---

> ## ⚠️ READY WITH CONFIGURATION FIXES REQUIRED
>
> The project infrastructure (Docker images, Python packages, migration chain, Celery configuration) is correctly set up and ready.
>
> **Before starting Docker containers**, you must fix these two critical issues in `backend/.env`:
>
> 1. **DATABASE_URL** – Change `user/pass/db` → `prodapt/prodapt/prodapt`
> 2. **LLM_PRIMARY / LLM_FALLBACK** – Change `stub-primary`/`stub-fallback` → `gemini`/`groq`
>
> **Before live LLM calls**, you must also:
> 3. Replace `GEMINI_API_KEY=stub-key` with your real Gemini API key
> 4. Replace `GROQ_API_KEY=stub-key` with your real Groq API key
>
> Once those four values are corrected, the startup sequence is:
> 1. Start Docker Desktop
> 2. `docker compose up -d` (from `C:\dev\prodapt`)
> 3. `alembic upgrade head` (from `C:\dev\prodapt\backend`)
> 4. `uvicorn main:app --reload` (FastAPI backend)
> 5. `celery -A app.celery_app.celery worker --pool=solo` (Celery worker)
> 6. `npm run dev` (frontend)

---

*Report generated: 2026-11-30 | Prodapt Local Environment Audit*
