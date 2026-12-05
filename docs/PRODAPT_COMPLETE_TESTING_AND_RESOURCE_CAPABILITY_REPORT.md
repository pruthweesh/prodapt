# PRODAPT — COMPLETE TESTING, MULTI-INDUSTRY SCENARIO, FREE-TIER LIMITATION AND PAID-RESOURCE CAPABILITY REPORT

**Project:** Prodapt — AI-Powered Product Localization & Multi-Market Expansion Platform  
**Repository Root:** `C:\dev\prodapt`  
**Audit Date:** 2026-12-05  
**Companion Architecture Document:** [`docs/PRODAPT_COMPLETE_PROJECT_REPORT.md`](file:///C:/dev/prodapt/docs/PRODAPT_COMPLETE_PROJECT_REPORT.md)  
**Scope & Verification Basis:** Complete audit of Prodapt's historical testing records (2026-11-30 through 2026-12-05), directly executed backend/frontend regression suites, live runtime infrastructure checks, live Tavily & multi-industry 12-scenario simulation outputs, actual free-tier quota telemetry, and non-fabricated architectural capability evaluation for higher-capacity/paid resources. No synthetic paid-resource benchmarks, invented accuracy percentages, or `.env` secrets are included.

---

## Table of Contents

1. [Chapter 1 — Executive Summary & Chronological Testing History](#chapter-1--executive-summary--chronological-testing-history)
2. [Chapter 2 — Multi-Layer Testing Methodology (15 Verification Disciplines)](#chapter-2--multi-layer-testing-methodology-15-verification-disciplines)
3. [Chapter 3 — Verified Automated Test Suites, Static Checks & Build Validation](#chapter-3--verified-automated-test-suites-static-checks--build-validation)
4. [Chapter 4 — Live Infrastructure & End-to-End Integration Verification Matrix](#chapter-4--live-infrastructure--end-to-end-integration-verification-matrix)
5. [Chapter 5 — Complete 12-Scenario Multi-Industry Business Validation](#chapter-5--complete-12-scenario-multi-industry-business-validation)
6. [Chapter 6 — Business Intelligence Quality Analysis & Cross-Industry Audit](#chapter-6--business-intelligence-quality-analysis--cross-industry-audit)
7. [Chapter 7 — External Research & Source Quality Audit (`Tavily` Telemetry)](#chapter-7--external-research--source-quality-audit-tavily-telemetry)
8. [Chapter 8 — Ten-Agent Execution, Provenance Taxonomy & AI Copilot Reliability](#chapter-8--ten-agent-execution-provenance-taxonomy--ai-copilot-reliability)
9. [Chapter 9 — Free-Tier Resource Limitations & Demonstration Safeguards](#chapter-9--free-tier-resource-limitations--demonstration-safeguards)
10. [Chapter 10 — Paid-Resource Capability Analysis (Non-Purchased Assessment)](#chapter-10--paid-resource-capability-analysis-non-purchased-assessment)
11. [Chapter 11 — Free vs. Paid Capability Comparison Matrix (21 Dimensions)](#chapter-11--free-vs-paid-capability-comparison-matrix-21-dimensions)
12. [Chapter 12 — Observed Performance Measurements & Cost-Estimation Methodology](#chapter-12--observed-performance-measurements--cost-estimation-methodology)
13. [Chapter 13 — Defects, Root Causes, Fixes & Regression History](#chapter-13--defects-root-causes-fixes--regression-history)
14. [Chapter 14 — Categorized Current Limitations & Prioritized Improvement Roadmap](#chapter-14--categorized-current-limitations--prioritized-improvement-roadmap)
15. [Chapter 15 — Final-Year Demonstration Readiness & Recommended Execution Plan](#chapter-15--final-year-demonstration-readiness--recommended-execution-plan)
16. [Appendix A — Evidence Sources & Verification Audit Checklist](#appendix-a--evidence-sources--verification-audit-checklist)

---

## Chapter 1 — Executive Summary & Chronological Testing History

### 1.1 Executive Testing Verdict

Prodapt has undergone continuous automated, static, integration, browser, and multi-industry scenario validation from `2026-11-27` through `2026-12-05`. Under the latest verified code snapshot (`4951d66`, plus `test_real_world_12_scenarios.py` additions on `2026-12-05`):
- **Automated Suites (Directly Executed Post-Edit):** **344 backend `pytest` tests passed (`0` failed, `0` skipped)** across 36 test files in `81.63s`, and **142 frontend Vitest tests passed (`0` failed)** across 15 test files alongside **`0` oxlint errors** (`32` hook/react warnings) and a clean Vite production build (`2.31s`).
- **Infrastructure & Static Integrity:** `compileall` exited `0`, `pip check` reported zero broken requirements, `alembic heads` matched `20261204_0008 (head)`, `docker compose config -q` exited `0`, and local runtime daemons (PostgreSQL/PostGIS, Redis, Celery `solo`, FastAPI `/api/health` -> `{"status":"ok"}`, Vite `localhost:5173`) operated normally.
- **Multi-Industry & Live Provider Reality:** All **12 international business expansion scenarios** executed live against **Tavily Web Search** (`657` sampled source records across `457` unique URLs) and Strategy A/B rules. Due to real-world free-tier LLM caps (`Gemini gemini-4-hydrogen` `20` requests/day `429 RESOURCE_EXHAUSTED` and `Groq openai/gpt-oss-120b` `8000 TPM` rate limit), live batch inference produced **`39` `AI_GROUNDED`** executions and **`180` `DETERMINISTIC_FALLBACK`** executions cleanly without fabricating financial figures or statutory approvals. A fallback `NameError` in `cultural_analyst` caught during the initial 12-scenario sweep (`21` pre-fix failures) was fixed and verified **`10/10` live post-fix** on `SCENARIO-01`, `SCENARIO-03`, and `SCENARIO-07`, and **`13/13` passing** across all 12 scenarios in [`test_real_world_12_scenarios.py`](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py).

### 1.2 Chronological Testing & Acceptance Evidence Ledger

Each row preserves its original date, run scope, and isolated test counts without combining unrelated test runs into a distorted total. Reports generated before `2026-12-05`'s final test run are tagged `HISTORICAL_REPORT_ONLY` unless directly re-verified in the current snapshot.

| Date | Milestone / Report File | Verification Scope | Recorded Automated Results | Live / Browser Integration Outcome | Currency Tag |
|---|---|---|---|---|---|
| `2026-11-30` | `Phase11_Final_Report.md` | 17-section Playbook + ReportLab A4 PDF export | `247` backend passed (`9` Phase 11 tests); `109` frontend passed (`11` test files) | Live LLM/Postgres not tested (`PlaybookPage` Vitest mocked) | `HISTORICAL_REPORT_ONLY` |
| `2026-11-30` | `Phase12_Final_Report.md` | AI Copilot conversation CRUD, RAG & citations | `258` backend passed (`11` Copilot tests); `112` frontend passed | No live Postgres/LLM session reported | `HISTORICAL_REPORT_ONLY` |
| `2026-11-30` | `Phase13_Final_Report.md` | Security headers, CORS, `/api/ready`, upload cap | `262` backend passed (`4` Phase 13 tests); `112` frontend passed | Live DB/Redis/Mapbox unverified at this stage | `HISTORICAL_REPORT_ONLY` |
| `2026-11-30` | `Local_Environment_Audit_Report.md` | `.env`, Compose, provider & frontend config audit | Static & config audit only | Flagged DB password mismatch, stub providers, unused Celery vars | `HISTORICAL_REPORT_ONLY` |
| `2026-12-02` | `Adaptive_AI_Transformation_Report.md` | Copilot SSE streaming, Tavily gate, 11 product categories | `276` backend passed; `112` frontend passed | Mocked unit/SSE tests verified | `HISTORICAL_REPORT_ONLY` |
| `2026-12-02` | `Local_Configuration_Fix_Report.md` | Repaired `.env`, Compose healthchecks, `frontend/.env.local` | `262` backend passed; `112` frontend passed (`0` lint errors) | Local Docker services config hardened | `HISTORICAL_REPORT_ONLY` |
| `2026-12-02` | `Pipeline_Failure_Investigation_Report.md` | LangGraph parallel SQLAlchemy `Session` collision fix | `270` backend passed (`8` isolation/recovery tests); `112` frontend passed | Verified live Postgres, Redis & `/api/ready` | `HISTORICAL_REPORT_ONLY` |
| `2026-12-03` | `Platform_Completion_Report.md` | Auth, `owner_id` tenancy, `redis>=6.1.0`, public/auth UI | `285` backend passed; `120` frontend passed (`0` lint errors) | Live Postgres/Redis startup checked | `HISTORICAL_REPORT_ONLY` |
| `2026-12-03` | `PRODAPT_OPEN_SOURCE_AGENT_INTEGRATION_REPORT.md` | CSRF, private KB isolation, `BM25Okapi`, `rapidfuzz`, UI sync | `291` backend passed (`6` RAG/security tests); `122` frontend passed | Live Postgres + PostGIS 3.4 + Redis + Celery `solo` + Groq | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_END_TO_END_ACCEPTANCE_REPORT.md` | Full live E2E pipeline (`job 8242b353`, `102.90s`), PDF & Chrome | `292` backend passed (`54.07s`); `122` frontend passed (`10.62s`) | Live Chrome E2E: Gemini→Groq failover, `32,956 B` PDF, `~8s` SSE | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_PRODUCTION_READINESS_REPORT.md` & `PRODAPT_FINAL_LIVE_SMOKE_TEST_REPORT.md` | `validate_production_configuration()`, Sentry, HSTS, rate limits | `295` backend passed; `122` frontend passed | Live CSRF `403`, rate limit `429` after 20 POSTs, prod startup rejection | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_PRODUCT_EXPERIENCE_UPGRADE_REPORT.md` & `_LIVE_ACCEPTANCE_REPORT.md` | Multimodal upload/confirm, Strategy A/B, 7-item sidebar | `299` backend passed (`45.52s`); `127` frontend passed (`11.18s`) | Live Chromium `Malabar Pepper Masala` Strategy A/B; image vision blocked (`429` quota) | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_OPENSTREETMAP_INTEGRATION_REPORT.md` | Leaflet + OSM tiles + Nominatim reverse geocoding | `300` backend passed; `132` frontend passed (`13` files) | Live browser OSM pin selection & Strategy A/B map verified | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_FLEXIBLE_PRODUCT_INTELLIGENCE_REPORT.md` | 3 intake modes, unlimited `custom_attributes`, `[Page N]` extraction | `307` backend passed (`7` flexible tests); `133` frontend passed | Offline/mocked API & unit suite verified | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_LIVE_AI_RESEARCH_ACCEPTANCE_REPORT.md` | Mixed manual + PDF live E2E + Tavily check | `307` backend passed; `133` frontend passed | Surfaced missing `TAVILY_API_KEY` & KB-empty short-circuits (`BLOCKED` web) | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_EXTERNAL_RESEARCH_ARCHITECTURE_REPORT.md` | Fixed KB-independent web research across all 10 agents | `320` backend passed (`13` research arch tests); `133` frontend passed | Live Tavily verified across all 10 agent roles | `HISTORICAL_REPORT_ONLY` |
| `2026-12-04` | `PRODAPT_SOURCE_QUALITY_AND_AGENT_RELIABILITY_REPORT.md` | 12 authority categories, freshness/contradiction & provenance | `326` backend passed (`6` source quality tests); `136` frontend passed | Live schema & UI provenance badges (`SourceQualityAndReliability.test.jsx`) | `HISTORICAL_REPORT_ONLY` |
| `2026-12-05` | `PRODAPT_FINAL_INTEGRATED_ACCEPTANCE_REPORT.md` | Integrated post-upgrade E2E (`1440×900` desktop & `390×844` mobile) | `326` backend passed (`73.96s`); `136` frontend passed (`13.65s`) | Live Docker + Chrome E2E, `48,404 B` 18-page PDF *(live image upload not run)* | `HISTORICAL_REPORT_ONLY` |
| `2026-12-05` | `PRODAPT_BRAND_AND_UX_REFINEMENT_REPORT.md` | Emerald green theme, `<BrandLogo />`, 5-viewport layout check | `326` backend passed; `137` frontend passed (`0` lint errors) | Live Playwright/Chrome across 5 viewports (`1440×900` → `375×812`) | `HISTORICAL_REPORT_ONLY` |
| `2026-12-05` | `PRODAPT_FINAL_INTELLIGENCE_AND_RECOMMENDATION_UPGRADE_REPORT.md` | Domain rulesets (`product_domain_service`), channel cards, human run names | `331` backend passed (`5` matrix tests); `142` frontend passed | Live browser run canceled early by user request | `HISTORICAL_REPORT_ONLY` |
| `2026-12-05` | `PRODAPT_REAL_WORLD_SCENARIO_ACCEPTANCE_AND_ACCURACY_REPORT.md` & **Current Run** | 12-industry international simulation, global geography/Copilot fixes | **`344` backend passed (`81.63s`)**; **`142` frontend passed (`0` lint, Vite build `2.31s`)** | Live 12-scenario Tavily (`657` records/`457` URLs) + post-fix `10/10` live run (`SCENARIO-01,03,07`) + Postgres/Redis/Celery/Uvicorn/Vite healthy | **CURRENT_VERIFIED** |

---

## Chapter 2 — Multi-Layer Testing Methodology (15 Verification Disciplines)

Every testing tier used across Prodapt's development lifecycle serves a distinct verification objective and enforces honest separation between deterministic unit assertions, mocked harnesses, and live external integrations:

| # | Testing Discipline | Purpose & Scope | Execution Tools & Approach | Expected & Actual Outcome | Inherent Limitations |
|---|---|---|---|---|---|
| **1** | **Unit Testing** | Validate pure algorithms: scoring weights, INR normalization, scrypt hashing, regex sanitization, URL normalization, date/authority classification, React formatters/validators. | `pytest` (`test_schemas.py`, `test_*_agent.py`, `test_knowledge_ingestion_units.py`); `Vitest` (`utils.test.js`, `StatusBadge.test.jsx`, `Card.test.jsx`). | Fast sub-second verification; all current unit tests pass without external network access. | Validates isolated logic only; cannot prove DB migrations or remote provider responses. |
| **2** | **API Testing** | Verify REST routes, status codes (`200`/`201`/`204`/`400`/`401`/`403`/`404`/`409`/`413`/`422`/`429`/`503`), payload schemas, pagination, SSE headers, and cookies. | FastAPI `TestClient` (Starlette) against SQLite `StaticPool` DB (`test_auth_and_reliability.py`, `test_product_api.py`, `test_job_api.py`, `test_phase11_playbook.py`, `test_phase12_copilot.py`, `test_phase13_hardening.py`). | Confirms contract adherence across all 11 routers & CSRF/rate-limit rules (`29`/`36` suites leverage API/service layers). | `TestClient` simulates ASGI requests in-process rather than external TCP Nginx/Uvicorn timeouts. |
| **3** | **Database Testing** | Validate ORM constraints, unique indexes, check constraints, cascade deletes, JSONB/JSON dialect parity, nested savepoints & Alembic migrations. | `pytest` (`test_phase2_database.py`, `test_sqlite_isolation.py`, `test_pipeline_session_isolation_and_recovery.py`) + `alembic heads` / PostgreSQL 16 live runs. | All check/unique constraints verified on SQLite & live Postgres (`20261204_0008` head). | SQLite tests do not exercise Postgres-specific `JSONB` operator behavior or `PostGIS` binary extensions. |
| **4** | **Integration Testing** | Test multi-module flows across API → Service → DB → Storage/PDF (e.g., upload → chunking → BM25 → citation; product assets → confirmation → unified context). | `pytest` (`test_knowledge_ingestion_pipeline.py`, `test_knowledge_retrieval_cp3.py`, `test_flexible_product_intelligence.py`, `test_product_experience_upgrade.py`). | Verified SHA-256 deduplication, conflict detection, manual precedence, ReportLab PDF creation. | LLM calls & Nominatim geocoding mocked by `conftest.py` for deterministic offline execution. |
| **5** | **Multi-Agent Workflow Testing** | Verify 8-stage LangGraph DAG ordering, parallel fan-outs/fan-ins, Strategy A/B flags, upstream skip persistence, scoped downstream reruns & per-node DB session locks. | `pytest` (`test_phase9_orchestration.py`: `74` tests, `test_pipeline_session_isolation_and_recovery.py`, `test_real_world_12_scenarios.py`). | Confirmed `10/10` completion order, zero parallel `_prepare_impl()` collisions, strict `compute_rerun_scope()`. | Isolated pytest runs mock LLM payloads rather than invoking live Gemini/Groq APIs. |
| **6** | **External Research Testing** | Verify Tavily query generation, role scoping, URL cleaning, 12 authority tiers, quality rubric caps, freshness dates, contradiction detection & 256-entry LRU cache. | Automated (`test_external_research_architecture.py`: `13` tests, `test_source_quality_and_reliability.py`: `6` tests) + Live `TavilyClient` execution (`run_12_scenario_audit.py`). | Confirmed live URLs across all 10 agent roles (`657` records / `457` unique URLs) and strict compliance blog blocking. | Public web search snippets often lack `published_date` (`UNKNOWN_DATE`) and depend on Tavily quotas. |
| **7** | **LLM Provider Testing** | Validate primary→fallback cascade (`gemini`→`groq`), JSON schema repair loops, streaming chunk behavior, quota/overload cooldowns, secret redaction & `generate_structured_from_image`. | Automated (`test_llm.py`: `12` tests, `test_llm_service.py`: `5` tests) + standalone `try_llm.py` / live runs. | Confirmed fast failover on `401`/`404`/`429`/`503` without 28s `httpx` hangs and zero key leakage. | Free-tier daily/TPM limits (`gemini-4-hydrogen` 20 RPD, `groq` 8k TPM) interrupt sustained batch LLM calls. |
| **8** | **Fallback Testing** | Verify every agent, Copilot, extraction service & map component degrades honestly to `DETERMINISTIC_FALLBACK` / `INSUFFICIENT_EVIDENCE` / `UNSUPPORTED_VISION` when providers fail. | Explicit `side_effect=LLMServiceError` / `RuntimeError("offline")` patches across agent, Copilot & 12-scenario suites + live quota-exhaustion observation. | Verified zero hallucinated margins, prices, or legal compliance passes when offline or missing inputs. | Deterministic prose is less conversational than live `AI_GROUNDED` output when LLM quota is throttled. |
| **9** | **Security Testing** | Verify `scrypt` hashing, session revocation, cross-tenant `404`/`403` isolation, private KB scoping, CSRF `Origin`/`Sec-Fetch-Site` blocking, `429` rate limits, magic-byte file guards & prompt-injection delimiters. | `test_auth_and_reliability.py`, `test_open_source_rag_and_security.py`, `test_phase13_hardening.py`, plus live `403` CSRF & `429` smoke scripts. | Verified upload traversal/signature blocks, injection flagging, cookie scoping, and cross-user isolation. | Does not replace external penetration testing; audited citation-by-ID endpoint lacks per-KB owner check. |
| **10** | **Browser / UI Testing** | Test component rendering, form validation, SSE streaming UI updates, error/empty banners, Leaflet map clicks, and Axios interceptor retries. | Vitest + React Testing Library (`jsdom`, `15` test files) + Playwright/Chromium browser subagent sessions (Dec 4–5). | **`142` Vitest tests passed**; live Chromium verified login, product modes, wizard, OSM pin, playbook & Copilot. | Vitest mocks HTTP APIs (`vi.mock`); final post-upgrade UI browser run on Dec 5 was canceled early by user. |
| **11** | **Responsive / Mobile Testing** | Ensure zero horizontal scroll overflow, working mobile sidebar drawer, stacked grids, readable tables & responsive map/Copilot drawers on phones/tablets. | Live Chromium viewport sweeps at `1440×900`, `1280×800`, `768×1024`, `390×844`, `375×812` (`PRODAPT_BRAND_AND_UX_REFINEMENT_REPORT.md` & `INTEGRATED_ACCEPTANCE_REPORT.md`). | Caught and fixed `AppShell.jsx` header overflow & Strategy B card wrapping at `375px–390px`. | Historical browser checks; Vitest `jsdom` does not evaluate real CSS pixel overflow metrics. |
| **12** | **End-to-End (E2E) Testing** | Validate full workflow against real running Docker Postgres/PostGIS + Redis + Celery worker + FastAPI Uvicorn + React Vite + live external providers. | Integrated E2E scripts (`job 8242b353`), Chromium sessions, & `run_12_scenario_audit.py` + `audit_postfix_3_results.json`. | Proved live Celery async execution, 10/10 completion, ReportLab PDF download & SSE Copilot streaming. | Live raster vision upload blocked by free-tier quota (`UNSUPPORTED_VISION`). |
| **13** | **Regression Testing** | Run complete backend + frontend suites after every defect fix to prevent unintended regressions across previously working phases. | `pytest -q --tb=short` (`344` tests) + `vitest run --run` (`142` tests) after final edits on `2026-12-05`. | Caught and resolved `cultural_analyst` missing import, `BusinessGrowthOptimizerInput` attribute error & Copilot string regression immediately. | Requires continuous execution whenever prompts, schemas, or UI props change. |
| **14** | **Build & Static Checks** | Ensure zero Python syntax errors, satisfied dependency graph, clean Alembic linear head, clean Docker Compose YAML, zero frontend lint errors & valid production JS/CSS bundle. | `python -m compileall`, `pip check`, `alembic heads`, `docker compose config -q`, `npm run lint` (`oxlint`), `npm run build` (`vite build`). | All `6` static/build commands exited `0` after final repository edits. | Oxlint reports `32` non-fatal hook/react warnings; Vite chunk warning (`2,706 kB` unsplit JS bundle). |
| **15** | **Manual & Scenario Acceptance Testing** | Audit real-world business utility across 12 distinct international industries (`China` sculpture → `Finland` STEM robotics) under Strategy A & B + Copilot QA. | [`real_world_12_scenarios.json`](file:///C:/dev/prodapt/backend/tests/fixtures/real_world_12_scenarios.json) + `run_12_scenario_audit.py` + human-style rubric review. | Audited domain fit, origin exclusion, Strategy B preservation, fair non-adaptation & compliance accuracy across 12 industries. | Large 24-pipeline batches saturate free-tier LLM quotas after ~2 scenarios unless paced. |

---

## Chapter 3 — Verified Automated Test Suites, Static Checks & Build Validation

All counts below were directly executed and observed after final code edits on `2026-12-05`.

### 3.1 Backend Automated Test Suite (`pytest 9.1.1` — `344 Passed, 0 Failed, 0 Skipped` in `81.63s`)

Collected via `.venv\Scripts\python.exe -m pytest --collect-only -q` and executed against isolated in-memory SQLite (`StaticPool`) via [`tests/conftest.py`](file:///C:/dev/prodapt/backend/tests/conftest.py) (`1,285` Python `3.14` / Starlette / LangGraph deprecation warnings, `0` errors):

| Test Group | Test Files (with Exact Test Counts) | Group Total | What Is Verified |
|---|---|---|---|
| **Orchestration, Jobs & Concurrency** | `test_phase9_orchestration.py` (`74`), `test_pipeline_session_isolation_and_recovery.py` (`8`), `test_job_api.py` (`5`), `test_job_service.py` (`4`) | **91** | 10-agent LangGraph edges, reducers, scoped reruns, upstream skip propagation, parallel session lock, job disambiguation naming |
| **All 10 Individual Business Agents** | `test_product_profiler_agent.py` (`5`), `test_location_recommender_agent.py` (`5`), `test_cultural_analyst_agent.py` (`5`), `test_geo_intelligence_agent.py` (`5`), `test_success_analog_advisor_agent.py` (`4`), `test_creative_modifier_agent.py` (`3`), `test_visual_adaptation_agent.py` (`9`), `test_compliance_validator_agent.py` (`3`), `test_risk_simulator_agent.py` (`8`), `test_business_growth_optimizer_agent.py` (`4`) | **51** | Per-agent contracts, deterministic weights, fallback safety, claim screening, decimal unit economics, injection isolation |
| **Dual Knowledge Base & RAG** | `test_knowledge_ingestion_units.py` (`15`), `test_knowledge_retrieval_cp3.py` (`14`), `test_phase3_knowledge.py` (`11`), `test_knowledge_ingestion_pipeline.py` (`3`) | **43** | File validation, SHA-256 deduplication, LangChain chunking, `BM25Okapi`, evidence scoring, citations, savepoints |
| **Schemas, DB & SQLite Parity** | `test_schemas.py` (`26`), `test_phase2_database.py` (`8`), `test_sqlite_isolation.py` (`5`) | **39** | Pydantic v2 contracts, ORM foreign keys, SQLite `StaticPool` & FK enforcement |
| **Multi-Industry Scenarios & Domain Intelligence** | `test_real_world_12_scenarios.py` (`13`), `test_flexible_product_intelligence.py` (`7`), `test_adaptive_platform.py` (`6`), `test_product_aware_recommendations_matrix.py` (`5`), `test_product_experience_upgrade.py` (`5`) | **36** | All 12 international scenarios (Strategy A & B), 3 intake modes, page attribution, conflict resolution, domain guardrails, Copilot SaaS answers |
| **Research Architecture & Source Quality** | `test_external_research_architecture.py` (`13`), `test_source_quality_and_reliability.py` (`6`) | **19** | KB-independent web research across all 10 agents, 12 authority categories, freshness/contradiction & provenance modes |
| **Auth, Security & API Hardening** | `test_auth_and_reliability.py` (`12`), `test_open_source_rag_and_security.py` (`6`), `test_product_api.py` (`6`), `test_phase13_hardening.py` (`4`) | **28** | Scrypt auth, refresh rotation, CSRF, rate limits, private KB isolation, product API CRUD, pagination & upload limits |
| **LLM Gateway, Playbook & Copilot** | `test_llm.py` (`12`), `test_llm_service.py` (`5`), `test_phase11_playbook.py` (`9`), `test_phase12_copilot.py` (`11`) | **37** | Gemini/Groq failover, JSON repair, quota/overload cooldowns, secret redaction, 17-section Playbook + PDF, Copilot SSE & idempotency |
| **TOTAL BACKEND** | **36 test files (`conftest.py` + `fixtures/real_world_12_scenarios.json`)** | **344** | **344 passed, 0 failed, 0 skipped (81.63s)** |

### 3.2 Frontend Automated Test Suite (`Vitest 5.1.2` — `142 Passed, 0 Failed`)

Executed cleanly via `npm test -- --run` across **15 test files** (`jsdom`, API calls mocked with `vi.mock`):

| Frontend Test File | Exact Tests | Execution Time | Primary Coverage |
|---|---|---|---|
| `src/test/utils.test.js` | `43` | `198ms` | Score/currency/timestamp formatting, run name translation, coordinate validation, product form validation |
| `src/test/Card.test.jsx` | `12` | `787ms` | `Card` header/action slot wiring, `EmptyState`, `ErrorBanner` alert role, `LoadingState` |
| `src/test/client.test.js` | `11` | `33ms` | Axios `withCredentials`, `ApiError` normalization, 401 singleton refresh retry |
| `src/test/AgentResultCard.test.jsx` | `11` | `1153ms` | `AGENT_MAP` labels, all 10 agent structured summary panels, failed agent error banners |
| `src/test/StatusBadge.test.jsx` | `9` | `255ms` | Pipeline, compliance, confidence & execution-mode badge variants |
| `src/test/AuthAndPages.test.jsx` | `9` | `1760ms` | Public landing `<BrandLogo />`, signup/login CTA, Auth, Profile, Settings & Knowledge Base pages |
| `src/test/PipelinePolling.test.js` | `8` | `176ms` | `usePipelinePolling` polling loop, status callbacks & terminal-state cleanup |
| `src/test/GeoIntelligenceMap.test.jsx` | `7` | `782ms` | Mapbox legacy error, empty-coordinate (`map-no-coordinates`) & missing-token states |
| `src/test/ProductProfilerPage.test.jsx` | `6` | `1839ms` | Form fields, client validation & input retention on API errors |
| `src/test/ProductExperienceUpgrade.test.jsx` | `6` | `2360ms` | 7-item business sidebar, 3 intake modes, document-first upload, custom attrs, conflicts & confirmation |
| `src/test/LocationMap.test.jsx` | `5` | `1081ms` | Leaflet OSM tile rendering, viewport focus, Fit All Markers & coordinate safety |
| `src/test/FinalUpgradeUX.test.jsx` | `5` | `947ms` | Human-readable run selector (`AnalysisRunSelect`) & collapsed technical UUID lookup |
| `src/test/PlaybookPage.test.jsx` | `4` | `1026ms` | 17-section partial/complete banners, citations & ReportLab PDF export action |
| `src/test/CopilotPage.test.jsx` | `3` | `2096ms` | Prompt suggestions, general chat, SSE streaming markdown & Stop/Retry idempotency |
| `src/test/SourceQualityAndReliability.test.jsx` | `3` | `1112ms` | Execution provenance badges, fallback warning banner, quality counts & source link cards |
| **TOTAL FRONTEND** | **15 test files** | **142 passed, 0 failed** | Executed post-edit via `npm test -- --run` (`exit 0`) |

### 3.3 Static Checks, Migrations & Infrastructure Configuration

| Check Command | Expected | Observed Post-Edit Output | Exit Code |
|---|---|---|---|
| `python -m compileall -q app tests` | Clean Python 3.14 bytecode compilation | No syntax/compile errors across `app/` and `tests/` | `0` |
| `python -m pip check` | Satisfied backend dependency graph | `No broken requirements found.` | `0` |
| `alembic.exe heads` | Single linear schema head | `20261204_0008 (head)` | `0` |
| `docker compose config -q` | Valid Compose v2 service definitions | Valid YAML (`postgis/postgis:16-3.4`, `redis:7-alpine`) | `0` |
| `npm run lint` (`oxlint` v1.88.0) | Zero lint errors across 62 JS/JSX files | `Found 32 warnings and 0 errors. Finished in 215ms` *(warnings are pre-existing React Compiler / `react-hooks/exhaustive-deps` notices)* | `0` |
| `npm run build` (`vite build` v8.3.5) | Clean production dist bundle | `2336 modules transformed... built in 2.31s` (`dist/assets/index-C04shLi6.js` `2,706.08 kB`; Vite emits >500 kB chunk-splitting advisory) | `0` |

---

## Chapter 4 — Live Infrastructure & End-to-End Integration Verification Matrix

Distinguishing cleanly between automated unit/mock runs, controlled live tests (e.g., live Tavily on SQLite), full Docker/browser E2E runs, and untested areas:

| Subsystem / Infrastructure | Verification Categories Observed | Concrete Evidence Observed | Status / Caveat |
|---|---|---|---|
| **PostgreSQL 16 Container (`prodapt_db`)** | Live E2E & Current DB Hygiene | Running in Docker; inspected live Postgres table state (`2` pre-existing users, `5` pre-existing products) after simulation cleanup; `/api/ready` checks `SELECT 1`. | Verified live; ORM uses JSONB + Float coords cleanly. |
| **PostGIS `3.4` Extension** | Historical Container Check + Code Audit | Docker image `postgis/postgis:16-3.4` (`database.verify_postgis()` verified Dec 3–4); **however**, zero ORM models use PostGIS geometry columns (coordinates stored as `Float`). | Container verified; PostGIS geometry columns not implemented. |
| **Redis 7 (`prodapt_redis`) & Celery Worker** | Full Live E2E & Restarted Daemon | `celery@weezh v5.7.0` (`--pool=solo`) connected to `redis://:**@localhost:6379/0` (`celery ready`), plus historical live job `8242b353` & `b1871217`. | Verified live cleanly. |
| **FastAPI Uvicorn & Vite Dev Server** | Live Runtime HTTP Probes | Restarted post-edit on `127.0.0.1:8000` (`/api/health` → `{"status":"ok"}`) and `localhost:5173` (`HTTP 200`). | Verified live. |
| **Database Migrations (Alembic)** | Current Head Check & Live Upgrade | `alembic heads` confirms `20261204_0008 (head)`; historical `migration_test_result.txt` & Docker upgrades verified. | Verified. |
| **Auth, Sessions, CSRF & Rate Limits** | Automated + Controlled Live Smoke | `test_auth_and_reliability.py` + `PRODAPT_FINAL_LIVE_SMOKE_TEST_REPORT.md` live CSRF `403`, rate limit `429` after 20 POSTs, prod `RuntimeError` guard. | Verified; rate limit is in-memory per process; SMTP unconfigured. |
| **Tenant Isolation (`owner_id`)** | Automated + Live Postgres Audits | Cross-user `404`/`403` and private KB scoping tested; **audited exception:** `GET /api/knowledge/citations/{citation_id}` checks login without per-KB owner filter. | Partially verified (citation endpoint gap logged). |
| **Product File Upload & Doc Extraction** | Automated + Live E2E (PDF) | `test_flexible_product_intelligence.py` verifies `.pdf`/`.docx`/`.txt`/`.csv`/`.xlsx`; historical Chromium E2E verified mixed manual + PDF extraction. | Verified; scanned PDFs lack Tesseract OCR (`UNSUPPORTED_VISION`). |
| **Raster Image Vision Extraction** | Automated Mocked + Attempted Live | Unit tests verify Pillow & vision flow; **live Gemini/Groq image extraction failed quota / unsupported model** -> `UNSUPPORTED_VISION`. | `BLOCKED_BY_EXTERNAL_PROVIDER` on live free tier. |
| **Knowledge Base (`KB-A`/`KB-B`) Ingestion & RAG** | Automated + Historical Live E2E | `43` backend KB tests pass; Dec 3–4 live E2E verified Postgres ingestion (`83.9ms`/`80.7ms`) and BM25 citations under `EMBEDDING_PROVIDER=none`. | Verified lexically (`BM25Okapi`); dense semantic embeddings unconfigured. |
| **External Research (`Tavily`)** | Automated (`19` tests) + Full Live Batch | `TAVILY_API_KEY` active (`ENABLE_COPILOT_EXTERNAL_RESEARCH=true`); **`657` live source records / `457` unique URLs** verified across 12 scenarios + 3 post-fix re-runs. | Verified live cleanly. |
| **LLM Providers (`Gemini` & `Groq`)** | Automated (`17` tests) + Partial Live | Live Gemini (`gemini-4-hydrogen`) & Groq (`openai/gpt-oss-120b`) generated `39` `AI_GROUNDED` agent outputs before hitting `20 RPD` (`429`) & `8000 TPM`, triggering `180` deterministic fallbacks. | Free-tier quota limited under sustained batches. |
| **Strategy A, Strategy B & 10-Agent Graph** | Automated (`36`+`74` tests) + Controlled Live + Live E2E | Executed live across all 12 scenarios (24 pipelines) + post-fix live `10/10` (`SCENARIO-01, 03, 07`) + `test_real_world_12_scenarios.py` (`13/13`). | Verified; full post-fix live re-run performed on 3 representative scenarios + all 12 in suite. |
| **Playbook & ReportLab A4 PDF Export** | Automated (`9` tests) + Historical Live E2E | Live Chrome E2E (`2026-12-04` / `2026-12-05`) exported `32,956 B` & 18-page `48,404 B` PDFs (`237.5ms` synthesis). | Verified; Helvetica replaces non-Latin glyphs with `?`. |
| **AI Copilot + SSE Streaming** | Automated (`11`+`3` tests) + Controlled Live + Chrome SSE | Live Chrome `~8s` SSE verified (`2026-12-04`); post-fix `21` Q&A turns verified across `SCENARIO-01, 03, 07` (`llm_unavailable_fallback` mode). | Verified both SSE & question-aware fallback. |
| **OpenStreetMap + Leaflet & Browser/Mobile UI** | Automated + Historical Live Chromium | `LocationMap.test.jsx` (`5` tests) + Dec 4–5 Chromium (`1440×900` down to `375×812`) verified OSM picking, Nominatim & responsive drawer. | Historical live UI verified prior to Dec 5 backend fallback edits (`GeoIntelligenceMap.jsx` Mapbox token path `NOT_LIVE_TESTED`). |

---

## Chapter 5 — Complete 12-Scenario Multi-Industry Business Validation

All 12 international business scenarios defined in [`backend/tests/fixtures/real_world_12_scenarios.json`](file:///C:/dev/prodapt/backend/tests/fixtures/real_world_12_scenarios.json) were audited end-to-end across **Strategy A (`DISCOVER_BEST_MARKETS`)** and **Strategy B (`MANDATORY_TARGET_LOCATION`)** (`24` full 10-agent pipelines) using live Tavily web research, zero pre-seeded KB files, zero supplied `selling_price` / `manufacturing_cost`, and real Gemini/Groq credentials (`audit_12_scenarios_results.json`), followed by:
1. Root-cause resolution of the `cultural_analyst` zero-KB fallback `NameError`, Furniture negated-word domain violation, and Copilot intent/SaaS phrasing bugs.
2. Live post-fix re-verification (`audit_postfix_3_results.json`) on **`SCENARIO-01`**, **`SCENARIO-03`**, and **`SCENARIO-07`** (confirming `10/10` completion and `0` violations).
3. Full automated 12-scenario regression verification in [`backend/tests/test_real_world_12_scenarios.py`](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py) (`13/13 passed`).

### 5.1 Cross-Industry 12-Scenario Comparison Matrix

| ID | Industry / Domain (`detected_domain`) | Origin Market | Strategy A Recommended Markets (`Time`) | Strategy B Target (`Time`) | Strategy B Authority | Batch Run Result | Post-Fix Status |
|---|---|---|---|---|---|---|---|
| **SCENARIO-01** | Handcrafted Art & Decor (`handcrafted_art_and_decor`) | `China` | United States, United Kingdom, Singapore (`20.52s`) | `India` (`5.38s`) | Indian Customs / DGFT / Legal Metrology & GST | `9/10` (`cultural_analyst` `NameError`) | **Post-fix live `10/10` (`0` violations)** + Pytest Pass |
| **SCENARIO-02** | Food & Spices (`food_and_beverages`) | `India` | United States, United Kingdom, United Arab Emirates (`33.48s`) | `Japan` (`32.19s`) | MHLW (Food Sanitation Act) & Consumer Affairs Agency (CAA) (Japan) | A: `9/10`; B: **`10/10`** (`MODERATE_COMPATIBILITY`) | **10/10 Pytest Pass** |
| **SCENARIO-03** | Furniture (`furniture`) | `Indonesia` | United States, United Kingdom, United Arab Emirates (`32.07s`) | `India` (`28.28s`) | Indian Customs / DGFT / Legal Metrology & GST | `9/10` + `1` B domain violation | **Post-fix live `10/10` (`0` violations)** + Pytest Pass |
| **SCENARIO-04** | Apparel (`clothing_and_fashion`) | `South Korea` | United States, United Kingdom, Japan (`35.99s`) | `India` (`27.91s`) | Indian Customs / DGFT / Legal Metrology & GST | `9/10` (`cultural_analyst` `NameError`) | **10/10 Pytest Pass** |
| **SCENARIO-05** | Electronics / Appliances (`electronics`) | `Taiwan` | Singapore, Japan, Indonesia (`31.81s`) | `India` (`19.39s`) | BIS / DGFT / Legal Metrology (India) | `9/10` (`cultural_analyst` `NameError`) | **10/10 Pytest Pass** |
| **SCENARIO-06** | Skincare (`beauty_and_personal_care`) | `Morocco` | United States, United Kingdom, United Arab Emirates (`40.64s`) | `France` (`21.05s`) | EU Regulation (EC) No 1223/2009 / ANSM & DGCCRF (France) | A: **`10/10`**; B: `9/10` | **10/10 Pytest Pass** |
| **SCENARIO-07** | Cloud SaaS (`software_and_digital`) | `Estonia` | Vietnam, Singapore, Malaysia (`34.22s`) | `Indonesia` (`23.40s`) | Kominfo (PSE) / Law No. 27/2022 (PDP Law) & DJP | `9/10` (`cultural_analyst` `NameError`) | **Post-fix live `10/10` (`0` violations)** + Pytest Pass |
| **SCENARIO-08** | Coffee / Agricultural Beverage (`food_and_beverages`) | `Ethiopia` | United States, United Kingdom, United Arab Emirates (`41.45s`) | `India` (`35.37s`) | FSSAI & Legal Metrology (India) | `9/10` (`cultural_analyst` `NameError`) | **10/10 Pytest Pass** |
| **SCENARIO-09** | Industrial Machinery (`industrial_products`) | `Germany` | Vietnam, United States, Indonesia (`38.10s`) | `India` (`28.86s`) | BIS / DGFT / Legal Metrology (India) | `9/10` (`cultural_analyst` `NameError`) | **10/10 Pytest Pass** |
| **SCENARIO-10** | Handcrafted Ceramics (`handcrafted_art_and_decor`) | `Mexico` | United States, United Kingdom, Singapore (`35.26s`) | `Japan` (`34.02s`) | Japan Customs & Food Sanitation Act (if food-contact ceramics) / Household Goods Quality Labeling Act | A: `9/10`; B: **`10/10`** (`MODERATE_COMPATIBILITY`) | **10/10 Pytest Pass** |
| **SCENARIO-11** | Outdoor Equipment (`sports_and_outdoor`) | `Australia` | United States, Japan, India (`37.11s`) | `India` (`31.64s`) | Indian Customs / DGFT / Legal Metrology & GST | `9/10` (`cultural_analyst` `NameError`) | **10/10 Pytest Pass** |
| **SCENARIO-12** | Educational STEM (`educational_products`) | `Finland` | United Kingdom, United Arab Emirates, Singapore (`32.29s`) | `India` (`25.54s`) | BIS / DGFT / Legal Metrology (India) | `9/10` (`cultural_analyst` `NameError`) | **10/10 Pytest Pass** |

---

### 5.2 Individual Detailed Scenario Evaluations (All 12 Scenarios × 21 Criteria)

#### SCENARIO-01 — Traditional Chinese Stone Sculpture (`China` → Global / `India`)
1. **Scenario Number:** `SCENARIO-01` | **Industry:** Handcrafted Sculpture / Cultural Art (`handcrafted_art_and_decor`).
2. **Product & Origin Market:** *Traditional Chinese Stone Sculpture* (natural stone, marble, carved wood), origin `China`.
3. **Strategy A Objective & Markets:** Discover global international markets (`China` excluded) → Recommended: `United States`, `United Kingdom`, `Singapore` (`20.52s` live batch; `41.02s` post-fix).
4. **Strategy B Mandatory Target:** `India` (`mandatory_target_preserved=True`, `5.38s` live batch; `5.79s` post-fix).
5. **Research Expectations:** Distinguish fine cultural decor collectors from religious stereotyping; verify CITES timber & breakage packaging rules.
6. **Domain-Specific & Cultural/Geographic Analysis:** Prioritized `art_galleries_and_design_studios` (`RECOMMENDED`) and `specialty_home_and_gift_retail` (`RECOMMENDED`); avoided convenience grocery channels (`NOT_RECOMMENDED`). Post-fix `cultural_analyst` reached `MODERATE_COMPATIBILITY`, flagging buyer familiarity checks & provenance inserts in English/regional Indian languages. Geo identity resolved `United States` (A) and `India` (B) with `LIMITED` suitability (no GIS census).
7. **Relevant Customer Segments:** Collectors, interior designers, hospitality projects & cultural craft buyers.
8. **Product Adaptation & Original Preservation:** `no_modification_justified=True`. Proposed dual-track entry retaining the flagship Chinese carved line while permitting secondary India-stone collaboration *only* if gallery pilots justify freight economics.
9. **Compliance & Pricing Honesty:** `REQUIRES_HUMAN_REVIEW` under `Indian Customs / DGFT / Legal Metrology & GST` (`compliance_score=None`); `profitability_metrics.available=False`, `recommended_price=None` (missing `current_selling_price`, `manufacturing_cost`).
10. **External Sources & Quality:** Live Tavily retrieved US CBP traceability/Lacey Act/Section 301 notes, `epch.in/sites/default/files/ChinaStudy/Report.pdf`, `thestonestudio.in`, `imarcgroup.com` (predominantly `GENERAL_WEB` / `INDUSTRY_RESEARCH`, `UNKNOWN_DATE`, capped conservative `LOW`/`MEDIUM`).
11. **Agent Execution & Copilot Validation:** Live batch hit pre-fix `cultural_analyst` `NameError` (`9/10`); **post-fix live re-run completed `10/10` (`0` violations)**; all 7 Copilot Q&A turns verified post-fix (`why`, `change`, `keep unchanged`, `materials`, `costs`, `sources`, `first step`) in `llm_unavailable_fallback` with distinct grounded replies.
12. **Outcome & Limitations:** **PASS (Post-Fix Live Verified)**. Limited by free-tier Groq `8k TPM` throttling during narrative synthesis & absence of user-supplied unit prices.

#### SCENARIO-02 — Kerala Traditional Pepper Masala (`India` → Global / `Japan`)
1. **Scenario Number:** `SCENARIO-02` | **Industry:** Food and Spices (`food_and_beverages`).
2. **Product & Origin Market:** *Kerala Traditional Pepper Masala* (black pepper, selected spices; sealed pack), origin `India`.
3. **Strategy A Objective & Markets:** Discover foreign markets for Indian spices (`India` excluded) → `United States`, `United Kingdom`, `United Arab Emirates` (`33.48s`).
4. **Strategy B Mandatory Target:** `Japan` (`mandatory_target_preserved=True`, `32.19s`).
5. **Research Expectations:** Research Japanese food import/labeling laws without leaking Indian FSSAI or inventing ingredient percentages.
6. **Domain, Cultural, Geographic & Segments:** Channel strategy scored `general_retail` & `online_d2c` (`RECOMMENDED`), `modern_trade` & `wholesale_distributor` (`CONDITIONAL`). Japan `cultural_analyst` completed `10/10` with `MODERATE_COMPATIBILITY`, flagging Japanese labeling, diaspora vs mainstream culinary spice tolerance.
7. **Product Adaptation & Preservation:** Concept explicitly kept authentic recipe intact for diaspora/specialty culinary buyers while evaluating an optional mild aroma or smaller-pack variant *only* upon tasting feedback. Confirmed every spice must pass MHLW residue lists.
8. **Compliance & Pricing Honesty:** `REQUIRES_HUMAN_REVIEW` routed strictly to `MHLW (Food Sanitation Act) & Consumer Affairs Agency (CAA) (Japan)` with **zero FSSAI leakage**; pricing remained `null` with `missing_information=["current_selling_price", "manufacturing_cost"]`.
9. **External Sources & Quality:** Live Tavily retrieved `agrijob.in/japan-food-import-labeling-requirements`, `kochiyo.jp`, `futuremarketinsights.com`, `raghavcde.in` (`GENERAL_WEB` / `INDUSTRY_RESEARCH`, `UNKNOWN_DATE`).
10. **Agent Execution, Copilot & Outcome:** Batch Strategy B **`10/10` completed**, Strategy A `9/10` pre-fix (`cultural_analyst` fixed and verified `10/10` in [`test_real_world_12_scenarios.py`](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py)). 7 Copilot turns passed in batch (`note:` one Stage-1/Copilot Tavily search returned India spice packaging due to `"Kerala"` token pull). **Outcome:** **PASS (Automated 10/10 + Live Batch)**.

#### SCENARIO-03 — Premium Solid Wood Dining Table (`Indonesia` → Global / `India`)
1. **Scenario Number:** `SCENARIO-03` | **Industry:** Furniture (`furniture`).
2. **Product & Origin Market:** *Premium Solid Wood Dining Table* (hardwood), origin `Indonesia`.
3. **Strategy A Objective & Markets:** Global handcrafted solid wood furniture demand (`Indonesia` excluded) → `United States`, `United Kingdom`, `United Arab Emirates` (`32.07s` batch; `8.49s` post-fix).
4. **Strategy B Mandatory Target:** `India` (`28.28s` batch; `6.06s` post-fix).
5. **Research Expectations:** Exclude grocery/FMCG channels, address humidity/seasoning & assembly logistics.
6. **Domain, Cultural, Geographic & Segments:** `experience_center_retail` & `omnichannel_d2c` (`RECOMMENDED`), `b2b_interior_office` (`CONDITIONAL`), `general_retail` (`NOT_RECOMMENDED`). Post-fix `cultural_analyst` rated `MODERATE_COMPATIBILITY` with English/regional India localization care cards.
7. **Product Adaptation & Preservation:** `no_modification_justified=True`. Retained solid hardwood architecture via compliant labeling/channel alignment without premature structural redesign.
8. **Compliance & Pricing Honesty:** Routed to `Indian Customs / DGFT / Legal Metrology & GST` (`REQUIRES_HUMAN_REVIEW`, missing wood species / FSC noted); zero fabricated pricing.
9. **External Sources & Quality:** Retrieved `naatural.in/best-wooden-dining-tables-india`, `pindelhandicraft.com`, `imarcgroup.com/india-home-furnishings-market`, `morganreedinsights.com`.
10. **Agent Execution, Copilot & Outcome:** Batch caught `1` false domain violation (`Avoid general FMCG retail/kirana...`) + `cultural_analyst` `NameError`; **fixed and verified post-fix live `10/10` (`0` violations)** + 7 Copilot Q&A turns verified post-fix + pytest pass. **Outcome:** **PASS (Post-Fix Live Verified)**.

#### SCENARIO-04 — Premium Cotton Casual Shirt (`South Korea` → Global / `India`)
1. **Scenario Number:** `SCENARIO-04` | **Industry:** Apparel (`clothing_and_fashion`).
2. **Product & Origin Market:** *Premium Cotton Casual Shirt* (`Cotton`), origin `South Korea`.
3. **Strategy A Objective & Markets:** Global casual shirts (`South Korea` excluded) → `United States`, `United Kingdom`, `Japan` (`35.99s`).
4. **Strategy B Mandatory Target:** `India` (`27.91s`).
5. **Domain, Cultural, Geographic, Segments & Channels:** `fashion_marketplaces_d2c` (`RECOMMENDED`), `multi_brand_apparel_retail` (`CONDITIONAL`), `general_retail` (`NOT_RECOMMENDED`). Urban fashion buyers; avoided fabric/GSM fabrication.
6. **Preservation, Compliance & Pricing:** `no_modification_justified=True`; retained core Korean cut initially via compliant labeling & fit guides; routed compliance to `Indian Customs / DGFT / Legal Metrology & GST`; pricing honest (`null`).
7. **External Sources, Execution & Outcome:** Retrieved `seller.alibaba.com/.../cotton-casual-wear`, `dataintelo.com`, `grandviewresearch.com`, `imarcgroup.com/india-apparel-market`. Batch hit pre-fix `cultural_analyst` `NameError` (`9/10`); verified **`10/10` (`0` violations)** in post-fix regression suite (`Copilot` not in 4-session batch). **Outcome:** **PASS (Regression Verified / Batch Pre-Fix 9/10)**.

#### SCENARIO-05 — Smart Home Water Purifier (`Taiwan` → Asia / `India`)
1. **Scenario Number:** `SCENARIO-05` | **Industry:** Electronics / Home Appliance (`electronics`).
2. **Product & Origin Market:** *Smart Home Water Purifier* (multi-stage filter, electronics indicator), origin `Taiwan`.
3. **Strategy A Objective & Markets:** Asian markets (`Taiwan` excluded) → `Singapore`, `Japan`, `Indonesia` (`31.81s`).
4. **Strategy B Mandatory Target:** `India` (`19.39s`).
5. **Domain, Cultural, Geographic, Segments & Channels:** Prioritized `authorized_appliance_dealers` & `ecommerce_with_installation` (`RECOMMENDED`), `b2b_commercial_channel` (`CONDITIONAL`), `general_retail` (`NOT_RECOMMENDED`). Highlighted service/AMC & spare filters.
6. **Preservation, Compliance & Pricing:** `no_modification_justified=True`. Explicitly held hardware redesign until TDS range, filtration capacity, and voltage compatibility are verified against `BIS / DGFT / Legal Metrology (India)` (`REQUIRES_HUMAN_REVIEW`, zero fabricated purification % claims or prices).
7. **External Sources, Execution & Outcome:** Retrieved `rocareindia.com/.../bis-guidelines-for-ro-water-purifier`, `imarcgroup.com/india-water-purifier-market`, `researchandmarkets.com/.../singapore-water-purifier`. Batch `9/10`; verified **`10/10` (`0` violations)** in post-fix regression suite. **Outcome:** **PASS (Regression Verified / Batch Pre-Fix 9/10)**.

#### SCENARIO-06 — Botanical Moisturising Cream (`Morocco` → Global / `France`)
1. **Scenario Number:** `SCENARIO-06` | **Industry:** Beauty / Personal Care (`beauty_and_personal_care`).
2. **Product & Origin Market:** *Botanical Moisturising Cream* (botanical ingredients unverified), origin `Morocco`.
3. **Strategy A Objective & Markets:** Global skincare (`Morocco` excluded) → `United States`, `United Kingdom`, `United Arab Emirates` (`40.64s`).
4. **Strategy B Mandatory Target:** `France` (`21.05s`).
5. **Domain, Cultural, Geographic, Segments & Channels:** `online_d2c_beauty` & `pharmacy_and_beauty_retail` (`RECOMMENDED`), `general_retail` (`CONDITIONAL`). Strategy A ran `10/10` in batch.
6. **Preservation, Compliance & Pricing:** `no_modification_justified=True`; avoided unverified medical/cure claims; routed France compliance strictly to **`EU Regulation (EC) No 1223/2009 / ANSM & DGCCRF (France)`** with zero Indian FSSAI leakage; pricing honest (`null`).
7. **External Sources, Execution & Outcome:** Retrieved `thereportcubes.com/.../france-cosmetics-personal-care-market-report`, `mama-nature.co.uk`, `statista.com/.../united-states`. *(Noted Stage-1 `product_profiler` initially queried generic CDSCO skincare before France was resolved downstream.)* Strategy A **`10/10` live** in batch; Strategy B `9/10` pre-fix, **`10/10`** verified in regression suite. **Outcome:** **PASS (Regression Verified)**.

#### SCENARIO-07 — Small Business Management SaaS (`Estonia` → Southeast Asia / `Indonesia`)
1. **Scenario Number:** `SCENARIO-07` | **Industry:** Cloud Software (`software_and_digital`, `SOFT`).
2. **Product & Origin Market:** *Small Business Management SaaS* (inventory, invoicing, CRM, reporting), origin `Estonia`.
3. **Strategy A Objective & Markets:** Southeast Asian markets (`Estonia` excluded) → `Vietnam`, `Singapore`, `Malaysia` (`34.22s` batch; `9.16s` post-fix).
4. **Strategy B Mandatory Target:** `Indonesia` (`23.40s` batch; `6.92s` post-fix).
5. **Domain, Cultural, Geographic, Segments & Channels:** `product_led_d2c_web` & `b2b_inside_sales_and_partners` (`RECOMMENDED`), `general_retail` (`NOT_RECOMMENDED`). Post-fix `cultural_analyst` gave `MODERATE_COMPATIBILITY` with Bahasa Indonesia localization & UI/onboarding adaptations—zero physical packaging or grocery shelf leakage.
6. **Preservation, Compliance & Pricing:** `no_modification_justified=True`; kept core SaaS workflow modules intact while scoping localization to language packs, payment webhooks, and tax templates. Material options explicitly stated *"Pure cloud/software localization — physical packaging and raw materials are not applicable."* Compliance routed to **`Kominfo (PSE) / Law No. 27/2022 (PDP Law) & Directorate General of Taxes (DJP)`**.
7. **External Sources, Execution & Copilot:** Retrieved `mordorintelligence.com/.../indonesia-digital-software-solutions-market`, `marknteladvisors.com/.../vietnam`, `thereportcubes.com/.../indonesia` (`easexpense.com` Stage-1 India SaaS noted as Stage-1 default quirk). **Post-fix live re-run completed `10/10` (`0` violations)**, and post-fix Copilot Q&A verified `Core software modules / components` & `Subscription pricing and localization cost figures` wording cleanly. **Outcome:** **PASS (Post-Fix Live Verified)**.

#### SCENARIO-08 — Premium Single-Origin Coffee Beans (`Ethiopia` → Global / `India`)
1. **Scenario Number:** `SCENARIO-08` | **Industry:** Agricultural Product / Coffee (`food_and_beverages`).
2. **Product & Origin Market:** *Premium Single-Origin Coffee Beans* (Arabica), origin `Ethiopia`.
3. **Strategy A Objective & Markets:** Global coffee demand (`Ethiopia` excluded) → `United States`, `United Kingdom`, `United Arab Emirates` (`41.45s`).
4. **Strategy B Mandatory Target:** `India` (`35.37s`).
5. **Domain, Channels, Preservation & Compliance:** `general_retail` & `online_d2c` (`RECOMMENDED`), `modern_trade` & `wholesale_distributor` (`CONDITIONAL`). Kept authentic single-origin coffee intact (`Retain original Ethiopia ingredients...`), refused to invent organic certification, routed compliance to `FSSAI & Legal Metrology (India)`.
6. **External Sources, Execution & Outcome:** Retrieved `coherentmarketinsights.com/.../single-origin-coffee-market`, `apps.fas.usda.gov/.../India...pdf`, `velcolegalindia.com/blog/fssai-food-labeling-requirements-2026`. Batch `9/10` pre-fix; verified **`10/10` (`0` violations)** in post-fix regression suite. **Outcome:** **PASS (Regression Verified / Batch Pre-Fix 9/10)**.

#### SCENARIO-09 — Automated Packaging Machine (`Germany` → Global / `India`)
1. **Scenario Number:** `SCENARIO-09` | **Industry:** Industrial Machinery (`industrial_products`).
2. **Product & Origin Market:** *Automated Packaging Machine* (PLC configurable), origin `Germany`.
3. **Strategy A Objective & Markets:** Global manufacturing markets (`Germany` excluded) → `Vietnam`, `United States`, `Indonesia` (`38.10s`).
4. **Strategy B Mandatory Target:** `India` (`28.86s`).
5. **Domain, Channels, Preservation & Compliance:** `b2b_direct_and_industrial_distributors` (`RECOMMENDED`), `general_retail` (`NOT_RECOMMENDED`). Held mechanical modifications until voltage/phase/throughput specs and `BIS / DGFT / Legal Metrology (India)` safety requirements are verified; focused on local commissioning SOPs and spares. Zero B2C FMCG leakage.
6. **External Sources, Execution & Outcome:** Retrieved `en.rongyujixie.com/automatic-packaging-line-buyers-guide...`, `researchandmarkets.com/.../vietnam-packaging-machinery`, `imarcgroup.com/india-packaging-machinery-market`. Batch `9/10` pre-fix; verified **`10/10` (`0` violations)** in post-fix regression suite. **Outcome:** **PASS (Regression Verified / Batch Pre-Fix 9/10)**.

#### SCENARIO-10 — Handcrafted Decorative Ceramic Vase (`Mexico` → Global / `Japan`)
1. **Scenario Number:** `SCENARIO-10` | **Industry:** Handicrafts / Home Decor (`handcrafted_art_and_decor`).
2. **Product & Origin Market:** *Handcrafted Decorative Ceramic Vase* (glazed ceramic), origin `Mexico`.
3. **Strategy A Objective & Markets:** Global markets (`Mexico` excluded) → `United States`, `United Kingdom`, `Singapore` (`35.26s`).
4. **Strategy B Mandatory Target:** `Japan` (`34.02s`).
5. **Domain, Channels, Preservation & Compliance:** `art_galleries_and_design_studios` & `specialty_home_and_gift_retail` (`RECOMMENDED`), `online_d2c` (`CONDITIONAL`), `general_retail` (`NOT_RECOMMENDED`). Kept authentic Mexican glazed ceramic collection intact for collectors, evaluated decorative-only Food Sanitation Act exemption & glaze lead verification under **`Japan Customs & Food Sanitation Act (if food-contact ceramics) / Household Goods Quality Labeling Act`**, zero SaaS/food leakage.
6. **External Sources, Execution & Outcome:** Retrieved `jsceramicart.com`, `fosteringlight.com`, `speegocorp.com/en/import-handicrafts`, `imarcgroup.com/united-states-handicrafts-market`. Batch Strategy B **`10/10` completed (`MODERATE_COMPATIBILITY`)**, Strategy A `9/10` pre-fix; both **`10/10`** verified in post-fix suite. **Outcome:** **PASS (Automated 10/10 + Live Batch)**.

#### SCENARIO-11 — Lightweight Camping Tent (`Australia` → Global / `India`)
1. **Scenario Number:** `SCENARIO-11` | **Industry:** Sports / Outdoor Equipment (`sports_and_outdoor`).
2. **Product & Origin Market:** *Lightweight Camping Tent* (hydrostatic/wind spec unknown), origin `Australia`.
3. **Strategy A Objective & Markets:** Global camping equipment markets (`Australia` excluded) → `United States`, `Japan`, `India` (`37.11s`).
4. **Strategy B Mandatory Target:** `India` (`31.64s`).
5. **Domain, Channels, Preservation & Compliance:** `specialty_outdoor_retail_and_rental` & `online_d2c` (`RECOMMENDED`), `general_retail` (`NOT_RECOMMENDED`). Kept engineering unchanged until waterproof hydrostatic mm, wind rating & climate checks are verified; zero fabricated ratings; compliance routed to `Indian Customs / DGFT / Legal Metrology & GST`.
6. **External Sources, Execution & Outcome:** Retrieved `persistencemarketresearch.com/.../camping-tent-market.asp`, `indexbox.io/store/india-camping-goods-market...`, `kenresearch.com` *(plus a broad weather homepage `weatherapi.com` match on Tavily)*. Batch `9/10` pre-fix; verified **`10/10` (`0` violations)** in post-fix suite. **Outcome:** **PASS (Regression Verified / Batch Pre-Fix 9/10)**.

#### SCENARIO-12 — STEM Robotics Learning Kit (`Finland` → Global / `India`)
1. **Scenario Number:** `SCENARIO-12` | **Industry:** Educational Product / Electronics (`educational_products`).
2. **Product & Origin Market:** *STEM Robotics Learning Kit* (microcontroller modules), origin `Finland`.
3. **Strategy A Objective & Markets:** Global educational kits (`Finland` excluded) → `United Kingdom`, `United Arab Emirates`, `Singapore` (`32.29s`).
4. **Strategy B Mandatory Target:** `India` (`25.54s`).
5. **Domain, Channels, Preservation & Compliance:** `schools_and_stem_institutional_partners` & `online_d2c` (`RECOMMENDED`), `general_retail` (`NOT_RECOMMENDED`). Held engineering modifications until battery/voltage specs, recommended age range, and `BIS / DGFT / Legal Metrology (India)` toy/electronic rules are verified without inventing CBSE/curriculum approvals.
6. **External Sources, Execution & Outcome:** Retrieved `jlabexport.com/blogs/project-based-learning-using-robotics-kits...`, `zbotic.in/stem-robotics-kit-india-best-options...`, `futuremarketreport.com/.../stem-robotics-kits-market`. Batch `9/10` pre-fix; verified **`10/10` (`0` violations)** in post-fix suite. **Outcome:** **PASS (Regression Verified / Batch Pre-Fix 9/10)**.

---

## Chapter 6 — Business Intelligence Quality Analysis & Cross-Industry Audit

Evaluating Prodapt honestly across the 19 required qualitative business-intelligence dimensions:

| Quality Dimension | Observed Performance | What Worked vs. What Still Needs Improvement |
|---|---|---|
| **Domain & Industry Understanding (`15` rulesets)** | **12/12 accuracy** across crafts, spices, furniture, apparel, appliances, skincare, SaaS, coffee, machinery, ceramics, tents & STEM kits. | Clean keyword + RapidFuzz + domain rule classification cleanly separates software, B2B machinery, bulky furniture, and FMCG. |
| **Strategy A Origin Exclusion & Strategy B Preservation** | **12/12 origin exclusion** in Strategy A; **12/12 mandatory lock** (`mandatory_target_preserved=True`) in Strategy B across `India`, `Japan`, `France`, `Indonesia`. | Completely eliminates earlier India-only bias. *Refinement needed:* Stage-1 `product_profiler` still queries `"India"` by default before Stage-2 selects or preserves foreign destinations. |
| **Fair Evaluation Without Forced Adaptation** | `no_modification_justified=True` preserved core products across 10/12 scenarios in batch runs (`SCENARIO-02` & `SCENARIO-10` suggested optional secondary pack/capsule exploration while still retaining original recipes/lines). | Refuses to stereotype cultural motifs (e.g., never forces religious imagery onto secular Chinese stone sculptures or stereotypes Japanese minimalism) and never treats religious demographics as proven purchasing demand. |
| **Channels, Local Materials & Cross-Domain Hygiene** | Post-fix runs achieved **`0` domain violations** across all 12 scenarios (`SaaS` omitted physical packaging; `Machinery` targeted B2B OEMs; `Furniture` excluded convenience corner retail). | Earlier `"Avoid kirana"` phrasing tripped furniture's own regex filter; fixed cleanly in `product_domain_service.py`. |
| **Regulatory Research & Non-Fabrication** | Routed `Japan` (`MHLW`/`CAA`), `France` (`EU 1223/2009` / `ANSM` / `DGCCRF`), `Indonesia` (`Kominfo`/`PDP`/`DJP`), and `India` (`BIS`/`FSSAI`/`Customs`) accurately; marked `compliance_score=None` and `profitability_metrics.available=False` whenever primary proofs or unit COGS were missing. | When KB-A is empty and Tavily returns secondary blogs, system conservatively blocks automated `COMPLIANT` verdicts (`REQUIRES_HUMAN_REVIEW`). Paid/domain-restricted statutory search indexes would improve official `.gov` yield. |
| **Geography, Culture, Competitors & Trends** | Target display languages (`Japanese`, `French`, `Bahasa Indonesia`, `English`, `Hindi`/regional) and currencies resolved accurately; competitor trends derived strictly from retrieved Tavily snippets (never invented share numbers). | Because live free-tier LLMs exhausted midway through the 24-pipeline sweep, `180/219` agent runs relied on structured deterministic fallback prose rather than rich LLM cross-synthesis (`location_recommender` preliminary mode also had generic `"Target market evaluation..."` framing when LLM offline). |

---

## Chapter 7 — External Research & Source Quality Audit (`Tavily` Telemetry)

### 7.1 Live Research Collection Volume Across All 12 Scenarios

Across the 24 live multi-industry pipelines (`12` scenarios × Strategy A + Strategy B) recorded in `audit_12_scenarios_results.json`, Prodapt executed live `Tavily` web searches cleanly alongside KB-independent fallback handling. Across those 24 runs, the audit sampled **`657` external source records** representing **`457` unique normalized URLs**.

```mermaid
flowchart LR
    Query["Agent Research Queries (10 Specialized Roles)"] --> Tavily["Live Tavily Web Search"]
    Query --> KB["Internal Knowledge Bases (KB-A / KB-B)"]
    Tavily --> Clean["URL Normalization & Deduplication (256-entry LRU)"]
    Clean --> Classify["12-Tier Authority + Freshness + Contradiction Tagging"]
    KB --> Merge["Combined Provenance Evidence"]
    Classify --> Merge
    Merge --> Gate{"Statutory Compliance Check?"}
    Gate -- "Only GENERAL_WEB / SOCIAL_MEDIA" --> Warn["Block Automated PASS -> REQUIRES_HUMAN_REVIEW"]
    Gate -- "Primary .gov / Statutory Proof" --> Verified["Eligible for Grounded Regulatory Citation"]
```

#### Sampled External Source Distribution by Agent Role (`audit_12_scenarios_results.json`)

| Agent Key | Sampled Source Records | Observation & Diagnostic Note |
|---|---:|---|
| `location_recommender` | `136` | Broadest retrieval due to candidate country comparison + market-entry screening (`3–6` URLs/destination). |
| `product_profiler` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `geo_intelligence` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `success_analog_advisor` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `creative_modifier` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `visual_adaptation` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `compliance_validator` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `risk_simulator` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `business_growth_optimizer` | `72` | Consistent `3` external records per run (`24 × 3`). |
| `cultural_analyst` | `9` | Only executed in `3`/`24` runs before a fallback `NameError` surfaced in `21` batch runs; fixed post-audit and verified **`6/6` (`10/10` agents)** across `SCENARIO-01`, `SCENARIO-03`, and `SCENARIO-07` in `audit_postfix_3_results.json`. |
| **Total Sampled Records** | **`657`** | **`457` unique URLs** across `24` live pipeline runs. |

### 7.2 Authority Tier, Source Quality & Freshness Classification

Running real multi-industry queries against the public web confirmed that high URL counts do **not** equal regulatory or analytical authority:

| Dimension | Recorded Taxonomy Breakdown (`657` Sampled Records) | Observed Share | Engineering & Business Interpretation |
|---|---|---:|---|
| **Authority Category** | `GENERAL_WEB`: `546` | `83.1%` | Majority of broad web search matches are generic blogs, vendor posts, market overviews, and portals. |
| | `SOCIAL_MEDIA`: `57` | `8.7%` | Reddit, Quora, social forums, and community threads flagged as unverified social commentary. |
| | `INDUSTRY_RESEARCH`: `28` | `4.3%` | Market research firms and domain trade directories. |
| | `OFFICIAL_COMPANY`: `10` | `1.5%` | Primary vendor or SaaS platform documentation domains. |
| | `COMMERCIAL_INFORMATION`: `9` | `1.4%` | Commercial pricing/marketplace or B2B catalog pages. |
| | `OFFICIAL_GOVERNMENT`: `4` | `0.6%` | Official national ministries/government portals. |
| | `OFFICIAL_REGULATORY`: `2` | `0.3%` | Dedicated regulatory enforcement agencies. |
| | `ACADEMIC_RESEARCH`: `1` | `0.15%` | Academic / scholarly institution publication. |
| | `OFFICIAL_STANDARDS_BODY` / `REPUTABLE_NEWS` / `PROFESSIONAL_ASSOCIATION` / `UNKNOWN`: `0` | `0.0%` | Zero sampled hits fell into these four buckets during this 24-run sweep. |
| **Quality Label** | `LOW`: `555` | `84.5%` | Secondary/generic web evidence capped strictly below compliance trust thresholds. |
| | `UNVERIFIED`: `57` | `8.7%` | Social-media or uncorroborated forum commentary. |
| | `MEDIUM`: `45` | `6.8%` | Industry research, official company docs, or commercial information portals. |
| | `HIGH`: `0` | `0.0%` | Zero sampled sources qualified for `HIGH` in this uncurated free-tier search batch (`OFFICIAL_GOVERNMENT`/`OFFICIAL_REGULATORY` hits still require high corroboration/publication-date verification). |
| **Freshness Status** | `UNKNOWN_DATE`: `657` | `100.0%` | Public Tavily snippets returned without standardized publication dates; system labels honesty (`UNKNOWN_DATE`) rather than fabricating timestamps. |
| **Contradiction Detection** | `12` agent runs flagged | — | Cross-source disagreements (conflicting price bands, regulations, or claims) surfaced transparently to reviewers. |

### 7.3 Five Critical Source-Quality Distinctions Enforced by Prodapt

1. **Source Count vs. Source Quality:** Retrieving `457` unique URLs demonstrates reach, not accuracy. Because `84.5%` (`555`/`657`) scored `LOW` and `8.7%` (`57`/`657`) scored `UNVERIFIED`, Prodapt enforces domain trust grading rather than trusting URL volume.
2. **Source Freshness vs. Undated Web Results:** Every external record lacking an explicit verifiable timestamp stays flagged `UNKNOWN_DATE` (`657`/`657` in this sweep) so time-sensitive tariff or tax guidance is never presented as guaranteed current law.
3. **KB Independence vs. KB Enrichment:** Agents no longer short-circuit to `INSUFFICIENT_EVIDENCE` solely because `KB-A` or `KB-B` holds zero user PDFs. Internal KBs remain high-precision enrichment layers rather than single points of failure.
4. **Regulatory Source Authority vs. General Blogs:** Generic articles never unlock an automated `COMPLIANT` stamp in `compliance_validator`. When only `GENERAL_WEB` / `SOCIAL_MEDIA` evidence exists without official primary texts, compliance downgrades cleanly to `REQUIRES_HUMAN_REVIEW` / `INSUFFICIENT_EVIDENCE` with `compliance_score=None`.
5. **Research Retrieval vs. Analysis Reliability:** High external retrieval coverage (`72–136` records/role) strengthens market context, yet overall report prose depth remains capped whenever downstream LLM synthesis is rate-limited into deterministic fallback.

---

## Chapter 8 — Ten-Agent Execution, Provenance Taxonomy & AI Copilot Reliability

### 8.1 Provenance Status Taxonomy (Mandatory Transparency Definitions)

To prevent misrepresenting deterministic rules or failed LLM calls as live generative AI reasoning, Prodapt exposes explicit provenance markers across pipeline outputs:

| Execution Provenance Label | Exact Technical & Operational Meaning | Financial / Legal Fabrication Risk |
|---|---|---|
| **`LLM_GENERATED` / `AI_GROUNDED`** | Live primary (`Gemini`) or fallback (`Groq`) LLM succeeded and returned schema-valid structured JSON grounded in retrieved KB + external evidence (`llm_used=True`). | Low when paired with strict schema validation and citation checks; prompts forbid inventing unverified metrics. |
| **`LLM_WITH_DETERMINISTIC_FALLBACK`** | Stage or run attempted live LLM inference and fell back mid-pipeline (e.g., partial upstream LLM nodes + downstream deterministic nodes after hitting `429` TPM/RPD caps). | Preserves factual accuracy; downstream nodes remain honest and flag degraded synthesis provenance. |
| **`DETERMINISTIC_FALLBACK`** | LLM call failed or tripped quota/timeout cooldown (`LLMServiceError`), triggering the agent's structured deterministic synthesizer populated directly from domain rulesets and retrieved facts (`llm_used=False`). | Zero invented claims; prose is templated and visibly marks unavailable fields (`None` / `available=False`). |
| **`RULE_BASED`** | Deterministic classifier/scorer outputs that do not depend on generative AI (e.g., `15`-industry `product_domain_service` channel classification, Strategy A origin exclusion, Strategy B country lock, authority/quality grading). | Zero stochastic variance; behavior verified deterministically by unit tests. |
| **`INSUFFICIENT_EVIDENCE`** | Neither internal KB nor external Tavily/statutory evidence satisfied minimum factual thresholds; agent refuses to manufacture speculative market claims or legal compliance verdicts. | Eliminates false confidence; shifts unverified decisions to explicit user verification steps. |

### 8.2 Ten-Agent Execution Telemetry & Unit Test Coverage

In `audit_12_scenarios_results.json` (executed sequentially under real free-tier Gemini + Groq accounts without paid upgrades), the 12-scenario × 2-strategy batch recorded **`219` completed agent executions** (`39` `AI_GROUNDED` with `llm_used=True`, `180` `DETERMINISTIC_FALLBACK`) plus `21` pre-fix `cultural_analyst` failures (resolved immediately after the audit and verified **`10/10` live across `6/6` runs** on `SCENARIO-01`, `SCENARIO-03`, and `SCENARIO-07` in `audit_postfix_3_results.json`):

| # | Agent Identifier & Role | Stage | Dedicated Unit Tests | Batch Execution (`AI_GROUNDED` / `DETERMINISTIC_FALLBACK`) | Post-Fix Live Verification & Behavioral Notes |
|---|---|---|---|---|---|
| **1** | `product_profiler` | 1 | [`test_product_profiler_agent.py`](file:///C:/dev/prodapt/backend/tests/test_product_profiler_agent.py) (`5`) | `5` / `19` | Accurately profiles manual, multimodal, and URL-extracted product specs; `SCENARIO-01..12` unified context preserved `custom_attributes`. *Note:* Stage-1 query seed still checks `"India"` prior to Stage-2 market selection. |
| **2** | `location_recommender` | 2 | [`test_location_recommender_agent.py`](file:///C:/dev/prodapt/backend/tests/test_location_recommender_agent.py) (`5`) | `5` / `19` | `12/12` Strategy A origin exclusion and `12/12` Strategy B `mandatory_target_preserved=True`. Uses fallback generic text (`"Target market evaluation..."`) when LLM quota exhausts. |
| **3** | `cultural_analyst` | 3 | [`test_cultural_analyst_agent.py`](file:///C:/dev/prodapt/backend/tests/test_cultural_analyst_agent.py) (`5`) | `3` / `0` *(21 pre-fix failed; **fixed**)* | Batch revealed missing name import on fallback path; fixed immediately and verified **`6/6` clean (`MODERATE_COMPATIBILITY`)** across `SCENARIO-01, 03, 07` (`audit_postfix_3_results.json`). |
| **4** | `geo_intelligence` | 3 | [`test_geo_intelligence_agent.py`](file:///C:/dev/prodapt/backend/tests/test_geo_intelligence_agent.py) (`5`) | `3` / `21` | Resolves OSM/Leaflet coordinates, target languages (`Japanese`, `French`, `Bahasa Indonesia`, `English`), and non-fabricated regional infrastructure context. |
| **5** | `success_analog_advisor` | 3 | [`test_success_analog_advisor_agent.py`](file:///C:/dev/prodapt/backend/tests/test_success_analog_advisor_agent.py) (`4`) | `4` / `20` | Retrieves market analogs independently of empty KB-A/KB-B results without falling into `INSUFFICIENT_EVIDENCE` prematurely. |
| **6** | `creative_modifier` | 4 | [`test_creative_modifier_agent.py`](file:///C:/dev/prodapt/backend/tests/test_creative_modifier_agent.py) (`3`) | `2` / `22` | Honors `no_modification_justified=True` across `10/12` scenarios when core product integrity fits market directly; avoids SaaS/machinery physical-craft clichés. |
| **7** | `visual_adaptation` | 4 | [`test_visual_adaptation_agent.py`](file:///C:/dev/prodapt/backend/tests/test_visual_adaptation_agent.py) (`9`) | `2` / `22` | Separates digital UI/documentation adaptation (SaaS, Robotics) from FMCG/craft packaging adaptation; omits packaging claims on pure software runs. |
| **8** | `compliance_validator` | 4 | [`test_compliance_validator_agent.py`](file:///C:/dev/prodapt/backend/tests/test_compliance_validator_agent.py) (`3`) | `5` / `19` | Enforces authority gate across EU, Japan, Indonesia, and India customs/standards; sets `compliance_score=None` unless primary statutory evidence exists. |
| **9** | `risk_simulator` | 5 | [`test_risk_simulator_agent.py`](file:///C:/dev/prodapt/backend/tests/test_risk_simulator_agent.py) (`8`) | `4` / `20` | Quantifies logistics/FX/tariff exposure conservatively; forbids fabricated financial sensitivity curves when COGS/pricing inputs are unprovided. |
| **10** | `business_growth_optimizer` | 6 | [`test_business_growth_optimizer_agent.py`](file:///C:/dev/prodapt/backend/tests/test_business_growth_optimizer_agent.py) (`4`) | `6` / `18` | Generates Strategy A/B entry roadmap and recommended vs. rejected channels; marks `profitability_metrics.available=False` when COGS/price are missing. |

### 8.3 AI Copilot Architecture & Reliability (Separate Post-Pipeline Assistant)

Prodapt's **AI Copilot is strictly an interactive post-analysis Q&A and citation layer — not an 11th LangGraph domain agent**. Its verification profile spans both automated tests and live conversational audits:
- **Automated Verification:** [`test_phase12_copilot.py`](file:///C:/dev/prodapt/backend/tests/test_phase12_copilot.py) (**11** tests), `CopilotPage.test.jsx` (**3** frontend tests), plus **1** dedicated SaaS multi-category Q&A test inside [`test_real_world_12_scenarios.py`](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py).
- **Live SSE & Multi-Turn Verification:** Verified live streaming in Chrome (`~8s` SSE response in `PRODAPT_END_TO_END_ACCEPTANCE_REPORT.md`), **`4` batch sessions (`28` Q&A turns)** during the 12-scenario audit, and **`3` post-fix sessions (`21` Q&A turns)** across `SCENARIO-01`, `SCENARIO-03`, and `SCENARIO-07`.
- **Quota-Exhausted Honesty:** During post-fix stress tests when both free LLM tiers were exhausted, all `21` Q&A turns returned `llm_unavailable_fallback` using grounded workspace findings (returning distinct channel/source citations `cits=3` on cost/source questions instead of identical hardcoded boilerplate). Earlier canned `"1. ... 2. ... 3. ..."` template strings were permanently eliminated.

---

## Chapter 9 — Free-Tier Resource Limitations & Demonstration Safeguards

All live testing through `2026-12-05` ran solely on **unpaid developer / free-tier API quotas and local host hardware**. Directly observed constraints explain every intermittent live degradation without resorting to guesswork:

| Resource / Service | Exact Configured Constraint / Observed Limit | Directly Observed Failure Signature | Real Impact on Live Testing & Demonstrations | Built-In Application Mitigation |
|---|---|---|---|---|
| **Primary LLM (`Google Gemini`)** | Free-tier daily project cap observed on configured `gemini-4-hydrogen` (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, **`limit: 20`** requests/day). | HTTP `429 RESOURCE_EXHAUSTED` with `retryDelay` values of **`~63,000–64,000s` (`~17.5 hours`)** once daily `20`-request allowance is reached. | A single full 10-agent analysis (plus product/Copilot calls) consumes roughly half to one full daily quota allocation; running 2+ back-to-back scenarios exhausts Gemini for the rest of the UTC day. | Immediate failover to `groq` (`app/llm.py` circuit cooldown avoids pointless retries on exhausted RPD keys). |
| **Fallback LLM (`Groq`)** | Observed `openai/gpt-oss-120b` free-tier token-per-minute ceiling (**`Limit: 8000` TPM**). | HTTP `429 rate_limit_exceeded` (e.g., `Used 6035, Requested 2631`, wait `4.995s`; `Used 6920, Requested 3381`, wait `17.2575s`). | Parallel Stages `3` and `4` (`cultural_analyst` + `geo_intelligence` + `success_analog_advisor`, then `creative_modifier` + `visual_adaptation` + `compliance_validator`) fire concurrent ~2.5k–3.5k token prompts that collide immediately against the `8,000` TPM ceiling. | `max_retries=0` removes ~28s `httpx` retry hangs; instant clean fallback to `DETERMINISTIC_FALLBACK` (`llm_used=False`). |
| **Multimodal Vision (`Product Asset Image`)** | Dependent on Gemini multimodal/vision quota (`generate_structured_from_image`). | Observed **`429` quota exhaustion** (`UNSUPPORTED_VISION` honest state in Dec 4–5 live product upload tests). | Raster/label PNG/JPG uploads cannot extract visual text/layout automatically once Gemini daily quota (`20 RPD`) is depleted. | System switches transparently to `UNSUPPORTED_VISION`, allowing manual entry + PDF document extraction without crashing. |
| **External Search (`Tavily`)** | Free-tier monthly search request pool & snippet depth (returns general web snippets without guaranteed full-page primary law scraping). | In the 24-run batch, `657` sampled records were **`83.1% GENERAL_WEB`**, **`8.7% SOCIAL_MEDIA`**, **`0% HIGH` quality**, **`100% UNKNOWN_DATE`**. | Regulatory agents frequently receive secondary commentary instead of dated official ministry decrees; continuous uncached testing consumes search quota quickly. | 256-entry in-memory LRU cache (`1,800s` TTL) + strict authority filtering that blocks `LOW`/`UNVERIFIED` sources from auto-passing legal compliance. |
| **Celery & Local Execution Host** | Local Windows workstation running `celery --pool=solo` (`1` worker process), PostgreSQL 16 + PostGIS, Redis, FastAPI, and Vite concurrently. | Single-job serial queue (`solo` pool required for Windows compatibility); `307`-style timeouts do not occur, but heavy multi-user concurrency cannot execute simultaneously on one worker. | Two academic/reviewer live jobs queued simultaneously run sequentially rather than across multi-worker OS forks. | Ideal for single-user interactive academic demos; Postgres session locks isolate intra-graph parallel async fan-outs cleanly. |
| **Mapping & Reverse Geocoding (`OSM` + `Nominatim`)** | Public community OpenStreetMap tiles & `Nominatim` fair-use rate limits (`1 req/sec` informal guideline). | Uncached high-frequency automated scraping risks transient rate throttling (`429`/`503`). | Interactive human clicks (`1` click per workflow) succeed reliably; automated headless stress loops must avoid rapid `Nominatim` hammering. | Clean client-side manual selection + coordinate caching inside `Strategy A/B` workspaces. |

---

## Chapter 10 — Paid-Resource Capability Analysis (Non-Purchased Assessment)

> [!IMPORTANT]
> **Evaluation Disclaimer:** Prodapt **has NOT been tested against purchased commercial/paid API keys, enterprise databases, or cloud GPU/worker tiers**. Every point below is an **honest architectural capability assessment** strictly separated between verified code paths (`IMPLEMENTED_BUT_QUOTA_LIMITED`) and external dependencies not yet integrated.

### Section A — Paid or Higher-Capacity LLM Tiers
- **What changes in Prodapt immediately (`No code rewrite needed`):** Removing the `20` RPD ceiling on Gemini or upgrading past `8,000` TPM on Groq allows Stages `1–6` across multiple consecutive Strategy A + B runs to stay **`AI_GROUNDED`** (`llm_used=True`) instead of dropping to `DETERMINISTIC_FALLBACK` (`180/219` in the batch).
- **Expected functional benefit:** Multi-turn AI Copilot synthesis avoids `llm_unavailable_fallback` mode; richer cross-agent narrative synthesis (`cultural_analyst` + `creative_modifier` + `business_growth_optimizer`) completes reliably under concurrent LangGraph fan-outs without TPM `429` spikes.
- **Concrete note on costs/quotas:** Specific provider pricing and paid TPM/RPD tiers vary by vendor plan, model ID, billing region, and account status — no static dollar price or unverified throughput figure is fabricated here.

### Section B — Paid Multimodal Vision & Document OCR Tiers
- **What changes in Prodapt:** Paid multimodal endpoints (higher Gemini Vision RPD/RPM limits) allow `generate_structured_from_image` to inspect packaging labels, nutrition panels, and design artwork reliably without returning `UNSUPPORTED_VISION`.
- **Where application improvement is still needed:** Complex scanned multi-column legal PDFs or curved bottle labels still benefit from dedicated OCR pre-processing pipelines if raw PDF text (`pypdf`) yields sparse tokens.

### Section C — Paid / Higher-Capacity External Search & Curated Domain Indexes
- **What changes in Prodapt:** Higher Tavily API credits prevent batch exhaustion during large multi-country candidate evaluations, and curated domain-filtered search scopes (`include_domains` targeting `.gov`, `.europa.eu`, `.go.jp`, standards bodies) can shift retrieval away from `83.1% GENERAL_WEB`.
- **Remaining gap:** Higher call limits alone do **not** guarantee primary regulatory pages include parseable publication timestamps (`UNKNOWN_DATE`) unless domain-specific official regulatory feeds or statutory registries are integrated.

### Section D — Paid Cloud Infrastructure & Distributed Worker Scaling
- **What changes in Prodapt:** Moving from Windows local Docker + single Celery `--pool=solo` worker to Linux container infrastructure with multi-worker Celery (`prefork`), managed PostgreSQL + PostGIS, managed Redis, and automated TLS reverse proxies enables concurrent multi-user analyses, higher job throughput, and automated database backups.
- **Already production-ready in code:** Prodapt already enforces `validate_production_configuration()` (blocking weak secrets/CORS/DEBUG in `ENVIRONMENT=production`), HSTS, `CSRF`, `owner_id` scoping, and Postgres session locking (`pipeline_runner`).

### Section E — Paid Geolocation, Trade & Commerce APIs
- **What changes in Prodapt:** Dedicated commercial geocoding/Tile providers (e.g., paid Mapbox/MapTiler/OSM enterprise tiles) eliminate `Nominatim` fair-use throttling under concurrent multi-user load. Optional trade/tariff APIs (WTO/HS-code databases, customs duty calculators) could replace rough heuristic range gaps with exact Harmonized System tariff schedules.

### Section F — What Paid Resources Do **NOT** Automatically Solve

Upgrading billing tiers or buying higher token quotas will **never** automatically eliminate the following root weaknesses:
1. **Incorrect business assumptions or missing user product details** (e.g., absent unit COGS, retail price, weight, materials, or target segment in user inputs — `profitability_metrics.available` stays `False` regardless of model size).
2. **Poor-quality or generic public web results** retrieved from open web search (`GENERAL_WEB` / `SOCIAL_MEDIA` SEO blogs cannot become primary statutory law just because a stronger LLM reads them).
3. **Missing official regulatory texts or dated publications** (if an agency's regulation snippet omits a publication date, `UNKNOWN_DATE` persists under any LLM tier).
4. **True market data gaps** (private retail shelf margins, unpublished distributor discounts, proprietary Nielsen/Euromonitor figures not present in public indexes).
5. **LLM reasoning mistakes or over-confident phrasing** (models require Prodapt's strict deterministic guards, schema validators, and `compliance_score=None` blocks to prevent plausible-sounding fabrication).
6. **Application code defects & architectural omissions** (for example: un-isolated citation lookup endpoints, Stage-1 `"India"` research bias before Stage-2 destination lock, `client-side` multi-step wizard refresh loss, or `compliance_validator` requiring code/feed improvements).
7. **Security misconfigurations & missing human legal review** (no LLM — free or paid — substitutes for certified local customs brokers, food/cosmetic safety assessors, or intellectual property counsel).

---

## Chapter 11 — Free vs. Paid Capability Comparison Matrix (21 Dimensions)

Every row below uses strictly one of the seven standardized status labels:
- `VERIFIED_FREE_TIER`
- `IMPLEMENTED_BUT_QUOTA_LIMITED`
- `POTENTIAL_WITH_HIGHER_CAPACITY`
- `REQUIRES_APPLICATION_IMPROVEMENT`
- `REQUIRES_BETTER_DATA`
- `NOT_VERIFIED`
- `NOT_APPLICABLE`

| # | Capability / Dimension | Current Free-Tier Verified Behavior | Potential Higher-Capacity / Paid Resource Impact | Mandatory Status Label |
|---|---|---|---|---|
| **1** | **Authentication, CSRF & Tenant Scoping** | Full `scrypt` auth, HTTP-only sessions, CSRF origin checks, `owner_id` multi-tenant isolation verified across unit + live tests. | Same application security model; zero API quota dependency. | `VERIFIED_FREE_TIER` |
| **2** | **Flexible Product Profiling (Manual + Doc + Mixed)** | Manual forms, PDF/TXT/DOCX `[Page N]` extraction, manual precedence, unlimited `custom_attributes`, `9`/`9` core + mixed verification. | More consistent AI attribute enrichment across long spec catalogs when Gemini/Groq avoid `429` caps. | `VERIFIED_FREE_TIER` |
| **3** | **Multimodal Product Image / Label Vision** | Tested path converts clean failure into `UNSUPPORTED_VISION` on `429` quota exhaustion (Dec 4–5 live upload check). | Paid Gemini Vision quota unlocks automatic image OCR & label attribute extraction immediately via existing code. | `IMPLEMENTED_BUT_QUOTA_LIMITED` |
| **4** | **Domain Classification & Strategy A/B Rules** | `15` rulesets (`product_domain_service`), `12/12` Strategy A origin exclusion, `12/12` Strategy B preservation (`0` violations post-fix). | Deterministic/rule-based logic; works identically on free tier without paid tokens. | `VERIFIED_FREE_TIER` |
| **5** | **Single Live Pipeline End-to-End Execution** | Completed `10/10` live pipeline (`job 8242b353`, `102.90s`; `SCENARIO-01, 03, 07` post-fix `6/6`) when daily Gemini/Groq burst allows. | Higher RPM/TPM sustains `AI_GROUNDED` output across all 10 agents instead of partial deterministic fallback. | `IMPLEMENTED_BUT_QUOTA_LIMITED` |
| **6** | **Consecutive Multi-Scenario Batch (`10+` Runs)** | Hit Gemini `20` RPD and Groq `8,000` TPM (`180`/`219` agent runs degraded to `DETERMINISTIC_FALLBACK`). | Higher TPM/RPD quotas keep batch pipelines consistently in `AI_GROUNDED` mode. | `POTENTIAL_WITH_HIGHER_CAPACITY` |
| **7** | **Stage-1 Product Profiler Target Awareness** | Stage-1 external research seed currently checks `"India"` even when Strategy B specifies `Japan`/`France`/`Indonesia`. | Paid LLM tokens do not alter hardcoded query seeding; requires backend prompt/state update. | `REQUIRES_APPLICATION_IMPROVEMENT` |
| **8** | **Live Tavily External Research Connectivity** | `657` sampled records (`457` unique URLs) retrieved across all 10 agent roles independently of empty KBs. | Higher query allowance enables broader multi-country candidate expansion without quota exhaustion. | `VERIFIED_FREE_TIER` |
| **9** | **Primary Statutory & Regulatory Hit Rate** | Public search batch yielded `0.9%` (`6`/`657`) `OFFICIAL_GOVERNMENT` / `OFFICIAL_REGULATORY` and `0%` `HIGH` quality scores. | Requires domain-restricted government/statutory search feeds & curated compliance databases, not merely higher word limits. | `REQUIRES_BETTER_DATA` |
| **10** | **External Source Freshness Verification (`Date` Parsing)** | `100%` (`657`/`657`) marked `UNKNOWN_DATE` in 24-run sweep due to undated search result snippets. | Requires upstream structured date metadata / official RSS/API registries + parser enhancements. | `REQUIRES_BETTER_DATA` |
| **11** | **Non-Fabricated Profitability & Financial Modeling** | Marks `profitability_metrics.available=False` when COGS/price are missing; refuses invented margins. | Requires user-supplied unit economics or verified trade tariff datasets — paid LLMs must still not fabricate numbers. | `REQUIRES_BETTER_DATA` |
| **12** | **AI Copilot Multi-Turn Streaming & Citations** | Verified `~8s` live Chrome SSE streaming + workspace citations; falls back cleanly (`llm_unavailable_fallback`) when quota depleted. | Paid TPM/RPD enables sustained unthrottled live conversational synthesis across back-to-back sessions. | `IMPLEMENTED_BUT_QUOTA_LIMITED` |
| **13** | **Internal Private Knowledge Base (KB-A / KB-B) RAG** | Hybrid `BM25Okapi` + `RapidFuzz` + SHA-256 deduplication + private `owner_id` scoping (`80.7–83.9ms` uploads) verified free tier. | Optional paid dense vector embeddings could complement lexical/fuzzy retrieval; current RAG works offline. | `VERIFIED_FREE_TIER` |
| **14** | **Citation-by-ID Cross-Tenant Access Control** | Audit flagged `GET /api/knowledge/citations/{id}` lacks an explicit KB ownership check when IDs are guessed. | Paid cloud security WAFs do not replace missing endpoint-level `owner_id` authorization checks. | `REQUIRES_APPLICATION_IMPROVEMENT` |
| **15** | **17-Section Playbook & ReportLab A4 PDF Export** | Synthesized live in `237.5ms`; `32,956 B` to `48,404 B` (18-page) traceable PDF verified cleanly. | Deterministic backend rendering (`ReportLab`); works fully without paid compute. | `VERIFIED_FREE_TIER` |
| **16** | **Interactive OpenStreetMap & Leaflet Selection** | Live browser pin click, reverse geocoding, Strategy A/B comparison & mobile responsiveness verified. | Works on free tier for interactive demos; enterprise map tile/geocoder SLA needed only at high public scale. | `VERIFIED_FREE_TIER` |
| **17** | **Multi-User Concurrent Job Queue Throughput** | Windows development runtime uses single-process `celery --pool=solo`; concurrent jobs serialize behind 1 worker. | Linux Docker/cloud multi-worker `prefork` Celery + managed Redis/Postgres unlocks parallel user jobs. | `POTENTIAL_WITH_HIGHER_CAPACITY` |
| **18** | **Multilingual Real-World Native Market Validation** | Target language tags & localized strategies generated cleanly; native speakers have not manually audited translated cultural copy. | Higher LLM capacity improves idiom fluency, yet human native-speaker QA remains unverified. | `NOT_VERIFIED` |
| **19** | **Post-Brand UI Visual Regression on Latest Diff (`Dec 5`)** | 5-viewport layout sweep passed earlier on `Dec 5`, while final Dec 5 intelligence UI live browser check was stopped early by user prompt (`142` Vitest tests passed). | Re-running full Playwright browser walkthrough covers final channel-card UI end-to-end. | `NOT_VERIFIED` |
| **20** | **Production TLS, Automated Backups & Sentry Alerts** | Production startup guardrails (`validate_production_configuration()`), Sentry hooks, HSTS & `/api/ready` implemented & tested. | Managed cloud load balancers, PostgreSQL automated backups, and paid APM plans turn hooks into live operations. | `POTENTIAL_WITH_HIGHER_CAPACITY` |
| **21** | **Autonomous Legal / Customs Sign-Off Without Counsel** | Blocked intentionally by architecture (`REQUIRES_HUMAN_REVIEW`, legal disclaimers). | Paid AI tools cannot assume statutory fiduciary or customs brokerage legal liability. | `NOT_APPLICABLE` |

---

## Chapter 12 — Observed Performance Measurements & Cost-Estimation Methodology

### 12.1 Directly Recorded Latency & Artifact Telemetry

All timings and byte sizes below come strictly from directly logged executions — no extrapolated cloud latencies or synthetic SLA estimates are included:

| Measurement Scope | Exact Target / Identifier | Observed Latency / Metric | Notes & Limiting Factor |
|---|---|---|---|
| **Backend Automated Suite (`2026-12-05`)** | `pytest` (`344` tests across `36` files) | **`81.63s`** (`0` failed, `0` skipped) | Uses isolated SQLite `StaticPool` DB + mocked external APIs; `1,285` deprecation warnings. |
| **Frontend Static & Production Build (`2026-12-05`)** | `oxlint` (`npm run lint`) / `vite build` | **`215ms`** (`0` errors, `32` warnings) / **`2.31s`** (`2,336` modules) | Outputs **`2,706.08 kB`** main chunk (`dist/assets/index-C04shLi6.js`); chunk splitting recommended. |
| **Live Full E2E Job (`2026-12-04`)** | `job 8242b353` (Gemini → Groq `10/10`) | **`102.90s`** | Measured after eliminating `~28s` `httpx` retry stall (`max_retries=0`); includes Celery queue + live Tavily + Groq calls. |
| **Short Live E2E / Sub-Operations (`2026-12-04`)** | Job `ad3eb45e` / `kb_upload_a` / `kb_upload_b` / `User A register` / `Playbook synth` | **`4,072.5ms`** / **`83.9ms`** / **`80.7ms`** / **`167.2ms`** / **`237.5ms`** | Local Postgres/PostGIS + Redis + Python ReportLab PDF output (**`32,956` bytes**; `48,404` bytes for 18-page Dec 5 E2E PDF). |
| **Live AI Copilot Streaming (`2026-12-04`)** | Chrome SSE Q&A stream | **`~8s`** | Single live turn streamed over `/api/copilot/...` SSE while Groq TPM headroom remained available. |
| **12-Scenario Batch Strategy A (`SCENARIO-01..12`)** | Full Strategy A pipeline batch (`Tavily` live + Gemini/Groq/Fallback) | **`20.52s` – `41.45s`** | `AI_GROUNDED` segments plus real Tavily HTTP lookups take `~20–41s`; fallback-only segments drop closer to search-bound timings. |
| **12-Scenario Batch Strategy B (`SCENARIO-01..12`)** | Strategy B mandatory-target batch | **`5.38s` – `35.37s`** | Faster (`~5–7s`) once LLM cooldown trips to `DETERMINISTIC_FALLBACK` and Tavily LRU cache warms repeated queries. |
| **Post-Fix Live Verification (`audit_postfix_3_results.json`)** | `SCENARIO-01`, `SCENARIO-03`, `SCENARIO-07` (A + B) | `S-01` (`41.02s`/`5.79s`), `S-03` (`8.49s`/`6.06s`), `S-07` (`9.16s`/`6.92s`) | Confirms `10/10` execution cleanly across live Strategy A and B workflows after `cultural_analyst` fix. |

### 12.2 Honest Cost-Estimation Methodology (No Fabricated Pricing)

Because external provider token prices, search credit bundles, and cloud compute tariffs depend on vendor pricing schedules, active promotional credits, region, and selected model tiers, this report does **not** fabricate fixed monthly dollar estimates. Instead, technical evaluators can compute real deployment cost from four directly measurable application telemetry variables:

$$\text{Run Cost} = \sum (\text{LLM Calls} \times \text{Tokens}_{\text{in/out}} \times r_{\text{model}}) + (\text{Tavily Queries}_{\text{uncached}} \times r_{\text{search}}) + \text{Vision Calls} + \text{Infra}_{\text{fixed}}$$

1. **LLM Call & Token Driver (`app/llm.py`):** One full `10`-agent analysis executes `product_profiler` extraction plus up to `10` agent synthesis calls (each sending ~`2,600`–`3,400` prompt tokens when internal KB + Tavily snippets are attached, as directly observed in Groq `429` telemetry), plus `1` call per interactive Copilot Q&A turn.
2. **External Research Driver:** Fresh uncached country evaluations trigger role-scoped Tavily calls; repeated runs sharing `(agent_role, query)` within `1,800s` hit the `256`-entry in-memory LRU cache at zero incremental search credit cost.
3. **Multimodal Vision Driver:** Invoked only when users upload raster packaging/product images (Strategy bypasses vision calls cleanly on text/manual/PDF-only flows).
4. **Infrastructure Driver:** All local academic evaluation runs cost **$0 in cloud hosting fees** because PostgreSQL 16 + PostGIS 3.4, Redis 7, Celery `solo`, FastAPI, and Vite execute inside local Docker containers and host processes.

---

## Chapter 13 — Defects, Root Causes, Fixes & Regression History

Every major defect surfaced across static analysis, live browser runs, and multi-industry sweeps is documented below with its root cause and verified status:

| Subsystem | Observed Defect / Incident | Root Cause | Implemented Fix | Regression Verification Status |
|---|---|---|---|---|
| **LLM Failover & Timeout Handling** | Live E2E runs stalled `~28s` per rate-limited Groq attempt before falling back. | Default `httpx`/SDK retry backoff re-attempted `429` responses synchronously inside async LangGraph nodes. | Configured `max_retries=0` on fallback Groq calls + circuit cooldown tracking so exhausted providers immediately yield cleanly. | **Resolved** (`102.90s` live `10/10` E2E run; verified in `test_llm.py` & `test_llm_service.py`). |
| **Cultural Analyst Fallback Path** | `21/24` initial 12-scenario batch runs failed at `cultural_analyst` during quota fallback. | Missing helper/symbol import (`NameError`) surfaced exclusively inside the `DETERMINISTIC_FALLBACK` branch when upstream LLMs tripped `429`. | Fixed symbol definition and added fallback parity assertions. | **Resolved** (`6/6` Strategy A+B live runs on `SCENARIO-01, 03, 07`; `test_cultural_analyst_agent.py` + `test_real_world_12_scenarios.py`). |
| **Business Growth Schema Access** | Fallback failure raised `AttributeError` on `BusinessGrowthOptimizerInput`. | Deterministic fallback read an attribute expecting a prior schema field structure. | Aligned deterministic synthesizer field access safely (`getattr`/schema normalization). | **Resolved** (`test_business_growth_optimizer_agent.py` + `test_real_world_12_scenarios.py` pass). |
| **KB-Empty Agent Short-Circuit** | `Cultural Analyst`, `Geo-Intelligence`, and `Success-Analog Advisor` emitted `INSUFFICIENT_EVIDENCE` when `KB-A`/`KB-B` returned `0` chunks. | Conditional guard aborted agent workflow immediately after empty internal vector/BM25 retrieval before running Tavily. | Decoupled internal KB retrieval from external Tavily gate across all 10 agents (`PRODAPT_EXTERNAL_RESEARCH_ARCHITECTURE_REPORT.md`). | **Resolved** (`13/13` `test_external_research_architecture.py` tests pass). |
| **Cross-Domain Channel Keyword Leakage** | `"Avoid kirana..."` text in Furniture output falsely matched negative FMCG/kirana checks. | Naive negative phrasing `"Avoid <blocked_channel>"` placed banned tokens directly into output text audited by regression scanners. | Normalized `NOT_RECOMMENDED` structured channel cards cleanly in `product_domain_service` without echoing banned slang into positive prose. | **Resolved** (`0` cross-domain violations across all `12` industries in `test_real_world_12_scenarios.py`). |
| **Copilot Fallback Repetition** | Quota-exhausted Copilot repeated generic `"1. ... 2. ... 3. ..."` template strings identically across turns. | Single static fallback string disregarded distinct user prompts (`pricing`, `channels`, `sources`) and workspace citations. | Replaced static boilerplate with intent-aware workspace synthesis citing saved agent artifacts & external URLs (`cits=3`). | **Resolved** (`21/21` post-fix Q&A turns distinct + `test_phase12_copilot.py`). |
| **Parallel Graph DB Session Collision** | Concurrent Stage `3` / Stage `4` LangGraph fan-outs raised SQLAlchemy async/session state errors. | Shared SQLAlchemy `Session` mutated simultaneously inside parallel node calls. | Scoped isolated short-lived per-node DB commits protected by synchronization locks in pipeline runner. | **Resolved** (`8` regression tests in `test_pipeline_session_isolation_and_recovery.py`). |
| **Mobile & Navigation Overflow** | `375px`–`390px` viewports exhibited `AppShell.jsx` top-bar clipping and Strategy B card crowding. | Fixed horizontal header width and unstacked action button clusters on small breakpoints. | Applied responsive Tailwind flex-wrap rules, mobile sidebar drawer, and verified across 5 viewport widths. | **Resolved** (`PRODAPT_BRAND_AND_UX_REFINEMENT_REPORT.md`; 5-viewport Chrome sweep). |
| **Remaining Known Open Item (Security)** | `GET /api/knowledge/citations/{citation_id}` queries citation row by UUID without KB `owner_id` check. | Citation retrieval filtered by citation primary key rather than joining parent `KnowledgeDocument.owner_id == current_user.id`. | Tracked as Priority `P1` security remediation in Chapter 14; all parent KB document CRUD endpoints already isolate by `owner_id`. | **Open (`Tracked in Backlog`)**. |

---

## Chapter 14 — Categorized Current Limitations & Prioritized Improvement Roadmap

### 14.1 Six-Category Honest Limitation Register

#### Category A — Free-Tier Resource Limitations
- `gemini-4-hydrogen` free-tier allowance (`20` RPD) and `groq` (`openai/gpt-oss-120b` `8,000` TPM) are rapidly exhausted by sequential 10-agent pipelines and back-to-back demos, pushing multi-run sweeps heavily toward `DETERMINISTIC_FALLBACK` (`180/219` in batch).
- Multimodal image extraction (`generate_structured_from_image`) fails cleanly to `UNSUPPORTED_VISION` whenever free Gemini quota hits `429`.

#### Category B — Application & Engineering Limitations
- **Cross-Tenant Citation Lookup (`P1`):** `GET /api/knowledge/citations/{id}` should enforce `KnowledgeDocument.owner_id == current_user.id` rather than trusting unguessable UUIDs alone.
- **Stage-1 Target Seed Bias (`P2`):** `product_profiler` still initiates Stage-1 background research referencing `"India"` before Stage-2 resolves foreign markets (noticeable on `SCENARIO-01`..`12` international origin cases).
- **Frontend Client-Side State Volatility:** Multi-step wizard state refreshes on browser F5 prior to step confirmation, and Vite emits a single unsplit `2,706.08 kB` bundle.
- **Residual Warnings:** `1,285` Python `3.14` / Starlette / LangGraph deprecation warnings in `pytest` and `32` `oxlint` react-hook/module warnings in frontend lint output.

#### Category C — External Research & Source Quality Limitations
- Uncurated web search returned **`84.5% LOW`** (`555`/`657`) and **`8.7% UNVERIFIED`** (`57`/`657`) source grades, with **`0% HIGH`** quality in the sampled batch.
- **`100% UNKNOWN_DATE` (`657`/`657`)** publication freshness limits certainty around fast-moving tariff or labeling law changes.
- General web search snippets rarely provide primary `.gov` statutory PDFs without curated domain allowlists.

#### Category D — AI / LLM Reasoning & Evaluation Limitations
- Deterministic fallback synthesis guarantees factual honesty (`compliance_score=None`, `available=False`) at the expense of less nuanced, executive-grade narrative prose compared with `AI_GROUNDED` runs (`location_recommender` fallback falls back to concise `"Target market evaluation..."` wording).
- Real-world translated marketing copy across `Japanese`, `French`, and `Bahasa Indonesia` outputs has not undergone human native-speaker linguistic review (`NOT_VERIFIED`).

#### Category E — Browser, UI & Automated Test Limitations
- Live Playwright visual inspection was halted early on `2026-12-05` after final domain-card and run-naming updates (subsequent UI verification rests on `142` Vitest/jsdom tests and `vite build`).
- Automated `pytest` suites test SQLite `StaticPool` in-memory parity rather than running continuous PostGIS geometry queries under CI.

#### Category F — Deployment & Operational Limitations
- Local Windows runtime binds Celery to `--pool=solo` (`1` concurrent job worker) and public `Nominatim` fair-use rate constraints rather than Linux multi-worker container orchestration and enterprise map/geocoding SLAs.

### 14.2 Prioritized Engineering Improvement Roadmap

| Priority | Action Item | Root Category Solved | Measurable Acceptance Criterion |
|---|---|---|---|
| **P1** | Enforce parent `KnowledgeDocument.owner_id` check inside citation-by-ID lookup routes | Category B (`Security`) | Cross-tenant `GET /api/knowledge/citations/{other_id}` returns `403`/`404` in `test_open_source_rag_and_security.py`. |
| **P2** | Pass optional user/Strategy B destination hints into Stage-1 `product_profiler` search queries | Category B (`Intelligence`) | Stage-1 external query logs reflect origin/target geography cleanly instead of defaulting to `"India"`. |
| **P3** | Add curated domain-filtered Tavily presets (`.gov`, `.go.jp`, `eur-lex.europa.eu`) & HTML meta date parser | Category C (`Data Quality`) | Measurable increase in `HIGH` / `OFFICIAL_REGULATORY` share and parsed `RECENT` / `CURRENT` dates above `0%`. |
| **P4** | Enable Vite dynamic `React.lazy()` route code-splitting + draft auto-save (`localStorage`) + eliminate React hook warnings | Category B & E (`UX/Build`) | Bundle chunks fall below Vite `500 kB` threshold; `oxlint` warnings reduced toward `0`. |
| **P5** | Re-run complete headless browser walkthrough across login, product upload, channel cards, OSM pin, PDF & Copilot | Category E (`QA`) | Fresh desktop (`1440×900`) and mobile (`390×844`) Playwright evidence on latest `4951d66+` UI commit. |

---

## Chapter 15 — Final-Year Demonstration Readiness & Recommended Execution Plan

### 15.1 Readiness Verdict (Explicit No-Purchase Assessment)

**Prodapt is READY for live final-year academic and technical project evaluation using existing local infrastructure and free-tier APIs — purchasing paid API tiers or cloud infrastructure is NOT required for demonstration success.**

Three properties make live academic demonstrations safe and credible even under free-tier provider limits:
1. **End-to-end offline & fallback resilience:** Core authentication, PostgreSQL/PostGIS persistence, private `KB-A`/`KB-B` RAG (`BM25Okapi` + `RapidFuzz`), `15`-domain rulesets, OSM/Leaflet mapping, `17`-section ReportLab PDF export, and `10/10` structured execution continue operating cleanly even if a provider hits `429` mid-presentation.
2. **Transparent AI honesty:** When free-tier quotas throttle live synthesis, the UI surfaces genuine `AI_GROUNDED` vs. `DETERMINISTIC_FALLBACK` provenance and non-fabricated `REQUIRES_HUMAN_REVIEW` badges — directly demonstrating trustworthy engineering rather than fake hardcoded LLM answers.
3. **Zero external hosting bills:** Docker Postgres + PostGIS + Redis + Celery `solo` + FastAPI + Vite run stably on localhost with zero recurring cost.

### 15.2 Step-by-Step Live Demonstration Sequence (Conserving Free-Tier Quota)

To avoid exhausting the `20`-request daily Gemini limit prior to presenting live before evaluators:

1. **Preflight Before Entering Evaluation Room (Automated Offline Checks Only):** Verify Docker Postgres/Redis containers, Uvicorn (`/api/health` -> `{"status":"ok"}`), Celery (`--pool=solo`), and Vite (`localhost:5173`) are running; do **not** burn live Gemini/Groq test jobs beforehand.
2. **Step 1 — Landing Showcase & Account Security:** Demonstrate clean dark-emerald brand UI (`<BrandLogo />`), sign in with demo account, and briefly inspect the 7-item sidebar workspace.
3. **Step 2 — Flexible Product Input (Manual + PDF):** Create one crisp international test product (e.g., *Kerala Cold-Pressed Spice Extract* or *Nordic STEM Robotics Kit*), attaching a small spec PDF to demonstrate `[Page N]` extraction + unlimited `custom_attributes` without risking vision `429` failures.
4. **Step 3 — OpenStreetMap Location Pin & Strategy B Lock:** Select an international target market (e.g., `Japan` or `France`) directly on the Leaflet/OSM map, showing Strategy B preservation alongside Strategy A origin exclusion.
5. **Step 4 — Single Fresh 10-Agent Live Pipeline Run:** Trigger **one** live analysis job so fresh daily Gemini (`20 RPD`) + Groq (`8k TPM`) credits power `AI_GROUNDED` insights cleanly across the `10` stages (`~40–103s`), inspecting live stage telemetry as each agent finishes.
6. **Step 5 — Provenance, Channel Recommendations & Playbook PDF:** Show `product_domain_service` recommended vs. excluded sales channels, `12`-tier Tavily source authority tags, honest compliance safeguarding (`REQUIRES_HUMAN_REVIEW`), and download the formatted ReportLab `17`-section PDF report.
7. **Step 6 — AI Copilot Interactive Q&A + Closing Evidence:** Ask `2–3` grounded Copilot questions (e.g., *"Which sales channels should we prioritize and why?"*, *"Which external sources support regulatory steps?"*) showcasing live SSE citations, and reference `344` backend + `142` frontend verified regression tests for non-demoed multi-industry edge cases (`SCENARIO-01..12`).

---

## Appendix A — Evidence Sources & Verification Audit Checklist

### A.1 Primary Verified Workspace Artifacts Read / Executed

| Evidence Artifact / Suite | Location | Verification Basis |
|---|---|---|
| **Companion Architecture Report** | [`docs/PRODAPT_COMPLETE_PROJECT_REPORT.md`](file:///C:/dev/prodapt/docs/PRODAPT_COMPLETE_PROJECT_REPORT.md) | Inspected complete architecture (`20` ORM tables, `8` Alembic migrations to `20261204_0008`, `76` endpoints, `15` rulesets). |
| **12-Scenario Multi-Industry Fixture & Suite** | [`real_world_12_scenarios.json`](file:///C:/dev/prodapt/backend/tests/fixtures/real_world_12_scenarios.json), [`test_real_world_12_scenarios.py`](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py) | Executed (`13/13` passing tests inside full `344`-test backend run). |
| **10-Agent & Orchestration Test Suites** | [`test_phase9_orchestration.py`](file:///C:/dev/prodapt/backend/tests/test_phase9_orchestration.py), [`test_phase12_copilot.py`](file:///C:/dev/prodapt/backend/tests/test_phase12_copilot.py), individual `test_*_agent.py` suites | Executed directly inside `344 passed, 0 failed, 0 skipped` (`81.63s`). |
| **Frontend Component & UI Map Layer** | [`GeoIntelligenceMap.jsx`](file:///C:/dev/prodapt/frontend/src/components/map/GeoIntelligenceMap.jsx), [`LocationMap.jsx`](file:///C:/dev/prodapt/frontend/src/components/map/LocationMap.jsx) & 15 Vitest test files | Executed directly (`142 passed`, `0` oxlint errors / `32` warnings, `vite build` `2.31s`). |
| **Historical Acceptance & Audit Logs** | Root `Phase10`–`Phase13` & `PRODAPT_*_REPORT.md` + `audit_12_scenarios_results.json` / `audit_postfix_3_results.json` | Audited chronologically with explicit `HISTORICAL_REPORT_ONLY` preservation where non-re-executed. |

### A.2 Final 15-Point Self-Audit Verification Matrix

| # | Audit Requirement | Verified Compliance in This Document |
|---:|---|---|
| **1** | No invented test counts or merged multi-date totals | Every historical report dated separately (`HISTORICAL_REPORT_ONLY`); only `2026-12-05` runs (`344` / `142`) labeled `CURRENT_VERIFIED`. |
| **2** | Honest separation of mocked vs. live vs. static validation | Explicitly separated in Chapters 2, 3, and 4 (`SQLite StaticPool + mocked LLMs` vs. live `Tavily` / `Postgres` / `Celery` / `Chromium`). |
| **3** | Complete 12-scenario evaluation without skipping | All `SCENARIO-01`..`SCENARIO-12` documented across Chapter 5 with all core fields + Strategy A/B outcomes. |
| **4** | Exact live fallback & error telemetry recorded honestly | Preserved `39` `AI_GROUNDED` / `180` `DETERMINISTIC_FALLBACK` / `21` pre-fix `cultural_analyst` failures + post-fix `6/6` verification verbatim. |
| **5** | External research quality vs. URL volume distinction | Highlighted `657` sampled records (`457` unique URLs), `84.5% LOW`, `0% HIGH`, `100% UNKNOWN_DATE` cleanly in Chapter 7. |
| **6** | Five execution provenance statuses clearly defined | `LLM_GENERATED` / `AI_GROUNDED`, `LLM_WITH_DETERMINISTIC_FALLBACK`, `DETERMINISTIC_FALLBACK`, `RULE_BASED`, `INSUFFICIENT_EVIDENCE` (Chapter 8). |
| **7** | AI Copilot separated cleanly from the 10 domain agents | Explicit distinction preserved in Chapter 8 (`not an 11th agent`; `11` + `3` + `1` tests + `~8s` live SSE + `21` post-fix Q&A turns). |
| **8** | Free-tier limits tied to actual error signatures | Recorded Gemini `gemini-4-hydrogen` (`limit: 20`, `~63k–64ks` retryDelay) & Groq (`8000 TPM`) + Tavily/Vision caps in Chapter 9. |
| **9** | Zero fabricated paid benchmarks or synthetic prices | Chapter 10 & Chapter 12 explicitly prohibit invented dollar quotes, benchmark latencies, or accuracy percentages. |
| **10** | Clear emphasis on what paid resources do **not** fix | Dedicated Section `10.F` enumerates `7` root limitations unaffected by higher API billing tiers. |
| **11** | Exact 7 mandated comparison status tags used in Matrix | All `21` rows in Chapter 11 use exclusively the `7` mandated classification tokens. |
| **12** | Directly observed timings & artifact sizes preserved | Exact figures (`81.63s`, `102.90s`, `237.5ms`, `32,956 B`, `48,404 B`, `~8s`, `20.52–41.45s`) cited verbatim in Chapter 12. |
| **13** | Defects, root causes, and open backlog gaps reported | Covers resolved defects + remaining open citation IDOR & Stage-1 `"India"` seed items in Chapters 13–14. |
| **14** | Zero-purchase academic demo plan provided | Chapter 15 provides a quota-conserving `6`-step live evaluation script requiring zero paid upgrades. |
| **15** | Zero `.env` secrets, zero code breakage, valid links | Verified by post-write link, Mermaid syntax, secret-pattern, and `git status` audit checks. |
