# PRODAPT — COMPLETE PROJECT REPOSITORY AUDIT AND COMPREHENSIVE PROJECT REPORT

**Project:** Prodapt — AI-Powered Product Localization & Multi-Market Expansion Platform  
**Repository Root:** `C:\dev\prodapt`  
**Audit Date:** 2026-12-05  
**Repository Head Commit Reviewed:** `4951d66` (`2026-12-05`)  
**Alembic Schema Head Verified:** `20261204_0008` (8 linear revisions from `20261127_0001`)  
**Primary Authoring Basis:** Direct inspection of source files, FastAPI application routes, SQLAlchemy metadata, installed dependency manifests, historical reports, and automated/live test outputs in `C:\dev\prodapt`. No source code was modified during this audit, and no `.env` secrets or personal credentials are exposed.

---

## Table of Contents

1. [Chapter 1 — Executive Summary, Abstract & Academic/Business Foundation](#chapter-1--executive-summary-abstract--academicbusiness-foundation)
2. [Chapter 2 — Project Development History, Chronological Milestones & Documentation-vs-Code Audit](#chapter-2--project-development-history-chronological-milestones--documentation-vs-code-audit)
3. [Chapter 3 — Complete Project Directory Structure & Logical Source File Inventory](#chapter-3--complete-project-directory-structure--logical-source-file-inventory)
4. [Chapter 4 — Complete System Architecture & 12 Lifecycle Diagrams](#chapter-4--complete-system-architecture--12-lifecycle-diagrams)
5. [Chapter 5 — Feature Documentation: Auth, Product Management, Document Intelligence, Knowledge Base & External Research](#chapter-5--feature-documentation-auth-product-management-document-intelligence-knowledge-base--external-research)
6. [Chapter 6 — Feature Documentation: The 10-Agent Intelligence System, Strategy A & Strategy B](#chapter-6--feature-documentation-the-10-agent-intelligence-system-strategy-a--strategy-b)
7. [Chapter 7 — Feature Documentation: Maps & Locations, Expansion Playbooks & PDF, AI Copilot & Frontend Experience](#chapter-7--feature-documentation-maps--locations-playbooks--pdf-ai-copilot--frontend-experience)
8. [Chapter 8 — Database Schema, ER Diagram & Complete FastAPI API Reference](#chapter-8--database-schema-er-diagram--complete-fastapi-api-reference)
9. [Chapter 9 — Technology Stack, Verified Package Versions & Dependency Classification](#chapter-9--technology-stack-verified-package-versions--dependency-classification)
10. [Chapter 10 — Security, Reliability, Fault Tolerance & Error Handling](#chapter-10--security-reliability-fault-tolerance--error-handling)
11. [Chapter 11 — Beginner-Friendly Installation, Configuration & Execution Guide](#chapter-11--beginner-friendly-installation-configuration--execution-guide)
12. [Chapter 12 — Implementation Verification Matrix, Limitations, Future Enhancements & Conclusion](#chapter-12--implementation-verification-matrix-limitations-future-enhancements--conclusion)
13. [Appendix A — Documentation Quality & Coverage Checklist](#appendix-a--documentation-quality--coverage-checklist)

---

## Chapter 1 — Executive Summary, Abstract & Academic/Business Foundation

### 1.1 Executive Summary

**Prodapt** is a full-stack, multi-tenant web application designed to help product makers, SMEs, and growth teams evaluate new geographic markets and design evidence-backed product localization strategies without hiring expensive regional consultancies or blindly copy-pasting home-market launches. Built with **FastAPI**, **Python 3.14**, **PostgreSQL/PostGIS**, **Redis**, **Celery**, **LangGraph**, **React 19**, **Vite 8**, **OpenStreetMap + Leaflet**, **ReportLab**, **Google Gemini**, **Groq**, and **Tavily Web Search**, the platform combines structured product intake (manual forms, multi-format document extraction, and optional raster vision), a dual-isolated internal Knowledge Base (`KB-A` Market/Culture/Compliance and `KB-B` Real-World Business Analogs), live external market research with automated authority/freshness/contradiction checks, an orchestrator running **10 specialized domain agents**, an exportable **17-section A4 Expansion Playbook PDF**, and a **separate conversational AI Copilot** supporting Server-Sent Events (SSE) token streaming.

Across its verified current state (`2026-12-05`), Prodapt supports international product expansion across **15 domain rule definitions** (covering Food & Beverages, Handcrafted Art & Decor, Furniture, Clothing & Fashion, Electronics, Beauty & Personal Care, Healthcare & Wellness, Software/Digital SaaS, Industrial Machinery, Sports & Outdoor Equipment, Educational/STEM Kits, Consumer Goods, Home & Lifestyle, Services, and fallback General Products) under two clear strategic modes:
- **Strategy A (`DISCOVER_BEST_MARKETS`):** Excludes the product's origin market and evaluates candidate international or domestic markets with transparent evidence criteria.
- **Strategy B (`MANDATORY_TARGET_LOCATION`):** Locks onto the user's mandatory chosen country or state/city and delivers a fair, non-stereotyped evaluation distinguishing what must change (`CHANGE`), what should stay untouched (`KEEP_AS_IS`), optional validation items, and country-accurate regulatory authorities.

### 1.2 Abstract

Small and mid-sized businesses expanding across regional or national boundaries face high failure rates caused by unexamined cultural preferences, regulatory noncompliance, mismatched distribution channels, and pricing miscalculations. Existing generic conversational AI tools lack structured product provenance, mix verified facts with guesses, fabricate financial forecasts, and blur legal mandates with commercial blog claims. Prodapt addresses these gaps through an evidence-grounded multi-agent architecture. Uploaded specification sheets, labels, and images undergo deterministic and vision-assisted extraction with page-level provenance, conflict detection, and manual precedence rules inside `backend/app/services/product_profile_service.py`. A central LangGraph `StateGraph` coordinates 10 business-analysis agents (`product_profiler` through `business_growth_optimizer`) backed by PostgreSQL persistence, per-node SQLAlchemy session isolation, BM25 lexical/hybrid dual-KB retrieval, and Tavily web research guarded by a 12-category authority taxonomy and strict compliance human-review gates. When LLM free-tier rate limits or missing evidence occur, every agent and the separate AI Copilot degrade safely to deterministic rules without fabricating prices, margins, market sizes, or certifications. Automated verification passes across **344 backend `pytest` tests** and **142 frontend Vitest tests (`0` oxlint errors)**, supplemented by live Docker, OpenStreetMap, Tavily, Playwright/Chromium, and 12-industry simulation audits.

### 1.3 Background & Problem Statement

Based on [`docs/Prodapt_Master_Project_Document_with_AI_Copilot.md`](file:///C:/dev/prodapt/docs/Prodapt_Master_Project_Document_with_AI_Copilot.md) (§1.1) and subsequent multi-industry upgrades:

1. **Product-Market Mismatch:** Formulations, flavors, packaging sizes, aesthetics, materials, electrical specifications, and user interfaces optimized for a home market frequently fail in a target market due to climate differences, regional languages, cultural conventions, household income brackets, or retail shelf realities.
2. **Existing System Limitations:**
   - *Manual Consulting Agencies:* High cost, multi-week turnaround, opaque methodology, and inaccessible to emerging MSMEs.
   - *Generic Single-Prompt LLMs:* Output ungrounded prose, hallucinate statutory regulations or market prices, lack persistent workspace state, apply FMCG grocery playbooks to SaaS/furniture/industrial equipment, and overwrite user-entered facts with guesses.
   - *Disconnected Research Silos:* Spreadsheets, PDF regulatory manuals, maps, pricing calculators, and chat tools operate separately with no shared audit trail.

### 1.4 Objectives, Proposed System & Scope

- **Core Pillar 1 — Target Market Discovery & Validation ("Where should it launch?"):** Rank or validate candidate locations (countries, states, cities, or user-picked coordinates) using transparent criteria without dropping mandatory selections.
- **Core Pillar 2 — Product Adaptation & Execution Guidance ("What must change vs. stay unchanged, and how?"):** Separate non-negotiable regulatory/safety changes from optional localizations and strengths that should remain untouched.
- **Epistemic Integrity Objectives:** Maintain explicit field provenance, preserve missing financials as `null`/`INSUFFICIENT`, separate internal official sources (`KB-A`) and real-world precedents (`KB-B`) from commercial web blogs, and isolate tenant workspaces via authenticated ownership checks.
- **In-Scope Boundaries:** SaaS multi-tenant web workspace (React + FastAPI), 10-agent analysis pipeline, dual-KB ingestion/RAG, optional Tavily live web research, OpenStreetMap/Leaflet geographic pinning + Nominatim reverse geocoding, 17-section JSON + A4 PDF playbooks, and conversational AI Copilot.
- **Explicit Out-of-Scope (Non-Goals):** Direct legal sign-off certification, live paid ERP/POS telemetry connectors, automated e-commerce store publishing, generative raster image creation (`visual_adaptation` outputs design instructions only with `image_generated=False`), and statistical sales forecasting (`Sales Forecaster` was deliberately replaced by `Success-Analog Advisor`).

### 1.5 Stakeholders, Target Users & Realistic Multi-Industry Use Cases

| Stakeholder / Persona | Role & Goals in Prodapt | Primary Platform Screens |
|---|---|---|
| **Founder / Product Owner (MSME or Brand)** | Enters product details or uploads spec PDFs/images, chooses Strategy A or B, reviews recommendations, exports PDF playbook for investors/team. | `My Products`, `Market Expansion`, `Reports & Playbooks`, `AI Copilot` |
| **Export / Localization Manager** | Compares candidate foreign markets, audits labeling/import compliance requirements by country, tests cultural messaging adaptations. | `Market Expansion`, `Knowledge Base`, `AI Copilot` |
| **Distributor / Sales Planner** | Reviews recommended channels, regional retail habits, operational requirements, and pricing guardrail comparisons. | `Market Expansion`, `Reports & Playbooks` |
| **Regulatory / Legal Reviewer** | Inspects `compliance_validator` warnings (`REQUIRES_HUMAN_REVIEW`), unverified web citations, and uploaded `KB-A` statutes. | `Knowledge Base`, `Pipeline` / `Agent Cards`, `Playbook PDF` |
| **Platform Engineer / Maintainer** | Monitors PostgreSQL/Redis/Celery/LLM readiness in Settings, inspects provenance metadata, and runs migrations/tests. | `Account Settings`, `/api/health/services`, Alembic CLI |

**Multi-Industry Use Cases (Verified in [`real_world_12_scenarios.json`](file:///C:/dev/prodapt/backend/tests/fixtures/real_world_12_scenarios.json)):**
1. *Handcrafted Art & Decor (`Traditional Chinese Stone Sculpture` from China → Strategy A Global / Strategy B India):* Preserves authentic Chinese artisan line for galleries/interior studios, evaluates dual-track optional capsules without stereotyping motifs, flags CITES timber & crating breakage risks.
2. *Packaged Food & Spices (`Kerala Traditional Pepper Masala` from India → Strategy B Japan):* Identifies Japan `MHLW (Food Sanitation Act)` & `Consumer Affairs Agency (CAA)` Japanese labeling rules, recommends retaining authentic recipe initially and piloting pack sizes.
3. *Industrial Furniture (`Premium Solid Wood Dining Table` from Indonesia → Strategy B India):* Excludes convenience retail channels, prioritizes furniture showrooms & D2C assembly delivery, evaluates hardwood humidity care and customs/GST.
4. *B2B Cloud SaaS (`Small Business Management SaaS` from Estonia → Strategy A ASEAN / Strategy B Indonesia):* Eliminates physical packaging advice; focuses on `Kominfo (PSE)`, `Law No. 27/2022 (PDP Law)`, `DJP` tax/e-invoicing workflows, Bahasa Indonesia UI, and QRIS/VA payments.
5. *Industrial Machinery (`Automated Packaging Machine` from Germany → Strategy B India):* Directs go-to-market toward B2B OEM/plant partners, flags unverified `415V/50Hz` phase compatibility, commissioning SOPs, and local spares inventory.
6. *Educational STEM Hardware (`STEM Robotics Learning Kit` from Finland → Strategy B India):* Targets K-12 STEM labs and institutional buyers without fabricating curriculum approvals or safety certificates.

### 1.6 Functional & Non-Functional Requirements Summary

- **Functional Requirements:** Cookie/JWT multi-tenant authentication with password recovery; 3 product creation/enrichment modes (`Manual`, `Documents Only`, `Combined`); dual-KB upload/versioning/BM25 RAG; LangGraph 10-agent execution + scoped downstream reruns; Strategy A & Strategy B market selection; OSM/Leaflet pinning & Nominatim lookup; 17-section JSON playbook + ReportLab PDF download; SSE-streaming AI Copilot with citations & idempotency.
- **Non-Functional Requirements:** Strict ownership scoping (`404`/`403` isolation); cryptographic password hashing (`scrypt`) & SHA-256 hashed refresh/reset tokens; CSRF origin enforcement & sliding-window rate limits; bounded async upload streaming (`10 MiB` default); thread-safe parallel LangGraph DB sessions; graceful degradation under LLM or external search outages; responsive layout verified at desktop (`1440px`) and mobile (`375px–390px`).

### 1.7 System Assumptions, Constraints, Feasibility & Expected Outcomes

- **Assumptions:** Users verify legal/regulatory checklists with qualified local counsel before launch; missing pricing or lab metrics must be supplied by the user rather than estimated; local PostgreSQL & Redis run smoothly via Docker Compose in standard deployments.
- **Constraints:** Free-tier LLM API quotas (`Gemini` daily caps, `Groq` TPM caps) throttle high-volume batch LLM inference; public OSM/Nominatim rate limits restrict reverse geocoding to `1 req/sec`; default `EMBEDDING_PROVIDER=none` operates lexically/BM25 until a dense vector provider is plugged in; ReportLab's built-in `Helvetica` font renders non-Latin glyphs as `?`.
- **Feasibility Analysis:** *Technical Feasibility* is proven by working FastAPI + LangGraph + Celery + PostgreSQL + React implementation passing 344 backend + 142 frontend tests; *Economic Feasibility* is high for academic/MSME prototyping due to open-source RAG/OSM/Leaflet components and low-cost/free-tier API fallbacks; *Operational Feasibility* is supported by unified 7-item business UX and containerized DB/Redis setup.
- **Expected Business Outcomes:** Faster structured expansion screening, reduced risk of costly premature product rework, explicit separation of proven facts vs. hypotheses, and audit-ready playbooks backed by verifiable citations.

---

## Chapter 2 — Project Development History, Chronological Milestones & Documentation-vs-Code Audit

### 2.1 Development Timeline & Chronological Milestones

Reconstructed directly from Git commits (`6b368fc` through `4951d66`), master specification timestamps (`2026-10-01`), Alembic migration dates (`20261127_0001` through `20261204_0008`), and root acceptance/phase reports:

| Date | Milestone | Purpose & Features Introduced | Implementation Modules | Verification / Result & Limitations |
|---|---|---|---|---|
| **2026-10-01 to 2026-10-08** | **Master Conception & Repo Init** (`6b368fc`) | Authored initial platform blueprint and evolved architecture from 7/8 MVP agents to 10 domain agents (`Success-Analog Advisor` replacing `Sales Forecaster`) + Feature 12 per-channel pricing + Feature 16 Copilot. | [`docs/Prodapt_Master_Project_Build_Document.md`](file:///C:/dev/prodapt/docs/Prodapt_Master_Project_Build_Document.md), [`docs/Prodapt_Master_Project_Document_with_AI_Copilot.md`](file:///C:/dev/prodapt/docs/Prodapt_Master_Project_Document_with_AI_Copilot.md) | Architectural baseline defined; implementation not yet built. |
| **2026-10-25** | **Scaffold, Key Validator & LLM Wrapper** (`5dab30f`, `0b79544`, `afda971`, `09dfc9f`) | Initialized `.gitignore`, FastAPI scaffold, early service key verifier (`test_keys.py`), base agent schemas, and unified Gemini+Groq `app/llm.py` wrapper (`try_llm.py`). | `backend/app/llm.py`, `backend/app/schemas/*`, `backend/test_keys.py`, `backend/try_llm.py` | Verified standalone LLM structured JSON smoke script. |
| **2026-11-27** | **Core DB Schema & Phase 3 Dual-KB RAG** (`0001`–`0003`) | Created core tables (`products`, `locations`, `pipeline_jobs`, `product_variants`, `agent_outputs`, `copilot_messages`), integrity constraints (`0002`), and 7-table Phase 3 Knowledge Base RAG/chunking/versioning/citation schema (`0003`). | `backend/alembic/versions/20261127_0001..0003`, `backend/app/models/*`, `knowledge_*_service.py` | Alembic migrations + unit/integration KB tests added (`test_phase2_database.py`, `test_phase3_knowledge.py`). |
| **2026-11-30** | **Phases 11, 12, 13 & Local Env Audit** (`0004`–`0005`) | Delivered **Phase 11** 17-section Playbook + ReportLab A4 PDF export (`0004`); **Phase 12** AI Copilot CRUD + KB RAG (`0005`); **Phase 13** HTTP security headers, `/api/ready`, pagination, streaming upload limits (`test_phase13_hardening.py`). Audited `.env` mismatches. | `playbook_service.py`, `playbook_pdf_service.py`, `copilot_service.py`, `main.py`, `PlaybookPage.jsx`, `CopilotPage.jsx` | Reported `262` backend + `112` frontend tests passing (`Phase13_Final_Report.md`); flagged no user auth yet and Helvetica non-Latin `?` glyph limitation. |
| **2026-12-02** | **Adaptive AI Copilot, Local Fix & Parallel Session Isolation** (`0006`) | Upgraded Copilot to **SSE token streaming** & general chat without product/job (`0006`); added Tavily web research gate, 11 product categories, 18 states; fixed LangGraph parallel thread SQLAlchemy `Session` crash (`session_factory` per node), `nodes.py` kwargs, and `.env` / Compose healthchecks. | `copilot_service.py`, `web_research.py`, `product_profiler/categories.py`, `orchestration/graph.py`, `nodes.py`, `docker-compose.yml` | Reported `276` backend (`Adaptive_AI`) / `270` backend (`Pipeline_Failure`) passing; verified live Postgres/Redis `/api/ready`. |
| **2026-12-03** | **Multi-Tenant Auth, Redis/Celery Fix & Open-Source Agent/RAG** (`0007`) | Added multi-tenant ownership (`owner_id` across 6 tables), `scrypt` password hashing, JWT+`HttpOnly` cookies, refresh rotation, password recovery, CSRF middleware; upgraded `redis>=6.1.0` for Celery 5.7; integrated `langchain-core`, `rank-bm25`, `rapidfuzz`; fixed 7 `AgentResultCard` UI mismatches. | `auth_service.py`, `api/auth.py`, `main.py`, `knowledge_retrieval_service.py`, `success_analog_advisor/scoring.py`, `alembic/versions/20261203_0007`, `AgentResultCard.jsx` | Reported `291` backend + `122` frontend passed; verified live Postgres + PostGIS 3.4 + Redis + Celery `--pool=solo` + Groq. |
| **2026-12-04 (Early)** | **Live E2E Acceptance & Production Hardening** | Full Chromium E2E across 10 agents + Playbook PDF + Copilot SSE; fixed `visual_adaptation` `set` bug, Groq `max_retries=0`, `rAF` SSE batching; added `validate_production_configuration()`, Sentry, Compose AOF, in-memory `429` limiter, `HSTS`, and `PRODAPT_DEPLOYMENT_GUIDE.md`. | `main.py`, `config.py`, `llm.py`, `CopilotPage.jsx`, `PRODAPT_DEPLOYMENT_GUIDE.md` | Reported `295` backend + `122` frontend passed; live `403` CSRF & `429` rate limit smoke-tested (`PRODAPT_FINAL_LIVE_SMOKE_TEST_REPORT.md`). |
| **2026-12-04 (Mid)** | **Product Experience, OSM/Leaflet Maps & Flexible Intake** (`0008`) | Added `product_assets` (`0008`), multimodal/doc extraction + Strategy A vs B (`MarketExpansionPage.jsx`, `StrategyResultsView.jsx`), 7-item business sidebar; replaced Mapbox picker on `/expand` with **OpenStreetMap + Leaflet** (`LocationMap.jsx`) & Nominatim (`location_lookup_service.py`); added 3 intake modes + unlimited `custom_attributes` + `[Page N]` attribution + `product_context_service.py`. | `product_profile_service.py`, `product_context_service.py`, `location_lookup_service.py`, `LocationMap.jsx`, `InteractiveLocationPicker.jsx`, `ProductProfilerPage.jsx` | Reported `307` backend + `133` frontend passed; live image vision blocked cleanly by Gemini quota (`UNSUPPORTED_VISION`). |
| **2026-12-04 (Late)** | **KB-Independent Research & Source Quality/Provenance Reliability** | Eliminated KB-empty short-circuits in `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `compliance_validator`; standardized `external_research_notes` across all 10 agents; built 12 authority categories, quality rubric, date/freshness/contradiction checks, `RegulatoryEvidenceStatus`, and `AgentExecutionProvenance`. | `web_research.py`, `agents/base.py`, all 10 `agents/*/agent.py`, `AgentResultCard.jsx`, `PlaybookPage.jsx` | Reported `326` backend + `136` frontend passed; live Tavily verified across all 10 agents. |
| **2026-12-05** | **Brand/UX Refinement, Domain Intelligence, Integrated E2E & 12-Scenario Global Audit** (`4951d66`) | Applied official `<BrandLogo />` (`prodapt-logo.webp`) + emerald green UI tokens; added `display_name` run naming, `product_domain_service.py` (domain rules & channel cards), green Playbook PDF styling; extended platform to international geography (`geography_service.py`) and audited **12 real-world industry scenarios** + Copilot, fixing `cultural_analyst` fallback `NameError`, furniture negated word violation, LLM overload cooldowns, and Copilot SaaS terminology + intent regexes. | `geography_service.py`, `product_domain_service.py`, `job_service.py`, `copilot_service.py`, `llm.py`, `AppShell.jsx`, `BrandLogo.jsx`, `index.css`, `test_real_world_12_scenarios.py` | Verified **344 backend `pytest` passed** (`0` failed) & **142 frontend Vitest passed** (`0` oxlint errors, Vite build ok), plus live Postgres/Redis/Celery/Uvicorn/Vite runtime & live 12-scenario Tavily run. |

### 2.2 Discrepancies Investigated Between Earlier Documentation and Current Code

Per Audit Rule 14, comparing early documentation (`docs/*.md`, `README.md`, `PRODAPT_DEPLOYMENT_GUIDE.md`, and early phase reports) against actual source code revealed **7 concrete discrepancies**:

| # | Earlier Documentation Claim | Actual Repository Implementation | Verification Evidence |
|---|---|---|---|
| **1** | **Mapbox GL JS** as active map provider (`docs/*.md`, `README.md`, `Phase13_Final_Report.md`, `PRODAPT_DEPLOYMENT_GUIDE.md`). | **OpenStreetMap + Leaflet (`LocationMap.jsx`) + OSM Nominatim (`location_lookup_service.py`)** is the active default map in `/expand` (`InteractiveLocationPicker.jsx`) and results (`StrategyResultsView.jsx`). Only legacy `/locations` (`GeoIntelligenceMap.jsx`) renders `mapbox-gl` if `VITE_MAPBOX_ACCESS_TOKEN` is supplied (falling back to coordinate notice without token). | [`frontend/.env.example`](file:///C:/dev/prodapt/frontend/.env.example), [`LocationMap.jsx`](file:///C:/dev/prodapt/frontend/src/components/map/LocationMap.jsx), [`GeoIntelligenceMap.jsx`](file:///C:/dev/prodapt/frontend/src/components/map/GeoIntelligenceMap.jsx) |
| **2** | **Anthropic Claude + Voyage AI + Chroma + Google Places + R2 + Railway** (`docs/*.md`). | **Google Gemini (`google-genai`) + Groq (`groq`)** via `app/llm.py`; local PostgreSQL chunks + **BM25 (`rank-bm25`)** with `EMBEDDING_PROVIDER=none` (`UnconfiguredEmbeddingProvider` + `JSONType` vector column, no Chroma/pgvector); **Tavily** + **OSM Nominatim**; local disk under `backend/storage/`. | [`backend/app/llm.py`](file:///C:/dev/prodapt/backend/app/llm.py), [`embedding_service.py`](file:///C:/dev/prodapt/backend/app/services/embedding_service.py), [`web_research.py`](file:///C:/dev/prodapt/backend/app/tools/web_research.py) |
| **3** | **PostGIS Geometry Columns** (`docker-compose.yml` runs `postgis/postgis:16-3.4`, `requirements.txt` includes `geoalchemy2>=0.14`, `database.py` has `verify_postgis()`). | **No ORM model uses `Geometry` or `Geography` columns.** Coordinates on `locations` (`latitude`, `longitude`) are `Float` with `-90..90` / `-180..180` SQL check constraints, and `pipeline_jobs.selected_locations` is JSON. | [`backend/app/models/location.py`](file:///C:/dev/prodapt/backend/app/models/location.py), [`backend/app/models/pipeline_job.py`](file:///C:/dev/prodapt/backend/app/models/pipeline_job.py) |
| **4** | **7-Agent Spec / `Sales Forecaster`** (`Prodapt_Master_Project_Build_Document.md`, legacy `backend/app/schemas/sales_forecaster.py`). | **Exact 10-agent DAG** where `Success-Analog Advisor` replaced `Sales Forecaster`, plus `Product Profiler` and `Location Recommender`. Legacy `app/schemas/*.py` remains intact for backward test compatibility while active agents read from `app/agents/*/schemas.py`. | [`backend/app/orchestration/registry.py`](file:///C:/dev/prodapt/backend/app/orchestration/registry.py), [`backend/app/schemas/__init__.py`](file:///C:/dev/prodapt/backend/app/schemas/__init__.py) |
| **5** | **Password Hashing & Token Storage (`bcrypt` references in some planning notes / `backend/test_keys.py` Foursquare/Calendarific/Supabase/Langfuse checks).** | Active auth uses **OpenSSL `hashlib.scrypt`** (`N=16384, r=8, p=1, dklen=64`) with constant-time `hmac.compare_digest` and `PyJWT` HS256. Foursquare, Calendarific, and Supabase storage are NOT used in runtime application code (Sentry DSN init in `main.py` is implemented and optional). | [`backend/app/services/auth_service.py`](file:///C:/dev/prodapt/backend/app/services/auth_service.py), [`backend/test_keys.py`](file:///C:/dev/prodapt/backend/test_keys.py) |
| **6** | **Alembic Head Version & Dates** (`Phase13` cites `20261128_0002` / `20261129_0003`; `PRODAPT_DEPLOYMENT_GUIDE.md` cites `20261203_0007`). | Actual migration files on disk are dated `20261127_0001..0003` and extend through **`20261204_0008` (current head)**. | [`backend/alembic/versions/`](file:///C:/dev/prodapt/backend/alembic/versions) |
| **7** | **Unused Celery Config Fields (`CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`) & `openai` key omission.** | `config.py` and `.env.example` define `CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND`, but `celery_app.py` reads `settings.REDIS_URL` directly (`broker=settings.REDIS_URL`, `backend=settings.REDIS_URL`). Likewise `.env.example` omits `PRODUCT_STORAGE_DIR` (defaults to `storage/products`). | [`backend/app/celery_app.py`](file:///C:/dev/prodapt/backend/app/celery_app.py), [`backend/app/config/config.py`](file:///C:/dev/prodapt/backend/app/config/config.py) |

---

## Chapter 3 — Complete Project Directory Structure & Logical Source File Inventory

### 3.1 Repository Directory Tree (Excluding Generated Dependencies, Virtual Environments, Caches & Build Outputs)

> **Excluded Generated/Runtime Artifacts Note:** `backend/.venv/` (Python 3.14 virtualenv), `frontend/node_modules/` (npm packages), `frontend/dist/` (Vite production bundle), `__pycache__/`, `.pytest_cache/`, `backend/.llm_cache/`, `.git/`, and binary uploaded/generated runtime files under `backend/storage/{knowledge,playbooks,products}/` are runtime/build outputs or developer artifacts excluded from source listings.

```text
C:\dev\prodapt\
├── .env.example                           # Root Docker Compose credential placeholders
├── .gitignore                             # VCS exclusions (.env, .venv, node_modules, dist, storage/)
├── README.md                              # Project quickstart & overview
├── docker-compose.yml                     # PostgreSQL 16 + PostGIS 3.4 & Redis 7 Alpine services
├── PRODAPT_DEPLOYMENT_GUIDE.md            # Production deployment & backup runbook
├── Adaptive_AI_Transformation_Report.md ... PRODAPT_REAL_WORLD_SCENARIO_ACCEPTANCE_AND_ACCURACY_REPORT.md (20 historical/audit reports)
├── docs/
│   ├── Prodapt_Master_Project_Build_Document.md
│   ├── Prodapt_Master_Project_Document_with_AI_Copilot.md
│   └── PRODAPT_COMPLETE_PROJECT_REPORT.md # This comprehensive technical & academic report
├── backend/
│   ├── .env.example                       # Backend environment template (placeholders only)
│   ├── alembic.ini                        # Alembic migration config
│   ├── alembic/
│   │   ├── env.py                         # Alembic migration runner binding Base.metadata
│   │   ├── script.py.mako
│   │   └── versions/                      # 8 sequential revisions (20261127_0001 -> 20261204_0008)
│   ├── main.py                            # FastAPI entrypoint, CORS, CSRF, rate-limit, headers, lifespan
│   ├── pytest.ini                         # Pytest discovery root (`tests`)
│   ├── requirements.txt                   # Backend dependency pins & bounds
│   ├── test_keys.py                       # Early standalone external service key smoke verifier
│   ├── try_llm.py                         # Early standalone structured LLM smoke check
│   ├── scratch/                           # Legacy bootstrap scripts (fix_imports_and_products.py, test_imports.py, test_models_import.py)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── celery_app.py                  # Celery app & Redis reachability probe
│   │   ├── database.py                    # SQLAlchemy engine, Session factory, get_db, verify_postgis
│   │   ├── llm.py                         # Unified Gemini + Groq structured/streaming/vision wrapper
│   │   ├── config/                        # Settings(BaseSettings) & production config validator
│   │   ├── models/                        # 20 SQLAlchemy ORM table modules + base mixins/enums
│   │   ├── schemas/                       # Shared API & legacy schema definitions
│   │   ├── api/                           # 11 FastAPI router modules (~76 app endpoints)
│   │   ├── services/                      # 19 domain/business/RAG/auth/playbook/copilot services
│   │   ├── agents/                        # Base agent framework + 10 agent packages
│   │   ├── orchestration/                 # LangGraph StateGraph, state reducers, nodes, registry, exceptions
│   │   ├── tools/                         # Tavily external research & quality classifier (web_research.py)
│   │   ├── workers/                       # Celery async tasks (execute_pipeline, rerun_pipeline_agents)
│   │   └── rag/                           # Package marker (RAG logic lives in app/services/knowledge_*)
│   ├── storage/                           # Local file storage (knowledge/, playbooks/, products/)
│   └── tests/                             # 36 pytest suites + conftest.py + fixtures/real_world_12_scenarios.json
└── frontend/
    ├── .env.example                       # Frontend env template (VITE_API_BASE_URL, TILE_URL, MAPBOX)
    ├── .oxlintrc.json                     # Oxlint config (react/rules-of-hooks, oxc)
    ├── index.html                         # Vite HTML root + emerald favicon link
    ├── package.json                       # React 19, Vite 8, Leaflet, Axios, Vitest manifests
    ├── vite.config.js                     # Vite + Tailwind v4 + Vitest jsdom test config
    ├── public/                            # Official BrandLogo assets (prodapt-logo.webp/.png, prodapt-mark.png, favicons)
    └── src/
        ├── App.jsx / App.css / index.css / main.jsx
        ├── api/                           # Axios client (cookie refresh retry) & API endpoint/SSE helpers
        ├── constants/                     # Canonical 10-agent list, product types, states, categories
        ├── context/                       # AuthContext & WorkspaceContext providers
        ├── hooks/                         # usePipelinePolling hook
        ├── utils/                         # Formatters, map coordinate validators, form validation
        ├── components/                    # agents/, auth/, common/, expansion/, layout/, map/
        ├── pages/                         # 11 workspace pages, 4 auth pages, 6 public/legal pages
        └── test/                          # 15 Vitest test files + setup.js
```

### 3.2 Complete Source File Inventory (Grouped Logically)

#### Group 1 — Backend Core Application (`backend/main.py`, `app/`)

| File | Responsibility | Key Classes / Functions | Dependencies & Used By |
|---|---|---|---|
| `backend/main.py` | FastAPI app construction, lifespan config guard, CORS, CSRF, sliding-window rate limiter, security headers, global 500 handler, API router mounting. | `_parse_allowed_origins`, `_init_sentry`, `_app_lifespan`, `_check_public_rate_limit`, `reset_rate_limit_buckets`, `_is_trusted_csrf_origin`, `csrf_and_security_headers`, `global_exception_handler` | FastAPI, Sentry SDK, `app.config`, `app.api.router`. Entrypoint for `uvicorn main:app` & tests. |
| `backend/app/config/config.py` | Centralized environment parsing, blank-string normalization, and fail-fast production startup validator. | `Settings(BaseSettings)`, `validate_production_configuration` | `pydantic_settings`, `SecretStr`. Imported globally across all backend modules. |
| `backend/app/database.py` | Lazy SQLAlchemy engine & `sessionmaker` creation, SQLite FK pragma hook, FastAPI `get_db` generator, PostGIS check. | `create_engine_for_url`, `get_engine`, `get_session_factory`, `get_db`, `verify_postgis` | `sqlalchemy`, `app.config`. Used by FastAPI deps, workers, orchestration. |
| `backend/app/celery_app.py` | Celery instance bound to `REDIS_URL`, Windows `solo` worker pool defaults, soft/hard limits, TCP broker probe. | `celery`, `is_redis_broker_reachable`, `redact_url_credentials` | `celery`, `redis`, `socket`, `app.config`. Used by `api/pipelines.py`, `api/health.py`, `workers/pipeline_tasks.py`. |
| `backend/app/workers/pipeline_tasks.py` | Celery task execution for full/rerun multi-agent LangGraph runs with exponential jittered retries and DB failure persistence. | `execute_pipeline`, `rerun_pipeline_agents`, `_load_job_and_product`, `_mark_job_failed`, `_compute_retry_countdown`, `_build_product_input` | `celery_app`, `orchestration.graph`, `orchestration.registry`, `product_context_service`. |

#### Group 2 — Backend API Routers (`backend/app/api/`)

| File | Prefix & Role | Key Functions / Schemas | Supports Feature |
|---|---|---|---|
| `app/api/__init__.py` | Root API router aggregation under `/api`. | `router` | Global HTTP routing. |
| `app/api/health.py` | Health, DB readiness, and Celery/Redis dependency probes. | `health_check`, `readiness_check`, `service_health` | Operational readiness & Settings diagnostics. |
| `app/api/auth.py` | Register, login, cookie refresh, logout, `/me`, settings, password change/recovery, public contact form. | `register`, `login`, `refresh_session`, `logout`, `get_me`, `update_me`, `change_password`, `get_settings`, `patch_settings`, `forgot_password`, `reset_password`, `submit_contact_inquiry` | Multi-tenant auth, session lifecycle & profile settings. |
| `app/api/products.py` | Product CRUD, document-first creation, image/doc asset uploads (`10 MiB` cap), preview/content serving, AI extraction & confirmation. | `list_products`, `create_product`, `create_product_from_documents_endpoint`, `read_product`, `update_product`, `delete_product`, `get_product_profile`, `upload_product_images`, `upload_product_documents`, `get_product_asset_content`, `preview_product_asset`, `remove_product_asset`, `extract_product_profile_endpoint`, `confirm_product_profile_endpoint` | Flexible Product Intelligence & Asset Extraction. |
| `app/api/locations.py` | Authenticated city/state autocomplete & coordinate reverse geocoding. | `ReverseGeocodeRequest`, `search_candidate_locations`, `reverse_lookup_location` | Interactive OSM/Leaflet Market Picker. |
| `app/api/jobs.py` | Legacy/simple job creation and status with human-readable run naming. | `list_jobs`, `create_job`, `get_job_status` | Analysis run metadata & Dashboard. |
| `app/api/pipelines.py` | Multi-agent run submission (Strategy A/B), status/results, scoped downstream rerun, retry, cancel, Redis/sync fallback dispatch. | `SelectedLocationInput`, `PipelineCreateRequest`, `list_pipelines`, `start_pipeline`, `get_pipeline_status`, `get_pipeline_results`, `rerun_pipeline`, `retry_pipeline`, `cancel_pipeline`, `_enqueue_pipeline` | Market Expansion Wizard & Pipeline Tracker. |
| `app/api/agents.py` | Direct authenticated single-agent invocation endpoints for all 10 agents (`_verify_payload_ownership`). | All 10 `analyze_*` / `recommend_*` / `validate_*` routes | Individual agent testing & `LocationsPage` / `AgentsExplorerPage`. |
| `app/api/knowledge_ingestion.py` | KB-A/KB-B management, multipart file uploads, status/version inspection, atomic failed-job retry. | `KnowledgeBaseCreateRequest`, `KnowledgeBaseRead`, `list_knowledge_bases`, `create_knowledge_base`, `list_kb_documents`, `upload_knowledge_document`, `get_document_status`, `get_document_versions`, `retry_failed_ingestion_job` | Knowledge Base A & B ingestion. |
| `app/api/knowledge_retrieval.py` | Tenant-isolated KB lexical/BM25/hybrid search, grounded RAG Q&A, citation lookup. | `search_knowledge`, `answer_knowledge_query`, `get_citation` | Knowledge Base Search & Citation Verification. |
| `app/api/playbooks.py` | 17-section Playbook generation/regeneration, list/retrieve, ReportLab A4 PDF export & file download. | `list_playbooks`, `generate_playbook`, `get_playbook_for_pipeline`, `get_playbook`, `regenerate_playbook`, `export_playbook_pdf`, `download_playbook_pdf` | Expansion Playbooks & PDF Reporting. |
| `app/api/copilot.py` | Copilot conversation CRUD, sync structured turn, real token SSE streaming, message citations. | `create_conversation`, `list_conversations`, `get_conversation`, `update_conversation`, `delete_conversation`, `send_message`, `stream_message`, `get_message_citations` | Separate AI Copilot Experience. |

#### Group 3 — Database Models & Migrations (`backend/app/models/`, `backend/alembic/`)

| File | Entity / Table(s) | Key Classes & Enums | Supported Features |
|---|---|---|---|
| `app/models/base.py` | Base mixins & JSONB dialect adapter | `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`, `JSONType`, `utcnow` | All 20 tables. |
| `app/models/user.py`, `user_session.py`, `user_settings.py`, `password_reset_token.py` | `users`, `user_sessions`, `user_settings`, `password_reset_tokens` | `User`, `UserSession`, `UserSettings`, `PasswordResetToken` | Multi-tenant auth, session rotation, user preferences, reset tokens. |
| `app/models/product.py`, `product_asset.py`, `product_variant.py` | `products`, `product_assets`, `product_variants` | `Product`, `ProductType` (`HARD`/`SOFT`/`IDEA`), `ProductAsset`, `AssetKind`, `ExtractionStatus`, `ProductVariant` | Product profiles, uploaded images/docs, localized variants. |
| `app/models/location.py` | `locations` | `Location` (country/state/district/city/lat/lng + range checks) | Target geographic market records. |
| `app/models/pipeline_job.py`, `agent_output.py` | `pipeline_jobs`, `agent_outputs` | `PipelineJob`, `JobStatus`, `AgentOutput`, `AgentExecutionStatus` | Strategy A/B jobs, selected locations, persisted 10-agent results. |
| `app/models/knowledge_base.py`, `knowledge_document.py`, `knowledge_document_version.py`, `knowledge_chunk.py`, `embedding_record.py`, `knowledge_ingestion_job.py`, `knowledge_citation.py` | 7 Phase-3 KB & RAG tables | `KnowledgeBase` (`KB_A`/`KB_B`), `KnowledgeDocument`, `KnowledgeDocumentVersion`, `KnowledgeChunk`, `EmbeddingRecord`, `KnowledgeIngestionJob`, `KnowledgeCitation` | Dual KB ingestion, SHA-256 versioning, BM25/embedding vectors, citations. |
| `app/models/expansion_playbook.py` | `expansion_playbooks` | `ExpansionPlaybook` | 17-section Playbook persistence, PDF filename, versioning. |
| `app/models/copilot_conversation.py`, `copilot_message.py` | `copilot_conversations`, `copilot_messages` | `CopilotConversation`, `CopilotMessage`, `CopilotRole` | Multi-turn Copilot threads, `client_request_id` idempotency. |
| `alembic/versions/20261127_0001..20261204_0008` | 8 sequential Alembic schema migrations | DDL upgrade/downgrade functions | Schema evolution from core MVP → KB → Playbook → Copilot → Auth → Product Assets & Strategy. |

#### Group 4 — Shared Agent Orchestration (`backend/app/orchestration/`)

| File | Responsibility | Key Classes / Functions | Used By |
|---|---|---|---|
| `orchestration/state.py` | Typed workflow state and parallel reducer functions. | `PipelineLifecycleStatus`, `PipelineState`, `_merge_dicts`, `_merge_unique_list`, `_last_value` | `graph.py`, `nodes.py`, `workers/pipeline_tasks.py`. |
| `orchestration/registry.py` | Canonical 10-agent order, mandatory dependency specs, and downstream scoped rerun propagation. | `AGENT_ORDER`, `AGENT_SPECS`, `AgentSpec`, `validate_agent_names`, `get_downstream_dependents`, `compute_rerun_scope` | `api/pipelines.py`, `workers/pipeline_tasks.py`. |
| `orchestration/graph.py` | Compiles LangGraph `StateGraph(PipelineState)` DAG with per-node DB session isolation & `StaticPool` thread lock. | `build_pipeline_graph`, `build_initial_state`, `_make_conditional_node`, `_resolve_session_factory` | `workers/pipeline_tasks.py`, pipeline integration tests. |
| `orchestration/nodes.py` | 10 LangGraph node adapters transforming shared `PipelineState` into typed agent inputs & persisting outputs/skips/failures. | `NODE_FN_REGISTRY`, `node_product_profiler`..`node_business_growth_optimizer`, `_check_mandatory_upstream`, `_finalize_node_run`, `_resolve_location_fields` | `orchestration/graph.py`. |
| `orchestration/exceptions.py` | Orchestration exception hierarchy and retryability classifier for Celery backoff. | `OrchestrationError`, `OrchestrationValidationError`, `OrchestrationNotFoundError`, `OrchestrationConflictError`, `TransientOrchestrationError`, `classify_error_retryability` | `api/pipelines.py`, `workers/pipeline_tasks.py`. |

#### Group 5 — All 10 AI Agents (`backend/app/agents/`) & Shared Schemas (`backend/app/schemas/`)

| Package / File | Stage | Key Classes / Functions | Supporting Domain Logic |
|---|---|---|---|
| `app/agents/base.py` | Shared | `FieldProvenance`, `AgentExecutionMode`, `ExecutionProvenanceMode`, `AgentExecutionProvenance`, `AgentExecutionMeta`, `DualKBEvidence`, `ExternalResearchSourceRecord`, `retrieve_dual_kb_evidence`, `get_unified_product_context_for_agent`, `collect_external_web_evidence`, `build_enriched_agent_prompt`, `build_agent_execution_provenance`, `apply_execution_provenance`, `invoke_agent_llm`, `persist_agent_output` | Shared KB isolation, unified product context formatting, prompt-injection sanitization, Tavily collection, LLM invocation tracing, provenance metadata. |
| `app/agents/product_profiler/` | Stage 1 | `agent.py`, `categories.py` (`CategoryProfile`, `resolve_category_profile`), `schemas.py` | 13 categories, disallowed safety filter, readiness scoring, INR positioning, unified context + web enrichment. |
| `app/agents/location_recommender/` | Stage 2 | `agent.py`, `scoring.py` (`ScoredCandidate`, `score_candidate_location`), `schemas.py` | Strategy A origin-excluding market discovery vs Strategy B mandatory target lock, qualitative external-research fallback. |
| `app/agents/cultural_analyst/` | Stage 3 (Parallel) | `agent.py` (`_compute_deterministic_compatibility`), `schemas.py` | Regional language, festival, dietary, packaging & buyer compatibility grounded in KB-A/KB-B + Tavily. |
| `app/agents/geo_intelligence/` | Stage 3 (Parallel) | `agent.py`, `scoring.py` (`score_geo_criteria`), `schemas.py` | Geographic distribution & logistics suitability without fabricated census/GIS data. |
| `app/agents/success_analog_advisor/` | Stage 4 | `agent.py`, `scoring.py` (`classify_analog_outcome`, `score_analog_chunk`), `schemas.py` | KB-B precedent similarity matching (RapidFuzz) + external case research (`no` sales forecasting). |
| `app/agents/creative_modifier/` | Stage 5 | `agent.py` (`_detect_unsupported_claims`), `schemas.py` | Localized messaging/copy recommendations + unsupported medical/health/green/cert claim filter. |
| `app/agents/visual_adaptation/` | Stage 6 | `agent.py`, `schemas.py` (`VisualAdaptationMode.DESIGN_RECOMMENDATION_ONLY`) | Textual visual/UI/packaging adaptation recommendations (`image_generated=False`). |
| `app/agents/compliance_validator/` | Stage 7 (Parallel) | `agent.py`, `schemas.py` (`RegulatoryEvidenceStatus`, `OverallComplianceStatus`) | KB-A regulatory evaluation + country-specific statutory screening; blocks commercial blogs from proving compliance. |
| `app/agents/risk_simulator/` | Stage 7 (Parallel) | `agent.py`, `scoring.py` (`compute_ordinal_severity`, `summarize_overall_risk`), `schemas.py` | Deterministic 3×3 ordinal risk matrix + 3 illustrative scenarios + upstream risk aggregation. |
| `app/agents/business_growth_optimizer/` | Stage 8 | `agent.py`, `scoring.py` (`normalize_unit_price`, `compute_profitability_and_breakeven`, `build_channel_pricing_recommendations`), `schemas.py` | Cross-agent synthesis across all 9 prior agents, rated channel cards, price/margin honesty, `strategy_b_adaptation_proposal`. |
| `app/schemas/` (`auth.py`, `copilot.py`, `job.py`, `knowledge_*.py`, `playbook.py`, `product.py`, + legacy agent schemas) | Shared API & Compat | `ProductCreate`/`Read`, `PlaybookResponse`, `CopilotTurnResponse`, `KnowledgeSearchRequest`, `SalesForecasterOutput` (legacy compat) | FastAPI request/response serialization & backward test compatibility. |

#### Group 6 — LLM, Web Research, RAG, Product Intelligence, Playbook, Copilot & Geography Services (`backend/app/llm.py`, `tools/`, `services/`)

| Module | Primary Domain | Key Classes / Functions |
|---|---|---|
| `app/llm.py` | Multi-provider LLM gateway | `LLMError`, `generate_structured`, `stream_text`, `generate_text`, `generate_structured_from_image`, quota/overload cooldowns, 3-stage JSON extraction & repair loop. |
| `app/services/llm_service.py` | Cached LLM service facade | `LLMServiceError`, `generate_structured_output`, `stream_text_output`, SHA-256 service cache, trace pass-through, secret redaction. |
| `app/tools/web_research.py` | External Tavily research | `ExternalResearchResult`, `ExternalResearchBundle`, `classify_external_source` (12 categories), `assess_external_source_quality`, `classify_external_freshness`, `_detect_external_contradictions`, `research_for_agent_role`, thread-safe 256-entry LRU cache. |
| `app/services/auth_service.py` | Auth & tenant isolation | `hash_password`/`verify_password` (`scrypt`), JWT (`PyJWT`), refresh session rotation, password reset tokens, `get_current_user`, `ensure_resource_owner`. |
| `app/services/document_storage_service.py` | Upload validation & atomic I/O | `validate_and_store_upload`, magic-byte/ZIP validation, path traversal guard, `PayloadTooLargeError`. |
| `app/services/text_extraction_service.py` | KB text extraction | `extract_text_from_bytes` (`PDF`/`DOCX`/`TXT`), `ScannedPDFUnsupportedError`, per-page attribution. |
| `app/services/chunking_service.py` | Document chunking | `chunk_text` (LangChain `RecursiveCharacterTextSplitter`, 1000/200 chars), `TextChunk`. |
| `app/services/embedding_service.py` | Embedding abstraction | `UnconfiguredEmbeddingProvider`, `MockEmbeddingProvider`, `get_embedding_provider`. |
| `app/services/knowledge_ingestion_service.py` | KB ingestion pipeline | `ingest_uploaded_document`, `retry_ingestion_job` (atomic SQL claim), SHA-256 deduplication, savepoints. |
| `app/services/knowledge_retrieval_service.py` | KB retrieval & BM25 | `retrieve_knowledge` (DB lexical + `BM25Okapi` + optional genuine semantic cosine), owner/shared KB isolation. |
| `app/services/knowledge_rag_service.py` | Grounded RAG Q&A | `detect_prompt_injection_signals`, `sanitize_untrusted_chunk_text`, `generate_grounded_answer`. |
| `app/services/knowledge_citation_service.py` | Citation persistence | `create_citations_for_retrieved_chunks`, `get_citation_by_id` (`IntegrityError`-safe savepoints). |
| `app/services/evidence_assessment_service.py` | Evidence scoring | `assess_evidence`, `EvidenceConfidence`, URL requirement for `HIGH`/`MEDIUM`, stale/contradiction rules. |
| `app/services/product_profile_service.py` | Product docs & images | Multi-format extraction (PDF/DOCX/TXT/CSV/XLSX + Pillow/LLM vision), heuristic+LLM parsing, conflicts, manual precedence, confirmation, `create_product_from_documents`. |
| `app/services/product_context_service.py` | Unified context builder | `build_unified_product_context` merging manual, confirmed, extracted, custom attributes, asset excerpts & layered intelligence. |
| `app/services/product_domain_service.py` | Domain intelligence | `classify_product_domain` (15 domain rulesets), `evaluate_distribution_channels`, `validate_and_synthesize_recommendations`, `build_strategy_b_adaptation_proposal`. |
| `app/services/geography_service.py` | International geography | `infer_target_country`, `extract_origin_country`, `suggest_international_candidate_markets`, `resolve_display_language`, `resolve_local_currency`, `get_country_regulatory_context`. |
| `app/services/location_lookup_service.py` | Search & OSM Nominatim | `search_locations` (`INDIA_STATE_CATALOG`), `reverse_geocode_coordinates` (Mapbox / OSM Nominatim 1 req/sec + 24h cache / bbox retention). |
| `app/services/job_service.py` | Job naming & CRUD | `resolve_jobs_display_metadata`, `resolve_job_display_name`, `create_job`, `get_job`. |
| `app/services/playbook_service.py` | Playbook synthesis | `generate_playbook_for_job` (17 sections, `COMPLETE`/`PARTIAL`, consolidated citations & provenance). |
| `app/services/playbook_pdf_service.py` | A4 PDF rendering | ReportLab `render_playbook_pdf_to_path`, `_NumberedCanvas`, WinAnsi sanitization, atomic save. |
| `app/services/copilot_service.py` | Conversational AI Copilot | `classify_copilot_intent`, `_gather_adaptive_context`, `prepare_and_stream_message` (SSE), `send_message`, `_build_natural_fallback_text`, `client_request_id` idempotency. |

#### Group 7 — Frontend Application (`frontend/src/` & `frontend/public/`)

- **Entry, Config, Contexts, API, Hooks & Utils:** `main.jsx`, `App.jsx` (all routes), `index.css` (emerald `#087A5B` theme + dark/compact modes), `App.css`, `constants/agents.js`, `context/AuthContext.jsx`, `context/WorkspaceContext.jsx`, `api/client.js`, `api/endpoints.js`, `hooks/usePipelinePolling.js`, `utils/formatters.js`, `utils/validation.js`.
- **Layout & Shared Components:** `AppShell.jsx` (7-item business sidebar + mobile drawer + top Copilot pill), `PublicLayout.jsx`, `ProtectedRoute.jsx`, `BrandLogo.jsx` (paired with `public/brand/prodapt-logo.webp`, `.png`, `prodapt-mark.png`, `favicon.png`), `Card.jsx`, `StatusBadge.jsx`, `AnalysisRunSelect.jsx`, `InfoPopover.jsx`, `MarkdownMessage.jsx`, `ToastContainer.jsx`, `AgentResultCard.jsx`, `StrategyResultsView.jsx`.
- **Maps Components:** `LocationMap.jsx` (OpenStreetMap + Leaflet), `InteractiveLocationPicker.jsx` (search, map pin, reverse geocode, manual coordinates, priority reorder, Strategy B mandatory lock), `GeoIntelligenceMap.jsx` (legacy Mapbox GL component with honest empty/missing-token states).
- **Pages (21 Page Components across 20 Files):**
  - *Public (`pages/public/`):* `LandingPage.jsx`, `FeaturesPage.jsx`, `HowItWorksPage.jsx`, `ContactPage.jsx`, `LegalPages.jsx` (`TermsPage`, `PrivacyPage`).
  - *Auth (`pages/auth/`):* `LoginPage.jsx`, `SignupPage.jsx`, `ForgotPasswordPage.jsx`, `ResetPasswordPage.jsx`.
  - *Workspace (`pages/`):* `DashboardPage.jsx`, `ProductProfilerPage.jsx`, `MarketExpansionPage.jsx`, `LocationsPage.jsx`, `PipelinePage.jsx`, `AgentsExplorerPage.jsx`, `PlaybookPage.jsx`, `CopilotPage.jsx`, `KnowledgeBasePage.jsx`, `ProfilePage.jsx`, `SettingsPage.jsx`.

#### Group 8 — Tests, Scripts, Infrastructure & Documentation

- **Backend Tests (`backend/tests/` — 36 test files + `conftest.py` + `fixtures/real_world_12_scenarios.json`):** Isolated in-memory SQLite (`StaticPool`), offline LLM/external mocks by default, covering database, schemas, all 10 agents individually, RAG ingestion/retrieval/security, LangGraph orchestration, Playwright/API contracts, Playbook PDF, Copilot SSE/idempotency, auth/CSRF/rate-limit, OSM/Nominatim, flexible product intelligence, source quality, and 12 real-world scenarios.
- **Frontend Tests (`frontend/src/test/` — 15 test files + `setup.js`):** Vitest + React Testing Library + JSDOM testing formatters, validation, Axios refresh interceptor, polling hook, StatusBadge, Card, AgentResultCard, GeoIntelligenceMap, LocationMap, PlaybookPage, CopilotPage SSE, ProductProfilerPage, UX upgrades, and Auth/Public pages.
- **Infrastructure & Ops:** `docker-compose.yml` (PostGIS 16-3.4 + Redis 7 Alpine), `.env.example`, `backend/.env.example`, `frontend/.env.example`, `PRODAPT_DEPLOYMENT_GUIDE.md`, `backend/test_keys.py`, `backend/try_llm.py`, `backend/scratch/*.py`.

---

## Chapter 4 — Complete System Architecture & 12 Lifecycle Diagrams

### 4.1 Multi-Layer Architecture Narrative

- **Frontend Architecture:** Single-Page Application built on React 19, Vite 8, Tailwind CSS v4 (emerald green theme tokens in `index.css`), and React Router v7 (`App.jsx`). Uses two React contexts (`AuthContext` for cookie/JWT authentication and persisted preferences; `WorkspaceContext` for product/pipeline hydration, polling health indicators, and toasts), centralized Axios (`client.js`) with singleton 401 refresh deduplication and native `fetch` SSE streaming (`endpoints.js`), OpenStreetMap + Leaflet (`LocationMap.jsx`) for spatial workflows, and a 7-item business sidebar (`AppShell.jsx`).
- **Backend Architecture:** Modular FastAPI `0.115.5` application (`main.py`) enforcing fail-fast production startup validation, CORS, cookie-authenticated CSRF checks, in-memory sliding-window public rate limiting, and security headers. Business logic resides in 19 decoupled services (`app/services/`) cleanly separated from HTTP routers (`app/api/`) and ORM models (`app/models/`).
- **Database Architecture:** SQLAlchemy 2.x models (`20` tables) managed via 8 linear Alembic migrations (`20261127_0001` → `20261204_0008`), backed in runtime by PostgreSQL 16 (`postgis/postgis:16-3.4`) and in isolated test runs by in-memory SQLite (`StaticPool`) via dialect-agnostic `UUID` and `JSONType` (`JSONB` on Postgres). Note that geographic lat/lng coordinates use `Float` columns and JSON blobs rather than PostGIS geometry columns, and embeddings use `JSONType` float arrays rather than `pgvector`.
- **Background-Task Architecture:** Celery `5.7.0` with Redis `6.4.0` (`redis://localhost:6379/0`) executes `prodapt.execute_pipeline` and `prodapt.rerun_pipeline_agents` under soft/hard limits (`300s`/`360s`) and exponential jittered retries. Non-production configurations with `ALLOW_SYNC_PIPELINE_FALLBACK=True` automatically run the pipeline synchronously if Redis is unreachable, whereas `ENVIRONMENT=production` fails with `503`.
- **AI, Multi-Agent, KB, External Research & Copilot Architecture:** Single LLM wrapper (`app/llm.py`) routes `capable` (structured agent JSON + repair loop) and `fast` (streaming Copilot) tiers across Gemini and Groq with quota/overload cooldowns. LangGraph (`StateGraph`) runs 10 agents across 8 stages (including 2 parallel fan-outs) with per-node SQLAlchemy sessions (`sessionmaker`), dual-KB isolation (`KB-A` official/market vs. `KB-B` precedent analogs via BM25/hybrid retrieval), KB-independent Tavily live web research classified across 12 authority tiers, 17-section Playbook + ReportLab PDF generation, and a separate grounded SSE AI Copilot (`CopilotService`).

### 4.2 High-Level System Architecture Diagram

```mermaid
flowchart TB
    User["User Browser (React 19 + Vite 8 + Leaflet OSM)"]
    API["FastAPI Application (main.py: CORS, CSRF, Rate Limit, Headers)"]
    AuthSvc["Auth & Tenant Isolation Service (scrypt, PyJWT, HttpOnly Cookies)"]
    CoreSvc["Domain Services (Product, Profile, Context, Geography, Playbook, Copilot)"]
    PG[("PostgreSQL 16 (20 ORM Tables + JSONB)")]
    Redis[("Redis 7 Broker & Result Backend")]
    Worker["Celery Worker (--pool=solo / prefork)"]
    LG["LangGraph StateGraph (10 Domain Agents, 8 Stages)"]
    KB["Dual Knowledge Base (KB-A & KB-B + BM25 / Optional Embeddings)"]
    Ext["Tavily External Web Research + OSM Nominatim"]
    LLM["Unified LLM Gateway (app/llm.py: Gemini & Groq + Cooldowns)"]
    FS[("Local Storage (storage/knowledge, playbooks, products)")]

    User -- "HTTPS / REST / SSE (withCredentials)" --> API
    User -- "Map Tiles" --> OSM["OpenStreetMap Tile Server"]
    API --> AuthSvc
    API --> CoreSvc
    API -- "Health / Enqueue" --> Redis
    AuthSvc --> PG
    CoreSvc --> PG
    CoreSvc --> FS
    CoreSvc --> KB
    CoreSvc --> Ext
    CoreSvc --> LLM
    Redis --> Worker
    Worker --> LG
    LG --> PG
    LG --> KB
    LG --> Ext
    LG --> LLM
```

### 4.3 Frontend-to-Backend Request Lifecycle

```mermaid
sequenceDiagram
    participant UI as "React Component / Page"
    participant AX as "apiClient (Axios withCredentials)"
    participant MW as "FastAPI Middleware (main.py)"
    participant RT as "FastAPI Router & Depends(get_current_user)"
    participant SV as "Backend Service + SQLAlchemy Session"
    participant DB as "PostgreSQL"

    UI->>AX: "Call endpoint wrapper in endpoints.js"
    AX->>MW: "HTTP Request + prodapt_access HttpOnly Cookie"
    MW->>MW: "Check public POST rate limit (if applicable)"
    MW->>MW: "Check Origin / Sec-Fetch-Site CSRF (if cookie-auth unsafe method)"
    MW->>RT: "Forward request"
    RT->>SV: "Validate JWT & active UserSession in DB"
    alt "Access Token Expired (401)"
        RT-->>AX: "401 Unauthorized"
        AX->>MW: "POST /api/auth/refresh (deduplicated singleton promise)"
        MW->>SV: "Rotate UserSession refresh_token_hash + issue new JWT"
        SV-->>AX: "200 Set-Cookie (rotated tokens)"
        AX->>MW: "Retry original request once"
    end
    SV->>DB: "Execute ownership-scoped query / mutation"
    DB-->>SV: "Rows / Commit"
    SV-->>RT: "Pydantic Response Schema"
    RT-->>MW: "HTTP 200/201/204"
    MW-->>UI: "Response + nosniff / X-Frame-Options / Referrer headers"
```

### 4.4 Product Creation and Asset Ingestion Lifecycle

```mermaid
flowchart LR
    Start["Product Intake Mode Choice (ProductProfilerPage.jsx)"]
    ModeA["Mode A: Manual Entry (POST /api/products/)"]
    ModeB["Mode B: Upload Documents Only (POST /api/products/from-documents)"]
    ModeC["Mode C: Combined Manual + Documents/Images"]
    Valid["File Validation (<=10 MiB, Extension, MIME, Magic Bytes / Pillow Verify)"]
    Disk[("storage/products/<product_id>/<uuid>.<ext>")]
    Extract["Text & Vision Extraction (PDF/DOCX/TXT/CSV/XLSX + Gemini/Groq Vision)"]
    Save["Persist Product + ProductAsset Rows (status=EXTRACTED / UNSUPPORTED_VISION / FAILED)"]
    Review["Optional Trigger POST /api/products/{id}/extract & /confirm"]

    Start --> ModeA --> Save
    Start --> ModeB --> Valid --> Disk --> Extract --> Save --> Review
    Start --> ModeC --> ModeA
    ModeC --> Valid
```

### 4.5 Document Extraction, Conflict Detection & Provenance Lifecycle

```mermaid
flowchart TD
    Assets["Uploaded ProductAssets (PDF / DOCX / TXT / CSV / XLSX / Images)"]
    Manual["User-Supplied Manual Product Fields & Custom Attributes"]
    Parse["Heuristic Regex Parser + Structured LLM Extraction (_LLMExtractedProductFields)"]
    Vision["Multimodal Vision Extraction (app/llm.py -> Extracted or UNSUPPORTED_VISION)"]
    PageAttr["Page Attribution (_infer_page_number_from_text [Page N])"]
    Normalize["Compare Normalized Values Across All Sources (_normalize_compare_value)"]
    Conflict{"Distinct Normalized Values > 1?"}
    Provenance["Assign Provenance Tiers (MANUAL Precedence -> USER_CONFIRMED / CONFLICTING / EXTRACTED_* / UNKNOWN)"]
    Confirm["User Reviews & Calls POST /api/products/{id}/confirm (Override, Accept, Reject, Resolve)"]
    Unified["build_unified_product_context() + build_layered_product_intelligence()"]

    Assets --> Parse --> PageAttr --> Normalize
    Assets --> Vision --> Normalize
    Manual --> Normalize
    Normalize --> Conflict
    Conflict -- "Yes" --> Provenance
    Conflict -- "No" --> Provenance
    Provenance --> Confirm --> Unified
```

### 4.6 Knowledge Ingestion and Retrieval (RAG) Lifecycle

```mermaid
flowchart TB
    Upload["Upload Document (.pdf/.docx/.txt <=10 MiB) to KB-A or KB-B"]
    Storage["validate_and_store_upload() -> Atomic Temp Write & fsync"]
    Hash["SHA-256 Deduplication Check per KnowledgeBase"]
    TextExt["extract_text_from_bytes() (pypdf / python-docx / decoded TXT)"]
    Version["Create/Increment KnowledgeDocumentVersion"]
    Chunk["LangChain RecursiveCharacterTextSplitter (1000 chars, 200 overlap)"]
    Embed["get_embedding_provider() (none=PENDING | mock=MockVector | semantic)"]
    Persist[("Save KnowledgeChunks + EmbeddingRecords + Job COMPLETED")]

    Query["Agent or Copilot Query (KB-A and/or KB-B, owner_id / shared)"]
    Iso["Tenant & Version Isolation Filter (owner_id IS NULL OR owner_id == user)"]
    Score["DB Lexical Candidate Fetch + BM25Okapi (+ Cosine if non-mock semantic)"]
    Assess["assess_evidence() (URL Check, Staleness, Contradiction, Confidence Tier)"]
    Cite["create_citations_for_retrieved_chunks() + sanitize_untrusted_chunk_text()"]

    Upload --> Storage --> Hash --> TextExt --> Version --> Chunk --> Embed --> Persist
    Persist --> Query --> Iso --> Score --> Assess --> Cite
```

### 4.7 Complete 10-Agent LangGraph Workflow

```mermaid
flowchart TD
    S(["START"]) --> PP["Stage 1: product_profiler (Mandatory)"]
    PP --> LR["Stage 2: location_recommender (Mandatory)"]
    LR --> CA["Stage 3 Parallel: cultural_analyst"]
    LR --> GI["Stage 3 Parallel: geo_intelligence"]
    CA --> SAA["Stage 4 Fan-In: success_analog_advisor"]
    GI --> SAA
    SAA --> CM["Stage 5: creative_modifier"]
    CM --> VA["Stage 6: visual_adaptation"]
    VA --> CV["Stage 7 Parallel: compliance_validator (KB-A + Regulators)"]
    VA --> RS["Stage 7 Parallel: risk_simulator (3x3 Ordinal Matrix)"]
    CV --> BGO["Stage 8 Fan-In: business_growth_optimizer (Cross-Agent Synthesis)"]
    RS --> BGO
    BGO --> E(["END (Note: AI Copilot is a Separate Layer Above Pipeline)"])
```

### 4.8 Strategy A Workflow — Discover Best Markets

```mermaid
flowchart TD
    AStart["User Selects Strategy A (DISCOVER_BEST_MARKETS) + Objective / Optional Preferred Places"]
    AOrigin["extract_origin_country() Detects Home Market (Excluded from Discovery Candidates)"]
    ACand["location_recommender: Merge Preferred Places + suggest_international_candidate_markets() / Approved States"]
    AKB{"KB-A & KB-B Evidence Found?"}
    AScored["Deterministic Weighted Scoring (6 Weights over Available Criteria Only) + _LLMLocationSynthesis"]
    APrelim["Flexible Geography Qualitative Evaluation via Tavily External Research (_extract_ext_insights)"]
    ADown["Downstream 8 Agents Analyze Top Market Selection (Language, Geo, Analogs, Creative, Visual, Compliance, Risk, GTM)"]
    AOut["StrategyResultsView: Multi-Market Comparison Table + Channels + Guardrails + Ranked Cards"]

    AStart --> AOrigin --> ACand --> AKB
    AKB -- "Yes" --> AScored --> ADown
    AKB -- "No (or International Mode)" --> APrelim --> ADown
    ADown --> AOut
```

### 4.9 Strategy B Workflow — Expand Into Selected Location

```mermaid
flowchart TD
    BStart["User Locks Mandatory Target Country / State / City (MANDATORY_TARGET_LOCATION, allow_ai_discovery=False)"]
    BPres["location_recommender Forces mandatory_target_preserved=True & selection_type=MANDATORY"]
    BReg["geography_service.get_country_regulatory_context() Resolves Target Country Authorities & Languages"]
    BFair["Fair Origin Evaluation (no_modification_justified Check: Does NOT Force Adaptation Automatically)"]
    BProp["product_domain_service.build_strategy_b_adaptation_proposal() Builds Retain vs Optional Concept, Materials, Costs & Pilot Plan"]
    BDown["compliance_validator, cultural_analyst, creative_modifier, risk_simulator & business_growth_optimizer Align to Target Country"]
    BOut["StrategyResultsView (strategy-b-results): Adaptation Decision Cards + Regulatory Checklist + Channels + OSM Pin"]

    BStart --> BPres --> BReg --> BFair --> BProp --> BDown --> BOut
```

### 4.10 External Research and Evidence Quality Lifecycle

```mermaid
flowchart LR
    Role["Agent Role + Product + Country + Domain Facets"]
    Q["build_agent_research_query() (<=300 chars)"]
    Cache{"In-Process LRU Cache Hit? (256 max, 3600s TTL)"}
    Tavily["TavilyClient.search(max_results 1..5, timeout)"]
    Clean["normalize_external_url() (Strip utm_* / 17 Tracking Params, Deduplicate)"]
    Auth["classify_external_source() (12 Strict Domain/Host Categories)"]
    Fresh["parse_publication_date() & classify_external_freshness() (CURRENT / OLD / OUTDATED / UNKNOWN_DATE)"]
    Qual["assess_external_source_quality() (Quality Score 0..1 & Label HIGH/MEDIUM/LOW/UNVERIFIED)"]
    Contra["_detect_external_contradictions() (Opposing Claims & 2x Price Divergence)"]
    Gate["Compliance Safety Gate (RegulatoryEvidenceStatus Blocks Commercial Blogs from Compliance Proof)"]

    Role --> Q --> Cache
    Cache -- "Hit" --> Clean
    Cache -- "Miss" --> Tavily --> Clean
    Clean --> Auth --> Fresh --> Qual --> Contra --> Gate
```

### 4.11 Expansion Playbook and PDF Generation Lifecycle

```mermaid
flowchart TD
    Req["POST /api/playbooks/pipelines/{job_id}/generate"]
    Check{"Pipeline Status Terminal? (COMPLETED or FAILED with allow_partial=True)"}
    Load["Load Product, Unified Context, PipelineJob, All Completed AgentOutputs & Citations"]
    Build["playbook_service._build_sections() Synthesizes 17 Structured PlaybookSections"]
    Prov["Collect Consolidated Citations (KB + EXT) & Agent Execution Provenance Summary"]
    PersistPB[("Save ExpansionPlaybook (version, COMPLETE/PARTIAL, playbook_data JSONB)")]
    PDFReq["POST /api/playbooks/{playbook_id}/export/pdf"]
    Render["playbook_pdf_service.render_playbook_pdf_to_path() (ReportLab A4, WinAnsi Sanitize, 2-Pass Numbered Footer)"]
    DiskPDF[("storage/playbooks/<safe_filename>.pdf (Atomic Temp -> os.replace)")]
    Download["GET /api/playbooks/{playbook_id}/pdf (FileResponse application/pdf)"]

    Req --> Check
    Check -- "No" --> Err409["409 Conflict"]
    Check -- "Yes" --> Load --> Build --> Prov --> PersistPB --> PDFReq --> Render --> DiskPDF --> Download
```

### 4.12 AI Copilot Request & SSE Streaming Lifecycle

```mermaid
sequenceDiagram
    participant U as "CopilotPage.jsx"
    participant API as "POST /api/copilot/conversations/{id}/messages/stream"
    participant CP as "copilot_service.py"
    participant CTX as "Adaptive Context Tools (Product, Job, Playbook, KB, Tavily)"
    participant LLM as "llm_service.stream_text_output (fast tier)"

    U->>API: "JSON { content, client_request_id } + Auth Cookie"
    API->>CP: "prepare_and_stream_message()"
    CP->>CP: "Validate ownership, check _lookup_idempotent_turn()"
    CP->>CP: "_sanitize_user_text() (strip tags, count injection patterns) + classify_copilot_intent()"
    CP->>CTX: "_gather_adaptive_context() (Skip heavy loads on general_chat; optional Tavily if <2 KB chunks)"
    CTX-->>CP: "Compact Project Payload + Untrusted Evidence XML Tags + Citations"
    API-->>U: "SSE event: start"
    CP->>LLM: "Stream tokens with system safety boundaries"
    loop "Every Token Chunk"
        LLM-->>API: "Delta chunk"
        API-->>U: "SSE event: delta (buffered via requestAnimationFrame in React)"
    end
    alt "LLM Streaming Fails"
        CP->>CP: "_build_natural_fallback_text() (Question-aware, workspace-grounded fallback)"
        API-->>U: "SSE event: delta (fallback reply)"
    end
    CP->>CP: "_persist_turn_on_session() on independent Session"
    API-->>U: "SSE event: done (Persisted CopilotTurnResponse + Citations + SuggestedActions)"
```

### 4.13 Authentication and Tenant-Isolation Flow

```mermaid
flowchart TD
    Login["POST /api/auth/login or /register (Rate Limited 60/min or 40/min)"]
    Verify["scrypt Hash Verification + User.is_active Check"]
    Session["Create UserSession (SHA-256 refresh_token_hash, expires_at)"]
    Cookies["Set HttpOnly Lax Cookies (prodapt_access path=/, prodapt_refresh path=/api/auth)"]
    Req["Authenticated Request -> get_current_user()"]
    TokenCheck{"Bearer Header or prodapt_access Cookie Valid JWT + Active Non-Revoked UserSession?"}
    OwnerCheck["ensure_resource_owner(record.owner_id, current_user, allow_shared_null=...)"]
    Allow["Execute Scoped DB Query (Filtered by owner_id == current_user.id)"]
    Deny["Return 404 Not Found (Hides Cross-Tenant Existence) or 401 Unauthorized"]

    Login --> Verify --> Session --> Cookies --> Req --> TokenCheck
    TokenCheck -- "No" --> Deny
    TokenCheck -- "Yes" --> OwnerCheck
    OwnerCheck -- "Mismatch" --> Deny
    OwnerCheck -- "Match (or Shared KB NULL)" --> Allow
```

---

## Chapter 5 — Feature Documentation: Auth, Product Management, Document Intelligence, Knowledge Base & External Research

### 5.1 Subsystem A — User Authentication, Session Lifecycle & Account Management

- **Business Purpose & Problem Solved:** Protects each customer's product formulas, uploaded specification documents, private market knowledge bases, pipeline analyses, playbooks, and Copilot chats inside a strict multi-tenant workspace while preserving seamless session persistence across page refreshes.
- **Technical Implementation:** Implemented in [`backend/app/services/auth_service.py`](file:///C:/dev/prodapt/backend/app/services/auth_service.py), [`backend/app/api/auth.py`](file:///C:/dev/prodapt/backend/app/api/auth.py), and [`backend/main.py`](file:///C:/dev/prodapt/backend/main.py).
  - **Password Hashing:** OpenSSL `hashlib.scrypt` (`N=16384`, `r=8`, `p=1`, `dklen=64`, 16-byte random salt) verified with constant-time `hmac.compare_digest`.
  - **Tokens & Rotation:** `PyJWT` (`HS256`) access tokens (`60m` default lifetime, claim `sid` linked to `UserSession`) paired with 48-byte URL-safe opaque refresh tokens hashed via SHA-256 in `user_sessions`. `POST /api/auth/refresh` validates session non-revocation/expiry and rotates `refresh_token_hash` in-place while minting a new access JWT.
  - **Logout & Password Reset:** `POST /api/auth/logout` sets `revoked_at` on the active `UserSession` and clears cookies. `POST /api/auth/forgot-password` generates a 36-byte SHA-256-hashed `PasswordResetToken` (`30m` expiry, never echoed in HTTP responses) and always returns HTTP `200` to prevent account enumeration; `POST /api/auth/reset-password` validates single-use expiry, updates password, and revokes *all* active `UserSession` rows.
  - **CSRF, CORS & Rate Limiting:** Browser requests carrying cookies on unsafe methods (`POST`/`PUT`/`PATCH`/`DELETE`) without Bearer auth must pass `Origin` and `Sec-Fetch-Site != cross-site` validation; public auth/contact `POST` routes enforce an in-memory per-(IP, path) 60s sliding window (`login: 60`, `register: 40`, `forgot/reset/contact: 20`).
- **Frontend Modules:** [`AuthContext.jsx`](file:///C:/dev/prodapt/frontend/src/context/AuthContext.jsx), [`ProtectedRoute.jsx`](file:///C:/dev/prodapt/frontend/src/components/auth/ProtectedRoute.jsx), [`client.js`](file:///C:/dev/prodapt/frontend/src/api/client.js), `LoginPage.jsx`, `SignupPage.jsx`, `ForgotPasswordPage.jsx`, `ResetPasswordPage.jsx`, `ProfilePage.jsx`, `SettingsPage.jsx`.
- **API Endpoints & Tables:** `/api/auth/{register,login,refresh,logout,me,change-password,settings,forgot-password,reset-password}`, `/api/public/contact`; tables `users`, `user_sessions`, `user_settings`, `password_reset_tokens`.
- **Tests Performed:** `tests/test_auth_and_reliability.py`, `tests/test_open_source_rag_and_security.py`, `frontend/src/test/AuthAndPages.test.jsx`, `client.test.js`, live Chrome/HTTP CSRF `403` and rate-limit `429` verification.
- **Limitations:** Outbound password-reset emails require configuring external SMTP (`SMTP_HOST` empty in local defaults); in-memory rate limiter operates per worker process rather than shared Redis.
- **Example Usage:** A user registers at `/signup` -> receives `HttpOnly` `prodapt_access` & `prodapt_refresh` cookies -> browser interceptor transparently refreshes expired access cookies via `/api/auth/refresh` on subsequent API calls.

### 5.2 Subsystem B — Flexible Product Management & Context Construction

- **Business Purpose & Problem Solved:** Eliminates rigid food-only forms by letting businesses define physical goods (`HARD`), software/digital products (`SOFT`), or early ideas (`IDEA`) with partial information, unlimited custom domain attributes, images, and uploaded spec files.
- **Technical Implementation:**
  - **Persistence & Assets:** [`backend/app/models/product.py`](file:///C:/dev/prodapt/backend/app/models/product.py) (`products` table with `owner_id`, JSON lists/dicts for `ingredients_or_materials`, `current_markets`, `type_details`, `product_metadata`, plus `profile_status` & `confirmed_profile` JSON snapshot). Uploaded files map to `product_assets`.
  - **Unlimited Custom Attributes & Uniqueness:** `product_profile_service.py` supports manual `custom_attributes` plus unique product-name collision suffixes when auto-naming from documents (`_generate_unique_product_name`).
  - **Centralized Non-Stale Context Builder:** [`backend/app/services/product_context_service.py`](file:///C:/dev/prodapt/backend/app/services/product_context_service.py) (`build_unified_product_context`) merges manual facts, approved extracted fields, unconfirmed suggestions, custom attributes, uploaded document excerpts, image notes, target locations, and optional live Tavily product context into `build_layered_product_intelligence()` across all 10 agents, Playbook, and Copilot.
- **Frontend & API:** `ProductProfilerPage.jsx` (`manual`, `documents`, and `combined` modes, custom-attribute key/value editor, CRUD), `/api/products/` CRUD + `/profile`.
- **Tests Performed:** `tests/test_product_api.py`, `tests/test_flexible_product_intelligence.py`, `tests/test_adaptive_platform.py`, `frontend/src/test/ProductProfilerPage.test.jsx`, `ProductExperienceUpgrade.test.jsx`.

### 5.3 Subsystem C — Product Document & Image Intelligence

- **Business Purpose & Problem Solved:** Extracts structured product attributes from existing catalogs, labels, brochures, spreadsheets, and packaging photos while tracking exact page provenance, flagging contradictions cleanly, and protecting user-entered ground truth from accidental overwrite.
- **Technical Implementation:** Implemented in [`backend/app/services/product_profile_service.py`](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py) and [`backend/app/services/text_extraction_service.py`](file:///C:/dev/prodapt/backend/app/services/text_extraction_service.py):
  - **Supported Formats:** Documents: `.pdf` (`pypdf`), `.docx` (`python-docx`), `.txt`, `.csv` (stdlib `csv`), `.xlsx` (stdlib `zipfile` + XML `sharedStrings.xml` parser, zero `openpyxl` dependency). Raster Images: `.png`, `.jpg`/`.jpeg`, `.webp` validated via `Pillow` (`Image.open().verify()`). Max `10 MiB` (`MAX_UPLOAD_SIZE_BYTES`) per file.
  - **Vision / OCR & Fallback:** Raster images call `app.llm.generate_structured_from_image` (Gemini vision or Groq vision-capable models if listed). Scanned PDFs lacking extractable text (`ScannedPDFUnsupportedError`) and image uploads during exhausted vision quotas cleanly record `ExtractionStatus.UNSUPPORTED_VISION` without guessing contents (`AI Copilot` explicitly refuses to fabricate unreadable file contents).
  - **Page-Level Attribution, Confidence & Provenance Tiers:** Multi-page PDFs embed `[Page N]` markers so `_infer_page_number_from_text` maps extracted attributes & `custom_attributes` back to page numbers and asset filenames. Provenance tiers assign `USER_CONFIRMED`, `USER_APPROVED_EXTRACTED`, `EXTRACTED_DOCUMENT`, `EXTRACTED_IMAGE`, `CONFLICTING`, or `UNKNOWN`. Confidence heuristics assign `1.0` (manual), `0.84` (LLM+heuristic doc extraction), `0.78` (vision LLM), `0.70` (deterministic regex heuristic).
  - **Conflict Detection & Manual Precedence:** Values from manual fields and all extracted assets are normalized via `_normalize_compare_value`. Whenever distinct normalized values disagree, fields move to `CONFLICTING` (while prioritizing user manual inputs as leading candidate) until the user edits, accepts, rejects, or resolves via `POST /api/products/{id}/confirm` (retaining last 20 revisions in `revision_history`).
- **Tests Performed:** `tests/test_flexible_product_intelligence.py`, `tests/test_product_experience_upgrade.py`, `frontend/src/test/ProductExperienceUpgrade.test.jsx`.
- **Limitations:** No local Tesseract OCR binary is integrated for scanned image-only PDFs; image extraction requires live multimodal quota on Gemini or Groq vision models.

### 5.4 Subsystem D — Dual Knowledge Base (`KB-A` / `KB-B`) & RAG Retrieval

- **Business Purpose & Problem Solved:** Separates authoritative market/cultural/regulatory rules (**KB-A**) from historical launch case studies and analogs (**KB-B**) so agents never cite commercial anecdotes as legal regulations, and enforces multi-tenant isolation across private and shared knowledge bases.
- **Technical Implementation:**
  - **Ingestion (`knowledge_ingestion_service.py`, `document_storage_service.py`, `chunking_service.py`):** Validates `.pdf`/`.docx`/`.txt` magic bytes/ZIP internals, deduplicates identical content per KB via SHA-256 (`DUPLICATE_SKIPPED` idempotent job), increments `KnowledgeDocumentVersion`, splits pages using LangChain `RecursiveCharacterTextSplitter` (`1000` chars / `200` overlap), and writes `KnowledgeChunk` + `EmbeddingRecord` inside `db.begin_nested()` savepoints. Failed jobs retry safely via atomic SQL claim (`UPDATE ... WHERE status='FAILED'`).
  - **Retrieval (`knowledge_retrieval_service.py`, `embedding_service.py`):** Filters strictly by `knowledge_base.owner_id IS NULL OR owner_id == user` and active document versions. Under default `EMBEDDING_PROVIDER=none`, ranks candidate chunks using SQL `ILIKE` token matching + exact coverage scoring blended with `rank_bm25.BM25Okapi` (`lexical_bm25`). Genuine non-mock vector embeddings unlock `hybrid` scoring (`0.4 * lex + 0.6 * cosine`).
  - **Evidence Assessment, Citations & Empty-KB Handling (`evidence_assessment_service.py`, `knowledge_citation_service.py`, `knowledge_rag_service.py`):** Requires `>=2` recent URL-backed independent docs for `HIGH` confidence (`>=1` URL-backed for `MEDIUM`), detects stale docs (`>5` yrs or past `effective_until`) and contradictions, creates deterministic `KnowledgeCitation` keys (`cit-{chunk_id}-{ver}`), isolates chunks in `<untrusted_evidence_data>` tags with injection detection, and returns explicit `insufficient_evidence` when KBs are empty rather than inventing citations.
- **API Endpoints & UI:** `/api/knowledge/{bases,documents,ingestion-jobs,search,answer,citations}`, [`KnowledgeBasePage.jsx`](file:///C:/dev/prodapt/frontend/src/pages/KnowledgeBasePage.jsx).
- **Tests Performed:** `tests/test_phase3_knowledge.py`, `tests/test_knowledge_ingestion_units.py`, `tests/test_knowledge_ingestion_pipeline.py`, `tests/test_knowledge_retrieval_cp3.py`, `tests/test_open_source_rag_and_security.py`.
- **Limitations:** Default local installation uses lexical/BM25 (`EMBEDDING_PROVIDER=none`) without pgvector dense vector indexing; `GET /api/knowledge/citations/{citation_id}` verifies authentication but not resource ownership on `citation_id`.

### 5.5 Subsystem E — External Web Research & Source Quality Classification

- **Business Purpose & Problem Solved:** Enables real-world market, tariff, competitor, cultural, and regulatory lookup across global geographies even when users upload zero internal knowledge base documents, while shielding users from untrusted blogs or stale data masquerading as legal compliance.
- **Technical Implementation (`backend/app/tools/web_research.py`):**
  - **Role-Targeted Query Builder:** Combines product name, category domain facets (from `product_domain_service.py`), target country regulatory terms (from `geography_service.py` — never injecting India terms into international queries), and role-specific terms (`<=300` chars) across all 10 agent roles.
  - **URL Sanitation & Deduplication:** `normalize_external_url` removes fragments, `www.`, default ports, `utm_*`, and 17 tracking parameters before deduplicating search entries.
  - **12-Category Authority & Conservative Quality Rubric:** Classifies publishers strictly by domain suffix (plus commercial cue phrases) across `OFFICIAL_STANDARDS_BODY`, `OFFICIAL_REGULATORY`, `OFFICIAL_GOVERNMENT`, `ACADEMIC_RESEARCH`, `PROFESSIONAL_ASSOCIATION`, `INDUSTRY_RESEARCH`, `REPUTABLE_NEWS`, `OFFICIAL_COMPANY`, `COMMERCIAL_INFORMATION`, `SOCIAL_MEDIA`, `GENERAL_WEB`, and `UNKNOWN`. Only current `OFFICIAL_*` or `ACADEMIC_RESEARCH` sources reach `HIGH`; social media and invalid URLs cap at `UNVERIFIED`; commercial blogs cap at `LOW`.
  - **Freshness, Contradictions & Cache:** `classify_external_freshness` labels `CURRENT`, `OLD_AUTHORITATIVE`, `POTENTIALLY_OUTDATED`, or `UNKNOWN_DATE` (never fabricating missing dates); `_detect_external_contradictions` detects opposing demand/mandate claims and `>= 2.0x` price divergence; `_web_cache` holds up to `256` entries (`3600s` TTL) protected by a thread lock + `0.25s` inter-call throttling.
- **Tests Performed:** `tests/test_external_research_architecture.py`, `tests/test_source_quality_and_reliability.py`, and live Tavily runs across 12 international scenarios (`657` source records, `457` unique URLs verified).

---

## Chapter 6 — Feature Documentation: The 10-Agent Intelligence System, Strategy A & Strategy B

### 6.1 Subsystem F — The Exact 10-Agent Intelligence Architecture

> **Architectural Boundary Clarification:** Prodapt's LangGraph pipeline contains **exactly 10 business-analysis agents** defined in `AGENT_ORDER` ([`backend/app/orchestration/registry.py`](file:///C:/dev/prodapt/backend/app/orchestration/registry.py)). **AI Copilot** ([`backend/app/services/copilot_service.py`](file:///C:/dev/prodapt/backend/app/services/copilot_service.py)) is explicitly separated as a conversational layer sitting *above* the pipeline and is **never** counted as an 11th business-analysis agent.

Every agent shares [`backend/app/agents/base.py`](file:///C:/dev/prodapt/backend/app/agents/base.py), which enforces:
- Tenant-isolated dual-KB retrieval (`retrieve_dual_kb_evidence`).
- Unified Product Context injection (`get_unified_product_context_for_agent` + `format_unified_context_for_agent`).
- KB-independent external web research (`collect_external_web_evidence` + `build_enriched_agent_prompt` wrapping untrusted evidence inside `<untrusted_evidence_data>` delimiters).
- Honest provenance tracking (`AgentExecutionMeta` + `AgentExecutionProvenance` capturing live `LLM_GENERATED` vs. `LLM_WITH_DETERMINISTIC_FALLBACK` vs. `DETERMINISTIC_FALLBACK` vs. `INSUFFICIENT_EVIDENCE`, model/provider trace via `ContextVar`, quality/freshness/contradiction metrics, and human-review gates).

#### Agent 1: `product_profiler` (Stage 1 — Mandatory)
- **Responsibility & Business Value:** Normalizes raw manual/extracted product data into a verified `ProductIdentityProfile`, enforces category safety rules (`_DISALLOWED_CATEGORIES`), scores launch readiness, and resolves INR/local price positioning.
- **Inputs / Outputs:** `ProductProfilerInput` (`product_id`, `name`, `category`, `product_type`, `description`, `ingredients_or_materials`, `base_price`) → `ProductProfilerOutput` (`profile`, `readiness`, `cultural_considerations`, `expansion_opportunities`, `knowledge_gaps`, `external_research_notes`, `execution`).
- **Category & Scoring Logic (`product_profiler/categories.py`):** 13 `CategoryProfile` entries (`food_and_beverages`, `clothing_and_fashion`, `electronics`, `beauty_and_personal_care`, `home_and_lifestyle`, `healthcare_and_wellness`, `consumer_goods`, `industrial_products`, `sports_and_outdoor`, `educational_products`, `software_and_digital`, `services`, `other_products`) resolved via weighted keyword regex + RapidFuzz (`>=78.0`). `assess_readiness()` returns `NOT_ENOUGH_INFORMATION`, `NEEDS_CLARIFICATION`, `READY_WITH_MISSING_INFORMATION`, or `READY_FOR_LOCATION_ANALYSIS`.
- **KB / External / LLM / Fallback:** Dual KB-A + KB-B (`limit_per_kb=4`) + Tavily (`product_profiler`, max 3) + `_LLMProfilerEnrichment` (skipped when `NOT_ENOUGH_INFORMATION`); deterministic fallback uses KB-A/KB-B chunks and domain cues, capping `HIGH -> MEDIUM` when fallback active.
- **Dependencies & Consumers:** Upstream: none (`mandatory=True`). Downstream consumers: **all 9 downstream agents**.
- **Files & Tests:** `app/agents/product_profiler/{agent.py,categories.py,schemas.py}`; `tests/test_product_profiler_agent.py`.

#### Agent 2: `location_recommender` (Stage 2 — Mandatory)
- **Responsibility & Business Value:** Identifies best candidate target markets (Strategy A) or locks and validates mandatory target selections (Strategy B) using transparent criteria without dropping user-specified destinations.
- **Inputs / Outputs:** `LocationRecommenderInput` (`product_profile`, `target_states`, `expansion_strategy`, `selected_locations`, `allow_ai_discovery`, `flexible_geography`) → `LocationRecommenderOutput` (`recommendations`, `mandatory_target_preserved`, `expansion_strategy`, `external_research_notes`).
- **Deterministic Scoring (`scoring.py`):** 6 default weights (`category_demand 0.30`, `cultural_fit 0.25`, `price_fit 0.15`, `competition_gap 0.15`, `regulatory_ease 0.10`, `seasonal_fit 0.05`) normalized strictly across *available* criteria only. When KB is empty and `flexible_geography=True`, switches cleanly to qualitative external-research evaluation (`overall_suitability_score=None`, `confidence=LOW`, grounded in Tavily + `geography_service`).
- **KB / External / LLM / Fallback:** Dual KB-A + KB-B (`limit_per_kb=5`, cross-state retry) + per-candidate Tavily (`location_recommender`) + `_LLMLocationSynthesis`; fallback cleans Tavily claims (`_clean_ext_claim`) and pairs `get_country_regulatory_context` + cultural/distribution cues so fields are never blank.
- **Dependencies & Consumers:** Depends on `product_profiler` (`mandatory=True`). Consumed by `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `visual_adaptation`, `risk_simulator`, `business_growth_optimizer`.
- **Files & Tests:** `app/agents/location_recommender/{agent.py,scoring.py,schemas.py}`; `tests/test_location_recommender_agent.py`.

#### Agent 3: `cultural_analyst` (Stage 3 — Parallel with `geo_intelligence`)
- **Responsibility & Business Value:** Evaluates consumer compatibility across local languages (`resolve_display_language`), dietary norms (when food), festivals/seasonality, naming/messaging, packaging conventions, and cultural barriers.
- **Inputs / Outputs:** `CulturalAnalystInput` → `CulturalAnalystOutput` (`overall_cultural_compatibility`, `compatibility_score`, language/dietary/religious/taste/packaging/behavior/festival/naming findings, `cultural_barriers`, `recommended_adaptations`).
- **Deterministic Compatibility:** `base = 0.50 + 0.25*avg_rel + pos_hits - barrier_hits - (0.08 if missing_ingredients)` clamped `[0.10, 0.95]`.
- **KB / External / LLM / Fallback:** Dual KB-A (primary) + KB-B (`limit_per_kb=5`) + Tavily (`cultural_analyst`, max 3); short-circuits to `INSUFFICIENT_EVIDENCE` **only** when both KB and external sources are empty. Fallback populates `language_considerations` (`resolve_display_language`), software-vs-physical `packaging_and_visual_preferences`, `cultural_barriers`, `recommended_adaptations`, and external-source `consumer_behavior`.
- **Dependencies & Consumers:** Depends on `product_profiler`, `location_recommender`. Consumed by `success_analog_advisor`, `creative_modifier`, `visual_adaptation`, `risk_simulator`, `business_growth_optimizer`.
- **Files & Tests:** `app/agents/cultural_analyst/{agent.py,schemas.py}`; `tests/test_cultural_analyst_agent.py`.

#### Agent 4: `geo_intelligence` (Stage 3 — Parallel with `cultural_analyst`)
- **Responsibility & Business Value:** Assesses physical retail density, hub accessibility, logistics reach, and demographic suitability while strictly refusing to invent missing GIS or census coordinates.
- **Inputs / Outputs:** `GeoIntelligenceInput` (including `selected_latitude` / `selected_longitude` / `location_identity` matched from user map pins) → `GeoIntelligenceOutput` (`location_identity`, `suitability_status`, `overall_geo_score`, `criterion_scores`, `geo_provider_status`, `excluded_criteria`).
- **Deterministic Scoring (`scoring.py`):** 5 weights (`accessibility_and_logistics 0.25`, `retail_and_market_concentration 0.25`, `regional_demand_indicators 0.20`, `urban_rural_and_audience_suitability 0.15`, `competitive_proximity 0.15`), re-normalizing over available evidence only; `>=0.70 SUITABLE`, `>=0.45 MODERATE`, `<0.45 LIMITED`.
- **KB / External / LLM / Fallback:** Dual KB-A + KB-B + Tavily (`geo_intelligence`) + `_LLMGeoSynthesis`; fallback surfaces KB/external logistics notes and flags `excluded_criteria`.
- **Dependencies & Consumers:** Depends on `product_profiler`, `location_recommender`. Consumed by `success_analog_advisor` (graph edge), `risk_simulator`, `business_growth_optimizer`, and frontend map markers.
- **Files & Tests:** `app/agents/geo_intelligence/{agent.py,scoring.py,schemas.py}`; `tests/test_geo_intelligence_agent.py`.

#### Agent 5: `success_analog_advisor` (Stage 4 — Fan-In Sequential)
- **Responsibility & Business Value:** Replaces opaque statistical sales forecasting (`Sales Forecaster`) with real historical brand/product launch precedents, extracting transferable pricing, packaging, distribution, cultural, and regulatory lessons.
- **Inputs / Outputs:** `SuccessAnalogAdvisorInput` → `SuccessAnalogAdvisorOutput` (`analogs_found`, `strong_or_moderate_analogs`, `overall_assessment`, `transferable_strategies`).
- **Deterministic Similarity (`scoring.py`):** 9 weighted criteria (`product_category 0.25`, `product_characteristics 0.15`, `ingredients_or_materials 0.15`, `target_audience 0.10`, `price_positioning 0.10`, `geographic_market 0.10`, `cultural_and_dietary_fit 0.05`, `distribution_model 0.05`, `localization_strategy 0.05`) using RapidFuzz (`token_set_ratio`, `partial_ratio`); strong/moderate match threshold `sim_score >= 0.45 and coverage >= 0.25`.
- **KB / External / LLM / Fallback:** KB-B primary + KB-A (`limit>=5`) + Tavily (`success_analog_advisor`) + `_LLMAnalogSynthesis`; proceeds on external case studies whenever KB-B is empty.
- **Dependencies & Consumers:** Depends on `product_profiler`, `location_recommender`, `cultural_analyst` (+ `geo_intelligence` fan-in edge). Consumed by `creative_modifier`, `risk_simulator`, `business_growth_optimizer`.
- **Files & Tests:** `app/agents/success_analog_advisor/{agent.py,scoring.py,schemas.py}`; `tests/test_success_analog_advisor_agent.py`.

#### Agent 6: `creative_modifier` (Stage 5 — Sequential)
- **Responsibility & Business Value:** Generates localized names, descriptions, taglines, messaging, front/back packaging copy (or digital UI copy for SaaS), and regional transliteration guidance tailored to target languages and consumer habits without introducing forbidden unverified claims.
- **Inputs / Outputs:** `CreativeModifierInput` → `CreativeModifierOutput` (`target_language`, `localized_product_names`, `localized_descriptions`, `brand_messaging`, `marketing_taglines`, `packaging_front_copy`, `packaging_back_copy`, `promotional_content`, `social_media_content`, `regional_language_adaptations`, `recommended_creative_changes`, `unsupported_claims_flagged`).
- **Guardrails & LLM / Fallback:** `_detect_unsupported_claims` screens `medical`, `health`, `environmental`, and `certification` phrasing; every suggestion sets `human_review_needed=True`. Uses Dual KB + Tavily + domain-specific deterministic fallback (`software_and_digital`, `handcrafted_art_and_decor`, `furniture`, `food_and_beverages`, general).
- **Dependencies & Consumers:** Depends on `product_profiler`, `cultural_analyst`, `success_analog_advisor`. Consumed by `visual_adaptation`, `compliance_validator`, `risk_simulator`, `business_growth_optimizer`.
- **Files & Tests:** `app/agents/creative_modifier/{agent.py,schemas.py}`; `tests/test_creative_modifier_agent.py`.

#### Agent 7: `visual_adaptation` (Stage 6 — Sequential)
- **Responsibility & Business Value:** Translates cultural, domain, and uploaded product image context into actionable packaging hierarchy, color suitability, typography/language placement, symbol safety, and UI/creative design briefs (`VisualAdaptationMode.DESIGN_RECOMMENDATION_ONLY`, `image_generated=False`).
- **Inputs / Outputs:** `VisualAdaptationInput` (receives `ProductAsset` image summary + `vision_analysis_used` from `nodes.py`) → `VisualAdaptationOutput` (`visual_recommendations`, `cultural_sensitivities_flagged`, `color_suitability`, `typography_and_language_placement`, etc.).
- **Guardrails & LLM / Fallback:** Screens claims with `_detect_unsupported_claims`; enforces `human_review_required=True`; uses Dual KB + Tavily + domain-tailored fallback templates.
- **Dependencies & Consumers:** Depends on `product_profiler`, `location_recommender`, `cultural_analyst`, `creative_modifier`. Consumed by `compliance_validator`, `risk_simulator`, `business_growth_optimizer`.
- **Files & Tests:** `app/agents/visual_adaptation/{agent.py,schemas.py}`; `tests/test_visual_adaptation_agent.py`.

#### Agent 8: `compliance_validator` (Stage 7 — Parallel with `risk_simulator`)
- **Responsibility & Business Value:** Evaluates statutory labeling, import customs, material/safety rules, allergen/nutrition applicability (marking food rules `NOT_APPLICABLE` on non-food domains), and creative-claim compliance strictly against **KB-A** and country-accurate regulators without leaking Indian `FSSAI` rules into foreign countries.
- **Inputs / Outputs:** `ComplianceValidatorInput` → `ComplianceValidatorOutput` (`target_country`, `overall_compliance_status`, `compliance_score`, `requirements_evaluated`, domain review lists, `critical_issues`, `corrective_actions`, `warnings`).
- **Deterministic Rules & External Safeguard:** Applicable-item scoring (`COMPLIANT 1.0`, `PARTIALLY 0.5`, `REQUIRES_HUMAN_REVIEW 0.4`, `MISSING/NON_COMPLIANT 0.0`). Never calls KB-B. When KB-A is empty and Tavily returns sources, maps each source to `RegulatoryEvidenceStatus` (`CONFIRMED_OFFICIAL_REQUIREMENT` only if `OFFICIAL_*` + `HIGH` + `PAGE_CONTENT_RETRIEVED`; else `HUMAN_VERIFICATION_REQUIRED` / `SECONDARY_SOURCE_INDICATION` / `UNVERIFIED_CLAIM`), sets `compliance_score=None`, and enforces `REQUIRES_HUMAN_REVIEW`. Optional `_LLMComplianceNotes` adds corrective tips without touching deterministic score/status.
- **Dependencies & Consumers:** Depends on `product_profiler`, `creative_modifier`, `visual_adaptation`. Consumed by `business_growth_optimizer`.
- **Files & Tests:** `app/agents/compliance_validator/{agent.py,schemas.py}`; `tests/test_compliance_validator_agent.py`.

#### Agent 9: `risk_simulator` (Stage 7 — Parallel with `compliance_validator`)
- **Responsibility & Business Value:** Consolidates compliance blockers, cultural friction, logistics gaps, margin uncertainty, and missing upstream evidence into an explainable ordinal risk register + 3 illustrative (non-statistical) contingency scenarios.
- **Inputs / Outputs:** `RiskSimulatorInput` → `RiskSimulatorOutput` (`overall_risk_assessment`, `risks`, `scenarios`, `mitigation_recommendations`).
- **Deterministic Matrix (`scoring.py`):** 3×3 ordinal likelihood × impact matrix (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) + residual post-mitigation stepping (`compute_residual_severity`). Note: runs in parallel with `compliance_validator` at Stage 7, so compliance risk aggregation happens when `compliance_output` is passed directly or at Stage 8 synthesis.
- **KB / External / LLM / Fallback:** Dual KB + Tavily (`risk_simulator`) + `_LLMRiskNotes`; deterministic fallback tailors data-uncertainty mitigations based on whether upstream agents ran without KB uploads vs. genuinely missing upstream steps.
- **Dependencies & Consumers:** Depends on `product_profiler`, `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `creative_modifier`, `visual_adaptation`. Consumed by `business_growth_optimizer`.
- **Files & Tests:** `app/agents/risk_simulator/{agent.py,scoring.py,schemas.py}`; `tests/test_risk_simulator_agent.py`.

#### Agent 10: `business_growth_optimizer` (Stage 8 — Terminal Cross-Agent Synthesis)
- **Responsibility & Business Value:** Synthesizes all 9 upstream agents into executable launch readiness (`READY`, `CONDITIONAL_ON_COMPLIANCE`, `NEEDS_FINANCIAL_OR_EVIDENCE_DATA`), structured 12-field distribution channel cards, validated `CHANGE` / `KEEP_AS_IS` / `OPTIONAL` / `NOT_RECOMMENDED` decisions, `cross_agent_conflicts`, unit-economics guardrails (zero fabricated margins/prices), and `strategy_b_adaptation_proposal`.
- **Inputs / Outputs:** `BusinessGrowthOptimizerInput` → `BusinessGrowthOptimizerOutput` (`launch_readiness`, `distribution_strategy`, `synthesized_recommendations`, `keep_unchanged`, `no_modification_justified`, `cross_agent_conflicts`, `pricing_recommendations`, `profitability_metrics`, `break_even_analysis`, `strategy_b_adaptation_proposal`, `layered_product_intelligence`).
- **Deterministic Engine (`scoring.py` & `product_domain_service.py`):** `Decimal` COGS/break-even math only when cost & price inputs exist; channel pricing requires a cited `CompetitorComparableInput` or cited KB match (`recommended_price=None` otherwise); 10-criterion recommendation filter eliminates cross-domain boilerplate and unsupported claims.
- **Dependencies & Consumers:** Terminal agent consuming all 9 upstream agents; feeds Playbook, `StrategyResultsView.jsx`, and Copilot.
- **Files & Tests:** `app/agents/business_growth_optimizer/{agent.py,scoring.py,schemas.py}`; `tests/test_business_growth_optimizer_agent.py`.

---

### 6.2 Subsystem G — Strategy A: Discover Best Markets

- **User Objective & Workflow:** Selected on `/expand` (`MarketExpansionPage.jsx`) by owners asking *"Where globally or regionally fits my product best?"*. Users confirm product details, choose **Strategy A (`DISCOVER_BEST_MARKETS`)**, supply an expansion objective (e.g., *"Southeast Asian markets"* or *"global demand"*), optionally pin preferred cities/countries via OSM map or search, and start the pipeline.
- **Origin Handling & Market Pool Construction:** `geography_service.extract_origin_country()` identifies the product's origin from `current_markets`, `description`, or `additional_info` and removes it from discovery candidates (`origin_country` is never re-recommended as a target). When `allow_ai_discovery=True`, `suggest_international_candidate_markets()` supplements user preferences using objective cues (`ASEAN`, `Asia`, `Europe`) or domain-strength pools across international markets.
- **Evaluation, Culture, Geography & Research Evidence:** When internal KB documents cover candidates, `location_recommender/scoring.py` calculates normalized weighted suitability scores across available criteria (`category_demand`, `cultural_fit`, `price_fit`, `competition_gap`, `regulatory_ease`, `seasonal_fit`). When KB documents are absent (or international markets lack local KB files), `location_recommender` runs KB-independent Tavily queries (`build_enriched_agent_prompt`) for each candidate and marks `overall_suitability_score=None`, `confidence=LOW`, and explicit `assumptions` rather than fabricating numeric scores. Downstream agents (Stages 3–8) then evaluate cultural fit, logistics, historical analogs, creative copy, visual guidance, country compliance, risk, and distribution channels for the lead discovered location.
- **Final Output (`StrategyResultsView.jsx` `strategy-a-results`):** Displays ranked discovery cards (`PREFERRED` vs `AI_DISCOVERED` badges, cities, supporting findings, cultural/regulatory/distribution notes, risks), comparison table, channel strategy, decision cards, external sources, and verified coordinates on Leaflet OSM.

### 6.3 Subsystem H — Strategy B: Expand Into My Selected Location

- **Mandatory Target Selection & Strict Preservation:** Selected on `/expand` (`MANDATORY_TARGET_LOCATION`, `allow_ai_discovery=False`). The user picks a mandatory target country or Indian state/city via OSM search, interactive map pin (`LocationMap.jsx`), or manual coordinates. `location_recommender` sets `mandatory_target_preserved=True`, `selection_type="MANDATORY"`, `is_mandatory=True`, guaranteeing the pipeline never overrides or swaps the target location even when other regions have denser KB files.
- **Fair Evaluation Without Automatic Forced Adaptation:** A core Prodapt design invariant enforced across [`product_domain_service.py`](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py), [`cultural_analyst/agent.py`](file:///C:/dev/prodapt/backend/app/agents/cultural_analyst/agent.py), and [`business_growth_optimizer/agent.py`](file:///C:/dev/prodapt/backend/app/agents/business_growth_optimizer/agent.py) is **evaluating the original product fairly first**:
  - `validate_and_synthesize_recommendations()` checks `no_modification_justified` and explicitly emits `KEEP_AS_IS` items under `keep_unchanged` whenever existing ingredients, engineering, or core identity already satisfy target safety and market expectations.
  - `build_strategy_b_adaptation_proposal()` separates **preserving the flagship original collection** (`retain_original_collection`) from **optional localized variants or secondary capsules** (e.g., evaluating authentic Chinese stone sculptures in India for galleries vs. testing a localized accent line *only* if gallery demand proves price/freight feasibility; retaining authentic Kerala spice or Ethiopian single-origin coffee intact rather than watering down recipes prematurely; recommending zero physical redesign on cloud SaaS or industrial machinery until voltage/water/compliance specs are verified).
- **Target Country Depth & Output:** Stages 3–8 align language (`Japanese`, `French`, `Bahasa Indonesia`, `Hindi`/regional Indian languages, `English`), currency (`JPY`, `EUR`, `IDR`, `INR`, `USD`), local material/sourcing trade-offs, target-country statutory authorities (`MHLW`/`CAA`, `EU 1223/2009`/`ANSM`/`DGCCRF`, `Kominfo PSE`/`PDP Law`/`DJP`, `Indian Customs`/`DGFT`/`BIS`/`FSSAI`/`Legal Metrology`), rated distribution channels, cost-component breakdowns (omitting fabricated unit margins when COGS/price are missing), and a 3-step `pilot_testing_plan` rendered under `strategy-b-results`.

---

## Chapter 7 — Feature Documentation: Maps & Locations, Playbooks & PDF, AI Copilot & Frontend Experience

### 7.1 Subsystem I — Geographic & Map Intelligence

- **Primary Active Mapping (`OpenStreetMap + Leaflet`):**
  - [`frontend/src/components/map/LocationMap.jsx`](file:///C:/dev/prodapt/frontend/src/components/map/LocationMap.jsx): Renders real interactive OpenStreetMap tiles (`VITE_MAP_TILE_URL` default `https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png` with mandatory `OSM_ATTRIBUTION`), bundled Leaflet marker assets (`markerIcon`, `markerIcon2x`, `markerShadow` so assets resolve offline/bundled without broken CDN markers), click-to-pin (`MapClickHandler`), animated focus & auto-bounds (`MapViewportController`), `India View` reset, `CircleMarker` highlight for selected/mandatory markers, tile error banners, coordinate validation (`isValidCoordinatePair`: rejects `(0,0)` / non-finite / out-of-range), and popup remove triggers.
  - [`frontend/src/components/map/InteractiveLocationPicker.jsx`](file:///C:/dev/prodapt/frontend/src/components/map/InteractiveLocationPicker.jsx): Connects `GET /api/locations/search` (`INDIA_STATE_CATALOG` 18 states/cities + offline fallback) and `POST /api/locations/reverse`, which calls [`backend/app/services/location_lookup_service.py`](file:///C:/dev/prodapt/backend/app/services/location_lookup_service.py).
  - **OSM Nominatim Policy Compliance (`location_lookup_service.py`):** Enforces a thread-safe `1.0s` minimum inter-request delay, custom `User-Agent`, `5.0s` timeout, and a 256-entry 24-hour LRU cache; falls back cleanly to Mapbox (if token set) or deterministic bounding-box state matching (`coordinate_retention`) without fabricating unverified city/district names if reverse lookup fails.
  - **Preferred vs. Mandatory Ordering & Editing:** Supports multiple ordered `PREFERRED` pins (up/down priority controls + inline city/district/postal editing) in Strategy A and locked single `MANDATORY` selection in Strategy B, responsive down to `375px` mobile viewports.
- **Legacy Mapbox GL Component (`GeoIntelligenceMap.jsx`):** Used on `/locations` (`LocationsPage.jsx`) and optionally on `StrategyResultsView.jsx` *only* when `VITE_MAPBOX_ACCESS_TOKEN` is configured; cleanly renders `data-testid="map-missing-token"` or `data-testid="map-no-coordinates"` without fabricating pins when no token or verified coordinates exist.

### 7.2 Subsystem J — Expansion Playbooks & ReportLab A4 PDF Export

- **17-Section Synthesis (`playbook_service.py`):** Requires a `COMPLETED` pipeline (or `FAILED` pipeline with `allow_partial=True` and `>=1` completed output). Persists `ExpansionPlaybook` with `completion_status` (`COMPLETE` vs. `PARTIAL`), incremented `version` on `regenerate=True`, `missing_sections`, consolidated `PlaybookCitationItem`s (`KB-A`, `KB-B`, `EXT-*`), `agent_provenance_summary` across all 10 agents, itemized claim tags (`FACT`, `RECOMMENDATION`, `ASSUMPTION`, `ILLUSTRATIVE_SCENARIO`), and explicit human-review flags across these 17 canonical sections:
  `executive_summary`, `product_overview`, `target_market_locations`, `market_opportunity_demand`, `cultural_consumer_insights`, `competitor_success_analogs`, `product_localization_strategy`, `packaging_visual_adaptation`, `regulatory_compliance`, `pricing_financial_analysis`, `distribution_marketing_strategy`, `geographic_infrastructure`, `risk_assessment_mitigation`, `implementation_roadmap`, `kpis_success_measurement`, `evidence_sources_citations`, `assumptions_limitations_review`.
- **ReportLab A4 PDF Export (`playbook_pdf_service.py`):** Renders an A4 executive report featuring emerald brand accents, a Cover Page with 10-row metadata & accuracy notice, 4-column Table of Contents, all 17 `KeepTogether` section blocks, wrapped repeating-header tables (`[ILLUSTRATIVE - NOT A FORECAST]` notices), atomic temporary file creation (`os.replace`), traversal-safe download resolution (`GET /api/playbooks/{id}/pdf`), and WinAnsi font sanitization (`font_limitations` note whenever non-Latin glyphs are transliterated/replaced).

### 7.3 Subsystem K — AI Copilot (Separate Conversational Intelligence Layer)

- **Architectural Role:** Multi-turn conversational workspace sitting above the 10-agent pipeline without silently mutating jobs or inventing facts. Supports standalone general chat (`product_id=None, job_id=None`), product-scoped Q&A, or full workspace Q&A (`product_id` + `job_id`).
- **Context & Tools (`copilot_service.py`):** `_gather_adaptive_context` routes intent via `classify_copilot_intent()` across 11 intent classes (`run_pipeline`, `generate_playbook`, `location_comparison`, `cultural_analysis`, `pricing_financial`, `compliance_regulatory`, `risk_analysis`, `market_research`, `expansion_strategy`, `product_analysis`, `follow_up` + `general_product` / `general_chat`), loading only needed contexts (`_tool_get_product_context`, `_tool_get_pipeline_context` with `synthesized_summary` for key agents, `_tool_get_playbook_context`, `_tool_retrieve_kb_evidence`, and live Tavily `search_external_market_context` when `kb_chunks < 2` on research/pricing/compliance queries).
- **Streaming, Idempotency & Guardrails:**
  - `POST .../messages/stream` emits SSE events (`event: start`, token `event: delta`, `event: done`) using an independent SQLAlchemy session factory so stream closure never conflicts with request-scoped DB dependencies.
  - `client_request_id` prevents duplicate turn creation on network retries (`deduplicated=True`).
  - `_sanitize_user_text` and `sanitize_untrusted_chunk_text` isolate `<untrusted_evidence_data>` delimiters, strip XML tag breakouts (`[TAG_REMOVED]`), detect execution/SQL injection phrases, filter hallucinated chunk citations, and gate mutations behind confirmation-required `CopilotSuggestedAction` links (`CONFIRM_RERUN`, `CONFIRM_GENERATE_PLAYBOOK`).
  - Question-aware deterministic fallback (`_build_natural_fallback_text`) answers questions directly from completed pipeline summaries, `strategy_b_adaptation_proposal`, software vs. physical labels, cost components, and retrieved citations if LLM quotas are exhausted.

### 7.4 Subsystem L — Complete Frontend Experience & Navigation Structure

- **Primary Workspace Navigation (`AppShell.jsx` `NAV_ITEMS`):**
  1. `Dashboard` → `/dashboard`
  2. `My Products` → `/products`
  3. `Market Expansion` → `/expand`
  4. `Knowledge Base` → `/knowledge`
  5. `Reports & Playbooks` → `/playbook`
  6. `AI Copilot` → `/copilot`
  7. `Account Settings` → `/settings`
  *(Footer links: `Profile` → `/profile`, `Help & Support` → `/contact`; top header: `Prodapt AI Copilot` pill + user account menu. Legacy direct routes `/locations`, `/pipeline`, and `/agents` remain accessible via React Router for direct navigation and backward compatibility.)*
- **All 21 Implemented Pages:**
  - **Public (6 pages):** `LandingPage` (official emerald `<BrandLogo />`, value proposition, workflow steps, CTAs), `FeaturesPage`, `HowItWorksPage`, `ContactPage` (submits `POST /api/public/contact`), `TermsPage`, `PrivacyPage`.
  - **Auth (4 pages):** `LoginPage`, `SignupPage`, `ForgotPasswordPage`, `ResetPasswordPage`.
  - **Workspace (11 pages):**
    - `DashboardPage`: Workspace metrics, searchable/selectable human-readable analysis runs (`AnalysisRunSelect`), recent products, quick action cards, and collapsed technical UUID lookup.
    - `ProductProfilerPage`: 3 intake modes (`Manual Entry`, `Upload Documents Only`, `Combine Manual + Documents`), unlimited `custom_attributes`, drag/drop files & image previews, inline extraction runner, side-by-side conflict reconciliation, accept/reject/override confirmation, and CRUD.
    - `MarketExpansionPage`: 5-step guided wizard integrating product selection, Strategy A vs. B cards, `InteractiveLocationPicker` (OSM/Leaflet), live `usePipelinePolling` progress bar, and full `StrategyResultsView` (including `strategy-a-results`, `strategy-b-results`, 12-field distribution cards, evidence & provenance alerts, and collapsible 10-agent cards).
    - `KnowledgeBasePage`: KB-A vs. KB-B creation, multipart upload (`.pdf`/`.docx`/`.txt`), ingestion job status polling/retry, version inspection, and semantic/BM25 search tester.
    - `PlaybookPage`: Interactive 17-section viewer with single-section/all-sections toggle, completion/claim-type badges, citation/provenance drawer, partial-generation toggle, regenerate, and A4 PDF export & download.
    - `CopilotPage`: Product/job/location context picker, conversation sidebar/mobile drawer, SSE streaming with `requestAnimationFrame` delta batching + `AbortController` Stop generation button + Retry/sync fallback, collapsible citations, and suggested action navigation.
    - `PipelinePage`, `LocationsPage`, `AgentsExplorerPage`: Advanced execution monitor with scoped downstream rerun controls (`include_downstream`), standalone Location/Geo agent runner with `GeoIntelligenceMap`, and 10-agent explorer.
    - `ProfilePage` & `SettingsPage`: Account profile editor, scrypt password rotation, dark/light/system theme toggle, compact UI mode, default region/currency preferences, and collapsible API/DB/Redis diagnostics.

---

## Chapter 8 — Database Schema, ER Diagram & Complete FastAPI API Reference

### 8.1 Relational Database Architecture (`20` SQLAlchemy Tables, `8` Alembic Migrations)

Prodapt runs on PostgreSQL 16 (with SQLite `StaticPool` compatibility for isolated unit tests via dialect-agnostic `UUID(as_uuid=True)` and `JSONType` = `JSON().with_variant(JSONB(), "postgresql")`). All UUID primary keys (`UUIDPrimaryKeyMixin`) and timezone-aware UTC timestamps (`TimestampMixin`) inherit from `app/models/base.py`. Multi-tenant ownership attaches `owner_id` (`FK users.id ON DELETE SET NULL`, indexed) across `products`, `product_assets`, `pipeline_jobs`, `expansion_playbooks`, `copilot_conversations`, `copilot_messages`, and `knowledge_bases`. *(As documented in Chapter 2, `locations` stores `latitude` and `longitude` as `Float` with `CheckConstraint` bounds `-90..90` and `-180..180` rather than PostGIS geometry columns, and `embedding_records` stores vectors as `JSONType` rather than `pgvector`.)*

#### Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_sessions : owns
    users ||--|| user_settings : configures
    users ||--o{ password_reset_tokens : requests
    users ||--o{ products : owns
    users ||--o{ knowledge_bases : owns
    users ||--o{ pipeline_jobs : runs
    users ||--o{ expansion_playbooks : owns
    users ||--o{ copilot_conversations : owns

    products ||--o{ product_assets : stores
    products ||--o{ product_variants : adapts
    products ||--o{ pipeline_jobs : analyzed_by
    products ||--o{ expansion_playbooks : summarized_in
    products ||--o{ copilot_conversations : scoped_to

    locations ||--o{ product_variants : targets

    pipeline_jobs ||--o{ agent_outputs : produces
    pipeline_jobs ||--o| expansion_playbooks : generates
    pipeline_jobs ||--o{ product_variants : creates
    pipeline_jobs ||--o{ copilot_conversations : contextualizes

    copilot_conversations ||--o{ copilot_messages : contains

    knowledge_bases ||--o{ knowledge_documents : holds
    knowledge_bases ||--o{ knowledge_chunks : indexes
    knowledge_bases ||--o{ knowledge_ingestion_jobs : tracks

    knowledge_documents ||--o{ knowledge_document_versions : revisions
    knowledge_documents ||--o{ knowledge_chunks : splits_into
    knowledge_documents ||--o{ knowledge_ingestion_jobs : processed_by
    knowledge_documents ||--o{ knowledge_citations : cited_via
    knowledge_document_versions ||--o{ knowledge_chunks : belongs_to
    knowledge_chunks ||--o{ embedding_records : embedded_in
    knowledge_chunks ||--o{ knowledge_citations : referenced_by
```

#### Table-by-Table Specification (`Base.metadata`)

| Table (`__tablename__`) | Primary Key | Foreign Keys (`table.col`) | Key Columns & Types | Indexes & Constraints |
|---|---|---|---|---|
| **`users`** | `id` (`UUID`) | — | `email` (`VARCHAR(255)`), `full_name` (`VARCHAR(150)`), `company_name`, `job_title`, `bio`, `password_hash` (`VARCHAR(512)` scrypt), `is_active`, `is_verified`, `last_login_at` | `ix_users_email` (UNIQUE) |
| **`user_sessions`** | `id` (`UUID`) | `users.id` (CASCADE) | `refresh_token_hash` (`VARCHAR(128)`), `user_agent` (`VARCHAR(255)`), `expires_at`, `revoked_at` | `ix_user_sessions_refresh_token_hash` (UNIQUE), `ix_user_sessions_user_id` |
| **`user_settings`** | `id` (`UUID`) | `users.id` (CASCADE) | `theme` (`'light'`), `email_notifications`, `pipeline_alerts`, `default_target_state`, `default_currency` (`'INR'`), `compact_mode`, `data_retention_opt_in` | `ix_user_settings_user_id` (UNIQUE) |
| **`password_reset_tokens`** | `id` (`UUID`) | `users.id` (CASCADE) | `token_hash` (`VARCHAR(128)`), `expires_at`, `used_at` | `ix_password_reset_tokens_token_hash` (UNIQUE), `ix_password_reset_tokens_user_id` |
| **`products`** | `id` (`UUID`) | `users.id` (`owner_id` SET NULL) | `name` (`VARCHAR(255)`), `product_type` (`HARD`/`SOFT`/`IDEA`), `category`, `subcategory`, `description`, `base_price` (`NUMERIC(12,2)`), `currency`, `ingredients_or_materials` (`JSONB`), `current_markets` (`JSONB`), `type_details` (`JSONB`), `image_urls`, `brand_asset_urls`, `product_metadata`, `brand_name`, `profile_status`, `confirmed_profile` (`JSONB`), `profile_confirmed_at` | `ix_products_name` (UNIQUE), `ix_products_owner_id`, `ix_products_product_type`, `ix_products_category`, `ck_products_base_price_non_negative` |
| **`product_assets`** | `id` (`UUID`) | `products.id` (CASCADE), `users.id` (SET NULL) | `asset_kind` (`IMAGE`/`DOCUMENT`), `role_or_category`, `original_filename`, `stored_filename`, `mime_type`, `file_extension`, `sha256_hash` (`VARCHAR(64)`), `size_bytes`, `extracted_text`, `extracted_fields` (`JSONB`), `extraction_status` (`PENDING`/`EXTRACTED`/`UNSUPPORTED_VISION`/`FAILED`), `extraction_error`, `vision_used` (`BOOLEAN`) | `ix_product_assets_product_id`, `ix_product_assets_owner_id`, `ix_product_assets_sha256_hash`, `ix_product_assets_asset_kind` |
| **`product_variants`** | `id` (`UUID`) | `products.id` (CASCADE), `pipeline_jobs.id` (SET NULL), `locations.id` (SET NULL) | `variant_number` (`INTEGER`), `name`, `description`, `attributes` (`JSONB`), `localization_metadata` (`JSONB`) | `uq_product_variants_scope_number`, `ck_product_variants_number_positive`, `ix_product_variants_{product,job,location}_id` |
| **`locations`** | `id` (`UUID`) | — | `country` (`'India'`), `state`, `district`, `city`, `postal_code`, `latitude` (`FLOAT`), `longitude` (`FLOAT`), `geo_metadata` (`JSONB`) | `ix_locations_country_state_district_city`, `ck_locations_latitude_range`, `ck_locations_longitude_range` |
| **`pipeline_jobs`** | `id` (`UUID`) | `products.id` (CASCADE), `users.id` (SET NULL) | `status` (`PENDING`/`RUNNING`/`COMPLETED`/`FAILED`/`CANCELLED`), `current_stage`, `started_at`, `finished_at`, `error_message`, `expansion_strategy` (`VARCHAR(48)`), `selected_locations` (`JSONB`), `pipeline_metadata` (`JSONB`) | `ix_pipeline_jobs_product_id`, `ix_pipeline_jobs_owner_id`, `ix_pipeline_jobs_status` |
| **`agent_outputs`** | `id` (`UUID`) | `pipeline_jobs.id` (CASCADE) | `agent_name`, `status` (`PENDING`/`RUNNING`/`COMPLETED`/`FAILED`), `output_data` (`JSONB`), `confidence`, `rationale`, `error_message`, `execution_metadata` (`JSONB`) | `ix_agent_outputs_job_id_agent_name`, `ix_agent_outputs_job_id`, `ix_agent_outputs_agent_name` |
| **`expansion_playbooks`** | `id` (`UUID`) | `pipeline_jobs.id` (CASCADE, 1:1), `products.id` (CASCADE), `users.id` (SET NULL) | `title`, `target_location`, `completion_status`, `version` (`INTEGER`), `playbook_data` (`JSONB`), `missing_sections` (`JSONB`), `pdf_filename`, `generated_at` | `ix_expansion_playbooks_job_id` (UNIQUE), `ix_expansion_playbooks_product_id`, `ix_expansion_playbooks_owner_id` |
| **`copilot_conversations`** | `id` (`UUID`) | `products.id` (CASCADE nullable), `pipeline_jobs.id` (CASCADE nullable), `users.id` (SET NULL) | `title`, `is_archived`, `active_screen`, `target_location`, `conversation_metadata` (`JSONB`) | `ix_copilot_conversations_{owner,job,product}_id`, `ix_copilot_conversations_is_archived` |
| **`copilot_messages`** | `id` (`UUID`) | `copilot_conversations.id` (CASCADE), `products.id` (CASCADE), `pipeline_jobs.id` (CASCADE), `users.id` (SET NULL) | `role` (`USER`/`ASSISTANT`/`SYSTEM`), `content` (`TEXT`), `client_request_id` (`VARCHAR(128)`), `context_metadata` (`JSONB`) | `ck_copilot_messages_context_present`, `ix_copilot_messages_client_request_id`, `ix_copilot_messages_{conversation,product,job,owner}_id` |
| **`knowledge_bases`** | `id` (`UUID`) | `users.id` (SET NULL) | `name` (`VARCHAR(128)`), `display_name`, `description`, `knowledge_type` (`KB_A`/`KB_B`), `is_active`, `configuration` (`JSONB`) | `ix_knowledge_bases_name` (UNIQUE), `ix_knowledge_bases_owner_id` |
| **`knowledge_documents`** | `id` (`UUID`) | `knowledge_bases.id` (CASCADE) | `title`, `original_filename`, `stored_filename`, `document_type`, `source_type`, `source_url`, `publisher`, `author`, `category`, `country`, `state`, `district`, `city`, `language`, `publication_date`, `effective_from`, `effective_until`, `document_hash`, `version_number`, `processing_status`, `is_active`, `is_verified`, `metadata` (`JSONB`) | `uq_knowledge_documents_kb_hash`, `ix_knowledge_documents_kb_status`, `ix_knowledge_documents_{category,state,document_hash}` |
| **`knowledge_document_versions`** | `id` (`UUID`) | `knowledge_documents.id` (CASCADE) | `version_number`, `document_hash`, `source_url`, `extracted_text_hash`, `processing_status`, `change_summary` | `uq_knowledge_document_versions_doc_ver`, `ix_knowledge_document_versions_document_id` |
| **`knowledge_chunks`** | `id` (`UUID`) | `knowledge_documents.id` (CASCADE), `knowledge_bases.id` (CASCADE), `knowledge_document_versions.id` (SET NULL) | `chunk_index`, `content`, `content_hash`, `token_count`, `page_number`, `section_title`, `chunk_type`, `embedding_status`, `metadata` (`JSONB`) | `uq_knowledge_chunks_doc_idx`, `ix_knowledge_chunks_kb_embedding`, `ix_knowledge_chunks_{document,knowledge_base,document_version,content_hash}` |
| **`embedding_records`** | `id` (`UUID`) | `knowledge_chunks.id` (CASCADE) | `embedding_provider`, `embedding_model`, `embedding_dimension`, `embedding_version`, `embedding_status`, `vector_data` (`JSONB`), `embedding_metadata` (`JSONB`) | `uq_embedding_records_chunk_provider_model_ver`, `ix_embedding_records_chunk_id` |
| **`knowledge_ingestion_jobs`** | `id` (`UUID`) | `knowledge_documents.id` (SET NULL), `knowledge_bases.id` (CASCADE) | `status`, `current_stage`, `total_chunks`, `processed_chunks`, `failed_chunks`, `started_at`, `finished_at`, `error_message`, `processing_metadata` (`JSONB`) | `ix_knowledge_ingestion_jobs_{document_id,status,knowledge_base_id}` |
| **`knowledge_citations`** | `id` (`UUID`) | `knowledge_documents.id` (SET NULL), `knowledge_document_versions.id` (SET NULL), `knowledge_chunks.id` (SET NULL) | `citation_key`, `source_title`, `source_url`, `publisher`, `page_number`, `section_title`, `publication_date`, `last_verified_at`, `source_type`, `citation_metadata` (`JSONB`) | `ix_knowledge_citations_citation_key` (UNIQUE), `ix_knowledge_citations_{document,chunk}_id` |

#### Migration History (`backend/alembic/versions/`)
1. `20261127_0001_initial_phase2_schema.py` — Core product/job/agent/location tables & enums.
2. `20261127_0002_integrity_constraints.py` — Variant scope uniqueness & copilot message non-null check.
3. `20261127_0003_knowledge_base_schema.py` — Dual KB, document versioning, chunks, embeddings, ingestion jobs & citations.
4. `20261130_0004_expansion_playbooks.py` — `expansion_playbooks` 1:1 with `pipeline_jobs`.
5. `20261130_0005_copilot_conversations.py` — `copilot_conversations` + `conversation_id` & `client_request_id` on `copilot_messages`.
6. `20261202_0006_allow_general_copilot_conversations.py` — Relaxes check constraint to allow general Copilot conversations without attached product/job.
7. `20261203_0007_auth_users_settings_and_ownership.py` — Adds `users`, `user_sessions`, `user_settings`, `password_reset_tokens`, and `owner_id` across 6 resource tables.
8. `20261204_0008_product_assets_profile_and_strategy.py` — Adds `product_assets`, product profile confirmation columns, and `pipeline_jobs` Strategy A/B columns (`CURRENT HEAD`).

---

### 8.2 Complete FastAPI API Reference (`76` Registered Application Endpoints)

> Introspected directly from `main.app.routes` (excluding FastAPI's built-in `/openapi.json`, `/docs`, `/docs/oauth2-redirect`, and `/redoc` which are disabled when `ENVIRONMENT=production`).

#### Group 1 — Health, Readiness & Public Endpoints (`4` Routes)
| Method | Endpoint | Auth / Guard | Purpose & Response / Error Mapping | Module |
|---|---|---|---|---|
| `GET` | `/api/health` | Public | Liveness check returning `{"status":"ok"}`. | `app.api.health` |
| `GET` | `/api/ready` | Public (`get_db`) | Executes `SELECT 1`; returns `503` if PostgreSQL unreachable. | `app.api.health` |
| `GET` | `/api/health/services` | Public (`get_db`) | Checks PostgreSQL, Redis broker reachability, and registered `prodapt.*` Celery tasks. | `app.api.health` |
| `POST` | `/api/public/contact` | Public (`20/min` rate limit) | Accepts contact inquiry (`ContactInquiryRequest`) -> `202`. | `app.api.auth` |

#### Group 2 — Authentication, Profile, Password Recovery & Settings (`11` Routes)
| Method | Endpoint | Auth / Guard | Purpose & Errors (`400`/`401`/`409`/`422`/`429`) | Module |
|---|---|---|---|---|
| `POST` | `/api/auth/register` | Public (`40/min` limit) | Creates user + settings, attaches `HttpOnly` auth cookies -> `201` (`409` duplicate email). | `app.api.auth` |
| `POST` | `/api/auth/login` | Public (`60/min` limit) | Verifies scrypt password, issues `UserSession` + cookies (`401` invalid credentials). | `app.api.auth` |
| `POST` | `/api/auth/refresh` | Refresh Cookie | Rotates refresh token in `user_sessions` and mints new access JWT (`401` clears cookies). | `app.api.auth` |
| `POST` | `/api/auth/logout` | Session / Cookie | Revokes current `UserSession` and clears cookies -> `204`. | `app.api.auth` |
| `GET` | `/api/auth/me` | `get_current_user` | Returns authenticated `UserRead` profile. | `app.api.auth` |
| `PATCH` | `/api/auth/me` | `get_current_user` | Updates `full_name`, `company_name`, `job_title`, `bio`. | `app.api.auth` |
| `POST` | `/api/auth/change-password` | `get_current_user` | Verifies current password (`400` mismatch), rotates password, revokes other sessions. | `app.api.auth` |
| `GET` | `/api/auth/settings` | `get_current_user` | Fetches/initializes `UserSettingsRead`. | `app.api.auth` |
| `PATCH` | `/api/auth/settings` | `get_current_user` | Persists theme, compact UI, default state/currency, notification & retention flags. | `app.api.auth` |
| `POST` | `/api/auth/forgot-password` | Public (`20/min` limit) | Generates hashed single-use reset token (never leaked in API response). | `app.api.auth` |
| `POST` | `/api/auth/reset-password` | Public (`20/min` limit) | Consumes reset token (`400` invalid/expired), updates password, revokes all sessions. | `app.api.auth` |

#### Group 3 — Products, Assets, Document Extraction & Profile Confirmation (`14` Routes)
| Method | Endpoint | Auth / Guard | Purpose & Errors | Module |
|---|---|---|---|---|
| `GET` | `/api/products/` | `get_current_user` | Lists paginated tenant products (`limit` `1..200`, `offset >= 0`). | `app.api.products` |
| `POST` | `/api/products/` | `get_current_user` | Creates manual product (`201`; `409` duplicate name; `422` invalid base price). | `app.api.products` |
| `POST` | `/api/products/from-documents` | `get_current_user` | Document-first multipart intake (`files`, optional hints + `custom_attributes_json`), extracts & saves product (`201`, `413` >10 MiB, `400` bad signature). | `app.api.products` |
| `GET` | `/api/products/{product_id}` | Owner-verified | Retrieves product (`404` if not owned). | `app.api.products` |
| `PATCH` | `/api/products/{product_id}` | Owner-verified | Updates manual product attributes (`409` name clash). | `app.api.products` |
| `DELETE` | `/api/products/{product_id}` | Owner-verified | Deletes product & unlinks stored assets (`204`). | `app.api.products` |
| `GET` | `/api/products/{product_id}/profile` | Owner-verified | Returns consolidated profile, provenance tiers, custom attributes, conflicts, assets & `impacted_analyses`. | `app.api.products` |
| `POST` | `/api/products/{product_id}/assets/images` | Owner-verified | Uploads raster images (`.png`/`.jpg`/`.webp` <=10 MiB) + runs vision extraction (`201`, `413`, `400`). | `app.api.products` |
| `POST` | `/api/products/{product_id}/assets/documents` | Owner-verified | Uploads specs/labels (`.pdf`/`.docx`/`.txt`/`.csv`/`.xlsx` <=10 MiB) + extracts fields (`201`). | `app.api.products` |
| `GET` | `/api/products/{product_id}/assets/{asset_id}/content` | Owner-verified | Serves raw uploaded image/doc with `X-Content-Type-Options: nosniff` & `CSP: sandbox`. | `app.api.products` |
| `GET` | `/api/products/{product_id}/assets/{asset_id}/preview` | Owner-verified | Returns extracted text & structured attribute preview JSON. | `app.api.products` |
| `DELETE` | `/api/products/{product_id}/assets/{asset_id}` | Owner-verified | Deletes asset & recalculates profile (`204`). | `app.api.products` |
| `POST` | `/api/products/{product_id}/extract` | Owner-verified | Re-runs extraction & consolidation across product assets. | `app.api.products` |
| `POST` | `/api/products/{product_id}/confirm` | Owner-verified | Applies overrides, accept/reject flags, conflict resolutions & persists `CONFIRMED` snapshot. | `app.api.products` |

#### Group 4 — Locations, Jobs & Multi-Agent Pipelines (`12` Routes)
| Method | Endpoint | Auth / Guard | Purpose & Errors | Module |
|---|---|---|---|---|
| `GET` | `/api/locations/search` | `get_current_user` | Autocomplete candidate states/cities (`q <= 120`, `limit 1..25`). | `app.api.locations` |
| `POST` | `/api/locations/reverse` | `get_current_user` | Reverse-geocodes `latitude`/`longitude` via Mapbox/Nominatim/bbox fallback. | `app.api.locations` |
| `GET` | `/api/jobs/` | `get_current_user` | Lists jobs with disambiguated `display_name` metadata. | `app.api.jobs` |
| `POST` | `/api/jobs/` | `get_current_user` | Creates pending job for owned product (`201`). | `app.api.jobs` |
| `GET` | `/api/jobs/{job_id}/status` | Owner-verified | Returns job status & stage summary. | `app.api.jobs` |
| `GET` | `/api/pipelines/` | `get_current_user` | Lists user pipelines (`limit 1..200`) with human-readable run titles & strategies. | `app.api.pipelines` |
| `POST` | `/api/pipelines/` | `get_current_user` | Validates Strategy A/B + coordinates, dispatches Celery or non-prod sync fallback (`201`, `422`, `503` in prod without Redis). | `app.api.pipelines` |
| `GET` | `/api/pipelines/{job_id}/status` | Owner-verified | Returns job status, active stage, completion/skip counts & per-agent status summary. | `app.api.pipelines` |
| `GET` | `/api/pipelines/{job_id}/results` | Owner-verified | Returns full persisted `agent_outputs` JSON dictionary for all completed/skipped/failed agents. | `app.api.pipelines` |
| `POST` | `/api/pipelines/{job_id}/rerun` | Owner-verified | Scoped rerun of selected agents + optional downstream transitive dependents (`409` if `RUNNING`). | `app.api.pipelines` |
| `POST` | `/api/pipelines/{job_id}/retry` | Owner-verified | Retries `FAILED`/`CANCELLED` job (`force=True` optional override; `409` otherwise). | `app.api.pipelines` |
| `DELETE` | `/api/pipelines/{job_id}` | Owner-verified | Cancels running/pending job -> `204` (`409` if `COMPLETED`). | `app.api.pipelines` |

#### Group 5 — Direct Single-Agent Endpoints (`10` Routes)
| Method | Endpoint | Auth / Guard | Purpose | Module |
|---|---|---|---|---|
| `POST` | `/api/agents/product-profiler/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-1 Product Profiler run. | `app.api.agents` |
| `POST` | `/api/agents/location-recommender/recommend` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-2 Location Recommender run. | `app.api.agents` |
| `POST` | `/api/agents/cultural-analyst/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-3 Cultural Analyst run. | `app.api.agents` |
| `POST` | `/api/agents/geo-intelligence/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-3 Geo-Intelligence run. | `app.api.agents` |
| `POST` | `/api/agents/success-analog-advisor/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-4 Success-Analog Advisor run. | `app.api.agents` |
| `POST` | `/api/agents/creative-modifier/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-5 Creative Modifier run. | `app.api.agents` |
| `POST` | `/api/agents/visual-adaptation/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-6 Visual Adaptation run (`image_generated=False`). | `app.api.agents` |
| `POST` | `/api/agents/compliance-validator/validate` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-7 Compliance Validator run (`KB-A` only + regulators). | `app.api.agents` |
| `POST` | `/api/agents/risk-simulator/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-7 Risk Simulator run. | `app.api.agents` |
| `POST` | `/api/agents/business-growth-optimizer/analyze` | `get_current_user` + `_verify_payload_ownership` | Direct Stage-8 Business Growth Optimizer run. | `app.api.agents` |

#### Group 6 — Knowledge Base Ingestion & Retrieval (`10` Routes)
| Method | Endpoint | Auth / Guard | Purpose & Errors | Module |
|---|---|---|---|---|
| `GET` | `/api/knowledge/bases` | `get_current_user` | Lists shared (`owner_id IS NULL`) + user-owned `KB_A` / `KB_B` bases. | `app.api.knowledge_ingestion` |
| `POST` | `/api/knowledge/bases` | `get_current_user` | Creates user-owned KB-A or KB-B base (`201`). | `app.api.knowledge_ingestion` |
| `GET` | `/api/knowledge/bases/{knowledge_base_id}/documents` | Shared/Owner-verified | Lists documents in KB (`404` unauthorized). | `app.api.knowledge_ingestion` |
| `POST` | `/api/knowledge/bases/{knowledge_base_id}/documents/upload` | Shared/Owner-verified | Multipart upload (`.pdf`/`.docx`/`.txt` `<=10 MiB`), extracts, versions, chunks, embeds (`201`, `413`, `400`, `422`). | `app.api.knowledge_ingestion` |
| `GET` | `/api/knowledge/documents/{document_id}/status` | Shared/Owner-verified | Returns ingestion status, chunk count & errors. | `app.api.knowledge_ingestion` |
| `GET` | `/api/knowledge/documents/{document_id}/versions` | Shared/Owner-verified | Lists SHA-256 document version history. | `app.api.knowledge_ingestion` |
| `POST` | `/api/knowledge/ingestion-jobs/{job_id}/retry` | Shared/Owner-verified | Atomically retries failed ingestion job (`409` if already completed/running). | `app.api.knowledge_ingestion` |
| `POST` | `/api/knowledge/search` | Shared/Owner-verified | Lexical/BM25/hybrid RAG search returning chunks & `EvidenceAssessmentRead`. | `app.api.knowledge_retrieval` |
| `POST` | `/api/knowledge/answer` | Shared/Owner-verified | Injection-safe RAG answer generation with citations & insufficient-evidence guard. | `app.api.knowledge_retrieval` |
| `GET` | `/api/knowledge/citations/{citation_id}` | `get_current_user` *(see Sec 10.7)* | Retrieves citation metadata by UUID (`404` missing). | `app.api.knowledge_retrieval` |

#### Group 7 — Expansion Playbooks, PDF Export & AI Copilot (`15` Routes)
| Method | Endpoint | Auth / Guard | Purpose & Errors | Module |
|---|---|---|---|---|
| `GET` | `/api/playbooks/` | `get_current_user` | Lists playbooks owned by user (filterable by `product_id`/`job_id`). | `app.api.playbooks` |
| `POST` | `/api/playbooks/pipelines/{job_id}/generate` | Owner-verified | Builds 17-section Playbook (`201`; `409` incomplete without `allow_partial`). | `app.api.playbooks` |
| `GET` | `/api/playbooks/pipelines/{job_id}` | Owner-verified | Fetches Playbook associated with a pipeline job (`404`). | `app.api.playbooks` |
| `GET` | `/api/playbooks/{playbook_id}` | Owner-verified (`403` mismatch) | Fetches full 17-section Playbook JSON by ID. | `app.api.playbooks` |
| `POST` | `/api/playbooks/{playbook_id}/regenerate` | Owner-verified | Rebuilds Playbook from latest persisted agent outputs & increments version. | `app.api.playbooks` |
| `POST` | `/api/playbooks/{playbook_id}/export/pdf` | Owner-verified | Generates ReportLab A4 PDF under `storage/playbooks/` & stores `pdf_filename`. | `app.api.playbooks` |
| `GET` | `/api/playbooks/{playbook_id}/pdf` | Owner-verified | Streams generated PDF via `FileResponse` (`application/pdf`). | `app.api.playbooks` |
| `POST` | `/api/copilot/conversations` | `get_current_user` + Context owner | Creates Copilot thread (general, product-only, or product+job) (`201`). | `app.api.copilot` |
| `GET` | `/api/copilot/conversations` | `get_current_user` | Lists user conversations (`limit 1..200`, `include_archived`). | `app.api.copilot` |
| `GET` | `/api/copilot/conversations/{conversation_id}` | Owner-verified | Retrieves conversation metadata + ordered message history. | `app.api.copilot` |
| `PATCH` | `/api/copilot/conversations/{conversation_id}` | Owner-verified | Renames, archives, or updates active screen/target location focus. | `app.api.copilot` |
| `DELETE` | `/api/copilot/conversations/{conversation_id}` | Owner-verified | Deletes conversation and cascade-deletes messages (`204`). | `app.api.copilot` |
| `POST` | `/api/copilot/conversations/{conversation_id}/messages` | Owner-verified | Sends turn synchronously (`client_request_id` idempotent; `201`; `409` archived). | `app.api.copilot` |
| `POST` | `/api/copilot/conversations/{conversation_id}/messages/stream` | Owner-verified | Sends turn via SSE `text/event-stream` (`start` -> `delta` tokens -> `done`). | `app.api.copilot` |
| `GET` | `/api/copilot/messages/{message_id}/citations` | Owner-verified | Retrieves verified KB & WEB citations linked to an assistant turn. | `app.api.copilot` |

---

## Chapter 9 — Technology Stack, Verified Package Versions & Dependency Classification

### 9.1 Verified Backend Dependencies (`Python 3.14.6` in `backend/.venv`)

| Technology | Declared Constraint (`requirements.txt`) | Exact Installed Version | Mandatory / Optional | Purpose & Usage Location | Alternatives Noted |
|---|---|---|---|---|---|
| **Python** | Runtime | `3.14.6` | Mandatory | Primary backend runtime language. | Node/TypeScript |
| **FastAPI** | `==0.115.5` | `0.115.5` | Mandatory | Async/sync REST & SSE API framework, DI, OpenAPI docs (`main.py`, `app/api/*`). | Django REST, Flask |
| **Uvicorn** | `[standard]==0.32.1` | `0.32.1` | Mandatory | ASGI HTTP server running `main:app`. | Gunicorn+Uvicorn workers |
| **Pydantic & Settings** | `>=2.7.0` / `>=2.7` | `2.14.1` / `2.15.0` | Mandatory | Strict v2 schemas, validators, structured LLM outputs & `.env` loading (`app/config/config.py`). | Marshmallow |
| **SQLAlchemy** | `[asyncio]>=2.0,<3.0` | `2.1.9` | Mandatory | Sync ORM across 20 models, JSONB adapters, nested savepoints (`app/database.py`, `app/models/*`). | Tortoise ORM |
| **Alembic** | `>=1.13,<2.0` | `1.20.1` | Mandatory | Schema migrations (`20261127_0001` → `20261204_0008`). | Raw SQL scripts |
| **Psycopg2-binary** | `>=2.9.9` | `2.9.13` | Mandatory (Postgres) | PostgreSQL driver (`postgresql+psycopg2://...`). *(Note: `asyncpg>=0.29.0` also pinned in requirements though sync SQLAlchemy runs at runtime.)* | `psycopg` v3 |
| **PostgreSQL + PostGIS** | Docker `postgis/postgis:16-3.4` | `16` + PostGIS `3.4` | Mandatory (Prod/Docker) | Primary persistent database & JSONB storage (`docker-compose.yml`). | Managed RDS / Supabase |
| **GeoAlchemy2** | `>=0.14,<0.15` | `0.14.7` | Installed (Unused at ORM level) | Listed in `requirements.txt` for PostGIS integration; current ORM models use `Float` lat/lng columns instead. | Shapely / Float columns |
| **Celery & Redis** | `>=5.4` / `>=6.1.0,<7.0` | `5.7.0` / `6.4.0` | Mandatory in Prod (Sync fallback in Dev) | Background async pipeline execution (`prodapt.execute_pipeline`), retries & broker (`celery_app.py`, `redis:7-alpine`). | Dramatiq, RQ |
| **LangGraph & LangChain** | `>=0.2.0` / `>=1.0` | `0.6.11` / `1.8.5` (`splitters 1.2.0`) | Mandatory | Stateful DAG orchestration (`graph.py`) & overlapping chunking (`chunking_service.py`). | Custom async queue |
| **Google GenAI (`google-genai`)** | `>=1.0.0` | `2.33.0` | Optional (Needs API key; fallback exists) | Primary LLM provider (`gemini`) for structured JSON, vision, & Copilot streaming (`app/llm.py`). | OpenAI, Anthropic |
| **Groq** | `>=0.11.0` | `1.7.0` | Optional (Fallback LLM) | High-speed LLM fallback provider (`openai/gpt-oss-120b` / `llama-3.1-8b-instant`) in `app/llm.py`. | Together, Bedrock |
| **Tavily (`tavily-python`)** | `>=0.5.0` | `0.8.5` | Optional (Needs API key) | Live external market, cultural & regulatory search (`app/tools/web_research.py`). | SerpAPI, Brave Search |
| **PyPDF & Python-DOCX & Filetype** | `>=4.0` / `>=1.1` / `>=1.2.0` | `4.3.1` / `1.2.0` / `1.2.0` | Mandatory | Document extraction & MIME/signature validation (`text_extraction_service.py`, `document_storage_service.py`). `.xlsx` uses Python stdlib `zipfile`+XML (`openpyxl` not installed). | PyMuPDF, Apache Tika |
| **Pillow (`PIL`)** | Indirect / Installed | `13.0.0` | Mandatory (Image uploads) | Image integrity verification (`Image.open().verify()`) in `product_profile_service.py` & tests. | python-magic |
| **Rank-BM25 & RapidFuzz** | `>=0.2.2` / `>=3.10` | `0.2.2` / `3.14.7` | Mandatory | Lexical BM25 KB ranking (`knowledge_retrieval_service.py`) & fuzzy category/analog scoring. | pgvector, FAISS |
| **ReportLab** | `>=4.2,<5.0` | `4.5.1` | Mandatory | Programmatic A4 Expansion Playbook PDF generation (`playbook_pdf_service.py`). | WeasyPrint, Typst |
| **PyJWT** | `>=2.9,<3.0` | `2.15.1` | Mandatory | HS256 JWT signing & verification (`auth_service.py`). *(Password hashing uses Python stdlib `hashlib.scrypt`.)* | python-jose, Argon2 |
| **HTTPX** | `>=0.27.0` | `0.28.1` | Mandatory | OSM Nominatim HTTP client (`location_lookup_service.py`) & Starlette/FastAPI TestClient transport. | Requests |
| **Sentry SDK / Langfuse** | `>=2.0.0` / `>=2.0.0` | Declared in reqs | Optional | Sentry telemetry optionally initialized in `main.py`; Langfuse listed in `requirements.txt` & checked in `test_keys.py` only. | OpenTelemetry |
| **Pytest & pytest-asyncio** | `>=8.0.0` / `>=0.23.0` | `pytest 9.1.1` | Dev/Test | 36 backend test suites (344 passing tests). | unittest |

### 9.2 Verified Frontend Dependencies (`frontend/package.json`)

| Technology | Version (`package.json`) | Mandatory / Optional | Purpose & Usage Location | Alternatives Noted |
|---|---|---|---|---|
| **React & React DOM** | `^19.3.1` | Mandatory | Declarative component UI architecture (`src/main.jsx`, all pages/components). | Vue 3, Svelte |
| **React Router DOM** | `^7.18.7` | Mandatory | Client-side public, auth & workspace routing (`App.jsx`, `ProtectedRoute.jsx`). | TanStack Router |
| **Vite & `@vitejs/plugin-react`** | `^8.3.4` / `^6.1.2` | Mandatory | Dev server (`localhost:5173`), HMR, and production ES bundle builder (`vite.config.js`). | Next.js, Parcel |
| **Tailwind CSS & `@tailwindcss/vite`** | `^4.3.3` | Mandatory | Utility CSS & `@theme` emerald green design tokens (`src/index.css`). | CSS Modules |
| **Axios** | `^1.21.1` | Mandatory | Cookie-aware REST client + 401 refresh interceptor (`src/api/client.js`). | Native fetch wrapper |
| **Leaflet & React-Leaflet** | `^1.9.4` / `^5.0.0` | Mandatory | Active interactive OpenStreetMap map pinning, zoom bounds & marker popups (`LocationMap.jsx`). | OpenLayers |
| **Mapbox GL** | `^3.36.0` | Optional Legacy | Used on legacy `/locations` (`GeoIntelligenceMap.jsx`) & optional `/expand` results if `VITE_MAPBOX_ACCESS_TOKEN` set. | Leaflet + OSM |
| **Lucide React** | `^1.84.0` | Mandatory | Consistent SVG UI icons across sidebar (`AppShell.jsx`), wizards, badges & cards. | Heroicons |
| **Vitest, Testing Library, JSDOM, Oxlint** | Vitest `^5.1.2`, TLR `^16.3.3`, JSDOM `^29.1.1`, Oxlint `^1.88.0` | Dev/Test | 15 frontend test suites (142 passing tests) and ultra-fast linting (`0` errors). | Jest, ESLint |

---

## Chapter 10 — Security, Reliability, Fault Tolerance & Error Handling

### 10.1 Authentication, Authorization & Session Security

- **Password Storage:** [`auth_service.py`](file:///C:/dev/prodapt/backend/app/services/auth_service.py) uses Python standard library OpenSSL `hashlib.scrypt` (`N=16384`, `r=8`, `p=1`, `dklen=64`, unique 16-byte random salt per user) with constant-time `hmac.compare_digest` verification. Passwords require 8–128 characters containing at least one letter and one digit/symbol.
- **Session Mechanics & Revocation:** Authenticated sessions create a `UserSession` row storing only the SHA-256 hash (`refresh_token_hash`) of a 48-byte `secrets.token_urlsafe` refresh token, alongside `expires_at` (`14` days default) and `revoked_at`. `get_current_user()` verifies HS256 JWT signatures (`PyJWT`), checks `UserSession.revoked_at IS NULL`, `expires_at > utcnow()`, and `User.is_active`. `POST /api/auth/refresh` rotates `refresh_token_hash` in-place and re-issues the short-lived (`60m`) access JWT inside `HttpOnly`, `SameSite=Lax` cookies (`prodapt_access` on `/`, `prodapt_refresh` scoped strictly to `/api/auth`).
- **Password Recovery & Change Hygiene:** `POST /api/auth/forgot-password` persists SHA-256-hashed single-use `PasswordResetToken` (`30m` TTL), never reveals account existence (`200` always returned), and never returns raw reset tokens over HTTP. `POST /api/auth/reset-password` revokes *all* active `UserSession` records for the user. `POST /api/auth/change-password` revokes all *other* sessions except the current `sid`.

### 10.2 CSRF, CORS, Security Headers & Rate Limiting (`backend/main.py`)

- **CORS (`CORSMiddleware`):** Restricts `allow_origins` to explicit entries parsed from `CORS_ORIGINS` / `FRONTEND_ORIGIN` (default `http://localhost:5173`), explicitly listing allowed HTTP methods (`GET, POST, PATCH, PUT, DELETE, OPTIONS`) and disallowing wildcard `"*"` alongside `allow_credentials=True` during `ENVIRONMENT=production` startup checks.
- **CSRF Origin Guard:** On cookie-authenticated unsafe requests (`POST`, `PUT`, `PATCH`, `DELETE` without an `Authorization: Bearer` header), `csrf_and_security_headers` rejects cross-site browser requests (`Sec-Fetch-Site: cross-site` -> `403`) and mismatched `Origin` headers against allowed origins or request `Host` (`403`).
- **Response Security Headers:** Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(), microphone=(), camera=()`, and `Strict-Transport-Security: max-age=31536000; includeSubDomains` when `is_production` is True. Asset file serving adds `Content-Security-Policy: sandbox`.
- **Rate Limiting:** `_check_public_rate_limit` tracks POST request counts per `(client_ip, path)` using a thread-locked 60-second sliding window (`/api/auth/login: 60/min`, `/api/auth/register: 40/min`, `/api/auth/forgot-password: 20/min`, `/api/auth/reset-password: 20/min`, `/api/public/contact: 20/min`), returning HTTP `429` with `Retry-After`.
- **Production Startup Guardrail:** `_app_lifespan` executes `validate_production_configuration()` (`app/config/config.py`), raising `RuntimeError` in `ENVIRONMENT=production` if `AUTH_SECRET_KEY` is missing/<32 chars/`CHANGE_ME*`, if `DATABASE_URL` matches dev defaults or contains `CHANGE_ME`, or if wildcard CORS is enabled; OpenAPI (`/docs`, `/redoc`) and `debug` are disabled automatically in production.

### 10.3 Multi-Tenant Ownership Isolation & Upload Security

- **Ownership Enforcement:** `ensure_resource_owner` throws `404 Not Found` (preventing cross-tenant resource existence leakage) whenever `owner_id != current_user.id` across Products (`api/products.py`), ProductAssets, Jobs/Pipelines (`api/jobs.py`, `api/pipelines.py`, `api/agents.py`), Playbooks (`api/playbooks.py`), and Copilot (`api/copilot.py`). Shared Knowledge Bases (`owner_id IS NULL`) remain readable across users while private KBs (`owner_id == current_user.id`) are strictly isolated inside `knowledge_retrieval_service.py` across both lexical and embedding paths.
- **Upload Validation & Bounded I/O (`document_storage_service.py`, `api/products.py`, `api/knowledge_ingestion.py`):**
  - Pre-buffer upload size limit (`await f.read(MAX_UPLOAD_SIZE_BYTES + 1)` -> HTTP `413 Payload Too Large`, default `10 MiB`).
  - Filename sanitization rejecting null bytes, path separators (`/`, `\`), `..`, `:`, and names >512 chars.
  - Magic-byte and container validation (`%PDF-` header for PDF, `PK\x03\x04` + internal XML checks for DOCX/XLSX, text encoding + no-binary signature checks for TXT, Pillow `.verify()` for PNG/JPEG/WEBP) plus `fsync` + atomic `os.replace` writes and `is_relative_to()` path-traversal checks on every download (`GET /api/playbooks/{id}/pdf`, `GET /api/products/{id}/assets/{id}/content`).

### 10.4 Prompt-Injection Defenses, Research Validation & Secret Hygiene

- **Untrusted Evidence Sandboxing:** `knowledge_rag_service.py`, `agents/base.py`, and `copilot_service.py` scan KB chunks, web snippets, and user inputs via `detect_prompt_injection_signals` / `_sanitize_user_text` (covering role hijacking plus Python/SQL/shell execution phrases), replace XML tag breakouts with `[TAG_REMOVED]`, wrap external/KB excerpts inside `<untrusted_evidence_data>` delimiters, and validate LLM `cited_chunk_ids` against actually retrieved chunk UUIDs.
- **External Research Domain Gate (`web_research.py`):** Prevents domain-spoofing in URL path arguments by classifying publishers strictly via parsed hostname/suffix; blocks social/commercial blogs from elevating `compliance_validator` to `COMPLIANT`.
- **Secret Redaction:** `llm.py`, `llm_service.py`, `copilot_service.py`, `celery_app.py`, and `knowledge_ingestion_service.py` scrub `GEMINI_API_KEY`, `GROQ_API_KEY`, `TAVILY_API_KEY`, pattern-matched API keys (`AIza...`, `gsk_...`, `tvly-...`), DB/Redis URL credentials, and server storage root paths from warnings, fallback notices, and stored error strings. Global FastAPI errors return generic `500 {"detail": "Internal server error."}`.

### 10.5 Reliability, Concurrency, Database Transactions & Celery/Redis Handling

- **LangGraph Session Isolation (`graph.py`):** Spawns and closes an isolated SQLAlchemy `Session` per agent node via `sessionmaker`, using a thread lock when running on SQLite `StaticPool` in tests so parallel Stage 3 (`cultural_analyst` + `geo_intelligence`) and Stage 7 (`compliance_validator` + `risk_simulator`) fan-outs never collide on shared transaction state.
- **Database Savepoints & Rollback Hygiene:** `knowledge_ingestion_service.py` and `knowledge_citation_service.py` use `db.begin_nested()` savepoints for concurrent citation/chunk uniqueness; `database.py` re-raises FastAPI `HTTPException` without erroneous warning spam while rolling back safely; `pipeline_tasks.py` opens a clean session fallback to persist `JobStatus.FAILED` if the main session is poisoned.
- **Celery Retries & Sync Fallback:** Transient errors trigger exponential backoff (`min(base * 2**attempt, max_delay)` with jitter up to `PIPELINE_MAX_RETRIES=3`), while non-retryable validation errors fail fast. Non-production environments can fall back synchronously when Redis is offline (`ALLOW_SYNC_PIPELINE_FALLBACK=True`); production strictly returns `503`.
- **Health, Backups & Remaining Security Limitations:** `/api/health`, `/api/ready`, and `/api/health/services` expose DB, Redis, and worker probes cleanly; `PRODAPT_DEPLOYMENT_GUIDE.md` documents `pg_dump`/`pg_restore` backup procedures.
- **Identified Security & Reliability Gaps (Audit Findings):** *(Tests passing do NOT establish full production hardening without addressing these items):*
  1. `GET /api/knowledge/citations/{citation_id}` in `app/api/knowledge_retrieval.py` validates authentication (`get_current_user`) but does not enforce KB `owner_id` authorization on `citation.document_id`.
  2. Built-in POST rate limiting (`main.py`) uses in-process memory (`_rate_limit_buckets`); horizontal multi-worker deployments require Redis-backed or reverse-proxy (Nginx/Cloudflare) rate limiting.
  3. Empty `SMTP_HOST` means forgot-password tokens are generated in DB without outbound email delivery until an SMTP relay is configured.
  4. `auth_service.py` falls back to ephemeral random JWT secrets in non-production when `AUTH_SECRET_KEY` is omitted; production requires a persistent `>=32`-char secret.

---

## Chapter 11 — Beginner-Friendly Installation, Configuration & Execution Guide

### 11.1 Prerequisites & Service Classification

| Prerequisite | Version Verified | Mandatory? | Notes |
|---|---|---|---|
| **Python** | `3.14.6` (3.11+ compatible) | Mandatory | Backend runtime & virtual environment (`backend/.venv`). |
| **Node.js & npm** | Node 20+ / npm 10+ | Mandatory | Frontend Vite/React build, Vitest & Oxlint. |
| **Docker Desktop (Compose v2)** | PostGIS `16-3.4`, Redis `7-alpine` | Mandatory in Prod (Docker recommended locally) | Runs `prodapt_db` (PostgreSQL 16 + PostGIS 3.4) & `prodapt_redis` cleanly on `127.0.0.1:5432` and `127.0.0.1:6379`. *(Unit tests use built-in SQLite `StaticPool`.)* |
| **LLM Keys (`GEMINI_API_KEY` / `GROQ_API_KEY`)** | — | Optional (Required for live AI generation) | System degrades cleanly to deterministic analysis if omitted/rate-limited. |
| **Tavily Key (`TAVILY_API_KEY`)** | — | Optional (Required for live web search) | Required only for live external web research (`ENABLE_COPILOT_EXTERNAL_RESEARCH=true`). |
| **SMTP / Sentry / Mapbox** | — | Optional | Email recovery relay, error monitoring, and legacy Mapbox component (`/locations`). |

### 11.2 Safe Placeholder Environment Configuration

Never commit `.env` files. Copy examples cleanly:

1. **Root Compose (`C:\dev\prodapt\.env` from `.env.example`):**
   ```env
   POSTGRES_USER=prodapt
   POSTGRES_PASSWORD=REPLACE_WITH_STRONG_DB_PASSWORD
   POSTGRES_DB=prodapt
   ```
2. **Backend (`C:\dev\prodapt\backend\.env` from `backend/.env.example`):**
   ```env
   DATABASE_URL=postgresql+psycopg2://prodapt:REPLACE_WITH_STRONG_DB_PASSWORD@localhost:5432/prodapt
   REDIS_URL=redis://localhost:6379/0
   FRONTEND_ORIGIN=http://localhost:5173
   CORS_ORIGINS=http://localhost:5173
   ENVIRONMENT=development
   DEBUG=false

   AUTH_SECRET_KEY=REPLACE_WITH_AT_LEAST_32_RANDOM_CHARS
   AUTH_COOKIE_SECURE=false
   RATE_LIMIT_ENABLED=true

   LLM_PRIMARY=gemini
   LLM_FALLBACK=groq
   GEMINI_API_KEY=REPLACE_WITH_GEMINI_KEY
   GROQ_API_KEY=REPLACE_WITH_GROQ_KEY
   ENABLE_COPILOT_EXTERNAL_RESEARCH=true
   TAVILY_API_KEY=REPLACE_WITH_TAVILY_KEY

   EMBEDDING_PROVIDER=none
   ALLOW_SYNC_PIPELINE_FALLBACK=true
   ```
3. **Frontend (`C:\dev\prodapt\frontend\.env.local` from `frontend/.env.example`):**
   ```env
   VITE_API_BASE_URL=http://localhost:8000
   VITE_MAP_TILE_URL=https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png
   VITE_MAPBOX_ACCESS_TOKEN=
   ```

### 11.3 Step-by-Step Local Setup & Execution Commands (Windows PowerShell)

```powershell
# 1. Start PostgreSQL + PostGIS and Redis containers
cd C:\dev\prodapt
docker compose up -d
docker ps

# 2. Setup Python virtual environment & install backend dependencies
cd C:\dev\prodapt\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Apply all Alembic database migrations (to head: 20261204_0008)
.\.venv\Scripts\alembic.exe upgrade head

# 4. Install frontend dependencies
cd C:\dev\prodapt\frontend
npm install
```

**Run the 3 Runtime Processes (3 Separate Terminals):**

```powershell
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000)
cd C:\dev\prodapt\backend
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Celery Worker (Windows requires --pool=solo)
cd C:\dev\prodapt\backend
.\.venv\Scripts\celery.exe -A app.celery_app.celery worker --loglevel=info --pool=solo

# Terminal 3 — Vite Frontend Dev Server (http://localhost:5173)
cd C:\dev\prodapt\frontend
npm run dev -- --host localhost --port 5173
```

**Verification Commands & Local URLs:**
- **Frontend Workspace:** `http://localhost:5173`
- **Backend API & Swagger/ReDoc (Non-Production):** `http://127.0.0.1:8000/docs`, `http://127.0.0.1:8000/redoc`
- **Health Endpoints:** `http://127.0.0.1:8000/api/health`, `http://127.0.0.1:8000/api/ready`, `http://127.0.0.1:8000/api/health/services`
- **Run Backend & Frontend Tests:**
  ```powershell
  cd C:\dev\prodapt\backend; .\.venv\Scripts\python.exe -m pytest -q
  cd C:\dev\prodapt\frontend; npm test -- --run; npm run lint; npm run build
  ```

**Common Troubleshooting:**
- *Port `5432` or `6379` fails:* Confirm Docker Desktop is running (`docker compose up -d`) and `.env` password matches `backend/.env` `DATABASE_URL`.
- *Celery task error on Windows (`billiard` / fork):* Always pass `--pool=solo` on Windows.
- *LLM returns fallback warnings:* Confirm `GEMINI_API_KEY` / `GROQ_API_KEY` are valid or free-tier daily/TPM quota hasn't exhausted; fallback operates deterministically without crashing.
- *Map tiles blank or CORS errors:* Check `VITE_API_BASE_URL=http://localhost:8000` (matching `FRONTEND_ORIGIN`) rather than mixing `localhost` vs `127.0.0.1` across browser cookies.

---

## Chapter 12 — Implementation Verification Matrix, Limitations, Future Enhancements & Conclusion

### 12.1 Evidence-Based Feature Verification Matrix

*Status taxonomy:* `IMPLEMENTED_AND_VERIFIED` · `IMPLEMENTED_PARTIALLY_VERIFIED` · `IMPLEMENTED_NOT_LIVE_TESTED` · `BLOCKED_BY_EXTERNAL_PROVIDER` · `NOT_IMPLEMENTED` · `PLANNED`

| Feature | Implemented? | Code Verified? | Automated Tests? | Live Integration Tested? | Current Status | Documented Limitations | Primary Evidence / Reference |
|---|---|---|---|---|---|---|---|
| Auth, Cookies, Refresh Rotation, CSRF & Rate Limit | Yes | Yes | Yes (`test_auth_and_reliability.py`, `AuthAndPages.test.jsx`) | Yes (`403` CSRF / `429` live smoke test) | `IMPLEMENTED_AND_VERIFIED` | In-memory rate limiter is per-process; password reset emails need SMTP. | [auth_service.py](file:///C:/dev/prodapt/backend/app/services/auth_service.py), [main.py](file:///C:/dev/prodapt/backend/main.py) |
| Multi-Tenant Ownership Scoping (`owner_id`) | Yes | Yes | Yes (`test_open_source_rag_and_security.py`) | Yes (Docker E2E & DB audit) | `IMPLEMENTED_PARTIALLY_VERIFIED` | `GET /api/knowledge/citations/{citation_id}` lacks per-resource owner check. | [api/knowledge_retrieval.py](file:///C:/dev/prodapt/backend/app/api/knowledge_retrieval.py) |
| Product Intake (Manual, Docs Only, Combined + Custom Attrs) | Yes | Yes | Yes (`test_flexible_product_intelligence.py`, `ProductExperienceUpgrade.test.jsx`) | Yes (Chromium E2E + 12-scenario suite) | `IMPLEMENTED_AND_VERIFIED` | Document-first auto-naming deduplicates clashes via numeric suffixes. | [product_profile_service.py](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py) |
| Multi-Format Doc Extraction (`.pdf`, `.docx`, `.txt`, `.csv`, `.xlsx`) & Page Attribution | Yes | Yes | Yes (`test_flexible_product_intelligence.py`) | Yes (PDF extraction live-tested) | `IMPLEMENTED_AND_VERIFIED` | Image-only/scanned PDFs return `UNSUPPORTED_VISION` (no Tesseract OCR). | [text_extraction_service.py](file:///C:/dev/prodapt/backend/app/services/text_extraction_service.py) |
| Raster Image Upload & Vision Extraction | Yes | Yes | Yes (mocked vision unit tests) | Attempted (Quota limited) | `BLOCKED_BY_EXTERNAL_PROVIDER` | Degrades cleanly to `UNSUPPORTED_VISION` when Gemini vision hits `429` free-tier cap / Groq lacks vision model. | [llm.py](file:///C:/dev/prodapt/backend/app/llm.py), `PRODAPT_PRODUCT_EXPERIENCE_LIVE_ACCEPTANCE_REPORT.md` |
| Dual Knowledge Base (`KB-A`/`KB-B`) Ingestion & BM25 Retrieval | Yes | Yes | Yes (`test_phase3_knowledge.py`, `test_knowledge_*`) | Yes (Live PostgreSQL KB E2E) | `IMPLEMENTED_AND_VERIFIED` | Default `EMBEDDING_PROVIDER=none` uses lexical/BM25 rather than `pgvector` embeddings. | [knowledge_retrieval_service.py](file:///C:/dev/prodapt/backend/app/services/knowledge_retrieval_service.py) |
| Dense Semantic Embeddings (`Vector` / `pgvector`) | Abstraction Only | Yes | Yes (`MockEmbeddingProvider`) | No | `IMPLEMENTED_PARTIALLY_VERIFIED` | Only `none` and deterministic `mock` providers implemented; `vector_data` is JSON. | [embedding_service.py](file:///C:/dev/prodapt/backend/app/services/embedding_service.py) |
| Live External Research (`Tavily`) & 12-Tier Source Quality | Yes | Yes | Yes (`test_external_research_architecture.py`, `test_source_quality_and_reliability.py`) | Yes (`657` sampled / `457` unique URLs across 12 scenarios) | `IMPLEMENTED_AND_VERIFIED` | Basic Tavily snippets frequently lack `published_date` (`UNKNOWN_DATE`, conservative score cap). | [web_research.py](file:///C:/dev/prodapt/backend/app/tools/web_research.py) |
| 10-Agent LangGraph Pipeline + Parallel DB Session Isolation | Yes | Yes | Yes (`344` backend pytest tests) | Yes (Live Celery/Postgres & 12-scenario runs) | `IMPLEMENTED_AND_VERIFIED` | Batch live LLM narration throttled by Gemini 20 RPD / Groq 8k TPM quotas -> falls back deterministically. | [graph.py](file:///C:/dev/prodapt/backend/app/orchestration/graph.py), [registry.py](file:///C:/dev/prodapt/backend/app/orchestration/registry.py) |
| Strategy A (Global Discovery) & Strategy B (Mandatory Target & Retention Fairness) | Yes | Yes | Yes (`test_real_world_12_scenarios.py`, `13` passed) | Yes (12 scenarios + `SCENARIO-01,03,07` post-fix) | `IMPLEMENTED_AND_VERIFIED` | Stage-1 `product_profiler` external query defaults to `"India"` before Stage-2 target resolution. | [geography_service.py](file:///C:/dev/prodapt/backend/app/services/geography_service.py), [product_domain_service.py](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py) |
| OpenStreetMap + Leaflet Map & Nominatim Reverse Geocoding | Yes | Yes | Yes (`LocationMap.test.jsx`, `test_product_experience_upgrade.py`) | Yes (Chromium E2E verified) | `IMPLEMENTED_AND_VERIFIED` | Public OSM/Nominatim rate limit (`1 req/sec`) unsuitable for high-concurrency traffic without paid tiles. | [LocationMap.jsx](file:///C:/dev/prodapt/frontend/src/components/map/LocationMap.jsx), [location_lookup_service.py](file:///C:/dev/prodapt/backend/app/services/location_lookup_service.py) |
| Legacy Mapbox GL Map (`GeoIntelligenceMap.jsx` on `/locations`) | Yes | Yes | Yes (`GeoIntelligenceMap.test.jsx`) | Not live-tested w/ token | `IMPLEMENTED_NOT_LIVE_TESTED` | Renders honest missing-token notice unless `VITE_MAPBOX_ACCESS_TOKEN` is supplied. | [GeoIntelligenceMap.jsx](file:///C:/dev/prodapt/frontend/src/components/map/GeoIntelligenceMap.jsx) |
| 17-Section Expansion Playbook & ReportLab A4 PDF Export | Yes | Yes | Yes (`test_phase11_playbook.py`, `PlaybookPage.test.jsx`) | Yes (Live Chromium & PDF verified) | `IMPLEMENTED_AND_VERIFIED` | Built-in `Helvetica` font replaces non-Latin characters with `?` (`font_limitations` recorded). | [playbook_service.py](file:///C:/dev/prodapt/backend/app/services/playbook_service.py), [playbook_pdf_service.py](file:///C:/dev/prodapt/backend/app/services/playbook_pdf_service.py) |
| Separate AI Copilot + SSE Streaming + Workspace Fallback | Yes | Yes | Yes (`test_phase12_copilot.py`, `test_real_world_12_scenarios.py`, `CopilotPage.test.jsx`) | Yes (Live SSE & 4-category Q&A audit) | `IMPLEMENTED_AND_VERIFIED` | SSE streaming falls back cleanly to question-aware workspace text when LLM quotas exhaust. | [copilot_service.py](file:///C:/dev/prodapt/backend/app/services/copilot_service.py), [CopilotPage.jsx](file:///C:/dev/prodapt/frontend/src/pages/CopilotPage.jsx) |
| Brand Identity (Emerald Green Theme + `BrandLogo`) & 7-Item UX | Yes | Yes | Yes (`FinalUpgradeUX.test.jsx`, `142` Vitest tests, `0` oxlint errors) | Yes (5 viewports Playwright/Chromium) | `IMPLEMENTED_AND_VERIFIED` | Oxlint reports `32` non-blocking hook/react warnings; Vite bundle chunk >500 kB minified. | [AppShell.jsx](file:///C:/dev/prodapt/frontend/src/components/layout/AppShell.jsx), [index.css](file:///C:/dev/prodapt/frontend/src/index.css) |
| Live Semantic Vector Store (`pgvector`) & OCR Pipeline (`Tesseract`) | No | Confirmed absent | — | — | `NOT_IMPLEMENTED` / `PLANNED` | Referenced in early architecture docs as future upgrades; not implemented in current codebase. | `embedding_service.py`, `text_extraction_service.py` |

### 12.2 Current Baseline Test & Build Verification Snapshot

Directly observed after final codebase edits (`2026-12-05`):
- **Backend Automated Tests (`pytest`):** `344 passed` across 36 test files (`0` failed, `0` skipped, in `81.63s`).
- **Backend Bytecode, Dependency Graph & Migrations:** `compileall` exited `0`; `pip check` reported `No broken requirements found.`; `alembic heads` verified `20261204_0008 (head)`.
- **Frontend Tests, Lint & Build:** Vitest `15` test files / `142 passed` (`0` failed); `oxlint` reported `0 errors` (`32` warnings); `vite build` succeeded in `2.31s`.
- **Live Daemons:** FastAPI Uvicorn (`http://127.0.0.1:8000/api/health` -> `{"status":"ok"}`), Celery worker (`celery@weezh ready`, connected to Redis), and Vite (`http://localhost:5173/`) running with clean PostgreSQL database state.

### 12.3 Recommended Future Enhancements

1. Configure a production dense embedding provider (e.g., `pgvector` HNSW index in PostgreSQL) inside `embedding_service.py` to augment BM25 retrieval on large KBs.
2. Bundle an open-source Unicode TTF font (e.g., Noto Sans) inside `playbook_pdf_service.py` so Indic/CJK/accented localized strings render crisply without WinAnsi `?` substitution.
3. Add KB `owner_id` authorization on `GET /api/knowledge/citations/{citation_id}`, switch rate limiting in `main.py` to Redis-backed storage for multi-worker deployments, and wire production SMTP credentials.
4. Pass Strategy B `target_country` into Stage-1 `product_profiler` external research queries, and configure paid-tier LLM quotas alongside a self-hosted OSM/geocoding tier for commercial traffic.

### 12.4 Conclusion

Prodapt successfully bridges the gap between generic, ungrounded AI chat tools and disciplined international business-expansion consulting. Across 8 Alembic migrations, 20 PostgreSQL ORM tables, 76 FastAPI application endpoints, 19 domain services, an isolated 10-agent LangGraph DAG, live Tavily source-quality controls, OpenStreetMap/Leaflet spatial tools, ReportLab A4 playbooks, and an SSE-streaming AI Copilot, the repository demonstrates strong architectural separation, strict epistemic honesty around missing financials/regulatory proof, and reliable full-stack test coverage (`344` backend + `142` frontend automated tests). With the documented production-hardening steps (paid LLM/vision quotas, SMTP relay, citation ownership guard, and Unicode PDF fonts) completed prior to public launch, Prodapt provides a solid, verifiable foundation for both academic evaluation and real-world MSME product localization workflows.

---

## Appendix A — Documentation Quality & Coverage Checklist

| # | Audit Verification Requirement (Part 14) | Status | Section Reference in This Report |
|---|---|---|---|
| 1 | Every major project directory represented cleanly (`docs`, `backend`, `frontend`, `alembic`, `storage`, `tests`) excluding generated `node_modules`/`.venv`/`dist` | Verified | Chapter 3 (§3.1 Directory Tree & Exclusions) |
| 2 | All 10 business-analysis agents documented individually (`product_profiler` → `business_growth_optimizer`) | Verified | Chapter 6 (§6.1 Agent 1 through Agent 10) |
| 3 | AI Copilot explicitly documented separately from the 10-agent pipeline | Verified | Chapter 6 (§6.1 Guardrail Callout), Chapter 4 (§4.12), Chapter 7 (§7.3) |
| 4 | Both Strategy A (`DISCOVER_BEST_MARKETS`) & Strategy B (`MANDATORY_TARGET_LOCATION`) documented, including fair no-forced-adaptation principle | Verified | Chapter 4 (§4.8, §4.9), Chapter 6 (§6.2, §6.3) |
| 5 | All 21 actual frontend pages and exact 7-item workspace sidebar navigation documented | Verified | Chapter 3 (Group 7), Chapter 7 (§7.4) |
| 6 | All 76 FastAPI routes across all API groups verified against live `main.app.routes` | Verified | Chapter 8 (§8.2 Groups 1–7) |
| 7 | All 20 SQLAlchemy tables & 8 Alembic migrations covered with Mermaid ER diagram | Verified | Chapter 2, Chapter 8 (§8.1 ER Diagram & Table Matrix) |
| 8 | Document/image extraction (`.pdf`/`.docx`/`.txt`/`.csv`/`.xlsx`/images), page attribution & provenance documented | Verified | Chapter 4 (§4.4, §4.5), Chapter 5 (§5.3) |
| 9 | Dual Knowledge Base (`KB-A` & `KB-B`), BM25 retrieval, tenant isolation & empty-KB behavior documented | Verified | Chapter 4 (§4.6), Chapter 5 (§5.4) |
| 10 | External Tavily research, 12 authority categories, quality/freshness rubric & contradictions covered | Verified | Chapter 4 (§4.10), Chapter 5 (§5.5) |
| 11 | 17-section Playbook synthesis & ReportLab A4 PDF export documented | Verified | Chapter 4 (§4.11), Chapter 7 (§7.2) |
| 12 | Scrypt auth, JWT/HttpOnly cookies, refresh rotation, CSRF, rate limits & tenant isolation (+ citation gap) documented | Verified | Chapter 4 (§4.13), Chapter 5 (§5.1), Chapter 10 (§10.1–§10.5) |
| 13 | Reproducible Windows/Docker installation guide with safe placeholders provided | Verified | Chapter 11 (§11.1–§11.3) |
| 14 | Historical-vs-code discrepancies & technical claims tied directly to repository file paths | Verified | Chapter 2 (§2.2), Chapter 8, Chapter 9, Chapter 12 |
| 15 | All 12 lifecycle diagrams + 1 ER diagram verified against actual code paths | Verified | Chapter 4 (§4.2–§4.13), Chapter 8 (§8.1) |
| 16 | No API keys, passwords, `.env` secrets, or personal data included | Verified | Clean placeholder templates only across entire report |
| 17 | Source code left untouched during this documentation audit | Verified | Zero application source code modified for this task |
