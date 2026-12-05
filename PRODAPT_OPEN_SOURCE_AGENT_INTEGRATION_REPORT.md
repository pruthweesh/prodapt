# Prodapt — Live Platform Verification, Open-Source AI Agent Reuse & Deep RAG Integration Report

**Repository:** `C:\dev\prodapt`  
**Date:** 2026-12-03  
**Alembic Migration Head:** `20261203_0007 (head)`

---

## 1. Current Project Health

All static checks, automated backend/frontend suites, production Vite build, live PostgreSQL/PostGIS database migrations, live Redis broker connectivity, live Windows Celery (`--pool=solo`) ping, and live LLM fallback routing passed cleanly after the final code changes:

- **Backend Python Syntax (`compileall -q app`):** Exit `0`
- **Python Dependencies (`pip check`):** `No broken requirements found.`
- **Backend Automated Tests (`pytest -q -ra`):** `291 passed` in `39.68s` (0 failed, 0 skipped; mocked LLM + SQLite isolation)
- **Frontend Tests (`vitest run --run`):** `11 test files passed`, `122 tests passed`
- **Frontend Lint (`oxlint`):** `0 errors` (`22 warnings`)
- **Frontend Production Build (`vite build`):** Exit `0` (`dist/` built in `1.61s`)
- **Live PostgreSQL (`postgis/postgis:16-3.4`) & Redis (`redis:7-alpine`):** Running and healthy

---

## 2. Platform Verification Results

Live HTTP verification against local `uvicorn main:app` on port `8019` connected to live Docker PostgreSQL + Redis verified:
- `GET /api/health` → `{"status": "ok"}`
- `GET /api/ready` → `{"status": "ready", "database": "ok"}`
- `GET /api/health/services` → `{"database": "ok", "redis": "ok", "celery_registered_tasks": ["prodapt.execute_pipeline", "prodapt.rerun_pipeline_agents"]}`
- Live PostgreSQL registration (`POST /api/auth/register` → `201`), cookie session retrieval (`GET /api/auth/me` → `200`), CSRF block (`Sec-Fetch-Site: cross-site` → `403`), followed by temporary test-user cleanup (`deleted_temp_user`).
- Frontend UI pages (Public Landing `/`, `/features`, `/how-it-works`, `/contact`, `/terms`, `/privacy`, `/login`, `/signup`, `/forgot-password`, `/reset-password`, protected `/dashboard`, `/products`, `/locations`, `/pipeline`, `/agents`, `/playbook`, `/copilot`, `/knowledge`, `/profile`, `/settings`) compile cleanly into the Vite production bundle and pass 122 Vitest assertions.

---

## 3. Database & Migration Results

- **Docker Containers:** `prodapt_db` (`postgis/postgis:16-3.4`) and `prodapt_redis` (`redis:7-alpine`) healthy on `127.0.0.1:5432` and `127.0.0.1:6379`.
- **PostGIS Extension:** Verified `SELECT PostGIS_Version();` → `3.4 USE_GEOS=1 USE_PROJ=1 USE_STATS=1`.
- **Alembic Upgrade:** Upgraded cleanly in place from `20261202_0006` to `20261203_0007 (head)` without dropping, resetting, or deleting any existing data.
- **Schema Verification:** Confirmed all 21 `public` tables (`users`, `user_sessions`, `password_reset_tokens`, `user_settings`, `products`, `pipeline_jobs`, `agent_outputs`, `product_variants`, `locations`, `expansion_playbooks`, `copilot_conversations`, `copilot_messages`, `knowledge_bases`, `knowledge_documents`, `knowledge_document_versions`, `knowledge_chunks`, `knowledge_citations`, `knowledge_ingestion_jobs`, `embedding_records`, `alembic_version`, `spatial_ref_sys`) and `owner_id` columns on all 6 owned resource tables (`products`, `pipeline_jobs`, `expansion_playbooks`, `copilot_conversations`, `copilot_messages`, `knowledge_bases`).

---

## 4. Authentication Security Results

- **Password Hashing & Token Security:** OpenSSL `scrypt` salted hashes (`n=16384, r=8, p=1`), `PyJWT` HS256 access tokens, `HttpOnly` + `SameSite=Lax` cookies (`prodapt_access` path `/`, `prodapt_refresh` path `/api/auth`), DB-backed refresh rotation (`user_sessions`), session revocation on logout & password change/reset, and hashed single-use expiring `password_reset_tokens`.
- **Added CSRF Defense-in-Depth (`backend/main.py`):** Added `csrf_and_security_headers` HTTP middleware blocking cookie-authenticated unsafe mutations (`POST`/`PUT`/`PATCH`/`DELETE` without `Authorization: Bearer`) when `Sec-Fetch-Site == "cross-site"` or `Origin` is outside configured allowed origins/host (`HTTP 403`).
- **Multi-Tenant Isolation Closed Across RAG:** Prior to this stage, `retrieve_knowledge()` queried active `KnowledgeBase` records without checking `KnowledgeBase.owner_id`. Now `RetrievalQuery` supports `owner_id` / `restrict_to_shared_only`, enforced across `api/knowledge_retrieval.py` (`/search`, `/answer`), `copilot_service.py`, `app/agents/base.py`, and all 10 agents. Shared (`owner_id IS NULL`) + the user's own KBs are searchable; other users' private KBs return 0 hits.

