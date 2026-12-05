# PRODAPT — Live Web Research & AI Accuracy Acceptance Test Report

**Date:** 2026-12-04  
**Workspace:** `C:\dev\prodapt`  
**Verification Scope:** Live Tavily Web Research Config & Execution, End-to-End Mixed Manual + PDF Product Experiment, Per-Agent Audit (10 Agents), Evidence Quality Assessment, Strategy A/B & Playbook Verification, Failure/Fallback Simulation, and Final Regression Verification  

---

## Executive Summary

| Verification Area | Status | Summary |
| :--- | :--- | :--- |
| **1. Live Tavily Web Search (`TAVILY_API_KEY`)** | **BLOCKED** | `ENABLE_COPILOT_EXTERNAL_RESEARCH=True` and `tavily` package is installed (`True`), but `TAVILY_API_KEY` is not configured (`present=False`, `length=0`). Actual live external Tavily queries could not run against the third-party API without inventing results. |
| **2. End-to-End Product Experiment (Manual + PDF + Custom Attr + Conflict)** | **PASS** | Live test product created via API (`HydroPulse Smart RO`), multi-page PDF extracted via live `llm_structured+heuristic` (`0.84` confidence), page-level provenance & conflict on `base_price` (`14999` manual vs `12499` PDF) preserved cleanly, custom attributes persisted across `POST /confirm` and `GET /profile`, temporary test data deleted (`204`). |
| **3. Individual 10-Agent Verification** | **PASS (with findings)** | All 10 agents completed via live local FastAPI/Celery (`Strategy B` & `Strategy A`), received unified context + custom attributes, and generated distinct role-scoped research queries in code. Live `creative_modifier` (Tamil output), `product_profiler`, and `location_recommender` used live Gemini/Groq; `product_profiler` persists `external_research_notes` metadata, while the 9 downstream agents pass web evidence via prompts/warnings without storing dedicated `external_research_notes` fields on their Pydantic outputs. |
| **4. Research & Evidence Quality** | **PASS (with limitations)** | Unconfirmed/missing facts stayed `UNKNOWN` / `INSUFFICIENT_EVIDENCE` (zero fabricated prices, competitors, or KB stats); official regulatory domains (`.gov.in`, `bis.gov.in`) ranked first (`OFFICIAL_REGULATORY`); KB staleness flagged old sources cleanly, while external `web_research.py` preserves `published_date` + `retrieved_at` without an explicit external staleness warning threshold. |
| **5. Strategy A & Strategy B + Playbooks** | **PASS** | Strategy B (`MANDATORY_TARGET_LOCATION`) preserved mandatory `Tamil Nadu` (`Chennai`); Strategy A (`DISCOVER_BEST_MARKETS`) preserved `PREFERRED` `Karnataka` and surfaced `AI_DISCOVERED` candidates (`Telangana`, `Tamil Nadu`, `Maharashtra`); Playbook returned `HTTP 201` (`COMPLETE`) with actual product attributes and honest `UNKNOWN` items. |
| **6. Failures & Fallbacks** | **PASS** | Verified missing key (`DISABLED`), simulated timeout (`UNAVAILABLE`), HTTP 429 rate-limit (`RATE_LIMITED`), empty results (`NO_RESULTS`), conflicting values (`CONFLICTING`), missing attributes, and failed extraction honesty without fabricated URLs. |
| **7. Final Regression Verification** | **PASS** | Backend: **307 passed, 0 failed** (`pytest -q -ra`), `compileall`, `pip check`, `alembic heads` (`20261204_0008`), `git diff --check` exit `0`. Frontend: **13 files, 133 passed** (`npm test -- --run`), `oxlint` **0 errors**, `vite build` exit `0`. |

---

## 1. Live Web Research Configuration & Credential Inspection

- **Configuration Read Directly from Runtime Environment (`backend/app/config/config.py`, `backend/app/tools/web_research.py`):**
  - `ENABLE_COPILOT_EXTERNAL_RESEARCH`: `True`
  - `LLM_PRIMARY`: `gemini`, `LLM_FALLBACK`: `groq`
  - `tavily` package available: `True` (`TavilyClient.search` signature verified)
  - `TAVILY_API_KEY` present: `False` (`length=0` — value not printed)
  - `is_external_research_configured()`: `False`
- **Actual Live Searches Status:** **BLOCKED** due to missing `TAVILY_API_KEY` in the runtime environment. Invoking `research_for_agent_role(...)` across all 10 agent roles immediately returned:
  - `status="DISABLED"`
  - `warnings=["External web research provider (Tavily) is disabled or unconfigured."]`
  - `results=[]`
