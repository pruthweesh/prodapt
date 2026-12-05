# PRODAPT — External Research Architecture Correction Report

**Date:** 2026-12-04  
**Scope:** Independent KB/External Research Execution, Standardized `external_research_notes` Across All 10 Agents, Source Freshness & Contradiction Tracking, Playbook Consolidation, and Regression Verification  

---

## 1. Executive Summary

All architectural limitations identified in the prior acceptance audit have been resolved without redesigning the existing Product Profiler or rewriting the 10-agent LangGraph pipeline:

1. **KB-Independent External Web Research:** `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, and `compliance_validator` no longer short-circuit to `INSUFFICIENT_EVIDENCE` when KB-A or KB-B returns zero chunks. Each agent executes external research independently, combines internal and external sources when both exist, continues analysis with appropriate low-confidence / human-review caveating when only external research returns results, and returns `INSUFFICIENT_EVIDENCE` honestly only when both KB and external research yield no verifiable evidence.
2. **Standardized `external_research_notes` Across All 10 Agents:** Added shared Pydantic schemas (`ExternalResearchEvidence`, `ExternalResearchSourceRecord`) and multi-location merge helper (`merge_external_research_notes`) in `backend/app/agents/base.py`, and attached `external_research_notes: Optional[Dict[str, Any]] = None` across all 10 agent output schemas and runners.
3. **Freshness, Contradiction & Quality Controls (`web_research.py`):** Implemented explicit configuration status (`DISABLED`, `API_KEY_MISSING`, `ENABLED`), runtime error status differentiation (`OK`, `NO_RESULTS`, `RATE_LIMITED`, `TIMEOUT`, `PROVIDER_UNAVAILABLE`), publication date parsing, category-aware freshness classification (`CURRENT`, `OLD_AUTHORITATIVE`, `POTENTIALLY_OUTDATED`, `UNKNOWN_DATE`), opposing-claim / >=2x price-dispersion contradiction detection, missing-URL exclusion counting, and normalized URL deduplication.
4. **Playbook Consolidation (`playbook_service.py`):** Consolidated `EXT-*` citations across all 10 agents by normalized URL while accumulating `agent_sources`, and deduplicated normalized custom attributes across Product metadata and Product Profiler outputs in Section 2 while preserving `USER_SUPPLIED` provenance.
5. **Live Tavily Verification:** Confirmed `ENABLE_COPILOT_EXTERNAL_RESEARCH=True` and `TAVILY_API_KEY` configured (`config_status=(True, 'ENABLED')` without logging secret values). Executed live Tavily searches cleanly across all 10 agent roles in an isolated in-memory 10-agent LangGraph run (`10` completed, `0` failed, every agent returned live external results with `status="OK"`).

---

## 2. Architecture & Code Changes

### 2.1 Configuration & Environment Documentation
- **`backend/app/config/config.py`**: Added `EXTERNAL_RESEARCH_TIMEOUT_SECONDS = 12.0`, `EXTERNAL_FRESHNESS_MAX_AGE_DAYS = 730`, and `EXTERNAL_REGULATORY_MAX_AGE_DAYS = 1825`.
- **`backend/.env.example`**: Documented `ENABLE_COPILOT_EXTERNAL_RESEARCH`, `TAVILY_API_KEY`, `EXTERNAL_RESEARCH_TIMEOUT_SECONDS`, `EXTERNAL_FRESHNESS_MAX_AGE_DAYS`, and `EXTERNAL_REGULATORY_MAX_AGE_DAYS`.

### 2.2 Centralized Web Research Tool (`backend/app/tools/web_research.py`)
- **`get_external_research_config_status()` & `is_external_research_enabled()`**: Explicitly separates feature toggle disabled (`DISABLED`) from unconfigured or placeholder credentials (`API_KEY_MISSING`). Note: runtime env overrides such as pytest's `ENABLE_COPILOT_EXTERNAL_RESEARCH="0"` are honored deterministically.
- **`ExternalResearchResult` & `ExternalResearchBundle`**: Preserves `title`, `url`, `snippet`, `publisher`, `published_date`, `retrieved_at`, `source_type` (`OFFICIAL_REGULATORY`, `INDUSTRY_RESEARCH`, `REPUTABLE_NEWS`, `GENERAL`), `verification_status`, `relevance_note`, `freshness_status`, `freshness_note`, `retrieval_age_days`, plus `stale_source_count`, `unknown_date_count`, `missing_url_count`, `contradiction_detected`, `warnings`, and `evidence_limitations`.
- **Freshness Classification (`classify_external_freshness`)**:
  - Parses ISO dates, `YYYY-MM`, and year-only strings cleanly (`parse_publication_date`).
  - Missing dates are tagged `UNKNOWN_DATE` with explicit limitation warnings.
  - Official regulatory sources (`OFFICIAL_REGULATORY` such as `.gov.in`, `bis.gov.in`, `fssai.gov.in`) older than `EXTERNAL_REGULATORY_MAX_AGE_DAYS` are classified as `OLD_AUTHORITATIVE` rather than dismissed as `POTENTIALLY_OUTDATED`, noting statutes may remain active pending amendment checks.
  - Non-regulatory sources older than `EXTERNAL_FRESHNESS_MAX_AGE_DAYS` are marked `POTENTIALLY_OUTDATED` and increment `stale_source_count`.
- **Contradiction & URL Hygiene**:
  - Excludes entries lacking a source URL while incrementing `missing_url_count` and appending an explicit limitation note.
  - Deduplicates results within a query via `_normalize_url()`.
  - Flags opposing textual claims (e.g., `mandatory` vs `exempt`, `required` vs `not required`) and wide numeric INR price divergence (`>= 2.0x`) via `_detect_external_contradictions()`.

### 2.3 Standardized Agent Contract (`backend/app/agents/base.py` & All 10 Agents)
- Added `ExternalResearchSourceRecord`, `ExternalResearchEvidence`, `collect_external_web_evidence()`, and `merge_external_research_notes()` in `backend/app/agents/base.py`.
- Updated `build_enriched_agent_prompt(..., precollected_external=None)` to avoid duplicate provider queries when agents pre-collect external evidence before deterministic evaluation.
- Added `external_research_notes: Optional[Dict[str, Any]] = None` across all remaining 9 agent output schemas (`location_recommender`, `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `creative_modifier`, `visual_adaptation`, `compliance_validator`, `risk_simulator`, `business_growth_optimizer`), complementing `product_profiler`.
- **KB-Empty Execution Paths Fixed:**
  - **`cultural_analyst`**: Executes external research regardless of empty KB-A/KB-B; incorporates external sources into findings when KB chunks are absent and returns `INSUFFICIENT_EVIDENCE` only when both KB and external research yield nothing.
  - **`geo_intelligence`**: Added `GeoDataOrigin.EXTERNAL_WEB_EVIDENCE`; attaches external web indicators with URL/publication metadata and continues analysis with `suitability_status="LIMITED"` when KB-A is empty but external sources exist.
  - **`success_analog_advisor`**: Executes external benchmark search independently of KB-B; maps external case-study findings into `transferable_strategies` / `localization_lessons` without fabricating KB-B similarity scores.
  - **`compliance_validator`**: Surfaces external regulatory references directly as `ComplianceRequirementItem` entries (`domain="external_regulatory"`, `REQUIRES_HUMAN_REVIEW`) with clickable `source_document` URLs when KB-A is empty and sets `overall_compliance_status=REQUIRES_HUMAN_REVIEW` instead of `INSUFFICIENT_EVIDENCE`.