---

## 5. Existing Agent Audit (Pre-Fix Findings Across All 10 Agents)

Auditing every `agent.py`, `schemas.py`, `pipelines.py`, and `AgentResultCard.jsx` revealed:
1. **Cross-Tenant Private KB Gap:** All 10 agents invoked `retrieve_dual_kb_evidence()` without passing `product_id`/`job_id`/`owner_id`, meaning user-uploaded private KBs were not scoped cleanly in retrieval.
2. **Naive Fixed-Window Chunking & Non-IDF Lexical Scoring:** `chunking_service.py` used manual offset slicing and `knowledge_retrieval_service.py` used raw substring hit frequency without IDF weighting.
3. **Evidence URL Check Missing:** `evidence_assessment_service.py` awarded `HIGH` / `MEDIUM` without verifying whether supporting sources carried `source_url`.
4. **7 Frontend Schema Mismatches (`frontend/src/components/agents/AgentResultCard.jsx`):** `AgentResultCard.jsx` read nonexistent property names (`compatibility_rating` instead of `overall_cultural_compatibility`, `data.analogs` instead of `data.recommended_analogs`, `data.suggestions` instead of `localized_product_names`/`recommended_creative_changes`, `data.adaptation_mode` instead of `data.visual_mode`, `data.overall_status` instead of `data.overall_compliance_status`, `data.risk_items` instead of `data.risks`, `data.strategic_recommendations` instead of `data.market_entry_strategy`), causing 7 agent cards to render empty/incorrect statuses on live pipeline results.
5. **Skipped Agent API Reporting:** `api/pipelines.py` returned `status="FAILED"` for downstream skipped rows instead of surfacing `"SKIPPED"` / `is_skipped=True`.

---

## 6. Open-Source Repositories Researched & 7. Licence Verification

| Repository / Package | Version Installed / Researched | Licence | Python 3.14 Compatibility | Evaluation |
| :--- | :--- | :--- | :--- | :--- |
| `langchain-ai/langgraph` (`langgraph`) | `0.6.11` | **MIT** | Compatible | Retained as core 10-agent DAG orchestrator. |
| `langchain-ai/langchain` (`langchain-core`, `langchain-text-splitters`) | `1.8.5` / `1.2.0` | **MIT** | Compatible (`cp314` / `py3`) | Selected for `RecursiveCharacterTextSplitter`, `ChatPromptTemplate`, and `@tool` KB retrieval wrappers. |
| `dorianbrown/rank_bm25` (`rank-bm25`) | `0.2.2` (+ `numpy 2.5.5`) | **Apache 2.0** | Compatible | Selected for genuine Okapi BM25 lexical corpus ranking inside `knowledge_retrieval_service.py`. |
| `rapidfuzz/RapidFuzz` (`rapidfuzz`) | `3.14.7` | **MIT** | Native `cp314-win_amd64` wheel | Selected for fast category resolution and analog criterion fuzzy matching. |
| `run-llama/llama_index` | Researched | **MIT** | Not installed | Reviewed `SentenceSplitter` / `BM25Retriever` patterns; avoided installing overlapping heavyweight framework since `langchain-core` + `langchain-text-splitters` + `rank-bm25` already provide equivalent capabilities cleanly with zero framework overlap. |
| `crewAIInc/crewAI` | Researched | **MIT** | Not installed | Reviewed role/@tool abstractions; preserved Prodapt's existing LangGraph DAG rather than adding a competing multi-agent runtime. |

---

## 8. Reused Components & 9. Agent-by-Agent Improvements

