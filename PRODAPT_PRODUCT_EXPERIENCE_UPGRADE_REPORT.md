# PRODAPT — Major Product Experience Upgrade Report

**Date:** 2026-12-04  
**Project:** `C:\dev\prodapt`  
**Scope:** End-to-end upgrade implementing multimodal product profiling, interactive multi-location selection, dual market expansion strategies (`Discover Best Markets` vs. `Mandatory Target Location`), simplified business-oriented navigation, inline explanatory popovers, and full integration with the existing 10-agent LangGraph pipeline and PostgreSQL + PostGIS + Redis/Celery stack.

---

## 1. Executive Summary

Prodapt previously exposed technical workflow views (`Locations`, `Pipeline`, `Agents`) and treated product intake as a basic text form without first-class separation between *discovering the best expansion markets* and *adapting a product for an already-selected target market*.

This upgrade preserves the core **10-agent LangGraph architecture** and **separate AI Copilot**, while upgrading the full product workflow end-to-end across database schema, FastAPI APIs, document/vision extraction services, LangGraph orchestration, and React UI.

---

## 2. Old vs. New Workflow

| Area | Previous Experience | Upgraded Experience |
| :--- | :--- | :--- |
| **Product Intake (`/products`)** | Single manual text form (`name`, `category`, `description`, `price`, `ingredients`, `target_audience`) | Multimodal Product Profiler supporting adaptive manual fields (including `brand_name`), multi-image upload (`.png`, `.jpg`, `.jpeg`, `.webp`), and document upload (`.pdf`, `.docx`, `.txt`, `.csv`, `.xlsx`) with automated extraction, source provenance, contradiction alerts, precedence merging, and explicit profile confirmation |
| **Expansion Intent** | Combined single pipeline launch without explicit strategy framing | Two distinct first-class strategies: **Strategy A — Discover the Best Markets** (`DISCOVER_BEST_MARKETS`) and **Strategy B — Expand Into My Selected Location** (`MANDATORY_TARGET_LOCATION`) |
| **Location Selection** | Separate `/locations` page with single location entry | Unified **Interactive Location Picker** supporting forward catalog search, interactive clickable India map (Mapbox when token configured, clickable SVG coordinate/hotspot selector fallback), manual multi-field location entry, editable location cards, mandatory target locks, and optional AI discovery toggle |
| **Results & Explanations** | Agent-centric technical output | Strategy-specific executive layouts (`StrategyResultsView`): comparison matrix & ranked market cards for Strategy A; mandatory target lock banner, readiness metrics, and grouped modification recommendations for Strategy B; clickable `(i)` `InfoPopover` explanations for business metrics; collapsible technical breakdown |
| **Primary Navigation** | Exposed internal mechanics in main sidebar | Simplified 7-item business sidebar (`Dashboard`, `My Products`, `Market Expansion`, `Knowledge Base`, `Reports & Playbooks`, `AI Copilot`, `Account Settings`), keeping `/profile` and `/contact` in footer/user menu and preserving `/locations`, `/pipeline`, and `/agents` direct routes for backward compatibility |

---

## 3. Architecture & Feature Implementation

### 3.1 Additive Database Schema & Migration (`20261204_0008`)