### 2.4 Playbook Evidence & Custom Attribute Consolidation (`backend/app/services/playbook_service.py`)
- **`_collect_citations()`**: Consolidates external sources from `external_research_notes["sources"]` across all 10 agents into unique `EXT-*` citation entries keyed by normalized URL while merging `agent_sources`.
- **Section 2 (`Product Overview`)**: Normalizes custom attribute keys across `Product.product_metadata["custom_attributes"]`, profiler `custom_attributes`, and `product_attributes` entries so duplicate `user_attribute` items (e.g., `Membrane Capacity: 500 LPH`) render once with `USER_SUPPLIED` provenance while retaining distinct attributes.

---

## 3. Automated Regression & Static Verification

All checks ran cleanly after the final code edit:

| Check | Command | Result |
| --- | --- | --- |
| New architecture tests | `pytest tests/test_external_research_architecture.py -v --tb=short` | **13 passed** |
| Full backend suite | `pytest -q -ra --tb=short` | **320 passed**, 0 failed |
| Python bytecode check | `python -m compileall -q app tests` | **Passed** (exit 0) |
| Dependency integrity | `python -m pip check` | **Passed** (`No broken requirements found.`) |
| Alembic head check | `alembic heads` | **`20261204_0008 (head)`** |
| Git whitespace check | `git diff --check` | **Passed** (exit 0) |
| Frontend test suite | `npm test -- --run` | **13 files / 133 tests passed** |
| Frontend linter | `npm run lint` (`oxlint`) | **0 errors** (29 warnings) |
| Frontend production build | `npm run build` (`vite build`) | **Built in 2.55s** |

