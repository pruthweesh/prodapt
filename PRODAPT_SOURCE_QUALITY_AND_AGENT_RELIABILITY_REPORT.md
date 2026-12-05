# PRODAPT — External Research Source Quality & Agent Reliability Report

**Date:** 2026-12-04  
**Scope:** 12-Category Source Authority Classification, Explainable Source Quality & Content Verification States, Strict Regulatory Evidence Safeguards, Standardized `execution_provenance` & Separated Reliability Assessment Across All 10 Agents, Playbook / PDF / Copilot Integration, Frontend UI Indicators, and Final Verification

---

## 1. Initial Architecture Audit

Before modifying code, we audited the existing platform architecture:
- **`backend/app/tools/web_research.py`**: Previously had a 4-bucket classifier (`OFFICIAL_REGULATORY`, `INDUSTRY_RESEARCH`, `REPUTABLE_NEWS`, `GENERAL`), coarse freshness classification, and URL deduplication without tracking-parameter stripping, publisher independence counting, content-retrieval verification state separation (`SEARCH_RESULT_ONLY` vs `PAGE_CONTENT_RETRIEVED`), or conservative `LOW` / `UNVERIFIED` caps.
- **`backend/app/llm.py` & `backend/app/services/llm_service.py`**: Supported primary/fallback provider routing (`gemini` -> `groq`) with cooldowns and secret redaction, but did not expose thread-safe provider/model provenance metadata back to calling agents.
- **`backend/app/agents/base.py` & All 10 Agent Schemas/Runners**: Persisted `AgentExecutionMeta` (`AI_GROUNDED`, `DETERMINISTIC_FALLBACK`, `INSUFFICIENT_EVIDENCE`), `external_research_notes`, and a single `confidence` value without separating `source_quality`, `analysis_confidence`, and `recommendation_reliability` or exposing `execution_provenance` (`LLM_GENERATED`, `LLM_WITH_DETERMINISTIC_FALLBACK`, `DETERMINISTIC_FALLBACK`, `RULE_BASED`, `INSUFFICIENT_EVIDENCE`).
- **`backend/app/agents/compliance_validator/agent.py`**: Surfaced external regulatory links when KB-A was empty but did not classify items by `RegulatoryEvidenceStatus` (`CONFIRMED_OFFICIAL_REQUIREMENT`, `SECONDARY_SOURCE_INDICATION`, `UNVERIFIED_CLAIM`, `CONFLICTING_EVIDENCE`, `HUMAN_VERIFICATION_REQUIRED`) or explicitly distinguish official authorities from commercial compliance consultancies.
- **`backend/app/services/playbook_service.py`, `playbook_pdf_service.py`, `copilot_service.py`**: Aggregated citations and workspace context but did not preserve per-agent `execution_provenance`, citation authority/quality/verification states, or source quality summary metrics.
- **`frontend/src/components/agents/AgentResultCard.jsx`, `PlaybookPage.jsx`, `CopilotPage.jsx`, `StatusBadge.jsx`, `InfoPopover.jsx`**: Displayed agent confidence and KB citations, without surfacing execution provenance pills, deterministic fallback banners, quality summary counts, authority badges, missing-date notices, or verification state indicators.

---

## 2. Files Inspected