- **Code Behavior Verified Separately (with controlled `TavilyClient` harness in offline script + pytest):**
  - **Cache Behavior:** Identical `(cleaned.lower(), max_results)` query cached for `_WEB_CACHE_TTL_SECONDS = 3600.0`; second call returned `cached=True` with `client_calls == 1`.
  - **Source Classification & URL Preservation:** `classify_external_source()` maps `.gov.in` / `bis.gov.in` -> `OFFICIAL_REGULATORY` (`VERIFIED_OFFICIAL_SOURCE`), `ibef.org` -> `INDUSTRY_RESEARCH` (`CREDIBLE_SECONDARY_SOURCE`), `livemint.com` -> `REPUTABLE_NEWS`, others -> `GENERAL` (`EXTERNAL_UNVERIFIED_SNIPPET`), sorting official sources first while preserving `url`, `publisher`, `published_date`, and `retrieved_at`.
  - **Note on Timeout Configuration:** `TavilyClient.search` defaults to `timeout=60` upstream; `web_research.py` relies on that default timeout and handles `TimeoutError` safely inside its `except Exception` fallback handler (`status="UNAVAILABLE"`).

---

## 2. End-to-End Product Experiment (Live API: `http://127.0.0.1:8000`)

Executed against the live PostgreSQL, Redis, Celery worker, and FastAPI backend using a temporary QA user account (`qa_live_*@example.com`, later cleaned up along with all temporary records; existing user products untouched):

- **Manual Input + Custom Attributes:**
  - Product: `HydroPulse Smart RO` (`product_type="HARD"`, `category="Home Appliances & Water Filtration"`, `base_price=14999`, `currency="INR"`, `description="Smart 7-stage countertop UV+RO water purifier with TDS display for urban apartments."`)
  - Custom attributes: `membrane_capacity="1500 L/year"`, `power_wattage="45 W"`
- **Uploaded Multi-Page PDF (`hydropulse_spec.pdf`):**
  - Page 1 contained `Product Name: HydroPulse Smart RO`, `Brand Name: ClearFlow Appliances`, and a **deliberate price conflict** (`Selling Price: INR 12499`).
  - Page 2 contained `Package Size: 420 x 280 x 480 mm`, `Certifications: BIS IS 16240, RoHS`, `Warranty: 24 months onsite`, `Target Customers: Urban families and apartment households`.
- **Observed Extraction & Provenance Results (`POST /api/products/{id}/extract`):**
  - **Method & Confidence:** `extraction_method="llm_structured+heuristic"`, `confidence=0.84`, `extracted_at="2026-12-04T14:12:29.387298+00:00"` (live LLM extractor active).
  - **Page Attribution:** `brand_name` (`ClearFlow Appliances`) and `base_price` (`12499.0`) mapped to `page_number=1`; `package_size`, `certifications`, `target_customers`, and custom attribute `warranty` (`24 months onsite`) mapped to `page_number=2`.
  - **Conflict Preservation:** `contradictions` flagged both `name` and `base_price`. Manual `base_price=14999.0` remained primary (`source="CONFLICTING"`, `provenance_tier="CONFLICTING"`) alongside both candidates (`14999.0` manual vs `12499.0` PDF) rather than overwriting manual data.
  - **Missing Info & Impacted Analyses:** Reported missing `Packaging Materials` and `Profile Consistency (2 conflicting field(s) need user choice)`.
- **Confirmation & Reload Persistence (`POST /confirm` -> `GET /profile`):**
  - Preserved `base_price=14999.0` (`provenance_tier="USER_CONFIRMED"`, `resolved_conflict=True`), persisted extracted `certifications` (`["BIS IS 16240", "RoHS"]`, `provenance_tier="USER_APPROVED_EXTRACTED"`), extracted custom attribute `warranty` (`USER_APPROVED_EXTRACTED`), manual custom attribute `membrane_capacity` (`USER_CONFIRMED`), and `revision_history_count=1`.

---

## 3. All 10 Agents Individually — Live Pipeline & Query Verification

