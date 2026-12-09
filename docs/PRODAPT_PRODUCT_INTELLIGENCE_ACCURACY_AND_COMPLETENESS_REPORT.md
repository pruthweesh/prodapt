# PRODAPT — Complete Product Intelligence, Evidence Quality, and End-to-End Expansion Accuracy Report

**Document ID:** `PRODAPT-M-INTELLIGENCE-ACCURACY-2026`  
**Repository Root:** `C:\dev\prodapt`  
**Verification Date:** 2026-12-07  
**Status:** Implemented and Verified Across Automated Suites, Isolated Hengyuan E2E Pipelines, and Live Worldwide OSM Nominatim Checks

---

## 1. Executive Summary & Milestone Objective

This milestone upgraded **Prodapt** (an AI-powered product localization and international market expansion platform) so that product ingestion, multimodal understanding, external market research, Strategy A global market discovery, Strategy B mandatory destination evaluation, financial landed-cost realism, cross-agent conflict reconciliation, worldwide map geocoding, AI Copilot grounding, and Playbook/PDF exports operate cohesively on complete, provenance-tracked product evidence without mutating or fabricating unverified facts.

All work preserved the existing core platform architecture:
- **FastAPI** backend with **SQLAlchemy 2.x**, **Alembic**, **PostgreSQL/PostGIS** (with SQLite test isolation), **Redis/Celery**, and **LangGraph** multi-agent orchestration.
- **Exactly 10 business-analysis agents** plus the independent **AI Copilot**.
- **Local Vision AI** via Ollama (`qwen3-vl:2b`, `D:\OllamaModels`, `storage/vision_cache/`) preserving cached view analyses.
- **React 19 + Vite** frontend with **Leaflet / OpenStreetMap** mapping and client-side validation.

### Verified Verification Snapshot (After Final Code & Test Edits)

| Verification Layer | Command / Scope | Observed Result | Execution Nature |
|---|---|---|---|
| **Backend Automated Test Suite** | `pytest -q --show-capture=no` | **362 passed, 0 failed** (1327 deprecation/LangChain warnings, `53.97s`) | Unit + Integration + API TestClient (offline LLM stubbed) |
| **Phase 12 Milestone Acceptance Suite** | `pytest tests/test_milestone_product_intelligence_and_accuracy.py -v` | **4 passed, 0 failed** (`0.97s`) | Synthetic + Real `Hengyuan.docx` + SQLite + PDF + Cache |
| **Frontend Test Suite** | `npm test -- --run` (Vitest v5.1.2) | **17 test files passed (17), 147 tests passed (147)** (`11.49s`) | Unit + Component DOM + Global Map Marker Tests |
| **Frontend Lint & Build** | `npm run lint` & `npm run build` | **0 errors** (33 hook/effect warnings), **Vite build succeeded** (`1.36s`) | Static Analysis & Production Bundle |
| **Hengyuan E2E + 8-Country Verification** | Isolated `verify_hengyuan_e2e.py` (temp SQLite DB & temp storage) | **Strategy A + 8/8 Strategy B full 10-agent pipelines + 9 Playbooks & PDFs (`80,968`–`85,249` bytes)** completed | Real Hengyuan DOCX + Deterministic Agent Synthesis (Ollama daemon stopped, LLM/Tavily offline) |
| **Worldwide OSM Nominatim Lookup** | `search_locations(...)` across 8 cities/countries | **8/8 resolved** (`India` via catalog; 7 non-India markets via `catalog+nominatim` with ambiguity warning on `Sao Paulo, Brazil`) | **Live HTTP** to OpenStreetMap Nominatim + Catalog |

---

## 2. Preserved Architecture & Scope Boundaries

No existing subsystems were replaced or redesigned unnecessarily:
- **10 Domain Agents:** `product_profiler`, `location_recommender`, `geo_intelligence`, `cultural_analyst`, `success_analog_advisor`, `creative_modifier`, `visual_adaptation`, `compliance_validator`, `risk_simulator`, and `business_growth_optimizer`.
- **Independent Copilot:** `copilot_service.py` remains isolated with its own conversational endpoints, SSE streaming, KB retrieval, and pipeline/playbook context tools (`_tool_get_product_context`, `_tool_get_pipeline_context`, `_tool_get_playbook_context`).
- **Dual Knowledge Bases (KB-A & KB-B):** Retained with origin/market-aware tool scoping inside `build_agent_kb_tools` (`app/agents/base.py`) so hardcoded `"India"` assumptions no longer override non-Indian targets.
- **Playbooks & ReportLab PDF Export:** Preserved 16-section + executive-summary structure (`17` rendered sections including appendices/summary), extending Section 10 (`human_review`) and Section 16 / PDF source traceability tables (`URL`, `Published`, `Retrieved`, `Quality`).

