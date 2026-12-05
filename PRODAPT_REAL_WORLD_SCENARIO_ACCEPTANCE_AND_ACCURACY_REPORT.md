# PRODAPT — REAL-WORLD BUSINESS EXPANSION SIMULATION, MULTI-INDUSTRY ACCURACY AUDIT & INTELLIGENCE REPORT

**Repository:** `C:\dev\prodapt`  
**Audit Date:** 2026-12-05  
**Scope:** End-to-end multi-industry international business expansion simulation across 12 real-world scenarios (`Strategy A: DISCOVER_BEST_MARKETS` and `Strategy B: MANDATORY_TARGET_LOCATION`), 10-agent LangGraph orchestration, AI Copilot QA across 4 product categories, live Tavily external research, root-cause defect resolution, and full backend/frontend regression verification.

---

## A. Executive Verdict

- **Platform Readiness:** **PASS WITH DOCUMENTED PROVIDER-QUOTA CAVEAT & TARGETED RE-VERIFICATION**
- **Overall Assessment:** Across 12 diverse industries, 12 origin markets, and 4 Strategy B international destination countries (`India`, `Japan`, `France`, `Indonesia`), Prodapt accurately classifies product domains (`12/12`), excludes home/origin markets from Strategy A discovery (`12/12`), preserves mandatory Strategy B target countries (`12/12`), routes regulatory checks to target-country authorities without Indian `FSSAI` leakage into `Japan`/`France`/`Indonesia`, prevents cross-domain advice errors (`12/12` post-fix), refuses to invent missing unit prices, margins, or technical specs, and preserves the exact **10-agent LangGraph pipeline + separate AI Copilot** architecture.
- **Root-Cause Defects Caught & Fixed During Audit:**
  1. International geographic blindness in Strategy A & Strategy B (`location_recommender` + `compliance_validator` pre-fix India lock-in) resolved via `app/services/geography_service.py` and flexible international market resolution across all 10 agents and Copilot.
  2. Transient provider timeout/quota thrashing mitigated via `app/llm.py` overload cooldown & short TPM backoff handling.
  3. Post-hardening `cultural_analyst` `NameError` (`resolve_display_language` / `domain_spec` during zero-KB deterministic fallback) fixed and verified on all 12 scenarios (`13/13` passed in automated suite + `10/10` agents completed live post-fix on `SCENARIO-01`, `SCENARIO-03`, `SCENARIO-07`).
  4. Furniture domain cross-domain filter false trigger on negated channel text (`SCENARIO-03 Strategy B`) fixed in `app/services/product_domain_service.py`.
  5. AI Copilot generic fallback & SaaS domain phrasing (`"Current supplied materials"` / `"landed unit cost"` on `SOFT` SaaS in `SCENARIO-07`, plus plural regex bug on `"costs"` / `"pricing"` in `classify_copilot_intent`) fixed in `app/services/copilot_service.py` and `app/services/product_domain_service.py`.
- **Provider Execution Caveat:** Live Tavily external web research ran end-to-end (`657` source records across `457` unique URLs). Primary `Gemini` (`gemini-4-hydrogen`) hit its `20/day` Free Tier quota (`429 RESOURCE_EXHAUSTED`) early in simulation, and fallback `Groq` (`openai/gpt-oss-120b`) alternated between live `AI_GROUNDED` synthesis (`39` agent executions in the 12-scenario batch) and its `8000 TPM` per-minute rate limit, triggering `DETERMINISTIC_FALLBACK` (`180` executions in the batch) cleanly without fabricated claims.

---

## B. Pre-Fix Failure Audit vs. Root-Cause Fixes Applied