### Covered Regression Scenarios (`backend/tests/test_external_research_architecture.py`)
1. Empty KB-A + successful external research (`cultural_analyst`, `geo_intelligence`, `compliance_validator` continue analysis).
2. Empty KB-B + successful external research (`success_analog_advisor` surfaces external benchmark takeaways).
3. Both KB and external research active (combined citations and `external_research_notes`).
4. Both KB and external research unavailable (`INSUFFICIENT_EVIDENCE` / omitted scores without fabrication).
5. Full 10-agent LangGraph pipeline preserving standardized `external_research_notes` across all 10 outputs.
6. Missing source URL exclusion and `missing_url_count` accounting.
7. Unknown publication date tagging (`UNKNOWN_DATE`) with explicit currency limitation.
8. Stale non-regulatory market source flagging (`POTENTIALLY_OUTDATED`).
9. Old authoritative regulatory source preservation (`OLD_AUTHORITATIVE`, not falsely rejected).
10. External source contradiction flagging (`contradiction_detected=True` and warning).
11. Normalized URL deduplication within single queries and across agents (`EXT-*` citation merging).
12. Playbook Section 2 custom attribute deduplication preserving `USER_SUPPLIED` provenance.
13. Status differentiation (`DISABLED`, `API_KEY_MISSING`, `TIMEOUT`, `RATE_LIMITED`, `PROVIDER_UNAVAILABLE`, `NO_RESULTS`).

---

## 4. Live External Web Research Verification

- **Configuration Verified Safely:** `ENABLE_COPILOT_EXTERNAL_RESEARCH=True`, `TAVILY_API_KEY_CONFIGURED=True`, `config_status=(True, 'ENABLED')` (credential value never printed or persisted).
- **Direct Single-Role Live Searches:**
  - `cultural_analyst` (`Home Appliances consumer preferences culture language Kerala India`): `status="OK"`, 2 live sources (`mordorintelligence.com`, `katha-ads.com`), `unknown_date_count=2`.
  - `compliance_validator` (`Home Appliances official regulations labeling licensing compliance Kerala India`): `status="OK"`, 3 live sources (`linkedin.com`, `advocategandhi.com`, `bizprocompliance.com`).
- **Live 10-Agent In-Memory LangGraph Verification (Empty KB-A / Empty KB-B):**
  - Product: `AquaPure Smart UV Purifier` (`Home Appliances`, custom attribute `Flow Rate: 2 LPM`, target `Kerala`).
  - Execution result: **`completed=10`**, **`failed=[]`**.
  - All 10 agents returned live `external_research_notes` with `status="OK"` and 3 retrieved external URLs per agent, propagating role-specific queries including custom attribute `Flow Rate` where applicable.
  - Note on LLM Quota Behavior: During the unmocked live run, Gemini free tier hit `429 RESOURCE_EXHAUSTED` and Groq hit a transient TPM rate limit after early steps; all affected agents fell back cleanly to deterministic mode while still completing and persisting live Tavily external research without errors.