- **Alembic Migration:** [`20261204_0008_product_assets_profile_and_strategy.py`](file:///c:/dev/prodapt/backend/alembic/versions/20261204_0008_product_assets_profile_and_strategy.py) (`20261203_0007 -> 20261204_0008`, verified additive `upgrade` and reversible `downgrade`).
- **Configuration (`PRODUCT_STORAGE_DIR`):** Added configurable upload directory (`default="storage/products"`) in [`config.py`](file:///c:/dev/prodapt/backend/app/config/config.py).
- **New Model — `ProductAsset`:** Added [`product_asset.py`](file:///c:/dev/prodapt/backend/app/models/product_asset.py) and exported `ProductAsset`, `AssetKind` (`IMAGE`, `DOCUMENT`), and `ExtractionStatus` (`PENDING`, `EXTRACTED`, `UNSUPPORTED_VISION`, `FAILED`) in [`models/__init__.py`](file:///c:/dev/prodapt/backend/app/models/__init__.py).
- **Extended `Product` Model:** Added `brand_name`, `profile_status` (`default="DRAFT"`), `confirmed_profile`, `profile_confirmed_at`, and cascading `assets` relationship in [`product.py`](file:///c:/dev/prodapt/backend/app/models/product.py).
- **Extended `PipelineJob` Model:** Added `expansion_strategy` and `selected_locations` in [`pipeline_job.py`](file:///c:/dev/prodapt/backend/app/models/pipeline_job.py).

### 3.2 Backend Multimodal Extraction, Vision & Location Services

- **Vision Support in [`llm.py`](file:///c:/dev/prodapt/backend/app/llm.py):** Added `_call_gemini_vision` (via `google.genai.types.Part.from_bytes`), `_call_groq_vision`, and `generate_structured_from_image()`. When no vision-capable provider or quota is available, it raises `LLMError` transparently rather than fabricating image contents.
- **Product Profile & Asset Service ([`product_profile_service.py`](file:///c:/dev/prodapt/backend/app/services/product_profile_service.py)):**
  - Validates and stores images (`.png`, `.jpg`, `.jpeg`, `.webp` verified via Pillow `verify()`, bounded by `MAX_UPLOAD_SIZE_BYTES`, stored with traversal-safe UUID filenames) and documents (`.pdf` via `pypdf`, `.docx` via `python-docx`, `.txt`/`.csv`, and `.xlsx` via Python stdlib `zipfile` + `xml.etree.ElementTree`).
  - Runs deterministic + LLM extraction over uploaded documents and images, detects cross-source contradictions, identifies missing adaptive fields, enforces strict resolution precedence (`Manual > Confirmed > Document/Image > AI-Inferred`), and persists `confirm_product_profile()`.
- **Location Lookup & Reverse Geocoding ([`location_lookup_service.py`](file:///c:/dev/prodapt/backend/app/services/location_lookup_service.py)):**
  - Provides forward catalog search across Indian states and cities (`INDIA_STATE_CATALOG`) and `reverse_geocode_coordinates()`, using Mapbox Geocoding API when configured or bounding-box nearest-state lookup without fabricating district/city names.

### 3.3 Backend API Endpoints

- **Products API ([`products.py`](file:///c:/dev/prodapt/backend/app/api/products.py) & [`schemas/product.py`](file:///c:/dev/prodapt/backend/app/schemas/product.py)):**
  - `GET /api/products/{id}/profile`
  - `POST /api/products/{id}/assets/images`
  - `POST /api/products/{id}/assets/documents`
  - `GET /api/products/{id}/assets/{aid}/content`
  - `DELETE /api/products/{id}/assets/{aid}`
  - `POST /api/products/{id}/extract`
  - `POST /api/products/{id}/confirm`
  - Strict tenant/owner authorization preserved (`404` for non-owners).
- **Locations API ([`locations.py`](file:///c:/dev/prodapt/backend/app/api/locations.py) & [`api/__init__.py`](file:///c:/dev/prodapt/backend/app/api/__init__.py)):**
  - `GET /api/locations/search`
  - `GET /api/locations/reverse`
- **Pipelines API ([`pipelines.py`](file:///c:/dev/prodapt/backend/app/api/pipelines.py)):**
  - Added `SelectedLocationInput`, `expansion_strategy` (`DISCOVER_BEST_MARKETS` | `MANDATORY_TARGET_LOCATION`), `selected_locations`, and `allow_ai_discovery`, returning HTTP `422` if `MANDATORY_TARGET_LOCATION` is invoked without a mandatory target location.

### 3.4 10-Agent & LangGraph Integration

The exact **10-agent LangGraph pipeline** (`orchestration/state.py`, `graph.py`, `nodes.py`, `workers/pipeline_tasks.py`) and separate AI Copilot remain intact:

- `_build_product_input` merges confirmed product profiles alongside image/document asset excerpts.
- `node_location_recommender` ([`location_recommender/schemas.py`](file:///c:/dev/prodapt/backend/app/agents/location_recommender/schemas.py), [`location_recommender/agent.py`](file:///c:/dev/prodapt/backend/app/agents/location_recommender/agent.py)):
  - **Strategy A (`DISCOVER_BEST_MARKETS`):** Evaluates user-preferred locations alongside AI-discovered candidates when enabled (`selection_type: PREFERRED | AI_DISCOVERED`).
  - **Strategy B (`MANDATORY_TARGET_LOCATION`):** Locks selected target location(s) (`selection_type: MANDATORY`, `is_mandatory: True`, `mandatory_target_preserved: True`).
- `node_geo_intelligence` receives verified `latitude` / `longitude` coordinates when supplied.
- `node_visual_adaptation` receives uploaded `ProductAsset` images and vision-extraction status context.

### 3.5 Frontend UI Consolidation & Experience Upgrade

- **Navigation & Routing ([`AppShell.jsx`](file:///c:/dev/prodapt/frontend/src/components/layout/AppShell.jsx), [`App.jsx`](file:///c:/dev/prodapt/frontend/src/App.jsx)):**
  - Consolidated main sidebar into 7 business-facing items (`Dashboard`, `My Products`, `Market Expansion`, `Knowledge Base`, `Reports & Playbooks`, `AI Copilot`, `Account Settings`), keeping `/profile` and `/contact` in footer/user menu and preserving `/expand`, `/locations`, `/pipeline`, and `/agents`.
- **Upgraded Pages & Components:**
  - [`ProductProfilerPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/ProductProfilerPage.jsx): Adaptive manual form + multi-image & document upload + extraction review + conflict resolution + confirmation workflow.
  - [`MarketExpansionPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/MarketExpansionPage.jsx): 5-step guided market expansion workflow.
  - [`InteractiveLocationPicker.jsx`](file:///c:/dev/prodapt/frontend/src/components/map/InteractiveLocationPicker.jsx): Search autocomplete, clickable interactive map / SVG India coordinate picker, manual location entry, editable/reorderable location cards.
  - [`StrategyResultsView.jsx`](file:///c:/dev/prodapt/frontend/src/components/expansion/StrategyResultsView.jsx): Dedicated views for Strategy A (comparison matrix & ranked markets) and Strategy B (mandatory target lock banner, readiness overview, grouped modifications, launch plan), plus collapsible technical details.
  - [`InfoPopover.jsx`](file:///c:/dev/prodapt/frontend/src/components/common/InfoPopover.jsx): Accessible circular `(i)` popovers (`METRIC_INFO_COPY`) explaining business metrics and terminology.
  - [`DashboardPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/DashboardPage.jsx), [`endpoints.js`](file:///c:/dev/prodapt/frontend/src/api/endpoints.js), [`validation.js`](file:///c:/dev/prodapt/frontend/src/utils/validation.js), [`README.md`](file:///c:/dev/prodapt/README.md).

---

## 4. Verification & Test Results

All verification commands were executed after source modifications were completed:

| Check | Command / Scope | Observed Result |
| :--- | :--- | :--- |
| **Backend Syntax** | `.\.venv\Scripts\python.exe -m compileall -q app` | Passed (exit `0`) |
| **Backend Dependencies** | `.\.venv\Scripts\pip.exe check` | `No broken requirements found.` (exit `0`) |
| **Alembic Migration Head** | `.\.venv\Scripts\alembic.exe heads` & live DB `alembic.exe current` | `20261204_0008 (head)` (live PostgreSQL upgraded via `alembic.exe upgrade head`) |
| **Backend Test Suite** | `.\.venv\Scripts\python.exe -m pytest -q -ra` | **`299 passed`**, `938 warnings` in `58.41s` (includes [`test_product_experience_upgrade.py`](file:///c:/dev/prodapt/backend/tests/test_product_experience_upgrade.py)) |
| **Frontend Test Suite** | `npm test -- --run` (Vitest) | **`12 test files, 127 tests passed`** in `7.89s` (includes [`ProductExperienceUpgrade.test.jsx`](file:///c:/dev/prodapt/frontend/src/test/ProductExperienceUpgrade.test.jsx)) |
| **Frontend Lint** | `npm run lint` (`oxlint`) | **`0 errors`**, `31` React Compiler warnings (`56 files`, `116ms`) |
| **Frontend Production Build** | `npm run build` (`vite build`) | **`2288 modules transformed`**, built in `1.46s` (exit `0`) |
| **Git Diff Hygiene** | `git diff --check` | Passed (exit `0`) |

---

## 5. Known Constraints & Environmental Notes

- **OCR / Spreadsheet Packages:** `pytesseract` and `openpyxl` are not installed in `backend/.venv`. `.xlsx` files are parsed cleanly using Python's built-in `zipfile` + `xml.etree.ElementTree` parser. Product image text/packaging extraction relies on multimodal vision LLMs (Gemini/Groq) via `generate_structured_from_image()` and explicitly surfaces `UNSUPPORTED_VISION` if no vision-capable model or API quota is available rather than fabricating data.
- **Mapbox Token Optionality:** When `VITE_MAPBOX_TOKEN` is unset, `InteractiveLocationPicker` and `location_lookup_service.py` operate using the interactive clickable India SVG hotspot/coordinate selector and Indian state bounding-box catalog.
- **Git Working Tree:** Per project constraints, no changes were staged or committed.