- Backend Core & Tools: `backend/app/tools/web_research.py`, `backend/app/llm.py`, `backend/app/config/config.py`, `backend/app/services/llm_service.py`, `backend/app/services/evidence_assessment_service.py`, `backend/app/services/product_context_service.py`
- Agent Framework & All 10 Agents: `backend/app/agents/base.py` and `agent.py` + `schemas.py` across `product_profiler`, `location_recommender`, `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `creative_modifier`, `visual_adaptation`, `compliance_validator`, `risk_simulator`, and `business_growth_optimizer`
- Playbook & Copilot Services/Schemas: `backend/app/services/playbook_service.py`, `backend/app/services/playbook_pdf_service.py`, `backend/app/schemas/playbook.py`, `backend/app/services/copilot_service.py`, `backend/app/schemas/copilot.py`
- Existing Tests: `backend/tests/test_flexible_product_intelligence.py`, `backend/tests/test_phase11_playbook.py`, `backend/tests/test_cultural_analyst_agent.py`, `frontend/src/test/AgentResultCard.test.jsx`, `frontend/src/test/PlaybookPage.test.jsx`, `frontend/src/test/CopilotPage.test.jsx`
- Frontend Components & Pages: `frontend/src/components/agents/AgentResultCard.jsx`, `frontend/src/components/common/StatusBadge.jsx`, `frontend/src/components/common/InfoPopover.jsx`, `frontend/src/components/expansion/StrategyResultsView.jsx`, `frontend/src/pages/PlaybookPage.jsx`, `frontend/src/pages/CopilotPage.jsx`

---

## 3. Files Changed

### Backend
- `backend/app/tools/web_research.py` — Extended to 12 authority categories, conservative classification guards, explainable quality scoring/labeling (`HIGH`/`MEDIUM`/`LOW`/`UNVERIFIED`), verification states (`SEARCH_RESULT_ONLY`, `PAGE_CONTENT_RETRIEVED`, `METADATA_VERIFIED`, `OFFICIAL_SOURCE_MATCHED`), tracking-parameter URL normalization, HTTP URL validation, and independent-publisher counting.
- `backend/app/llm.py` & `backend/app/services/llm_service.py` — Added `ContextVar` trace tracking (`get_last_llm_trace` / `get_last_llm_invocation_trace`) with secret redaction.
- `backend/app/agents/base.py` — Added `ExecutionProvenanceMode`, `AgentExecutionProvenance`, enriched `ExternalResearchSourceRecord` & `ExternalResearchEvidence`, `build_agent_execution_provenance()`, `apply_execution_provenance()`, and trace capture inside `invoke_agent_llm()`.
- All 10 `backend/app/agents/*/schemas.py` & `backend/app/agents/*/agent.py` — Attached standardized `execution_provenance` across all return paths and applied conservative confidence capping; added `RegulatoryEvidenceStatus` and stricter compliance authority guards in `compliance_validator`.
- `backend/app/agents/compliance_validator/__init__.py` — Exported `RegulatoryEvidenceStatus`.
- `backend/app/schemas/playbook.py`, `backend/app/services/playbook_service.py`, `backend/app/services/playbook_pdf_service.py` — Added `agent_provenance`, `source_quality_summary`, enriched citations, Section 16 provenance/quality tables, and PDF cover quality metrics.
- `backend/app/schemas/copilot.py`, `backend/app/services/copilot_service.py` — Exposed `execution_provenance` & external source summaries in pipeline context; enriched `CopilotCitationItem` metadata and added prompt instructions guarding against treating weak external/fallback claims as proven facts.
- `backend/tests/test_flexible_product_intelligence.py` — Updated 2 BIS assertions (`bis.gov.in`) to match the stricter `OFFICIAL_STANDARDS_BODY` classification alongside new `fssai.gov.in` -> `OFFICIAL_REGULATORY` verification.
- `backend/tests/test_source_quality_and_reliability.py` — Added 6 focused test suites covering source authority, quality/verification states, URL/publisher hygiene, regulatory safeguards, 10-agent execution provenance, Playbook/PDF export, and Copilot interpretation.

### Frontend
- `frontend/src/components/common/StatusBadge.jsx` — Added badge styling & readable labels for execution provenance modes, `UNVERIFIED`, and freshness states.
- `frontend/src/components/common/InfoPopover.jsx` — Added `executionMode` and `sourceQuality` tooltip copy.
- `frontend/src/components/agents/AgentResultCard.jsx` — Added execution mode pill, LLM model/reliability line, plain-language reliability/fallback notices, responsive `Evidence Quality Summary` grid (`Sources`, `High Quality`, `Medium Quality`, `Low Quality`, `Unverified`, `Last retrieved`), and detailed clickable external citations (authority, quality, publication date/`Date unknown`, freshness, verification state, limitations).
- `frontend/src/pages/PlaybookPage.jsx` — Added `Evidence Quality & Execution Provenance` banner and authority/quality/freshness/verification/limitation display on citations.
- `frontend/src/pages/CopilotPage.jsx` — Added LLM fallback/limited-evidence notices and authority/quality/freshness/verification/limitation tags inside collapsible citations.
- `frontend/src/test/SourceQualityAndReliability.test.jsx` — Added 3 UI verification tests for `AgentResultCard`, `PlaybookPage`, and `CopilotPage`.

---

## 4. Source Authority Classification Design

`classify_external_source(url, *, title, snippet, publisher, product_name)` implements conservative classification across all 12 required categories:
1. `OFFICIAL_GOVERNMENT` (strict `.gov.in`, `.nic.in`, `.gov`, `.gov.uk`, `.europa.eu` suffix match)
2. `OFFICIAL_REGULATORY` (domain-verified authorities: `fssai.gov.in`, `cdsco.gov.in`, `rbi.org.in`, `sebi.gov.in`, `dgft.gov.in`, `fda.gov`, etc.)
3. `OFFICIAL_STANDARDS_BODY` (domain-verified standards bodies: `bis.gov.in`, `iso.org`, `iec.ch`, `ieee.org`, `astm.org`, `codexalimentarius.org`, `qcin.org`, `nabl-india.org`)
4. `OFFICIAL_COMPANY` (only when non-blog, non-marketplace, non-social domain matches non-trivial product brand token)
5. `ACADEMIC_RESEARCH` (`.edu`, `.ac.in`, `.ac.uk`, `.edu.in`, `arxiv.org`, `ncbi.nlm.nih.gov`, `sciencedirect.com`, `springer.com`, `nature.com`, etc.)
6. `INDUSTRY_RESEARCH` (`ibef.org`, `statista.com`, `mordorintelligence.com`, `imarcgroup.com`, `euromonitor.com`, `nielseniq.com`, `mckinsey.com`, etc.)
7. `REPUTABLE_NEWS` (`reuters.com`, `livemint.com`, `economictimes.indiatimes.com`, `business-standard.com`, `thehindu.com`, `bbc.com`, `bloomberg.com`, etc.)
8. `PROFESSIONAL_ASSOCIATION` (`ficci.in`, `assocham.org`, `cii.in`, `nasscom.in`, `icsi.edu`, `icai.org`, `indianspices.com`, etc.)
9. `COMMERCIAL_INFORMATION` (known compliance consultancies/marketplaces like `indiafilings.com`, `vakilsearch.com`, `bizprocompliance.com`, `amazon.*`, `flipkart.com` OR conservative consultancy/vendor cues such as `consultant`, `apply online`, `certification services`, `add to cart`)
10. `SOCIAL_MEDIA` (`linkedin.com`, `x.com`, `twitter.com`, `youtube.com`, `reddit.com`, `medium.com`, `quora.com`, etc.)
11. `GENERAL_WEB` (valid HTTP(S) domains not matching higher-authority or social/commercial rules, e.g., blogs)
12. `UNKNOWN` (missing or invalid URLs or empty hosts)

**Anti-spoofing guard:** Non-official domains containing keywords such as `government`, `official`, `india`, or `regulation` in URLs or titles are NEVER classified as `OFFICIAL_*`.

---

## 5. Source Quality Assessment Design

`assess_external_source_quality(...)` evaluates every source deterministically using a documented `[0.0, 1.0]` rubric (`quality_score`) combined with explicit conservative label caps (`HIGH`, `MEDIUM`, `LOW`, `UNVERIFIED`):
- **Weights:** Authority base (`0.00` to `0.45`) + URL/publisher validity (`+0.20`) + Freshness (`+0.20` `CURRENT`, `+0.10` `OLD_AUTHORITATIVE`, `-0.12` `POTENTIALLY_OUTDATED`) + Verification depth (`+0.15` `PAGE_CONTENT_RETRIEVED`, `+0.12` `OFFICIAL_SOURCE_MATCHED` with `CURRENT` date, `+0.05` `METADATA_VERIFIED`, `+0.00` `SEARCH_RESULT_ONLY`).
- **Conservative Rules Enforced:**
  - Missing/invalid URLs, missing publishers, `UNKNOWN`, and `SOCIAL_MEDIA` -> always `UNVERIFIED`.
  - `COMMERCIAL_INFORMATION` and `GENERAL_WEB` -> capped at `LOW`, even with a recent date.
  - Missing publication dates (`UNKNOWN_DATE`) -> never assumed current; official sources without dates are capped at `MEDIUM`.
  - Older official documents (`OLD_AUTHORITATIVE`) -> retained as authoritative references capped at `MEDIUM` pending amendment verification.
  - Tracking query params (`utm_*`, `fbclid`, `gclid`, `ref`, etc.) are stripped before URL deduplication.
  - Same-publisher URLs collapse into 1 `independent_publisher_count` with an explicit limitation note.

---

## 6. Regulatory Evidence Safeguards

In `compliance_validator`:
- Every evaluated item carries `RegulatoryEvidenceStatus` (`CONFIRMED_OFFICIAL_REQUIREMENT`, `SECONDARY_SOURCE_INDICATION`, `UNVERIFIED_CLAIM`, `CONFLICTING_EVIDENCE`, `HUMAN_VERIFICATION_REQUIRED`), `authority_category`, and `source_quality_label`.
- Commercial compliance consultancies, social media, and general web blogs retrieved when KB-A is empty are tagged `UNVERIFIED_CLAIM`, forced to `RequirementComplianceStatus.REQUIRES_HUMAN_REVIEW`, never convert to `COMPLIANT`, leave `compliance_score=None`, and append an explicit warning that compliance has **NOT** been independently established.

---

## 7. Agent Execution Provenance Design

Added `AgentExecutionProvenance` (`execution_provenance`) to all 10 agent outputs alongside backward-compatible `execution` (`AgentExecutionMeta`):
- Controlled `execution_mode`: `LLM_GENERATED`, `LLM_WITH_DETERMINISTIC_FALLBACK`, `DETERMINISTIC_FALLBACK`, `RULE_BASED`, `INSUFFICIENT_EVIDENCE`.
- Fields: `llm_provider`, `llm_model`, `llm_attempted`, `llm_succeeded`, `fallback_used`, `fallback_reason` (sanitized; zero keys or stack traces exposed), `external_research_used`, `knowledge_base_used`, `source_count`, `independent_source_count`, `high_quality_source_count`, `medium_quality_source_count`, `low_quality_source_count`, `unverified_source_count`, `source_quality`, `analysis_confidence`, `recommendation_reliability`, `generated_at`.
- AI Copilot remains architecturally separate and is not added to the 10-agent LangGraph graph.

---

## 8. Confidence and Reliability Rules

- `source_quality`, `analysis_confidence`, and `recommendation_reliability` are tracked independently in `build_agent_execution_provenance()`.
- `apply_execution_provenance()` enforces conservative confidence bounds without inventing numeric scores or prices:
  - External-only runs backed solely by `LOW` or `UNVERIFIED` sources cannot exceed `EvidenceConfidence.LOW`.
  - Contradictions (`contradiction_detected=True`) prevent `HIGH` confidence.
  - Unsupported values (`overall_suitability_score`, `compliance_score`, channel prices) remain `None`.

---

## 9. Frontend Changes

- `AgentResultCard.jsx`: Displays execution mode pill, LLM model/reliability line (when AI succeeded), visible fallback/compliance/conflict/stale/search-only reliability notices, responsive 5-cell `Evidence Quality Summary` grid (`grid-cols-2 sm:grid-cols-5`), last-retrieved timestamp, and clickable external source cards showing authority category, quality pill, publication date (or `Date unknown`), freshness status, verification state, and limitation notes.
- `PlaybookPage.jsx`: Displays `Evidence Quality & Execution Provenance` summary and per-citation authority/quality/freshness/verification/limitation metadata while preserving clickable source URLs.
- `CopilotPage.jsx`: Displays fallback/limited-evidence notices and source authority/quality/freshness/verification metadata inside collapsible citations.

---

## 10. Playbook Changes

- `PlaybookResponse` includes `agent_provenance` and `source_quality_summary`.
- Normalized URL deduplication (`normalize_external_url`) and cross-agent `agent_sources` merging on `EXT-*` citations preserved intact alongside Section 2 custom attribute deduplication and Strategy A / B behavior.
- Section 16 renders enriched citations (Authority, Quality, Freshness) plus an `Agent Execution Provenance & Reliability` table.
- `playbook_pdf_service.py` includes `Evidence Quality` counts and `Fallback Agents` on the PDF cover table without breaking A4 column widths or pagination.

---

## 11. Copilot Changes

- `_tool_get_pipeline_context()` injects per-agent `execution_provenance` and summarized `external_research_notes` (authority, quality, URLs) before JSON truncation so Copilot accurately sees LLM vs fallback execution states and weak evidence.
- Web search citations preserve `authority_category`, `quality_label`, `freshness_status`, `verification_state`, `retrieved_at`, and `limitations`.
- Prompt instructions prohibit presenting commercial/unverified sources as proven legal compliance or inventing statistics/URLs.

---

## 12. Tests Added

1. **`backend/tests/test_source_quality_and_reliability.py`** (6 test functions):
   - All 12 authority categories + anti-spoofing checks
   - `HIGH`/`MEDIUM`/`LOW`/`UNVERIFIED` quality rules & all 4 verification states (`SEARCH_RESULT_ONLY`, `PAGE_CONTENT_RETRIEVED`, `METADATA_VERIFIED`, `OFFICIAL_SOURCE_MATCHED`)
   - Missing/invalid URLs (`missing_url_count`, `invalid_url_count`), tracking-parameter deduplication (`utm_*`, `fbclid`), and single-publisher deduplication (`independent_publisher_count`)
   - Compliance Validator rejecting commercial & social sources from passing (`REQUIRES_HUMAN_REVIEW`, `UNVERIFIED_CLAIM`, `compliance_score=None`)
   - Execution provenance verification across all 10 agents on fallback/insufficient modes and mocked LLM success trace (`LLM_GENERATED`)
   - Conservative confidence cap enforcement + Playbook traceability + valid PDF export (`%PDF-`) + Copilot citation quality & fallback verification
2. **`frontend/src/test/SourceQualityAndReliability.test.jsx`** (3 test functions):
   - `AgentResultCard` execution mode badge, reliability warnings, responsive quality grid, clickable external links, missing-date text
   - `PlaybookPage` evidence quality summary, citation badges, and clickable source links
   - `CopilotPage` fallback summary notice and `UNVERIFIED` social media citation badges

---

## 13. Full Test Results

Verified after the final code edit:

| Layer | Command | Result | Status |
| --- | --- | --- | --- |
| Backend Targeted Suite | `pytest tests/test_source_quality_and_reliability.py -v --tb=short` | `6 passed` | `PASS` |
| Backend Architecture Suite | `pytest tests/test_external_research_architecture.py -v --tb=short` | `13 passed` (included in full run) | `PASS` |
| Backend Full Suite | `pytest -q -ra --tb=short` | **`326 passed`, `0 failed`** (`1025` warnings) | `PASS` |
| Python Compile Check | `python -m compileall -q app tests` | Exited `0` | `PASS` |
| Dependency Check | `python -m pip check` | `No broken requirements found.` | `PASS` |
| Migration Head Check | `alembic heads` | `20261204_0008 (head)` | `PASS` |
| Git Whitespace Check | `git diff --check` | Exited `0` | `PASS` |
| Frontend Full Suite | `npm test -- --run` | **`14 files / 136 tests passed`**, `0 failed` | `PASS` |
| Frontend Lint | `npm run lint` (`oxlint`) | **`0 errors`** (`29` warnings) | `PASS` |
| Frontend Build | `npm run build` (`vite build`) | Built in `1.33s` | `PASS` |

*(Note: Backend automated tests use isolated in-memory SQLite and mocked/offline LLM & Tavily clients via `tests/conftest.py` unless explicitly enabled; frontend tests run under Vitest + JSDOM with mocked API endpoints.)*

---

## 14. Live Tavily Verification Results

Performed 4 minimal live Tavily searches (`max_results=3`) using configured credentials (`ENABLE_COPILOT_EXTERNAL_RESEARCH=True`, `TAVILY_API_KEY` configured; key value never printed):

| Role / Query Focus | Live Status | Returned Sources Summary | Authority / Quality Observed | Verification & Freshness |
| --- | --- | --- | --- | --- |
| `location_recommender` (`Home Appliances market demand... Kerala India`) | `OK` | `mordorintelligence.com`, `imarcgroup.com`, `kenresearch.com` (3 unique publishers) | 2 `INDUSTRY_RESEARCH` (`MEDIUM`), 1 `GENERAL_WEB` (`LOW`), 0 `HIGH` | All `SEARCH_RESULT_ONLY`, `UNKNOWN_DATE` |
| `cultural_analyst` (`Home Appliances consumer preferences... Kerala India`) | `OK` | `mordorintelligence.com`, `imarcgroup.com`, `katha-ads.com` (3 unique publishers) | 2 `INDUSTRY_RESEARCH` (`MEDIUM`), 1 `GENERAL_WEB` (`LOW`), 0 `HIGH` | All `SEARCH_RESULT_ONLY`, `UNKNOWN_DATE` |
| `geo_intelligence` (`Kochi, Kerala India retail trade...`) | `OK` | `en.wikipedia.org`, `katha-ads.com`, `youtube.com` (3 unique publishers) | 2 `GENERAL_WEB` (`LOW`), 1 `SOCIAL_MEDIA` (`UNVERIFIED`), 0 `HIGH` | All `SEARCH_RESULT_ONLY`, `UNKNOWN_DATE` |
| `compliance_validator` (`Home Appliances official regulations... Kerala India`) | `OK` | `advocategandhi.com`, `bizprocompliance.com`, `linkedin.com` (3 unique publishers) | 2 `COMMERCIAL_INFORMATION` (`LOW`), 1 `SOCIAL_MEDIA` (`UNVERIFIED`), 0 `HIGH` | All `SEARCH_RESULT_ONLY`, `UNKNOWN_DATE`; INR 5000 vs 300000 price divergence warning flagged |

- **Manual inspection outcome:** Returning 3 URLs from Tavily did **not** yield `HIGH` confidence or confirmed official regulatory proof because Tavily returned undated commercial/blog/social snippets (`SEARCH_RESULT_ONLY`, `UNKNOWN_DATE`). Every limitation and commercial/social downgrade operated as designed.

---

## 15. Known Limitations

- Tavily `search_depth="basic"` frequently omits `published_date` and full page `raw_content`; those results remain conservatively marked `UNKNOWN_DATE` and `SEARCH_RESULT_ONLY` rather than being promoted to `CURRENT` or `PAGE_CONTENT_RETRIEVED`.
- Full automated verification ran with offline/mocked LLM responses (`pytest`), while prior unmocked Gemini/Groq execution hit provider quota limits (`429 RESOURCE_EXHAUSTED` / TPM limit) and triggered deterministic fallback.
- Browser E2E acceptance (`live Chromium interaction`) and production cloud deployment checks were not re-run specifically for this change set.

---

## 16. Remaining External Dependencies

- Live AI synthesis quality depends on valid, unthrottled `GEMINI_API_KEY` / `GROQ_API_KEY` quotas.
- Live external web search depends on `TAVILY_API_KEY` quota and network connectivity.
- Live multi-container persistence, background worker execution, and reverse geocoding depend on Docker PostgreSQL/PostGIS, Redis, Celery worker, and Nominatim availability.

---

## 17. Security Review

- Zero API keys, secrets, or raw stack traces are exposed in `AgentExecutionProvenance`, `llm_service` traces (`_redact_secrets` / `_sanitize_error_message`), Copilot outputs, logs, or this report.
- Invalid or unsafe URL schemes (`javascript:`, malformed hosts) are rejected by `is_valid_http_url()` before storage or UI link rendering.
- Prompt-injection delimiters (`<untrusted_evidence_data>`) and tag-breakout sanitization (`_TAG_BREAKOUT_RE`) remain active for both KB chunks and external snippets.

---

## 18. Final Acceptance Status

| Area | Status | Notes |
| --- | --- | --- |
| Automated Backend Tests (`326 passed`) | `PASS` | Covers unit + mocked integration across all 10 agents, Playbook, PDF export, and Copilot. |
| Automated Frontend Tests (`136 passed`), Lint (`0 errors`), Build | `PASS` | Covers UI rendering, source quality counts, provenance pills, clickable links, and warnings. |
| Live External Research (`Tavily`) | `PASS` | Verified 4 live queries (`status=OK`) with accurate authority/quality/date/snippet limitations. |
| Live LLM Pipeline Execution | `NOT TESTED` (post-edit) / Prior run `BLOCKED` by Gemini/Groq 429 quota | Deterministic fallback path verified cleanly across automated and prior live tests. |
| Browser UI Acceptance | `NOT TESTED` (post-edit) | New UI components verified via React Testing Library (`SourceQualityAndReliability.test.jsx`); live Playwright session not re-run on this batch. |
| Production Deployment Verification | `NOT TESTED` | Local development workspace only; local passing tests do not constitute production sign-off. |
