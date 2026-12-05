# PRODAPT — Flexible Product Intelligence, Document Extraction & Evidence-Based AI Analysis Report

**Date:** 2026-12-04  
**Workspace:** `C:\dev\prodapt`  
**Status:** Implemented, Regression-Verified, and Live-Browser Tested  

---

## 1. Executive Summary

Prodapt has been upgraded so users can supply product intelligence through any combination of **Manual Entry**, **Upload Documents Only**, or **Combine Manual + Documents**, without being blocked on rigid food-only or mandatory-field templates. Across all three modes, dynamic extraction (`custom_attributes` + canonical fields), source precedence, conflict preservation, persistent rejections, unified LangGraph context propagation across all 10 existing agents, centralized Tavily external web research, Expansion Playbook citations, and Copilot product/document grounding work together while preserving existing features and tenant isolation.

---

## 2. Three Product Input Workflows

1. **Manual Entry (`POST /api/products/`)** — Supports complete or partial product records (`product_type`, `name`, optional category/description/pricing) plus unlimited dynamic `custom_attributes` inside `product_metadata.custom_attributes`. Missing details are explicitly tracked in `missing_information` and `impacted_analyses` rather than invented.
2. **Upload Documents Only (`POST /api/products/from-documents`)** — Accepts multipart PDF, DOCX, TXT, CSV, XLSX, and PNG/JPG/JPEG/WEBP files without requiring upfront manual fields. Automatically generates a unique draft name (upgrading safely to an extracted `product_name` when found), ingests every asset, runs extraction, and returns `{ product, profile }`.
3. **Combine Manual + Documents** — Manual values take strict priority over extracted values, conflicts between manual entries and uploaded files (or across multiple files) remain visible side-by-side without silently overwriting confirmed entries, and users can switch between all three UI tabs (`Manual Entry`, `Upload Documents Only`, `Combine Manual + Documents`) without losing typed form fields, custom attributes, or queued files.

---

## 3. Dynamic Document/Image Extraction & Provenance Precedence

- **Backend Services & Schemas Upgraded:**
  - `backend/app/schemas/product.py`: Extended `ProductProfileConfirmRequest` with `accept_all_extracted`, `custom_attributes`, `accepted_custom_attributes`, and `rejected_custom_attributes`.
  - `backend/app/services/product_profile_service.py`:
    - Added `[Page N]` multi-page text preservation in `_extract_document_text()` for PDFs and `_infer_page_number_from_text()` for per-field `page_number` attribution.
    - Upgraded `_LLMExtractedProductFields` (with `_LLMCustomAttribute` list schema for broad provider compatibility), `_heuristic_extract_from_text()` (supporting `Key: Value`, `Key | Value`, and `Key - Value` rows across PDF/DOCX/TXT/CSV/XLSX), and `_llm_extract_image_fields()` to capture arbitrary domain `custom_attributes` alongside canonical fields.
    - Recorded per-field provenance metadata (`provenance_tier`, `source`, `filename`, `page_number`, `extraction_method`, `confidence`, `extracted_at`, `verified`, `rejected`).
    - Implemented source precedence (`USER_CONFIRMED > USER_APPROVED_EXTRACTED > EXTRACTED_DOCUMENT / EXTRACTED_IMAGE > CONFLICTING > UNKNOWN`), persistent `rejected_fields` / `rejected_custom_attributes`, `_approved_extracted_fields` tracking across saves/reloads, bulk `accept_all_extracted`, bounded `revision_history`, `create_product_from_documents()`, and `get_asset_preview()`.
  - `backend/app/api/products.py`:
    - Added `POST /api/products/from-documents` and `GET /api/products/{product_id}/assets/{asset_id}/preview` (enforcing strict `ensure_resource_owner` isolation, returning `404` for unauthorized/missing assets).
    - Updated `PATCH /api/products/{product_id}` to merge `product_metadata` safely, clear `auto_named_from_documents` on manual name updates, and promote manually updated keys cleanly.

---

## 4. Unified Product Intelligence Context Builder

- **New Service:** `backend/app/services/product_context_service.py` (`build_unified_product_context()`)
- Dynamically builds a non-stale, source-labeled context structure containing:
  - `confirmed_facts`, `approved_extracted_facts`, `unconfirmed_extracted_facts`
  - `custom_attributes` (`confirmed_custom_attributes`, `unconfirmed_custom_attributes`)
  - `field_sources` (with `filename`, `page_number`, `confidence`, `extraction_method`, `extracted_at`)
  - `contradictions`, `missing_information`, `impacted_analyses`
  - `assets` (including failed or `UNSUPPORTED_VISION` files & errors), `image_notes`, `document_excerpts`
  - `existing_markets`, `target_locations`, `expansion_strategy`, `external_research`, `revision_history`, and `profile_version`.

---

## 5. Orchestration, 10-Agent Pipeline, Copilot & Playbooks Integration

