# Prodapt — AI-Powered Product Localization & Market Expansion Platform

Prodapt is a full-stack market expansion platform combining a **10-agent LangGraph analysis pipeline**, **KB-A / KB-B grounded RAG**, **Expansion Playbook + ReportLab PDF export**, **Mapbox geographic visualization**, and a **context-isolated AI Copilot** over a **FastAPI** backend and **React + Vite + Tailwind** frontend.

---

## Architecture Overview

- **Multimodal Product Profiler (`backend/app/services/product_profile_service.py`, `/products`):** Combines category-adaptive manual entry with multi-image uploads (`front`, `back`, `packaging`, `ingredient_label`, `nutrition_label`, `appearance`) and product documents (`PDF`, `DOCX`, `TXT`, `CSV`, `XLSX`), extracts provenance-tagged fields (`Provided manually`, `Extracted from document`, `Extracted from product image`, `Conflicting information`), detects cross-source contradictions, and persists user-confirmed profiles (`CONFIRMED`) before analysis.
- **Two Guided Expansion Strategies & Interactive Map Picker (`/expand`):**
  - **Strategy A — Discover the Best Markets (`DISCOVER_BEST_MARKETS`):** Evaluates preferred regions + optional AI discovery, comparing market suitability, cultural/regulatory fit, and evidence confidence without inventing demand figures.
  - **Strategy B — Expand Into My Selected Location (`MANDATORY_TARGET_LOCATION`):** Locks the user's mandatory target market (never silently replacing it) and produces grouped taste, packaging, language, pricing, marketing, and compliance modification recommendations.
  - Supports location search, manual entry, and click-to-pin coordinate selection via Mapbox GL (`VITE_MAPBOX_ACCESS_TOKEN`) or interactive coordinate grid fallback.
- **10-Agent Pipeline (`backend/app/orchestration/`):**
  `Product Profiler` → `Location Recommender` → `[Cultural Analyst ∥ Geo-Intelligence]` → `Success-Analog Advisor` → `Creative Modifier` → `Visual Adaptation` → `[Compliance Validator ∥ Risk Simulator]` → `Business Growth Optimizer`
- **Open-Source Agent & RAG Stack:** Uses `langgraph` (MIT) DAG orchestration, `langchain-core` (MIT) `ChatPromptTemplate` & `@tool` retrieval interfaces, `langchain-text-splitters` (MIT) `RecursiveCharacterTextSplitter`, `rank-bm25` (Apache-2.0) `BM25Okapi` lexical ranking, and `rapidfuzz` (MIT) fuzzy category & analog matching.
- **AI Copilot (`backend/app/services/copilot_service.py`):** Separate conversational interface over existing product, pipeline, playbook, and KB-A/KB-B RAG outputs with SSE token streaming and provider cooldown protection. Never silently mutates pipeline state.
- **Knowledge Base (`KB-A` & `KB-B`):** Document ingestion (PDF/DOCX/TXT), SHA-256 deduplication, versioned recursive chunking, BM25 + lexical + pluggable semantic retrieval, traceable citations, and per-user `owner_id` private Knowledge Base isolation (`/knowledge`).
- **Expansion Playbooks:** 17-section structured report + A4 ReportLab PDF export.
- **Authentication & Multi-Tenant Workspaces (`backend/app/api/auth.py`):** Salted scrypt password hashing, HttpOnly JWT access/refresh cookies with DB-backed session revocation, Origin/`Sec-Fetch-Site` CSRF guard, password reset flow, persisted user settings (`/profile`, `/settings`), and strict per-user resource ownership isolation.

---

## Local Development Setup

### 1. Start Infrastructure (PostgreSQL + PostGIS & Redis)

```powershell
docker compose up -d
```

### 2. Backend Setup & Migrations

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # Fill in DATABASE_URL, REDIS_URL, and LLM API keys
alembic upgrade head
```

**Start Backend API (Development):**
```powershell
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Start Celery Worker (Required for background async pipelines in staging/production; `--pool=solo` required on Windows):**
```powershell
celery -A app.celery_app.celery worker --loglevel=info --pool=solo
```

### 3. Frontend Setup

```powershell
cd frontend
npm install
copy .env.example .env.local   # Set VITE_API_BASE_URL and optional VITE_MAPBOX_ACCESS_TOKEN
npm run dev
```

---

## Production Deployment Notes

- **Backend ASGI:**
  ```bash
  uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
  ```
  Set `ENVIRONMENT=production`, `DEBUG=false`, and `CORS_ORIGINS=https://your-frontend.example.com`. In production mode, `/docs` and `/redoc` are disabled automatically and unhandled errors return sanitized `500` responses.
- **Health Probes:**
  - Liveness: `GET /api/health`
  - Readiness (DB check): `GET /api/ready`
  - Infrastructure Services (DB, Redis broker, Celery registered tasks): `GET /api/health/services`
- **Frontend Production Build:**
  ```bash
  cd frontend
  VITE_API_BASE_URL=https://api.your-domain.example.com npm run build
  ```
  Serve `frontend/dist/` behind Nginx/CDN with **SPA fallback** (`try_files $uri /index.html;`) so client routes (`/`, `/features`, `/how-it-works`, `/contact`, `/login`, `/signup`, `/dashboard`, `/products`, `/expand`, `/locations`, `/pipeline`, `/agents`, `/playbook`, `/copilot`, `/knowledge`, `/profile`, `/settings`) resolve properly.

---

## Testing Commands

**Backend:**
```powershell
cd backend
.\.venv\Scripts\python.exe -m compileall -q app
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\alembic.exe heads
.\.venv\Scripts\pytest.exe -q -ra
```

**Frontend:**
```powershell
cd frontend
npm test -- --run
npm run lint
npm run build
```

---

## Security Boundary & Known Limitations

- **Authentication & Ownership:** Built-in HttpOnly cookie JWT + DB-backed refresh session rotation protects all workspace API endpoints (`/api/products`, `/api/pipelines`, `/api/playbooks`, `/api/copilot`, `/api/agents`, `/api/knowledge`). Configure a strong unique `AUTH_SECRET_KEY` and `AUTH_COOKIE_SECURE=true` behind HTTPS in production.
- **SMTP Password Reset Delivery:** When `SMTP_HOST` is blank in local development, password reset tokens are hashed and stored in PostgreSQL (`password_reset_tokens`) without exposing tokens in API logs or JSON responses. Configure `SMTP_HOST`/`SMTP_PORT`/`SMTP_FROM_EMAIL` for outbound reset emails.
- **Embeddings:** By default `EMBEDDING_PROVIDER=none`, so retrieval runs in lexical mode. Configure a production embedding provider before relying on semantic vector search.
- **PDF Fonts:** ReportLab's built-in Helvetica font supports Latin-1/WinAnsi characters; non-Latin scripts (e.g., Kannada) are replaced with `?` and recorded in `font_limitations`.
- **Mapbox:** If `VITE_MAPBOX_ACCESS_TOKEN` is omitted, `GeoIntelligenceMap` degrades gracefully to a structured coordinate/location list.