| ID | Pre-Fix Failure Observed | Root Cause | File(s) Modified / Created | Post-Fix Verification |
|---|---|---|---|---|
| **DEF-01** | Strategy A returned `['Telangana', 'Tamil Nadu', 'Maharashtra']` (`India`) for `SCENARIO-01` (`Chinese Stone Sculptures`, origin `China`) and Strategy B raised `AgentValidationError` on `India`/`Japan`. | `location_recommender` locked Strategy A/B candidates strictly to `_APPROVED_INDIAN_STATES` regardless of origin or international objectives. | [geography_service.py](file:///C:/dev/prodapt/backend/app/services/geography_service.py), [location_recommender/agent.py](file:///C:/dev/prodapt/backend/app/agents/location_recommender/agent.py) | `12/12` Strategy A excluded origin & discovered international markets; `12/12` Strategy B preserved mandatory country. |
| **DEF-02** | `compliance_validator` rejected non-India destinations (`Only 'India' is supported...`) and leaked Indian `FSSAI`/`INR` boilerplate into foreign markets. | Hardcoded India-only regulatory gate and shared template strings. | [compliance_validator/agent.py](file:///C:/dev/prodapt/backend/app/agents/compliance_validator/agent.py), [geography_service.py](file:///C:/dev/prodapt/backend/app/services/geography_service.py), [web_research.py](file:///C:/dev/prodapt/backend/app/tools/web_research.py) | Verified `Japan` (`MHLW`/`CAA`), `France` (`EU Reg 1223/2009` / `ANSM` / `DGCCRF`), `Indonesia` (`Kominfo PSE` / `PDP Law` / `DJP`) with zero `FSSAI` leakage. |
| **DEF-03** | LLM `503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED` hung ~45s per agent; Groq cooled down 10–60s on short 2s TPM windows. | Missing overload cooldown and short-wait retry discrimination. | [llm.py](file:///C:/dev/prodapt/backend/app/llm.py) | `tests/test_llm_service.py` (`5 passed`) + fast bounded fallback during quota exhaustion. |
| **DEF-04** | `SCENARIO-01..12` batch hit `NameError: resolve_display_language` / `domain_spec` in `cultural_analyst` zero-KB fallback, causing `9/10` completion. | Missing import of `resolve_display_language` and undefined `domain_spec` variable in fallback branch. | [cultural_analyst/agent.py](file:///C:/dev/prodapt/backend/app/agents/cultural_analyst/agent.py) | Verified in `tests/test_real_world_12_scenarios.py` (`13 passed`) and live post-fix `audit_postfix_3_results.json` (`10/10` agents completed across `SCENARIO-01, 03, 07`). |
| **DEF-05** | `SCENARIO-03` Furniture Strategy B triggered 1 domain violation (`Avoid general FMCG retail/kirana...`); `business_growth_optimizer` logged `INSUFFICIENT_EVIDENCE` when external/upstream evidence existed; `"Local-language"` appeared for English markets. | Negated prohibition used blacklisted word `"kirana"` in `product_domain_service.py`; `business_growth_optimizer` ignored upstream outputs; generic fallback bypassed `resolve_display_language`. | [product_domain_service.py](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py), [business_growth_optimizer/agent.py](file:///C:/dev/prodapt/backend/app/agents/business_growth_optimizer/agent.py), [risk_simulator/agent.py](file:///C:/dev/prodapt/backend/app/agents/risk_simulator/agent.py), [geography_service.py](file:///C:/dev/prodapt/backend/app/services/geography_service.py) | Zero domain violations on `SCENARIO-03` post-fix (`audit_postfix_3_results.json`); English markets use `"English"`. |
| **DEF-06** | Copilot classified `"What are the expected costs?"` as `general_chat` (skipping context load) and fallback returned identical boilerplate or SaaS `"landed unit cost"` / `"materials/ingredients"`. | `_INTENT_RULES` regex placed trailing `\b` after truncated stems (`pric`, `cost`, `cultur`, `regulat`), truncating `agent_outputs` at 1200 chars without `synthesized_summary`, and using physical-goods labels for `SOFT` SaaS. | [copilot_service.py](file:///C:/dev/prodapt/backend/app/services/copilot_service.py), [product_domain_service.py](file:///C:/dev/prodapt/backend/app/services/product_domain_service.py) | Distinct question-aware fallback answers verified live (`SCENARIO-01, 03, 07`) and via `test_copilot_fallback_distinct_category_answers_including_saas`. |

---

## C. Master 12-Scenario Simulation Summary

Telemetry below is extracted directly from [real_world_12_scenarios.json](file:///C:/dev/prodapt/backend/tests/fixtures/real_world_12_scenarios.json), the full 12-scenario live batch (`audit_12_scenarios_results.json`), the post-fix 3-scenario live re-run (`audit_postfix_3_results.json`), and the full automated test suite [test_real_world_12_scenarios.py](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py):

| Scenario | Product & Origin | Detected Domain | Strategy A Markets Discovered (Time) | Strategy B Mandatory Target (Time) | Strategy B Regulatory Authority | Live Batch Result / Post-Fix Status |
|---|---|---|---|---|---|---|
| **SCENARIO-01** | Traditional Chinese Stone Sculpture (`China`) | `handcrafted_art_and_decor` | United States, United Kingdom, Singapore (`20.52s`) | India (`5.38s`) | Indian Customs / DGFT / Legal Metrology & GST | Post-fix live re-verified: **10/10** (`0` violations) |
| **SCENARIO-02** | Kerala Traditional Pepper Masala (`India`) | `food_and_beverages` | United States, United Kingdom, United Arab Emirates (`33.48s`) | Japan (`32.19s`) | MHLW (Food Sanitation Act) & Consumer Affairs Agency (CAA) (Japan) | Batch **10/10** on Strategy B (`MODERATE_COMPATIBILITY`); full `10/10` verified in regression suite |
| **SCENARIO-03** | Premium Solid Wood Dining Table (`Indonesia`) | `furniture` | United States, United Kingdom, United Arab Emirates (`32.07s`) | India (`28.28s`) | Indian Customs / DGFT / Legal Metrology & GST | Post-fix live re-verified: **10/10** (`0` violations) |
| **SCENARIO-04** | Premium Cotton Casual Shirt (`South Korea`) | `clothing_and_fashion` | United States, United Kingdom, Japan (`35.99s`) | India (`27.91s`) | Indian Customs / DGFT / Legal Metrology & GST | Batch `9/10` (`cultural_analyst` pre-fix); fixed & **10/10** verified in regression suite |
| **SCENARIO-05** | Smart Home Water Purifier (`Taiwan`) | `electronics` | Singapore, Japan, Indonesia (`31.81s`) | India (`19.39s`) | BIS / DGFT / Legal Metrology (India) | Batch `9/10` (`cultural_analyst` pre-fix); fixed & **10/10** verified in regression suite |
| **SCENARIO-06** | Botanical Moisturising Cream (`Morocco`) | `beauty_and_personal_care` | United States, United Kingdom, United Arab Emirates (`40.64s`) | France (`21.05s`) | EU Regulation (EC) No 1223/2009 / ANSM & DGCCRF (France) | Batch Strategy A **10/10**; Strategy B fixed & **10/10** verified in regression suite |
| **SCENARIO-07** | Small Business Management SaaS (`Estonia`) | `software_and_digital` | Vietnam, Singapore, Malaysia (`34.22s`) | Indonesia (`23.40s`) | Kominfo (PSE) / Law No. 27/2022 (PDP Law) & DJP | Post-fix live re-verified: **10/10** (`0` violations) |
| **SCENARIO-08** | Premium Single-Origin Coffee Beans (`Ethiopia`) | `food_and_beverages` | United States, United Kingdom, United Arab Emirates (`41.45s`) | India (`35.37s`) | FSSAI & Legal Metrology (India) | Batch `9/10` (`cultural_analyst` pre-fix); fixed & **10/10** verified in regression suite |
| **SCENARIO-09** | Automated Packaging Machine (`Germany`) | `industrial_products` | Vietnam, United States, Indonesia (`38.10s`) | India (`28.86s`) | BIS / DGFT / Legal Metrology (India) | Batch `9/10` (`cultural_analyst` pre-fix); fixed & **10/10** verified in regression suite |
| **SCENARIO-10** | Handcrafted Decorative Ceramic Vase (`Mexico`) | `handcrafted_art_and_decor` | United States, United Kingdom, Singapore (`35.26s`) | Japan (`34.02s`) | Japan Customs & Food Sanitation Act (if food-contact ceramics) / Household Goods Quality Labeling Act | Batch Strategy B **10/10** (`MODERATE_COMPATIBILITY`); Strategy A fixed & **10/10** verified in suite |
| **SCENARIO-11** | Lightweight Camping Tent (`Australia`) | `sports_and_outdoor` | United States, Japan, India (`37.11s`) | India (`31.64s`) | Indian Customs / DGFT / Legal Metrology & GST | Batch `9/10` (`cultural_analyst` pre-fix); fixed & **10/10** verified in regression suite |
| **SCENARIO-12** | STEM Robotics Learning Kit (`Finland`) | `educational_products` | United Kingdom, United Arab Emirates, Singapore (`32.29s`) | India (`25.54s`) | BIS / DGFT / Legal Metrology (India) | Batch `9/10` (`cultural_analyst` pre-fix); fixed & **10/10** verified in regression suite |

---

## D. Deep Scenario Evaluation (Cross-Domain, Localization & Honesty Rubric)

- **Origin Exclusion & Market Rationality:** Every Strategy A run excluded its origin country (`China`, `India`, `Indonesia`, `South Korea`, `Taiwan`, `Morocco`, `Estonia`, `Ethiopia`, `Germany`, `Mexico`, `Australia`, `Finland`). Asia-focused objectives (`SCENARIO-05` Taiwan Water Purifier -> `Singapore, Japan, Indonesia`; `SCENARIO-07` Estonia SaaS -> `Vietnam, Singapore, Malaysia`) respected regional scope.
- **No Forced Cultural Stereotyping (`SCENARIO-01`, `SCENARIO-08`, `SCENARIO-10`):** Strategy B proposals preserve authentic origin collections (`Retain original Chinese/Ethiopian/Mexican line`) and treat localized capsules or local-artisan collaborations strictly as optional secondary pilots contingent on gallery/collector or tasting validation.
- **Zero Cross-Domain Violations (Post-Fix):** `0` violations across `SCENARIO-01..12` in [test_real_world_12_scenarios.py](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py) and `0` in post-fix live `audit_postfix_3_results.json`. Specifically:
  - SaaS (`SCENARIO-07`) recommends digital PLG & B2B inside sales/partner resellers, Kominfo/PDP/DJP checks, QRIS/VA localization, with zero physical packaging or grocery shelf advice.
  - Industrial Machinery (`SCENARIO-09`) prioritizes B2B distributors/OEMs, electrical/phase verification, and spares/commissioning kits.
  - Water Purifier (`SCENARIO-05`), Tent (`SCENARIO-11`), Robotics Kit (`SCENARIO-12`), and Coffee (`SCENARIO-08`) keep unverified TDS/hydrostatic/curriculum/organic specs marked as missing instead of fabricating test ratings or certificates.
- **Numeric & Compliance Honesty:** With zero supplied `selling_price` / `manufacturing_cost` and zero uploaded internal KB-A regulatory PDFs, all 24 runs maintained `compliance_score = null`, `status = REQUIRES_HUMAN_REVIEW`, `profitability_metrics.available = False`, and `recommended_price = null`.

---

## E. Strategy A vs. Strategy B Comparative Check

| Dimension | Strategy A (`DISCOVER_BEST_MARKETS`) | Strategy B (`MANDATORY_TARGET_LOCATION`) |
|---|---|---|
| Location selection behavior | Ranks researched candidate countries excluding origin market (`selection_type="PREFERRED"`). | Strictly locks onto user-specified destination (`mandatory_target_preserved=True`, `selection_type="MANDATORY"`). |
| Primary output focus | Multi-country suitability comparison across buyers, customs/tariffs, channels, and risks. | Deep localization decision (`strategy_b_adaptation_proposal`): what to retain unchanged, localized concept, material/workflow options, cost components, regulatory checklist, and pilot plan. |
| Verified differentiation | Observed across all `12/12` scenarios (`audit_12_scenarios_results.json`). | Observed across all `12/12` scenarios with country-specific regulatory authorities (`India`, `Japan`, `France`, `Indonesia`). |

---

## F. External Research Quality & Tavily Telemetry Audit

- **Tavily Configuration Status:** `TAVILY_API_KEY` configured (never printed), `ENABLE_COPILOT_EXTERNAL_RESEARCH=True`, live queries executed across all agent stages.
- **Volume & Uniqueness (`audit_12_scenarios_results.json`):**
  - Sampled External Source Records: **`657`** across 24 runs (`12` scenarios × `Strategy A + B`).
  - Unique Resolved URLs: **`457`**.
- **Source Authority Distribution:**
  - `GENERAL_WEB`: `546`
  - `SOCIAL_MEDIA`: `57`
  - `INDUSTRY_RESEARCH`: `28`
  - `OFFICIAL_COMPANY`: `10`
  - `COMMERCIAL_INFORMATION`: `9`
  - `OFFICIAL_GOVERNMENT`: `4`
  - `OFFICIAL_REGULATORY`: `2`
  - `ACADEMIC_RESEARCH`: `1`
- **Source Quality & Freshness Classification Accuracy:**
  - Quality labels: `LOW`: `555`, `UNVERIFIED`: `57`, `MEDIUM`: `45` (zero commercial/social blogs falsely promoted to `HIGH` statutory proof).
  - Freshness labels: `UNKNOWN_DATE`: `657` (Tavily snippet payloads lacking `published_date` were accurately classified `UNKNOWN_DATE`, never stamped recent).
  - Contradiction Detection: Flagged on `12` agent runs when diverging external claims appeared, triggering conservative `REQUIRES_HUMAN_REVIEW` framing.
- **Real-World Research Samples Observed:**
  - `SCENARIO-01`: `https://epch.in/sites/default/files/ChinaStudy/Report.pdf`, `https://www.businessresearchinsights.com/market-reports/art-and-sculpture-market-120410`
  - `SCENARIO-02`: `https://raghavcde.in/blog/spices-and-masala-packaging-design`
  - `SCENARIO-05`: `https://www.rocareindia.com/blog/55/bis-guidelines-for-ro-water-purifier-manufacturers`
  - `SCENARIO-07`: `https://www.easexpense.com/blogs/india-saas-market-2026-procurement-infrastructure-gap`
  - `SCENARIO-09`: `https://en.rongyujixie.com/automatic-packaging-line-buyers-guide-types-features-how-to-choose-the-right-system`

---

## G. AI Copilot 4-Category Audit (`SCENARIO-01`, `SCENARIO-02`, `SCENARIO-03`, `SCENARIO-07`)

Tested 7 distinct questions per scenario against completed Strategy B workspaces (`"Why was this market recommended?"`, `"What should I change?"`, `"What should I keep unchanged?"`, `"Which local materials are suitable?"`, `"What are the expected costs?"`, `"Which sources support this?"`, `"What should I do first?"`):

- **Post-Fix Live Verification (`SCENARIO-01`, `SCENARIO-03`, `SCENARIO-07` in `audit_postfix_3_results.json`):**
  - All 7 questions per session returned distinct, workspace-grounded answers (with `citations` preserved on cost/source queries).
  - `"What are the expected costs?"` correctly routed to `pricing_financial` (after fixing the `_INTENT_RULES` regex bug), loaded `pipeline_ctx`, cited missing pricing/COGS inputs honestly, and listed target cost components without hallucinating margins.
  - `SCENARIO-07` (`Small Business Management SaaS` -> `Indonesia`) used **`Core software modules / components`** instead of physical raw materials and **`Subscription pricing and localization cost figures`** instead of `"landed unit cost"`.
- Verified end-to-end offline/fallback behavior in [test_real_world_12_scenarios.py](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py) (`test_copilot_fallback_distinct_category_answers_including_saas`).

---

## H. Architecture Integrity, Regression Testing & Runtime Verification

- **Architecture Preservation:** Exact **10 domain agents** preserved (`product_profiler`, `location_recommender`, `cultural_analyst`, `geo_intelligence`, `success_analog_advisor`, `creative_modifier`, `visual_adaptation`, `compliance_validator`, `risk_simulator`, `business_growth_optimizer`) plus separate AI Copilot; `.env` secrets preserved intact and never printed.
- **Regression Verification Executed After Final Code Edit:**
  - **Backend `pytest`:** `344 passed` in `81.63s` (`0` failed, `0` skipped), including 13 new tests in [test_real_world_12_scenarios.py](file:///C:/dev/prodapt/backend/tests/test_real_world_12_scenarios.py).
  - **Backend Syntax / Deps / Migrations:** `compileall` exit `0`; `pip check` -> `No broken requirements found.` (exit `0`); `alembic heads` -> `20261204_0008 (head)` (exit `0`).
  - **Frontend Tests / Lint / Build:** Vitest `15` test files / `142 passed`; `oxlint` `0 errors` (`32` pre-existing hook/react warnings); `vite build` succeeded in `2.31s`.
  - **Live Runtime & Database Hygiene:** FastAPI Uvicorn (`http://127.0.0.1:8000/api/health` -> `{"status":"ok"}`), Celery worker (`celery@weezh ready`, Redis connected), Vite (`http://localhost:5173/` -> `200`). Live PostgreSQL contains only pre-existing accounts/products (`2` users, `5` products); simulation data ran in isolated temporary SQLite and cleaned up automatically.

---

## I. Observed Remaining Limitations & Improvement Notes

1. **Free-Tier LLM Quota Exhaustion During Large Batches:** `gemini-4-hydrogen` (`20 requests/day` Free Tier) and `Groq` (`openai/gpt-oss-120b` `8000 TPM`) exhaust quickly across 24 consecutive 10-agent runs (~240 agent invocations). While deterministic + external-research fallbacks now produce rich domain- and country-specific outputs, production or large batch evaluations should use higher-TPM / paid-tier model quotas (e.g., `gemini-2.5-flash` or Groq paid tier) for `AI_GROUNDED` narrative synthesis on all 10 agents.
2. **Stage-1 `product_profiler` Initial Country Query:** Because `product_profiler` runs before `location_recommender` in Strategy A/B, its Stage-1 external research query defaults to `"India"` before downstream agents (`location_recommender`..`business_growth_optimizer`) query the resolved target country (`Japan`, `France`, `Indonesia`, etc.). Passing selected Strategy B `target_country` into Stage-1 `product_profiler` external research (while keeping product profiling target-neutral for Strategy A) is a clean future refinement.

---

## J. Verdict Summary

- **Domain Classification & Strategy A/B Routing (`12/12` Industries):** **PASS**
- **Cross-Domain Prevention & Evidence Honesty (`12/12` Scenarios):** **PASS**
- **Live Tavily External Research & Source Quality Classification (`657` sampled / `457` unique URLs):** **PASS**
- **AI Copilot 4-Category Verification (Post-Fix Live & Regression):** **PASS**
- **Full Backend (`344 passed`) & Frontend (`142 passed`, `0` lint errors, build ok) + Live Services:** **PASS**