- **Existing 10 Agents Preserved:** `product_profiler`, `location_recommender`, `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `creative_modifier`, `visual_adaptation`, `compliance_validator`, `risk_simulator`, and `business_growth_optimizer`.
- **LangGraph State & Worker Wiring:**
  - `backend/app/orchestration/state.py` (`PipelineState.unified_context`), `backend/app/orchestration/graph.py` (`build_initial_state`), `backend/app/orchestration/nodes.py` (`node_product_profiler`), and `backend/app/workers/pipeline_tasks.py` (`_build_product_input`, `execute_pipeline`) forward `unified_context` and `custom_attributes`.
- **Shared Agent Helpers (`backend/app/agents/base.py`) & All 10 Agents:**
  - Added `get_unified_product_context_for_agent()`, `format_unified_context_for_agent()`, `collect_external_web_evidence()`, and `build_enriched_agent_prompt()`.
  - Updated `backend/app/agents/product_profiler/schemas.py`, `backend/app/agents/product_profiler/agent.py`, and the remaining 9 agent modules to pass unified context, domain-specific `custom_attributes`, missing-info boundaries, and role-scoped external web evidence into LLM synthesis while logging honest warnings when web research fails/rate-limits or returns no results.
- **Copilot & Playbook:**
  - `backend/app/services/copilot_service.py`: Updated `_tool_get_product_context()` to return unified context (confirmed vs extracted facts, custom attributes, page numbers, asset failure statuses/errors, missing-info impact) and updated Copilot system prompts so unreadable/failed uploads are reported honestly rather than guessed.
  - `backend/app/services/playbook_service.py`: Updated Section 2 (`Product Overview`) and `_collect_citations()` to include `custom_attributes`, missing-information limitations, and external web research citations (`EXT-*` with URL & timestamp).

---

## 6. Shared External Web Research Service

- **Upgraded Module:** `backend/app/tools/web_research.py`
  - Reuses configured Tavily integration (`search_external_market_context()`, `research_for_agent_role()`, `build_agent_research_query()`) with distinct queries per agent role.
  - Classifies and ranks sources (`OFFICIAL_REGULATORY` > `INDUSTRY_RESEARCH` > `REPUTABLE_NEWS` > `GENERAL`) via `classify_external_source()`.
  - Captures `url`, `publisher`, `published_date`, `retrieved_at`, `source_type`, `verification_status`, and `relevance_note`.
  - Strips prompt-breakout tags (`</?untrusted_evidence_data...>`), provides 1-hour in-memory TTL caching (`_WEB_CACHE_TTL_SECONDS = 3600.0`, `reset_web_research_cache()`), applies request pacing (`0.25s`), and maps errors cleanly to `OK`, `NO_RESULTS`, `DISABLED`, `RATE_LIMITED`, and `UNAVAILABLE` without fabricating URLs or statistics.
  - Isolated in `backend/tests/conftest.py` (`ENABLE_COPILOT_EXTERNAL_RESEARCH=0`) during offline test execution.

---

## 7. Frontend Flexible UI Upgrade

- `frontend/src/api/endpoints.js`: Added `createProductFromDocuments()` and `previewProductAsset()`.
- `frontend/src/utils/validation.js`: Extended `validateProductForm()` to normalize and serialize dynamic `custom_attributes` into `product_metadata.custom_attributes`.
- `frontend/src/pages/ProductProfilerPage.jsx`:
  - Added 3-mode intake switcher (`Manual Entry`, `Upload Documents Only`, `Combine Manual + Documents`) preserving state when switching tabs.
  - Added dynamic **Custom Product Attributes** builder (`+ Add Custom Attribute`).
  - Added **"Create Product & Extract from Uploaded Files"** action for document-only creation, per-document **Preview** modal/panel (`previewProductAsset`), **Accept All Extracted** button, page/filename provenance badges, custom-attribute review/edit controls, and **Profile Readiness & Impact on Downstream Analysis** callout.

---

## 8. Verification Results

| Check | Command / Scope | Outcome | Details |
| :--- | :--- | :--- | :--- |
| **Backend Compilation & Env Integrity** | `compileall -q app tests`, `pip check`, `alembic heads`, `git diff --check` | **PASS** | All compiled cleanly; `No broken requirements found.`; `20261204_0008 (head)`; `git diff --check` exited `0` |
| **New Upgrade Test Suite** | `pytest -v tests/test_flexible_product_intelligence.py` | **PASS** | **7 passed** covering manual incomplete products, document-only multi-page PDF/XLSX extraction & isolation, combined precedence/conflicts/rejections/PATCH freshness, corrupt PDF & Copilot failed-vision honesty, all 10 agents + KB user isolation, Tavily query/classification/sanitization/cache/429 handling, and Playbook custom attributes + external citations |
| **Full Backend Regression Suite** | `pytest -q -ra --tb=short` (in `backend/`) | **PASS** | **307 passed, 0 failed** (run offline with LLM/web mocks in isolated SQLite test fixture) |
| **Frontend Test Suite** | `npm test -- --run` (in `frontend/`) | **PASS** | **13 test files, 133 tests passed** (includes new 3-mode intake, document-only submission, custom attributes, asset preview, and accept-all Vitest coverage) |
| **Frontend Lint & Build** | `npm run lint` & `npm run build` | **PASS** | `oxlint`: **0 errors** (29 pre-existing warnings); `vite build`: succeeded cleanly in 2.39s |
| **Live Browser E2E Verification** | Headless browser subagent (`http://localhost:5173`) | **PASS** | Verified `/signup`, `/products` 3-mode state retention + custom attribute persistence, live upload & LLM+heuristic extraction (`84%` confidence) of `aquasense_spec.txt` (`HydroGrid Systems`, `AquaSense Smart Water Meter`, `Battery Capacity`, `Ingress Protection`, `Warranty`, `Communications Protocol`), inline text preview (`HTTP 200`), `Accept All Extracted` + `Confirm Product Profile & Continue` (`HTTP 200`), `/expand` OpenStreetMap+Leaflet render (`8` tiles loaded), `/copilot` product context loading, and cleanup deletion (`HTTP 204`). **0 console errors, 0 HTTP 500s.** |
| **Live Tavily API Search (Live Quota/Key)** | Live external Tavily search in browser run | **NOT TESTED** | Verified thoroughly with mocked `TavilyClient` responses, classification, caching, and 429 error fallback; live third-party search results depend on configured `TAVILY_API_KEY` & `ENABLE_COPILOT_EXTERNAL_RESEARCH=1` in runtime `.env`. |