---

## 3. Phase 2 — Complete Document Extraction & Provenance Manifests

Implemented in [text_extraction_service.py](file:///C:/dev/prodapt/backend/app/services/text_extraction_service.py) and [product_profile_service.py](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py):

1. **Standardized Provenance Manifest (`_PARSER_VERSION = "2.0.0"`):**
   - Built via `_build_manifest(...)` on `ExtractedDocument` (`normalized_text`, `extracted_text_hash`, `page_count`, `pages`, `metadata`).
   - Tracks `file_sha256`, `extracted_text_hash`, `parser_version`, `file_type`, `total_pages_or_sheets`, `processed_pages_or_sheets`, `empty_pages_or_sheets`, `failed_pages_or_sheets`, `extracted_text_sections`, `extracted_paragraph_count`, `extracted_table_count`, `extracted_cell_count`, `embedded_images`, `headers_footers_count`, `section_headings`, `charts_or_objects`, `slide_count`, `ocr_status`, `warnings`, `unsupported_content`, `has_unsupported_content`, `has_unreadable_sections`, and `processing_status` (`COMPLETE` / `PARTIAL` / `FAILED`).
2. **PDF & Scanned PDF Failures:**
   - `ExtractionError` and `ScannedPDFUnsupportedError` attach `self.manifest` so empty or scanned PDFs without an OCR engine explicitly record `total_pages_or_sheets` and `ocr_status` (`UNAVAILABLE_NO_OCR_ENGINE`) rather than silently dropping diagnostic state.
3. **Reading-Order DOCX Extraction (`_extract_docx`):**
   - Extracts headers and footers across section slots, body paragraphs and tables in true XML reading order, section headings, `<w:txbxContent>` textboxes, `word/footnotes.xml`, `word/endnotes.xml`, `word/comments.xml`, embedded `word/charts/*.xml` references, and embedded `word/media/*` metadata (flagging un-OCRed media explicitly in `unsupported_content`).
4. **Pure-Python OOXML Spreadsheets & Presentations (Zero Heavy External Binaries Required):**
   - `extract_xlsx_document(...)` parses `xl/workbook.xml` and `xl/_rels/workbook.xml.rels` in true workbook tab order, extracts cell coordinates (`A1`, `B2`), `<f>` formulas with cached values, `<mergeCell>` ranges, and `xl/charts/*` references without requiring `openpyxl`.
   - `extract_pptx_document(...)` extracts ordered slides (`ppt/slides/slide*.xml`), tables, speaker notes resolved via `ppt/slides/_rels/*.rels` -> `ppt/notesSlides/*.xml` (`[Speaker Note] ...`), charts, and media metadata without requiring `python-pptx`.
   - `extract_csv_document(...)`, `_extract_txt(...)`, `.md`, and `.json` follow compatible manifest structures.
5. **Real Hengyuan `.docx` Extraction Check:**
   - Verified on `37a0b94256da479782b1e80e5cc10980.docx` (`37,295` bytes): `processing_status = "COMPLETE"`, `parser_version = "2.0.0"`, `extracted_text_sections = 49`, `extracted_paragraph_count = 150`, `extracted_table_count = 30`, `extracted_cell_count = 813`, `headers_footers_count = 2`, `40` tracked section headings, and accurate preservation of `CNY 17,430` (manufacturing cost), `CNY 26,000` (wholesale), and `CNY 38,000` (retail).

---

## 4. Phase 3 — Image Intelligence Completeness, Duplicate Detection & Reconciliation

Implemented in [local_vision_service.py](file:///C:/dev/prodapt/backend/app/services/local_vision_service.py) and [product_profile_service.py](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py):

1. **Perceptual `dhash` & Cryptographic `sha256` Duplicate Tracking:**
   - `detect_and_crop_views(...)` computes `dhash` (64-bit difference hash via `_compute_dhash`) and `view_sha256` per cropped view panel across `1x1` and multi-grid contact sheets, detecting exact (`EXACT_SHA256`) and near-duplicate (`NEAR_DUPLICATE_DHASH`, Hamming distance `<= 4`) panels without miscounting repeated views as independent confirmation.
2. **PostgreSQL Enum Safety Fix:**
   - Corrected assignment from invalid `ExtractionStatus.PARTIAL` to valid `ExtractionStatus.EXTRACTED` (matching the database enum `PENDING`, `EXTRACTED`, `UNSUPPORTED_VISION`, `FAILED` in [product_asset.py](file:///C:/dev/prodapt/backend/app/models/product_asset.py)).
3. **A/B/C/D Boundary & Document Reconciliation (`_reconcile_document_and_image_intelligence`):**
   - Explicitly separates (A) visibly observed cues, (B) readable OCR label text, (C) model-inferred context, and (D) non-verifiable physical/commercial truths (quarry composition, weight kg, dimensions cm/mm, manufacturing costs, MOQs).
   - Flags `packaging_vs_visible_packaging` and `ocr_origin_vs_document_origin` discrepancies (`DISCREPANCY_REQUIRES_CLARIFICATION` / `DISCREPANCY_FOUND`) without silently overwriting document facts.
4. **Local Cache Inventory & Daemon State Honesty:**
   - Inspected `C:\dev\prodapt\backend\storage\vision_cache`: **21** cached view JSON files are intact on disk.
   - During the live verification run (`e2e_verification_results.json`), the local Ollama daemon (`http://127.0.0.1:11434`) was stopped (`"ollama_installed": true`, `"ollama_running": false`, `"ollama_binary_found": true`, `"selected_model": "qwen3-vl:2b"`), so image extraction failed closed cleanly without blocking or hanging the pipeline.

---

## 5. Phase 4 — Authoritative `unified_context`, 8-Label Provenance Taxonomy & Agent Grounding

Implemented across [product_context_service.py](file:///C:/dev/prodapt/backend/app/services/product_context_service.py), [product_profile_service.py](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py), [base.py](file:///C:/dev/prodapt/backend/app/agents/base.py), and [nodes.py](file:///C:/dev/prodapt/backend/app/orchestration/nodes.py):

- **Canonical 8-Value Provenance Taxonomy:** `AUTHORITATIVE_PROVENANCE_LABELS` and `FieldProvenance` both support `DOCUMENT_VERIFIED`, `IMAGE_OBSERVED`, `EXTERNALLY_VERIFIED`, `USER_PROVIDED`, `MODEL_INFERRED`, `ESTIMATED`, `UNKNOWN`, and `CONFLICTING`.
- **Non-Auto-Verification Fix:** Uploading a new `ProductAsset` to a product with `profile_status == "CONFIRMED"` no longer blindly marks newly extracted unapproved fields as `verified=True`. Extracted values remain in `unconfirmed_extracted_facts` until explicit user confirmation.
- **Asset-Signature Cache Busting (`profile_version`):** Includes asset count, IDs, SHA-256 prefixes, and extraction status (`asset_sig`), preventing stale snapshot reuse across asset edits.
- **Pipeline-Wide `ContextVar` Snapshot:** `nodes.py` binds `_ACTIVE_UNIFIED_CONTEXT` via `set_active_unified_context(...)` / `reset_active_unified_context(...)` and exposes it through `get_unified_product_context_for_agent(db, ...)` so all 10 agents share one consistent snapshot with explicit target `country`, currency, and KB scope.

---

## 6. Phase 5 — External Research Global Authority & Contradiction Detection

Implemented in [web_research.py](file:///C:/dev/prodapt/backend/app/tools/web_research.py):

- **Global Official Authority Recognition:** `assess_external_source_quality(...)` classifies international government/customs/regulatory hosts (such as `.go.jp`, `.go.id`, `.gov.au`, `.gov.br`, `.gov.za`) accurately under `OFFICIAL_GOVERNMENT` / `OFFICIAL_REGULATORY` and grants `HIGH` quality when dated and retrieved (`raw_content_retrieved=True`).
- **Undated Secondary Source Quality Cap:** Secondary commercial/industry `SEARCH_RESULT_ONLY` snippets lacking publication dates receive a score penalty and are capped at `LOW` (`UNKNOWN_DATE`) so undated blog posts never masquerade as `HIGH` evidence.
- **Multi-Currency & Tariff Dispersion Contradiction Detection:** `_detect_external_contradictions(...)` compares quoted currencies and tariff percentage spreads across retrieved sources and surfaces conflict warnings.
- **Concurrency & Rate-Limit Protection:** Semaphore gating, `429` cooldown tracking, and single transient retry safeguard Tavily calls under parallel agent execution.

---

## 7. Phases 6 & 7 — Strategy A Global Discovery & Strategy B Mandatory Portfolio

Implemented across [geography_service.py](file:///C:/dev/prodapt/backend/app/services/geography_service.py), [agent.py](file:///C:/dev/prodapt/backend/app/agents/location_recommender/agent.py), and [product_domain_service.py](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py):

- **Strategy A International Discovery + Coordinates + 7-Dimension Contract:**
  - `location_recommender` outputs `latitude` and `longitude` directly on `LocationRecommendationItem`, preserves the **7-dimension** `market_dimensions` contract (`market_demand`, `customer_suitability`, `competition`, `commercial_feasibility`, `logistics`, `regulatory_suitability`, `cultural_product_suitability` — folding local resources, craftsmanship, suppliers, and artisan ecosystem keywords into `commercial_feasibility`, `logistics`, and `cultural_product_suitability`), and records explicit `origin_country_handling` (excluding `China` for cross-border Hengyuan expansion while preserving domestic Indian state discovery when Indian regional preferred states are supplied without international flags).
- **Strategy B Worldwide Country Support (8+ Destinations):**
  - `geography_service.py` maps currencies (`COUNTRY_CURRENCY`), display languages (`resolve_display_language`), and country regulatory bodies (`get_country_regulatory_context`) across `India`, `Japan`, `France`, `Indonesia`, `United States`, `Brazil`, `South Africa`, and `Australia`.
- **Dynamic 4-Track Strategy B Portfolio (`build_strategy_b_opportunity_portfolio`):**
  - Generates domain-appropriate commercial tracks (`ORIGINAL_CONTINUATION`, `MODIFIED_ORIGINAL`, `LOCATION_INSPIRED_COLLECTION`, `COMPLEMENTARY_PRODUCTS`) without food-biased copy leaking into sculpture, industrial, or digital domains.

---

## 8. Phase 8 — Financial Realism, Unwrapping & Landed-Cost Transparency

Implemented across [business_growth_optimizer/schemas.py](file:///C:/dev/prodapt/backend/app/agents/business_growth_optimizer/schemas.py), [business_growth_optimizer/agent.py](file:///C:/dev/prodapt/backend/app/agents/business_growth_optimizer/agent.py), and [product_profile_service.py](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py):

- **Scalar & Structured Money Dict Extraction:** `commercial_financials` exposes both FX-annotated structured entries (`manufacturing_cost`, `wholesale_price`, `retail_price`, each marking `conversion_status = "UNAVAILABLE_NO_LIVE_FX"` when live FX is unavailable) and deterministic `*_amount` scalars (`17430.0`, `26000.0`, `38000.0`), alongside `price_differences_before_export_costs` noting explicitly that raw origin spread excludes freight, duties, insurance, and retail channel margins.
- **`gross_margin_verified` Honesty Flag:** When `current_selling_price=38000` and `manufacturing_cost=17430` are supplied *without* `packaging_cost` and `distribution_cost`, `ProfitabilityMetrics` reports `gross_margin_pct = 54.13`, `gross_margin_verified = False`, and explicit `missing_inputs`; once full unit COGS inputs are supplied, `gross_margin_verified = True`.
- **`LandedCostModel` Gap Accounting:** Tracks `source_currency`, `target_currency`, `verified_supplied_subtotal`, `unverified_cost_count`, `missing_cost_inputs`, and `fx_rate_source`/`fx_rate_date` transparently.

---

## 9. Phase 9 — Cross-Agent Conflict Reconciliation & Creative/Compliance Enforcement

Implemented in [product_domain_service.py](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py), [creative_modifier/agent.py](file:///C:/dev/prodapt/backend/app/agents/creative_modifier/agent.py), and [compliance_validator/agent.py](file:///C:/dev/prodapt/backend/app/agents/compliance_validator/agent.py):

- **`validate_and_synthesize_recommendations(...)`** reconciles upstream regulatory rules (e.g., ISPM-15 solid-wood crating), cultural framing constraints, risk blockers, and confirmed product materials into non-contradictory final actions.
- **Two-Stage Claim Safety Enforcement:** `CreativeModifier` screens generated marketing/packaging copy with `_detect_unsupported_claims(...)`, withholds unverified claim copy from clean localized output buckets while marking `item.human_review_needed = True`, and logs them into `unsupported_claims_detected`; `ComplianceValidator` inspects both clean creative buckets and `co.unsupported_claims_detected` so unverified claims (`Boosts immunity`, `Certified Organic`) reliably register as `NON_COMPLIANT`.

---

## 10. Phases 10 & 11 — Worldwide Geocoding, Map Markers, Copilot & Playbook/PDF Traceability

Implemented across [location_lookup_service.py](file:///C:/dev/prodapt/backend/app/services/location_lookup_service.py), [copilot_service.py](file:///C:/dev/prodapt/backend/app/services/copilot_service.py), [playbook_service.py](file:///C:/dev/prodapt/backend/app/services/playbook_service.py), [playbook_pdf_service.py](file:///C:/dev/prodapt/backend/app/services/playbook_pdf_service.py), and [LocationMap.test.jsx](file:///C:/dev/prodapt/frontend/src/test/LocationMap.test.jsx):

- **Worldwide Geocoding (`search_locations` & `_forward_via_nominatim`):** Combines curated `INDIA_STATE_CATALOG` and `INTERNATIONAL_LOCATION_CATALOG` entries with live cached OpenStreetMap Nominatim lookups (`_forward_nominatim_cache`, tuple key `(norm_q, limit)`), emitting administrative ambiguity warnings when multiple distinct regions match.
- **Copilot Portfolio Grounding Hardening:** `_tool_get_pipeline_context(...)` safely handles `strategy_b_opportunity_portfolio` whether serialized as `list` or `dict` and includes `landed_cost_model`, `synthesized_recommendations`, and `cross_agent_conflicts` in Copilot context summaries.
- **Playbook & PDF Citation Traceability:** `render_playbook_pdf_to_path(...)` renders a dedicated *"Verified Source Traceability Log (URLs & Dates)"* table in Section 16 containing `Key`, `Source Title`, `URL`, `Published`, `Retrieved`, and `Quality` (with full ASCII-safe ReportLab sanitization via `_sanitize_text_for_pdf`). Fixed the earlier `NameError` on `_str` inside `playbook_pdf_service.py` so every PDF export cleanup and formatting test passes.

---

## 11. Complete Testing & Verification Matrix

### 11.1 Backend Automated Suite (`362 passed, 0 failed`)
Command: `cd C:\dev\prodapt\backend ; .\.venv\Scripts\python.exe -m pytest -q --show-capture=no`
- Result: **`362 passed, 1327 warnings in 53.97s`**.
- Includes **`test_milestone_product_intelligence_and_accuracy.py`** (`4 passed in 0.97s`):
  1. `test_phase2_complete_document_extraction_and_manifests`: Synthetic DOCX (headers/footers/reading-order table/textbox/footnote/endnote/comment/chart/media flags), XLSX (tab order, formulas, merged cells, charts), PPTX (slides, tables, speaker notes via rels, charts, media), scanned blank PDF `ScannedPDFUnsupportedError.manifest` (`UNAVAILABLE_NO_OCR_ENGINE`), and real `Hengyuan` `.docx`.
  2. `test_phase3_4_image_dhash_provenance_non_autoverify_and_contextvar`: `detect_and_crop_views` `dhash`, 8 provenance labels, `_reconcile_document_and_image_intelligence` (packaging & OCR origin contradictions), non-auto-verification of new uploads on `CONFIRMED` products, and `_ACTIVE_UNIFIED_CONTEXT` propagation.
  3. `test_phase5_6_7_8_research_strategy_ab_financials_and_synthesis`: Global `.go.jp` `HIGH` rating, undated secondary `LOW` cap, multi-currency/`%` tariff conflict detection, 8-country geography helpers, Strategy A 7-dimension + lat/lon discovery excluding China, domain-neutral Strategy B portfolio, BGO `gross_margin_verified` (`False` when partial COGS, `True` when complete) + `LandedCostModel`, and 4-way synthesis reconciliation.
  4. `test_phase9_10_11_geocode_cache_playbook_pdf_and_copilot`: Cached worldwide forward geocoding, Strategy B Brazil Playbook + PDF rendering (`>1,500` bytes), and Copilot `_tool_get_pipeline_context` grounding.

### 11.2 Frontend Automated Suite, Lint & Production Build (`147 passed, 0 failed`)
Commands: `cd C:\dev\prodapt\frontend ; npm test -- --run` -> `npm run lint` -> `npm run build`
- **Vitest (`v5.1.2`):** **`Test Files 17 passed (17)`, `Tests 147 passed (147)` in `11.49s`**, including new worldwide Strategy A/B `extractVerifiedMapMarkers` + `<LocationMap />` marker rendering test across `Japan`, `Brazil`, and `Australia` in [LocationMap.test.jsx](file:///C:/dev/prodapt/frontend/src/test/LocationMap.test.jsx).
- **Oxlint (`npm run lint`):** **`0 errors`**, `33 warnings` across `64` files (`163ms`).
- **Vite Production Build (`npm run build`):** Succeeded in **`1.36s`** (`dist/index.html`, CSS `108.50 kB`, JS bundle `2,718.04 kB`).

### 11.3 Isolated E2E Hengyuan + 8-Country Strategy A/B + Live Nominatim Results
Executed against temporary file-backed SQLite DB (`LLM_PRIMARY=offline-test-provider`, `ENABLE_EXTERNAL_WEB_RESEARCH=0`, `ENABLE_NOMINATIM_REVERSE_GEOCODING=1`):

1. **Strategy A International Discovery (from `Fujian Province, China`):**
   - Executed `10/10` LangGraph agents cleanly.
   - `origin_country_handling`: `"Origin country 'China' was excluded from Strategy A international candidates to align with cross-border expansion from China."`
   - Ranked international candidates (all with `7` market dimensions and coordinates):
     - `Singapore` (`1.3521, 103.8198`)
     - `United Kingdom` (`51.5072, -0.1276`)
     - `United States` (`40.7128, -74.006`)
   - Playbook generated **`17` sections**, **`23` citations**, and rendered **`83,197`-byte** PDF.

2. **Strategy B Mandatory Destination + Portfolio + PDF Verification Across All 8 Required Countries:**

| Target Country | Agents Executed | Mandatory Location Returned | `mandatory_target_preserved` | Portfolio Tracks Ranked | Playbook Target | Rendered PDF Size (bytes) |
|---|---|---|---|---|---|---|
| **India** | 10/10 | `India` | `true` | `LOCATION_INSPIRED_COLLECTION`, `MODIFIED_ORIGINAL`, `COMPLEMENTARY_PRODUCTS`, `ORIGINAL_CONTINUATION` | `India` | `80,968` |
| **Japan** | 10/10 | `Japan` | `true` | All 4 tracks ranked | `Japan` | `83,212` |
| **France** | 10/10 | `France` | `true` | All 4 tracks ranked | `France` | `84,731` |
| **Indonesia** | 10/10 | `Indonesia` | `true` | All 4 tracks ranked | `Indonesia` | `85,249` |
| **United States** | 10/10 | `United States` | `true` | All 4 tracks ranked | `United States` | `83,383` |
| **Brazil** | 10/10 | `Brazil` | `true` | All 4 tracks ranked | `Brazil` | `81,117` |
| **South Africa** | 10/10 | `South Africa` | `true` | All 4 tracks ranked | `South Africa` | `83,356` |
| **Australia** | 10/10 | `Australia` | `true` | All 4 tracks ranked | `Australia` | `85,240` |

3. **Live OSM Nominatim + Catalog Global `search_locations` Results:**
   - `"India"` -> `Karnataka, India` (`catalog`, `3` matches)
   - `"Tokyo, Japan"` -> `Tokyo, Japan` (`catalog+nominatim`)
   - `"Paris, France"` -> `Paris, Ile-de-France, France` (`catalog+nominatim`)
   - `"Jakarta, Indonesia"` -> `Special Capital Region of Jakarta, ID-JK, Indonesia` (`catalog+nominatim`)
   - `"New York, United States"` -> `New York, New York, United States` (`catalog+nominatim`)
   - `"Sao Paulo, Brazil"` -> `São Paulo, São Paulo, Brazil` (`catalog+nominatim`, warning: `"Multiple distinct administrative regions matched 'Sao Paulo, Brazil'; confirm intended destination."`)
   - `"Johannesburg, South Africa"` -> `Johannesburg, Gauteng, South Africa` (`catalog+nominatim`)
   - `"Sydney, Australia"` -> `Sydney, New South Wales, Australia` (`catalog+nominatim`)

---

## 12. Honest Limitations & Operational Notes

- **Live External LLM & Tavily Execution Not Re-Run in This Verification Pass:** Automated tests and the 9-pipeline Hengyuan matrix intentionally ran with `LLM_PRIMARY=offline-test-provider` and `ENABLE_EXTERNAL_WEB_RESEARCH=0` to guarantee deterministic repeatability and avoid free-tier quota exhaustion. Deterministic fallbacks, provenance preservation, and citation schemas ran end-to-end cleanly; full natural-language richness still depends on live LLM provider quotas (`Gemini`/`Groq`) and `TAVILY_API_KEY` availability in deployment.
- **Local Vision Daemon State:** `C:\Users\PRUTHWEESH\AppData\Local\Programs\Ollama\ollama.EXE` is installed and `21` cached view payloads reside in `backend\storage\vision_cache`, but the background `ollama serve` daemon was offline (`ConnectError` on `127.0.0.1:11434`) during `verify_hengyuan_e2e.py`. Starting `ollama serve` is required before live local image inference on new uncached product images.
- **Scanned PDF OCR:** Tesseract OCR binary is not installed in the Windows environment; scanned/image-only PDFs fail explicitly with `ocr_status = "UNAVAILABLE_NO_OCR_ENGINE"` inside `ScannedPDFUnsupportedError.manifest` rather than returning silent empty extractions.

---

## 13. Key Modified & Added Milestone Files

- **Extraction, Vision, Context & Profile:** [text_extraction_service.py](file:///C:/dev/prodapt/backend/app/services/text_extraction_service.py), [local_vision_service.py](file:///C:/dev/prodapt/backend/app/services/local_vision_service.py), [product_profile_service.py](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py), [product_context_service.py](file:///C:/dev/prodapt/backend/app/services/product_context_service.py)
- **Research, Geography & Orchestration:** [web_research.py](file:///C:/dev/prodapt/backend/app/tools/web_research.py), [geography_service.py](file:///C:/dev/prodapt/backend/app/services/geography_service.py), [location_lookup_service.py](file:///C:/dev/prodapt/backend/app/services/location_lookup_service.py), [product_domain_service.py](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py), [nodes.py](file:///C:/dev/prodapt/backend/app/orchestration/nodes.py), [base.py](file:///C:/dev/prodapt/backend/app/agents/base.py)
- **Agents:** [location_recommender/agent.py](file:///C:/dev/prodapt/backend/app/agents/location_recommender/agent.py), [cultural_analyst/agent.py](file:///C:/dev/prodapt/backend/app/agents/cultural_analyst/agent.py), [creative_modifier/agent.py](file:///C:/dev/prodapt/backend/app/agents/creative_modifier/agent.py), [compliance_validator/agent.py](file:///C:/dev/prodapt/backend/app/agents/compliance_validator/agent.py), [business_growth_optimizer/agent.py](file:///C:/dev/prodapt/backend/app/agents/business_growth_optimizer/agent.py)
- **Playbook, PDF & Copilot:** [playbook.py](file:///C:/dev/prodapt/backend/app/schemas/playbook.py), [playbook_service.py](file:///C:/dev/prodapt/backend/app/services/playbook_service.py), [playbook_pdf_service.py](file:///C:/dev/prodapt/backend/app/services/playbook_pdf_service.py), [copilot_service.py](file:///C:/dev/prodapt/backend/app/services/copilot_service.py)
- **Tests & Frontend:** [test_milestone_product_intelligence_and_accuracy.py](file:///C:/dev/prodapt/backend/tests/test_milestone_product_intelligence_and_accuracy.py), [LocationMap.test.jsx](file:///C:/dev/prodapt/frontend/src/test/LocationMap.test.jsx), [formatters.js](file:///C:/dev/prodapt/frontend/src/utils/formatters.js)