| # | Prodapt Agent | Open-Source / Engineering Improvement Applied | Module(s) Modified |
| :---: | :--- | :--- | :--- |
| 1 | **Product Profiler** | `rapidfuzz.fuzz.token_set_ratio` fuzzy category fallback (`categories.py`), `owner_id` private KB scoping (`product_id`/`job_id`), LangChain KB `@tool` + `ChatPromptTemplate` support | `app/agents/product_profiler/{agent.py,categories.py}`, `app/agents/base.py` |
| 2 | **Location Recommender** | `owner_id`-scoped dual KB-A/KB-B retrieval + BM25Okapi chunk ranking across candidate Indian states | `app/agents/location_recommender/agent.py` |
| 3 | **Cultural Analyst** | `owner_id`-scoped KB-A/KB-B retrieval + fixed frontend rendering (`overall_cultural_compatibility`, `target_location`, barriers/factors) | `app/agents/cultural_analyst/agent.py`, `frontend/.../AgentResultCard.jsx` |
| 4 | **Geo-Intelligence** | `owner_id`-scoped KB-A/KB-B retrieval + BM25 ranking + verified coordinate preservation | `app/agents/geo_intelligence/agent.py` |
| 5 | **Success-Analog Advisor** | `rapidfuzz` criterion similarity matching (`product_category`, `ingredients_or_materials`), `owner_id`-scoped KB-B retrieval, fixed frontend rendering (`recommended_analogs`, `transferable_strategies`) | `app/agents/success_analog_advisor/{agent.py,scoring.py}`, `AgentResultCard.jsx` |
| 6 | **Creative Modifier** | `owner_id`-scoped KB retrieval + claim pattern checks + fixed frontend rendering (`localized_product_names`, `marketing_taglines`, `recommended_creative_changes`) | `app/agents/creative_modifier/agent.py`, `AgentResultCard.jsx` |
| 7 | **Visual Adaptation** | `owner_id`-scoped KB retrieval + fixed frontend rendering (`visual_mode`, `visual_recommendations`) | `app/agents/visual_adaptation/agent.py`, `AgentResultCard.jsx` |
| 8 | **Compliance Validator** | `owner_id`-scoped strict KB-A-only retrieval + URL-enforced confidence + fixed frontend rendering (`overall_compliance_status`, itemized checks) | `app/agents/compliance_validator/agent.py`, `AgentResultCard.jsx` |
| 9 | **Risk Simulator** | `owner_id`-scoped dual KB retrieval + ordinal risk aggregation + fixed frontend rendering (`risks`, `mitigation_recommendations`) | `app/agents/risk_simulator/agent.py`, `AgentResultCard.jsx` |
| 10 | **Business Growth Optimizer** | `owner_id`-scoped dual KB retrieval + strict null pricing when comparables absent + fixed frontend rendering (`market_entry_strategy`, `pricing_recommendations`, `overall_business_assessment`) | `app/agents/business_growth_optimizer/agent.py`, `AgentResultCard.jsx` |

---

## 10. RAG Integration Changes

- `backend/app/services/chunking_service.py`: Replaced custom splitter loop with `langchain_text_splitters.RecursiveCharacterTextSplitter`.
- `backend/app/services/knowledge_retrieval_service.py`: Integrated `rank_bm25.BM25Okapi` scoring (`lexical_bm25` / `hybrid` modes) and added `owner_id` / `restrict_to_shared_only` tenant filtering across lexical and semantic queries.
- `backend/app/services/evidence_assessment_service.py`: Enforced supporting `source_url` requirements: `HIGH` requires `>= 2` recent, non-contradictory independent sources with `source_url`; sources lacking `source_url` log a limitation and cap at `LOW`.
- `backend/app/agents/base.py`: Added `resolve_owner_scope()`, `owner_id` forwarding in `retrieve_dual_kb_evidence()`, LangChain `ChatPromptTemplate` helper (`build_agent_chat_prompt`), citation filter (`validate_llm_cited_chunks`), and `@tool` wrappers (`build_agent_kb_tools`).

---

## 11. LangGraph Changes

- Preserved the exact 10-agent DAG workflow (`Product Profiler → Location Recommender → [Cultural Analyst ∥ Geo-Intelligence] → Success-Analog Advisor → Creative Modifier → Visual Adaptation → [Compliance Validator ∥ Risk Simulator] → Business Growth Optimizer → Expansion Playbook`).
- Enhanced skipped downstream agent visibility in `backend/app/api/pipelines.py`: `_build_agent_summary()` and `get_pipeline_results()` now emit `status="SKIPPED"` and `is_skipped=True` when `execution_metadata["skipped"]` is set, and `AgentResultCard.jsx` renders a distinct `"Agent Skipped"` state banner instead of `"COMPLETED"` or `"FAILED"`.

---

## 12. LLM & Copilot Improvements

- Verified `app/llm.py` live under real quota pressure: when configured `GEMINI_TEXT_MODEL=gemini-4-hydrogen` returned `429 RESOURCE_EXHAUSTED` (Free Tier limit `20` requests/day exceeded, retry delay `3823s`), `app/llm.py` automatically placed Gemini into cooldown, fell back to Groq (`openai/gpt-oss-120b`), returned `"READY"` (`live_llm_status="ok"`), and routed the next call directly to Groq (`live_structured_status="OK"`) without re-hitting Gemini.
- Wired `owner_id=conv.owner_id` into `_tool_retrieve_kb_evidence` in `backend/app/services/copilot_service.py`.

