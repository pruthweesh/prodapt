# Prodapt – Pipeline Failure Investigation and Repair Report

**Date:** 2026-12-02  
**Project root:** `C:\dev\prodapt`  
**Investigated Incident:** Job `d44fa646-ca6a-45e6-a57d-a73ef0b9f111` / Product `114b881f-98b6-4afb-91a1-e605a44da257` (`pot (HARD)`)  
**Observed Error:** `Method 'rollback()' can't be called here; method '_prepare_impl()' is already in progress and this would cause an unexpected state change to <SessionTransactionState.CLOSED: 5>`

---

## 1. Executive Summary & Root Causes

End-to-end execution of the Prodapt 10-agent pipeline uncovered **four interacting defects** across the LangGraph orchestration layer, Celery task wrapper, citation service, and FastAPI DB dependency — plus an external LLM credential configuration error (`400 API_KEY_INVALID` / `401 invalid_api_key`).

### Primary Root Causes

1. **Shared synchronous SQLAlchemy `Session` across concurrent LangGraph threads (`backend/app/orchestration/graph.py`)**:
   - `execute_pipeline` created one `Session` and passed it to `build_pipeline_graph(db=db)`.
   - `build_pipeline_graph` bound that **single shared `Session`** into every node closure (`_make_conditional_node`).
   - When LangGraph fanned out Stage 3 (`location_recommender` → `[cultural_analyst ∥ geo_intelligence]`) or Stage 7 (`visual_adaptation` → `[compliance_validator ∥ risk_simulator]`) concurrently on worker threads, both branches mutated and committed/rolled back the exact same `Session` (`_update_job_stage`, `create_citations_for_retrieved_chunks`, `persist_agent_output`).
   - Concurrent `commit()` / `rollback()` calls inside SQLAlchemy's `SessionTransaction._prepare_impl()` caused the exact fatal error:  
     `Method 'rollback()' can't be called here; method '_prepare_impl()' is already in progress and this would cause an unexpected state change to <SessionTransactionState.CLOSED: 5>`.
   - Because `_update_job_stage` ran *outside* each node's `try:` block in `nodes.py`, Stage 3's concurrent failure escaped before updating `current_stage`, leaving `job.current_stage` stuck at `location_recommender`, and subsequent error persistence on the corrupted coordinator `Session` masked/compounded failures.

2. **All 10 LangGraph node adapters passed the wrong keyword argument (`backend/app/orchestration/nodes.py`)**:
   - Every `run_<agent>(db: Session, payload: <Input>)` function defines parameter **`payload`**, while all 10 `node_*` functions called `run_<agent>(db=db, input_data=agent_input)` — raising `TypeError: run_*() got an unexpected keyword argument 'input_data'` at runtime.
   - Phase 9 tests previously missed this because `run_*` was patched with `MagicMock`.

3. **`ProductType` enum serialized as `'ProductType.HARD'` (`backend/app/workers/pipeline_tasks.py`)**:
   - `_build_product_input()` used `str(product.product_type)`, which in Python 3.14 (`class ProductType(str, Enum)`) returns `'ProductType.HARD'` instead of `'HARD'`, failing `_validate_and_normalize_product_type()`.
   - `_build_product_input()` also omitted `ingredients_or_materials`, `current_selling_price`, `currency`, and `current_markets`.

4. **Downstream schema field mismatches & missing target location forwarding (`nodes.py` & `pipeline_tasks.py`)**:
   - `execute_pipeline()` never forwarded `target_state` / `target_city` from `job.pipeline_metadata` into `build_initial_state()`.
   - Eight node adapters passed `target_state=` / `target_city=` instead of `state=` / `city=` (silently dropped by Pydantic v2), and `node_risk_simulator` passed `geo_intelligence_output` / `visual_adaptation_output` instead of `geo_output` / `visual_output`.

5. **Supporting concurrency & error-logging defects**:
   - **`backend/app/services/knowledge_citation_service.py`**: Concurrent branches retrieving the same KB chunk could collide on the `citation_key` unique constraint (`IntegrityError`).
   - **`backend/app/database.py`**: `get_db()` caught FastAPI's `HTTPException` (e.g., 404/409 from playbook endpoints) under `except Exception:` and logged misleading `"Database transaction failed, rolled back"` stack traces.
   - **`backend/app/services/llm_service.py`**: Credential failures (`400 API_KEY_INVALID`, `401 invalid_api_key`) needed an actionable configuration hint while preserving secret redaction.

---

## 2. Why the Transaction Conflict Occurred