**Important Honesty Statement:** Actual live external web searches did **NOT** occur in any of the 10 agents (`status="DISABLED"`, missing `TAVILY_API_KEY`). Offline unit verification ([test_flexible_product_intelligence.py](file:///C:/dev/prodapt/backend/tests/test_flexible_product_intelligence.py)) verified unified context & custom-attribute receipt across all 10 agent LLM prompts (`len(captured_prompts) >= 10`), while the table below records what occurred during the live **Strategy B** (`job_id=e384a4d4-a809-4f11-b493-fd3d40d39fc9`) and **Strategy A** (`job_id=94843150-4804-49a8-a483-2d39e58ff339`) executions against live local services:

| # | Agent | Received Unified Context | Generated Role Query (verified format) | Live External Search Occurred? | Live Strategy B Mode / LLM Used | Product-Connected & Uncertainty Behavior |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `product_profiler` | Yes | `Home Appliances & Water Filtration market standards certifications attributes India ...` | **No (BLOCKED — DISABLED)** | `AI_GROUNDED` (`llm_used=true`, 4846ms) | Referenced custom attributes (`1500 L/year`, `45 W`); flagged `ingredients_or_materials`, `existing_market` missing; confidence `INSUFFICIENT`; persisted `external_research_notes` (`status="DISABLED"`). |
| **2** | `location_recommender` | Yes | `Home Appliances & Water Filtration market demand competition retail trends Maharashtra India ...` | **No (BLOCKED — DISABLED)** | `AI_GROUNDED` (`llm_used=true`, 1205ms) | Referenced `HydroPulse Smart RO` + `Tamil Nadu`; assigned `overall_suitability_score=null` and `confidence="INSUFFICIENT"` with 6 explicit `missing_evidence` items rather than fabricating scores. |
| **3** | `cultural_analyst` | Yes | `Home Appliances & Water Filtration consumer preferences culture language ...` | **No (BLOCKED — DISABLED)** | `INSUFFICIENT_EVIDENCE` (`llm_used=false`, 55ms) | Refused to fabricate Tamil Nadu cultural claims without KB-A/KB-B or web sources (`Insufficient cultural evidence; no cultural claims fabricated.`). Skipped LLM external research call when insufficient local evidence triggered early guard. |
| **4** | `geo_intelligence` | Yes | `Tamil Nadu India retail trade demographics distribution hubs ...` | **No (BLOCKED — DISABLED)** | `INSUFFICIENT_EVIDENCE` (`llm_used=false`, 58ms) | Reported `suitability_status="INSUFFICIENT_EVIDENCE"`; refused to invent regional trade stats when neither KB nor web evidence existed. |
| **5** | `success_analog_advisor` | Yes | `Home Appliances & Water Filtration brand expansion case study launch ...` | **No (BLOCKED — DISABLED)** | `INSUFFICIENT_EVIDENCE` (`llm_used=false`, 50ms) | Reported `No documented KB-B analogs found; no hypothetical analogs fabricated.` Early exit guarded against hallucinating brand case studies. |
| **6** | `creative_modifier` | Yes | `Home Appliances & Water Filtration packaging messaging localization trends ...` | **No (BLOCKED — DISABLED)** | `AI_GROUNDED` (`llm_used=true`, 7637ms) | Generated Tamil-language packaging changes specifically mentioning `HydroPulse`, `ClearFlow`, `TDS display`, and `UV`; explicitly warned output is ungrounded requiring review (`confidence="INSUFFICIENT"`). |
| **7** | `visual_adaptation` | Yes | `Home Appliances & Water Filtration packaging label requirements design norms ...` | **No (BLOCKED — DISABLED)** | `DETERMINISTIC_FALLBACK` (`llm_used=false`, 256ms) | Triggered deterministic fallback after upstream LLM quota/schema unavailability; warned `image_generated=False` and `design suggestions require local review`. |
| **8** | `compliance_validator` | Yes | `Home Appliances & Water Filtration official regulations labeling licensing compliance ...` | **No (BLOCKED — DISABLED)** | `INSUFFICIENT_EVIDENCE` (`llm_used=false`, 48ms) | Returned `overall_compliance_status="INSUFFICIENT_EVIDENCE"` and explicit legal review warning; did not invent regulatory statutes. |
| **9** | `risk_simulator` | Yes | `Home Appliances & Water Filtration supply chain compliance market risks ...` | **No (BLOCKED — DISABLED)** | `DETERMINISTIC_FALLBACK` (`llm_used=false`, 74ms) | Marked risk levels as ordinal assessments (not calibrated forecasts), confidence `INSUFFICIENT`. |
| **10** | `business_growth_optimizer` | Yes | `Home Appliances & Water Filtration pricing channels distribution retail margins ...` | **No (BLOCKED — DISABLED)** | `INSUFFICIENT_EVIDENCE` (`llm_used=false`, 64ms) | Reported `launch_readiness="NEEDS_FINANCIAL_OR_EVIDENCE_DATA"`, `profitability_available=False`, `manufacturing_cost` missing, and `recommended_price=null` (`No cited comparable prices were available`). |

### Why Some Agents Skipped External LLM/Search Calls in Live Insufficient-Evidence Cases
- `cultural_analyst`, `geo_intelligence`, and `success_analog_advisor` short-circuit cleanly into `INSUFFICIENT_EVIDENCE` before `build_enriched_agent_prompt` / `invoke_agent_llm` when local KB-A/KB-B retrieval yields zero evidence. This prevents hallucinating regional statistics or historical case studies when KB coverage is empty, though it also means if KB is completely empty those 3 agents currently do not trigger external Tavily fallback on their own.

---

## 4. Research & Evidence Quality Assessment

- **Product & Market Relevance:** Role-specific templates in `build_agent_research_query()` include category, product name, custom attribute keys, and target market (`Tamil Nadu India` / `Maharashtra India`).
- **Official Source Preference:** Controlled test confirmed `https://www.bis.gov.in/old-notice` (`OFFICIAL_REGULATORY`, `VERIFIED_OFFICIAL_SOURCE`) ranked above higher-scored `livemint.com` (`REPUTABLE_NEWS`) and blog URLs (`EXTERNAL_UNVERIFIED_SNIPPET`).
- **Timestamp & URL Traceability (Mocked/Controlled Harness):**
  - Example retrieved item timestamp: `2026-12-04T14:11:13.385722+00:00`, `url="https://www.bis.gov.in/old-notice"`, `published_date="2018-04-01"`.
  - **Limitation Observed:** `product_profiler` persists `external_research_notes` (`query`, `retrieved_at`, `sources` URLs) onto its JSON output for `playbook_service._collect_citations()`, whereas downstream agents (`location_recommender`..`business_growth_optimizer`) currently pass `[EXT-*]` URLs into LLM prompts without persisting a separate `external_research_notes` array on their output schemas.
- **No Fabricated Competitor Prices / Stats:** Verified `business_growth_optimizer` left `recommended_price=null` (`No cited comparable prices were available`) and `location_recommender` left `overall_suitability_score=null` (`evidence_coverage=0.0`).
- **Staleness Handling:** Verified `assess_evidence()` flagged a `2015-01-10` KB chunk (`stale_source_count=1`, confidence downgraded to `LOW`, `"1 source(s) appear outdated or past their effective date."`). External `web_research.py` preserves `published_date` + `retrieved_at` faithfully, but does not yet emit an automated age warning when `published_date` is several years old.

---

## 5. Strategy A, Strategy B & Playbook Verification

- **Strategy B (`MANDATORY_TARGET_LOCATION`):**
  - Input: `Tamil Nadu / Chennai` (`latitude=13.0827, longitude=80.2707, is_mandatory=True, selection_source="MAP"`).
  - Observed: Completed all 10 agents; `location_recommender` output evaluated `Tamil Nadu` cleanly (`selection_type="MANDATORY"`, `is_mandatory=True`), without replacing it with another state.
- **Strategy A (`DISCOVER_BEST_MARKETS`):**
  - Input: Preferred `Karnataka / Bengaluru` (`allow_ai_discovery=True, selection_source="PREFERRED"`).
  - Observed: Preserved `Karnataka` (`selection_type="PREFERRED"`, rank 4) and surfaced additional `AI_DISCOVERED` candidate states (`Telangana`, `Tamil Nadu`, `Maharashtra`) while labeling `insufficient_evidence=True` and keeping numeric `overall_suitability_score=null` instead of fabricating scores.
- **Expansion Playbook (`POST /api/playbooks/pipelines/{job_id}/generate`):**
  - Live execution (`HydroPulse PB2 38e85`, `COMPLETE`, `HTTP 201`) populated Section 2 (`Product Overview`) with actual `Product Name`, `Category`, `Description`, `Base Selling Price` (`INR 14999.00`), `Membrane Capacity: 1500 L/year`, and marked `ingredients_or_materials` as `unknown` (`UNKNOWN`).
  - **Minor Defect Noted:** Section 2 listed `Membrane Capacity` both as a `user_attribute` and under merged `custom_attributes` (`USER_SUPPLIED` + duplicate `DOCUMENT_EXTRACTED` label from `pp_profile.custom_attributes`).

---

## 6. Failures & Fallback Behavior

| Scenario | Verified Status / Response | Behavior Observed |
| :--- | :--- | :--- |
| **Missing `TAVILY_API_KEY`** | **PASS** (`status="DISABLED"`) | Returned empty `results`, honest warning `"External web research provider (Tavily) is disabled or unconfigured."` |
| **External API Timeout (`TimeoutError`)** | **PASS** (`status="UNAVAILABLE"`) | Returned empty `results`, honest warning `"External web research unavailable (TimeoutError); proceeding without invented external facts."` |
| **Rate Limit / Quota (`HTTP 429`)** | **PASS** (`status="RATE_LIMITED"`) | Returned empty `results`, honest warning `"External web research rate-limited or quota exhausted."` |
| **No Relevant Search Results (`[]`)** | **PASS** (`status="NO_RESULTS"`) | Returned empty `results`, honest warning `"External search returned no verifiable web results for this query."` |
| **Conflicting Sources (Manual vs PDF)** | **PASS** (`CONFLICTING`) | Flagged both candidates (`14999.0` vs `12499.0`) without overwriting manual input. |
| **Missing Product Attributes** | **PASS** | Unsupplied attributes remained `None`/`unknown` and surfaced in `missing_information`, `impacted_analyses`, and `limitations`. |
| **Failed Document / Image Extraction** | **PASS** | Corrupt PDFs rejected `400`; offline vision marked `UNSUPPORTED_VISION`; Copilot context preserved failed asset errors instead of guessing contents. |

---

## 7. Final Regression Verification Results

Ran after cleanup of all temporary QA DB records (`qa_live_*`, `qa_pb_*`, `qa_pb2_*`, `qa_flex_*`):

- **Backend Python Checks (`C:\dev\prodapt\backend`):**
  - `python -m compileall -q app tests`: **exit 0**
  - `python -m pip check`: **exit 0** (`No broken requirements found.`)
  - `alembic heads`: **exit 0** (`20261204_0008 (head)`)
  - `git diff --check`: **exit 0**
  - `pytest -q -ra --tb=short`: **307 passed, 0 failed, 0 skipped** (offline SQLite test fixture; `conftest.py` keeps live LLM and live Tavily isolated cleanly).
- **Frontend Checks (`C:\dev\prodapt\frontend`):**
  - `npm test -- --run`: **13 test files passed, 133 tests passed, 0 failed** (fixed a sticky-mock test leak in `ProductExperienceUpgrade.test.jsx` `beforeEach` and eliminated redundant `GET /profile` fetch after `POST /from-documents` via `skipProfileFetchIdRef` in `ProductProfilerPage.jsx`).
  - `npm run lint` (`oxlint`): **0 errors** (29 pre-existing hook/component warnings).
  - `npm run build` (`vite build`): **succeeded in 1.82s** (`exit 0`).

---

## 8. Remaining Limitations

1. **Live External Web Research Requires `TAVILY_API_KEY`:** Live internet search via Tavily could not run in this environment because `TAVILY_API_KEY` is unconfigured (`BLOCKED`). Adding a valid key to `backend/.env` enables live Tavily retrieval immediately without code changes.
2. **Downstream Agent `external_research_notes` Persistence:** While all 10 agents integrate `build_enriched_agent_prompt()` -> `research_for_agent_role()` when `TAVILY_API_KEY` is active, only `product_profiler` persists `external_research_notes` metadata directly onto its output schema; the 9 downstream agents pass retrieved `[EXT-*]` URLs into LLM prompts rather than storing a dedicated `external_research_notes` field in `AgentOutput.output_data`.
3. **KB-Empty Short-Circuit in 3 Upstream Agents:** `cultural_analyst`, `geo_intelligence`, and `success_analog_advisor` exit cleanly into `INSUFFICIENT_EVIDENCE` when KB-A/KB-B returns zero chunks before calling external web research.
4. **External Result Age Flagging:** `web_research.py` preserves `published_date` and `retrieved_at` metadata cleanly, but unlike `assess_evidence()` on KB chunks, does not automatically append a staleness warning tag on multi-year-old external snippets.
5. **Playbook Section 2 Duplicate Custom Attribute Entry:** When user-supplied custom attributes pass through `product_profiler`, Section 2 can render both the `user_attribute` entry and the normalized `custom_attributes` entry for the same attribute key.