---

## 13. Celery & Redis Verification

- Verified `redis==6.4.0` installed and `is_redis_broker_reachable()` → `True` against `prodapt_redis` (`redis:7-alpine`).
- Started a live Celery worker with `--pool=solo --concurrency=1`; `celery.control.inspect()` confirmed worker heartbeat (`celery@weezh: {"ok": "pong"}`) and registered tasks (`["prodapt.execute_pipeline", "prodapt.rerun_pipeline_agents"]`).

---

## 14. New Dependencies

Added to `backend/requirements.txt`:
- `langchain-core>=1.0,<2.0` (MIT)
- `langchain-text-splitters>=1.0,<2.0` (MIT; installed `1.2.0`)
- `rank-bm25>=0.2.2,<1.0` (Apache 2.0; installed `0.2.2`, pulls `numpy 2.5.5`)
- `rapidfuzz>=3.10,<4.0` (MIT; installed `3.14.7`)

---

## 15. API Key Requirements

- **Backend (`backend/.env`):** `GEMINI_API_KEY` (optional fallback-only if exhausted), `GROQ_API_KEY` (active live fallback provider verified above), `TAVILY_API_KEY` (optional web research), `AUTH_SECRET_KEY` (required non-empty secret in production), optional `SMTP_HOST`/`SMTP_PORT`/`SMTP_FROM_EMAIL` for outbound reset emails. No API keys were modified or printed.
- **Frontend (`frontend/.env.local`):** `VITE_API_BASE_URL` (default `http://localhost:8000`), optional `VITE_MAPBOX_ACCESS_TOKEN`.

---

## 16. Backend Tests

- **Full Suite (`pytest -q -ra`):** `291 passed` in `39.68s` (offline mocked LLM + SQLite test DBs; includes [test_auth_and_reliability.py](file:///C:/dev/prodapt/backend/tests/test_auth_and_reliability.py) and [test_open_source_rag_and_security.py](file:///C:/dev/prodapt/backend/tests/test_open_source_rag_and_security.py)).

---

## 17. Frontend Tests

- **Vitest (`npm test -- --run`):** `11 test files passed`, `122 passed` (includes [AuthAndPages.test.jsx](file:///C:/dev/prodapt/frontend/src/test/AuthAndPages.test.jsx) and updated [AgentResultCard.test.jsx](file:///C:/dev/prodapt/frontend/src/test/AgentResultCard.test.jsx)).
- **ESLint (`npm run lint`):** `0 errors` (`22 warnings`).
- **Build (`npm run build`):** Succeeded cleanly (`dist/` generated in `1.61s`).

---

## 18. Live Integration Tests

Verified against live running containers (`prodapt_db` + `prodapt_redis`), live Celery worker `--pool=solo`, live `uvicorn` HTTP process, and live Groq LLM fallback (`openai/gpt-oss-120b`). Full 10-agent live E2E execution inside the browser with all Gemini primary quota intact remains subject to external Gemini free-tier daily quota (`20/day` currently exhausted on `gemini-4-hydrogen`, seamlessly backed by Groq when `GROQ_API_KEY` is valid).

---

## 19. Remaining Problems / Operational Notes

- **External Gemini Free-Tier Quota:** Configured `GEMINI_TEXT_MODEL=gemini-4-hydrogen` in `backend/.env` hit Google's Free Tier daily request quota (`20/day`), triggering fallback to `groq` (`openai/gpt-oss-120b`). Update `GEMINI_TEXT_MODEL` / billing tier if dedicated Gemini throughput is required.
- **Semantic Vector Embeddings (`EMBEDDING_PROVIDER=none`):** Configured default uses `lexical_only` / `lexical_bm25` (`BM25Okapi`); semantic dense-vector search activates once an embedding provider and matching `EmbeddingRecord` vectors are configured.
- **Outbound Email Reset (`SMTP_HOST` unset):** In local development without `SMTP_HOST`, reset tokens are hashed in `password_reset_tokens` without external email delivery.

---

## 20. Exact Local Startup Instructions (Windows PowerShell)

1. **Start Infrastructure (PostgreSQL + PostGIS & Redis):**
   ```powershell
   docker compose up -d
   ```
2. **Apply Database Migrations & Start Backend API:**
   ```powershell
   cd C:\dev\prodapt\backend
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\uvicorn.exe main:app --reload --host 0.0.0.0 --port 8000
   ```
3. **Start Celery Worker (`--pool=solo` required on Windows):**
   ```powershell
   cd C:\dev\prodapt\backend
   .\.venv\Scripts\celery.exe -A app.celery_app.celery worker --loglevel=info --pool=solo
   ```
4. **Start Frontend Dev Server:**
   ```powershell
   cd C:\dev\prodapt\frontend
   npm run dev
   ```