```
execute_pipeline (1 Session: db)
   └─ build_pipeline_graph(db=db)
        ├─ node_product_profiler(db)       [sequential]
        ├─ node_location_recommender(db)   [sequential → sets current_stage = "location_recommender"]
        └─ Stage 3 parallel fan-out (LangGraph ThreadPoolExecutor):
             ├─ Thread A: node_cultural_analyst(db) ──► _update_job_stage → db.commit() (_prepare_impl active!)
             └─ Thread B: node_geo_intelligence(db) ──► _update_job_stage → db.commit() / InvalidRequestError
                                                                            → db.rollback() while Thread A is in _prepare_impl()!
                                                                            → CRASH: <SessionTransactionState.CLOSED: 5>
```

Once `db` entered `CLOSED` / invalid state in Thread B, `_update_job_stage` (which sat outside `node_cultural_analyst`'s `try:` block) raised out of the graph, leaving `current_stage = "location_recommender"`, and `_mark_job_failed(db, ...)` attempted another write on the same broken session.

---

## 3. Session Ownership & Lifecycle After the Fix

- **API requests (`app/database.py` -> `get_db`)**: Request-scoped `Session`; rolls back silently on `HTTPException` (404/409/422), logs + rolls back safely on unexpected exceptions, always closed in `finally`.
- **Celery coordinator (`app/workers/pipeline_tasks.py` -> `execute_pipeline`)**: Opens one coordinator `Session` (`db = _get_session()`), marks `RUNNING`, runs the graph (never passing a shared session into concurrent branches), persists `COMPLETED`/`FAILED` status (`_mark_job_failed` falls back to a clean `_get_session()` if the primary session is broken), and closes `db` in `finally`.
- **LangGraph nodes (`app/orchestration/graph.py` -> `_make_conditional_node`)**: Derives a thread-safe `sessionmaker` from the bound `Engine` (or uses `session_factory`). **Every node invocation creates its own independent `node_db = session_factory()` and closes it in `finally: node_db.close()`.**
  - On PostgreSQL (`QueuePool`) and multi-connection SQLite, parallel branches (`[cultural_analyst ∥ geo_intelligence]` and `[compliance_validator ∥ risk_simulator]`) acquire separate connections and run concurrently with zero session sharing.
  - Only when an in-memory SQLite `StaticPool` test engine is detected (single shared DBAPI connection), a `StaticPool`-only lock prevents `sqlite3` single-connection transaction collisions.
- **Failure persistence (`app/orchestration/nodes.py` -> `_persist_failure`)**: Safely rolls back `node_db` before persisting `AgentOutput(status=FAILED)`, and falls back to a fresh session from the bound `Engine` if `persist_agent_output` fails on `node_db`, preserving the original exception.

---

## 4. Code Changes Made

| File | Summary of Changes |
|------|-------------------|
| [`backend/app/orchestration/graph.py`](file:///C:/dev/prodapt/backend/app/orchestration/graph.py) | Derive an independent per-node `sessionmaker` in `build_pipeline_graph` / `_make_conditional_node`; create and close a dedicated `Session` for every node execution; keep `StaticPool`-only guard for single-connection in-memory SQLite tests. |
| [`backend/app/orchestration/nodes.py`](file:///C:/dev/prodapt/backend/app/orchestration/nodes.py) | Fix all 10 `run_*(db=db, payload=agent_input)` calls (replacing invalid `input_data=`); move `_update_job_stage` inside `try:` with `_safe_rollback`; add `_resolve_location_fields` and fix `state`/`city`/`location_recommendation`/`location_recommendations`/`geo_output`/`visual_output` mappings across all 10 nodes; add fresh-session fallback in `_persist_failure`. |
| [`backend/app/workers/pipeline_tasks.py`](file:///C:/dev/prodapt/backend/app/workers/pipeline_tasks.py) | Fix `ProductType` `.value` serialization and forward `ingredients_or_materials`, `base_price`, `currency`, and `current_markets` in `_build_product_input`; forward `target_state`/`target_city` from `job.pipeline_metadata`; auto-load latest preserved `COMPLETED` outputs on scoped `rerun`; order `preserved_rows` by `created_at.desc()`; assign fresh dict copy in `_merge_pipeline_metadata`; skip `CANCELLED` jobs safely; add clean fallback-session persistence in `_mark_job_failed`. |
| [`backend/app/api/pipelines.py`](file:///C:/dev/prodapt/backend/app/api/pipelines.py) | Reset `current_stage = "pending"` and clear stale run arrays (`completed_agents`, `failed_agents`, `skipped_agents`, `agent_errors`, `execution_metadata`) on `retry_pipeline` while preserving `target_state`/`target_city`. |
| [`backend/app/services/knowledge_citation_service.py`](file:///C:/dev/prodapt/backend/app/services/knowledge_citation_service.py) | Handle per-chunk `IntegrityError` inside a `SAVEPOINT` (`db.begin_nested()`) so concurrent parallel branches citing the same KB chunk reuse the row cleanly instead of failing. |
| [`backend/app/database.py`](file:///C:/dev/prodapt/backend/app/database.py) | Roll back silently on `HTTPException` in `get_db()` so normal 404/409/422 HTTP responses (including playbook endpoints) do not emit misleading `"Database transaction failed, rolled back"` tracebacks. |
| [`backend/app/services/llm_service.py`](file:///C:/dev/prodapt/backend/app/services/llm_service.py) | Preserve secret redaction while appending an actionable `.env` hint when provider responses report `API_KEY_INVALID` / `invalid_api_key` / `401`. |
| [`backend/app/services/playbook_service.py`](file:///C:/dev/prodapt/backend/app/services/playbook_service.py) | Wrap playbook `db.commit()` with safe rollback and controlled `PlaybookValidationError` on DB failure. |
| [`backend/tests/conftest.py`](file:///C:/dev/prodapt/backend/tests/conftest.py) | Added `autouse` fixture `_isolate_tests_from_live_llm_apis` so unit tests never make live external Gemini/Groq API calls even when real API keys are present in `backend/.env`. |
| [`backend/tests/test_pipeline_session_isolation_and_recovery.py`](file:///C:/dev/prodapt/backend/tests/test_pipeline_session_isolation_and_recovery.py) | Added 8 regression tests covering independent per-node sessions, concurrent multi-connection agent DB/citation access, mocked full 10-agent LLM run, LLM credential-error deterministic fallback, `_persist_failure`/`_mark_job_failed` session recovery, partial failure + retry + scoped rerun lifecycle, playbook 404/409 without rollback log spam, Copilot fallback, and Celery worker config. |

> **Untouched by rule:** `app/llm.py`, `.env`, database credentials, models, Alembic migrations, frontend code, and the 10-agent + separate Copilot architecture were all preserved intact.

---

## 5. Celery Execution Findings & Windows Worker Command

- **Configuration (`app/celery_app.py`)**: Broker and result backend both use `settings.REDIS_URL` (`redis://localhost:6379/0`), JSON serialization, UTC timezone, and `worker_pool="solo"` (required for Windows compatibility).
- **Registered tasks (`app/workers/pipeline_tasks.py`)**: `prodapt.execute_pipeline` and `prodapt.rerun_pipeline_agents`, both with `acks_late=True`, `reject_on_worker_lost=True`, and retry exponential backoff bounded by `settings.PIPELINE_MAX_RETRIES`.
- **Persistence ordering**: Each agent node persists its `AgentOutput` row inside the node before returning its state patch, and `_mark_job_completed` persists `JobStatus.COMPLETED` (or `JobStatus.FAILED` if any agents failed) only after `graph.invoke(initial_state)` completes.
- **Exact Windows worker startup command** (run from `C:\dev\prodapt\backend`):
  ```powershell
  .\.venv\Scripts\celery.exe -A app.celery_app.celery worker --loglevel=info --pool=solo
  ```

---

## 6. Verification Results

All checks below ran **after** the final code and test edits:

| Check | Scope / Details | Exit Code | Result |
|-------|-----------------|-----------|--------|
| Backend compilation (`python -m compileall -q app`) | `backend/app` | `0` | Passed |
| Dependency integrity (`pip check`) | `.venv` | `0` | `No broken requirements found.` |
| New regression tests (`pytest -v tests/test_pipeline_session_isolation_and_recovery.py`) | Isolated SQLite DBs, mocked/offline LLM | `0` | **8 passed** (12.57s) |
| Complete backend suite (`pytest -q -ra`, run outside sandbox for Windows `TestClient` loopback socketpair) | All backend unit & integration tests (isolated SQLite, mocked/offline LLM) | `0` | **270 passed**, 665 warnings (31.82s) |
| Alembic migration head (`alembic heads` & `alembic current`) | Live PostgreSQL (`prodapt_db`) | `0` | `20261130_0005 (head)` |
| PostgreSQL & Redis readiness (`pg_isready`, `redis-cli PING`) | Live Docker containers (`prodapt_db`, `prodapt_redis`) | `0` | Accepting connections / `PONG` |
| Docker Compose validation (`docker compose config --quiet`) | `docker-compose.yml` | `0` | Valid Compose config |
| Live health endpoints (`GET /api/health`, `GET /api/ready`) | Running local backend on `127.0.0.1:8000` | `0` | `{"status":"ok"}` / `{"status":"ready","database":"ok"}` |
| Git hygiene (`git diff --check`) | Working tree | `0` | Clean (LF/CRLF advisories only); no commits/resets |
| Frontend tests & lint | Not re-run in this phase (`frontend/` untouched; previously 112 passed, 0 lint errors) | — | No frontend changes made |

> **Mocked vs. Live AI Notice:** All automated pipeline tests executed with mocked structured LLM outputs or deterministic offline fallbacks on isolated SQLite databases. Live external Gemini/Groq API execution was not charged/triggered by automated tests; it must be tested manually through the restarted worker and frontend UI.

---

## 7. Remaining External Configuration & Product-Scope Notes

1. **LLM API Keys (`backend/.env`)**: `GEMINI_API_KEY` and `GROQ_API_KEY` now show `CONFIGURED` (non-placeholder) in `settings`, with `LLM_PRIMARY=gemini` and `LLM_FALLBACK=groq`. Ensure the running FastAPI and Celery processes are **restarted** so they load the latest code fixes and `.env` values. (Remember that `400 API_KEY_INVALID` / `401 invalid_api_key` occurs whenever a key is missing, revoked, or mistyped.)
2. **Product Category Note for `pot (HARD)`**: In Prodapt's MVP rules (`app/agents/product_profiler/agent.py`), `HARD` products are scoped to **packaged food & beverage** categories (e.g., `Packaged Food`, `Snacks`, `Beverages`, `Millet Snacks`). If the product `pot` has a non-food category (e.g., `Pottery` or `Home Goods`), `product_profiler` and downstream agents will cleanly return `AgentValidationError` (`FAILED` status with explicit category-scope message — no transaction crashes). To test a full 10-agent `COMPLETED` expansion run for `pot (HARD)`, use an MVP-supported food/beverage category and select or seed KB data for an approved MVP state (`Karnataka`, `Kerala`, `Telangana`).

---

## 8. Commands to Restart Backend & Worker

Since code in `app/` and `.env` changed, **stop any older Uvicorn and Celery processes (`Ctrl+C`)** and start fresh instances:

```powershell
# Terminal 1 – FastAPI Backend (from C:\dev\prodapt\backend)
cd C:\dev\prodapt\backend
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 – Celery Worker (from C:\dev\prodapt\backend)
cd C:\dev\prodapt\backend
.\.venv\Scripts\celery.exe -A app.celery_app.celery worker --loglevel=info --pool=solo

# Terminal 3 – Frontend (if not already running, from C:\dev\prodapt\frontend)
cd C:\dev\prodapt\frontend
npm run dev
```

Verify both services before triggering a run:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/ready
cd C:\dev\prodapt\backend
.\.venv\Scripts\celery.exe -A app.celery_app.celery inspect ping
```

---

## 9. Exact Instructions to Retest Through the Frontend

1. Open `http://localhost:5173` in your browser.
2. **Product Selection / Creation**:
   - Either select an existing `HARD` packaged food/beverage product (or create a test `HARD` product with category `Packaged Food` and description >= 10 characters; if testing `pot` with an off-scope category, note expected validation rejection in `AgentOutput`).
   - Optionally upload KB-A / KB-B documents for `Karnataka`, `Kerala`, or `Telangana`, or supply `target_state` (e.g., `Karnataka`) when launching the pipeline.
3. **Run Pipeline**:
   - Navigate to the **Pipeline** page, select the product (and target state `Karnataka` if KB is empty), and click **Start Pipeline**.
   - Observe stage progression through all 10 agents (`product_profiler` → `location_recommender` → `cultural_analyst` & `geo_intelligence` → `success_analog_advisor` → `creative_modifier` → `visual_adaptation` → `compliance_validator` & `risk_simulator` → `business_growth_optimizer`).
4. **Verify Results**:
   - Confirm status finishes `COMPLETED` with `10` completed agent outputs and **zero** `_prepare_impl()` / `rollback()` errors in the Celery worker terminal.
   - Open **Playbook** → click **Generate Playbook** → verify 17 sections render cleanly and PDF export succeeds; confirm no `"Database transaction failed, rolled back"` tracebacks appear in the Uvicorn terminal.
   - Open **AI Copilot** → ask a question scoped to the product & completed pipeline job → confirm grounded answer + citations (or clean fallback banner if API keys are invalid/offline).
