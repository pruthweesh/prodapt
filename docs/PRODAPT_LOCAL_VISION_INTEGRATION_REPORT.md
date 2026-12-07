# Prodapt — Local AI Vision Integration, Hardware Evaluation & Multi-View Processing Report

**Document Status:** Verified Post-Implementation & Live Inference Report  
**Project Root:** `C:\dev\prodapt`  
**Target Host OS / Hardware:** Windows 11 (AMD64) · AMD Ryzen 7 7730U · 16 GB RAM  
**Local Vision Runtime:** Ollama `0.40.21` (`qwen3-vl:2b`, Q4_K_M, `D:\OllamaModels`)  

---

## 1. Executive Summary

Prodapt now includes a completely free, local-first AI Vision system powered by **Ollama (`0.40.21`)** and **Qwen3-VL 2B (`qwen3-vl:2b`)**, integrated alongside existing Gemini and Groq cloud vision providers behind a configurable provider priority chain (`VISION_PROVIDER_PRIORITY = ["ollama", "gemini", "groq"]`).

The local vision pipeline enables uploaded single-view and multi-view product images (such as 18-angle manufacturer composite sheets) to be segmented dynamically into individual view crops, analyzed sequentially within a 16 GB RAM envelope, cached per-view on disk via SHA-256 digests, retried selectively on failed panels only, and reconciled safely against uploaded product documents without ever overwriting authoritative document specifications or fabricating weight, dimensions, unit cost, or mineral authenticity.

Key verified outcomes:
- **Zero-quota local inference verified end-to-end** on the real Hengyuan marble guardian statue dataset (`18` cropped views from a `1312x1199` PNG grid): **`18/18` views succeeded** cold (`LOCAL_AI_GENERATED`, `2,179.62s`), and re-runs resolved from disk cache in **`1.12s`** (`CACHED_AI_GENERATED`, `18/18`).
- **Document integrity preserved 100%**: `Hengyuan.docx` extracted commercial fields (`base_price = 38000.0 CNY`, `wholesale_price = 26000.0 CNY`, `production_cost = 17430.0 CNY`, `origin_country = China`, `dimensions = 1,200 × 520 × 400 mm`, `weight = Approx. 380 kg`) remained completely untouched by visual inference.
- **Full post-edit regression suites passed**:
  - Backend (`pytest -q`): **`358 passed`** (`85.29s`, `0` failures) across all unit, integration, 10-agent, Copilot, Playbook, and 15 local-vision scenarios.
  - Frontend (`vitest run --run` / `npm run lint` / `npm run build`): **`17 test files / 146 tests passed`** (`27.72s`), **`0` lint errors**, production bundle built cleanly in **`5.96s`** (`2,336` modules).

---

## 2. Hardware Detection & Model Selection Rationale

### 2.1 Measured Host Specifications

Hardware inspection was conducted directly via Windows WMI/registry/memory counters and verified through `detect_hardware_profile()` in `backend/app/services/local_vision_service.py`:

| Component | Detected Value |
|---|---|
| System Model | Acer Aspire Lite AL15-41 |
| Operating System | Microsoft Windows 11 Home Single Language (`10.0.26300`, 64-bit AMD64) |
| CPU | AMD Ryzen 7 7730U with Radeon Graphics (`8` physical cores, `16` logical threads, `2000 MHz` max clock) |
| GPU | AMD Radeon (TM) Graphics (`PCI\VEN_1002&DEV_15E7`, Vega `gfx90c` integrated GPU) |
| GPU Memory & Driver | `512 MB` dedicated reported adapter RAM (`qwMemorySize_MB = 512`) + shared/unified RAM · Driver `31.0.21924.12002` |
| Graphics Runtimes | `vulkan-1.dll` present (`True`), `amdvlk64.dll` absent (`False`); official Windows ROCm does not support `gfx90c` APUs |
| System RAM | `15,708.1 MB` (`~15.34 GiB`) total · `~5.9–6.1 GiB` free before inference · `0.61 GiB` free immediately after cold inference |
| Primary Disk (`C:\`) | `200.67 GB` total · `29.9 GB` free prior to installation (`21.94 GB` post-install) |
| Secondary Disk (`D:\`) | `275.0 GB` total · `274.9 GB` free prior to installation (`273.14 GB` after model pull) |

### 2.2 Selected Model: `qwen3-vl:2b`

| Candidate Model | Approximate Disk Size | Approximate Runtime RAM | Suitability on 16 GB Windows (~5.9 GB free baseline) |
|---|---|---|---|
| **`qwen3-vl:2b` (Selected)** | **~1.9 GB** (`1,802 MB` in `D:\OllamaModels`) | **`~1.66 GiB` model + KV/runtime overhead (`size = 1,781,541,108` bytes)** | **Fits safely in free RAM alongside IDE/browser/backend without heavy swap thrashing** |
| `qwen3-vl:4b` | ~3.3 GB | ~6–8 GB total | High risk of OS paging / OOM alongside `~9–10 GB` baseline Windows usage |
| `qwen3-vl:8b` | ~6.2 GB | ~8–12 GB total | Exceeds safe available memory on 16 GB host; rejected |

Because `C:\` had limited headroom (`29.9 GB`), Ollama's model store was placed on **`D:\OllamaModels`** via persistent User environment variable `OLLAMA_MODELS=D:\OllamaModels`. No unsupported ROCm libraries were installed.

---

## 3. Ollama Installation & Execution Behavior

- **Installer Verification & Installation:** Downloaded official `OllamaSetup.exe` (`2,027,628,024` bytes), verified Windows Authenticode signature (`SigStatus = Valid`, signer `CN=Ollama Inc., O=Ollama Inc., L=Toronto, S=Ontario, C=CA`), and executed quiet per-user installation (`ExitCode = 0`) to `C:\Users\PRUTHWEESH\AppData\Local\Programs\Ollama\ollama.exe`.
- **Installed Version & Model:** Ollama `0.40.21` · pulled **`qwen3-vl:2b`** (`0635d9d857d4`, `2.1B` parameters, `Q4_K_M`, GGUF `qwen3vl` family).
- **Resource Guardrail Environment Variables:**
  - `OLLAMA_MODELS=D:\OllamaModels`
  - `OLLAMA_MAX_LOADED_MODELS=1`
  - `OLLAMA_NUM_PARALLEL=1`
  - `OLLAMA_HOST=127.0.0.1:11434`
- **GPU vs CPU Discovery Observation:** When started, Ollama `0.40.21` discovered the integrated GPU via Vulkan and logged:
  - `dropping integrated GPU; to enable, set OLLAMA_IGPU_ENABLE=1 id=0 library=Vulkan name=Vulkan0 description="AMD Radeon (TM) Graphics"`
  - `inference compute id=cpu library=cpu total="15.3 GiB" available="6.1 GiB"`
  - Live `/api/ps` confirmed `runner = "llamacpp"`, `size_vram = 0`, `context_length = 2048` (CPU execution). Observed token generation rate on Ryzen 7 7730U was **`~11.0–11.6 tokens/sec`**.

### Key Engineering Issue Resolved During Live Qwen3-VL Integration

During live testing of `qwen3-vl:2b` via Ollama `0.40.21`:
1. **Default `<think>` Token Exhaustion & Empty JSON:** Because `qwen3-vl:2b` carries thinking capability (`['completion', 'vision', 'tools', 'thinking']`), raw `/api/chat` requests either spent `45–90s` generating hidden `<think>` reasoning tokens (leaving `message.content` empty) or emitted empty `{}` against all-nullable Pydantic JSON schemas.
2. **Solution Implemented in [`local_vision_service.py`](file:///C:/dev/prodapt/backend/app/services/local_vision_service.py#L577-L690):**
   - Added `_OLLAMA_VISION_FORMAT_SCHEMA` specifying explicit `required` visual observation properties (`object_identity_and_category`, `shape_and_structure`, `material_appearance`, `surface_texture`, `colours_and_finishes`, `decorative_elements`, `cultural_or_artistic_features`, `model_interpretations`, `unknown_unverifiable_from_image`) so the model cannot short-circuit to `{}`.
   - For Qwen3 models, injected assistant prefill `{"role": "assistant", "content": "<think>\n\n</think>\n{"}` with concise instruction bounds (`Max 12 words per string field; max 3 short items per array`, `num_predict: 600`, `num_ctx: 2048`, `temperature: 0.1`) and non-empty observation validation (`has_signal` check).
   - Measured result on single panels: **`13.59s–16.30s`** per crop (`think_len = 0`, `reason = stop`, valid schema output).

---

## 4. Implemented System Architecture

### 4.1 Configuration ([`backend/app/config/config.py`](file:///C:/dev/prodapt/backend/app/config/config.py#L47-L58))

Added environment-backed settings:
- `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`)
- `OLLAMA_VISION_MODEL` (default `qwen3-vl:2b`)
- `OLLAMA_TIMEOUT_SECONDS` (default `120.0`, bounds `10.0–600.0`)
- `LOCAL_VISION_ENABLED` (default `True`)
- `LOCAL_VISION_VIEW_MAX_DIM` (default `672`, bounds `256–2048`)
- `LOCAL_VISION_MAX_VIEWS_PER_IMAGE` (default `18`, bounds `1–36`)
- `LOCAL_VISION_MAX_RETRIES` (default `1`, bounds `0–3`)
- `LOCAL_VISION_CACHE_ENABLED` (default `True`)
- `LOCAL_VISION_CACHE_DIR` (default `storage/vision_cache`)
- `VISION_PROVIDER_PRIORITY` (default `["ollama", "gemini", "groq"]`)

### 4.2 Local Vision Core ([`backend/app/services/local_vision_service.py`](file:///C:/dev/prodapt/backend/app/services/local_vision_service.py))

| Capability | Implementation Details |
|---|---|
| Hardware & Health Diagnostics | `detect_hardware_profile()` (300s TTL cache) + `check_ollama_health()` checking `/api/version`, `/api/tags`, `/api/ps`, `acceleration_mode`, and installed model matching |
| Dynamic Multi-View Segmentation | `detect_and_crop_views()` + `_detect_grid_cell_boxes()` scans horizontal & vertical luminance gradients with adaptive thresholds (`g_th = max(0.8, min(6.2, ...))`) to detect arbitrary `CxR` grids (tested cleanly on `2x2`, `3x2`, and `6x3` Hengyuan `18`-view sheets with zero hardcoded `18` assumption) and resizes crops cleanly within `LOCAL_VISION_VIEW_MAX_DIM` |
| Memory-Safe Sequential Lock | `_local_inference_lock` guarantees one active view inference at a time on 16 GB RAM systems |
| View-Level SHA-256 Disk Cache | Per-crop SHA-256 JSON cache in `storage/vision_cache/` keyed by version, model, asset role, and crop hash; bypassed cleanly when `LOCAL_VISION_ENABLED=false` |
| Selective Retry & Failure Isolation | Failed views are retried up to `LOCAL_VISION_MAX_RETRIES` without re-running already succeeded or cached views; explicit handling for corrupt images, unsupported formats, timeouts (`httpx.TimeoutException`), and memory allocation errors |
| Status Vocabulary | `LOCAL_AI_GENERATED`, `EXTERNAL_AI_GENERATED`, `CACHED_AI_GENERATED`, `PARTIAL_ANALYSIS`, `VISION_UNAVAILABLE`, `PROCESSING_FAILED` |

### 4.3 Consolidated Product Intelligence & API ([`backend/app/services/product_profile_service.py`](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py#L1310-L1436), [`backend/app/api/products.py`](file:///C:/dev/prodapt/backend/app/api/products.py), [`backend/app/llm.py`](file:///C:/dev/prodapt/backend/app/llm.py))

- **Provider Routing & Cooldowns:** `_extract_image_via_priority()` iterates `VISION_PROVIDER_PRIORITY`; when Ollama is unavailable/disabled, falls through cleanly to Gemini/Groq while `_is_provider_in_cooldown()` in `app/llm.py` skips quota-exhausted external providers.
- **Truthfulness & Document Precedence:** Image analysis output populates `image_intelligence` (`direct_visual_observations` / `visually_observed_attributes`, `model_interpretations`, `inferred_attributes`, `unverified_observations`, `visual_limitations`, `document_discrepancies`, `clarification_requests`) and **never overwrites** `MANUAL` or `DOCUMENT` commercial/specification values (`base_price`, `wholesale_price`, `production_cost`, `currency`, `origin_country`, `dimensions`, `weight`). `_reconcile_document_and_image_intelligence()` flags conflicts honestly instead of overwriting document truth.
- **New API Endpoints:**
  - `GET /api/products/vision/status`: reports readiness, `selected_model`, `installed_models`, `running_models`, `acceleration_mode`, `provider_priority`, and hardware metadata.
  - `POST /api/products/{product_id}/assets/images/reprocess`: safely re-runs vision extraction on uploaded images without wiping document extractions or manual edits.
- **Preserved Existing Systems:** All 10 expansion agents, LangGraph orchestration, External Research, Strategy A/B, Playbooks, PDF export, and AI Copilot remain intact and backwards-compatible.

### 4.4 Frontend Diagnostics UI ([`frontend/src/api/endpoints.js`](file:///C:/dev/prodapt/frontend/src/api/endpoints.js), [`frontend/src/pages/ProductProfilerPage.jsx`](file:///C:/dev/prodapt/frontend/src/pages/ProductProfilerPage.jsx))

- Added `getLocalVisionStatus` and `reprocessProductImages` API helpers and increased `extractProductProfile` timeout to `300000 ms` (`5 minutes`) for multi-view CPU runs.
- Added the `data-testid="image-intelligence-panel"` section inside Product Profiler displaying:
  - Uploaded image count, detected views, succeeded / partial / failed view counts
  - Active vision model (`qwen3-vl:2b`), provider (`ollama` / fallback), and processing status badge
  - Direct visual observations, unverified model interpretations/inferences, document-vs-image discrepancies, explicit visual limitations, and `Reprocess Images` control.

---

## 5. Live End-to-End Test: Hengyuan Marble Statue (18-View PNG + `.docx`)

Executed against real Ollama `0.40.21` (`qwen3-vl:2b`) using an isolated temporary SQLite database and real project assets (`Hengyuan.docx` + `55e9b4d887b6414b9f75c462ca926a6e.png`, `1312x1199`):

| Metric | Observed Result |
|---|---|
| Image Dimensions & Segmentation | `1312x1199` PNG -> **`18`** cropped panels (`views_detected = 18`) |
| Cold Run Status & Success Rate | **`LOCAL_AI_GENERATED`** · **`18/18` views succeeded** (`views_failed = 0`) |
| Cold Run Wall-Clock Duration | `2,179.62s` (~`36m 19s` across all 18 CPU panels including initial complex-view retries) |
| Warm Cache Re-Run | **`CACHED_AI_GENERATED`** · **`18/18` views** in **`1.12s`** |
| Model Runtime State (`/api/ps`) | `qwen3-vl:2b` (`2.1B`, `Q4_K_M`), `size = 1,781,541,108` bytes, `size_vram = 0`, `runner = llamacpp` |
| Host Memory After Inference | `total_ram_gb = 15.34`, `free_ram_gb = 0.61` (Ollama parent `36.7 MB` WorkingSet + child `llamacpp` model load) |
| Representative Panel Observations | Panel 1: `"statue"`, `"standing figure with a rectangular base"`, `"light-colored stone with visible veining"`, `["armored chest plate", "gold circular shoulder pads", "gold belt buckle", "gold staff top"]`<br>Panel 2: `"back view of a standing figure with a draped cloak, holding a staff"`, `"light beige or off-white marble with subtle veining"`<br>Panel 3: `"chainmail-like pattern on armor"`, `"gold-tipped staff"` |
| Truthfulness Guard Output | `visual_limitations` explicitly notes physical dimensions, unit weight, cost, wholesale/retail price, mineral purity, and cultural/historical authenticity cannot be verified from photos alone; `model_interpretations` separated cleanly into `unverified_observations` |
| Document Field Preservation | `base_price = 38000.0`, `wholesale_price = 26000.0`, `production_cost = 17430.0`, `currency = "CNY"`, `origin_country = "China"`, `dimensions = "1,200 × 520 × 400 mm (H × W × D)"`, `weight = "Approx. 380 kg total (marble approx. 345 kg; wood base 28 kg; metal and fittings 7 kg)"` |
| Document Discrepancies / Clarifications | `[]` / `[]` (image hints consistent; doc figures preserved unchanged) |

---

## 6. Post-Final-Edit Test Verification Summary

All automated verification ran **after** the final code edit (`local_vision_service.py`, `conftest.py`, `.gitignore`):

| Suite | Command | Result | Scope Covered |
|---|---|---|---|
| **Backend Full Suite** | `.\.venv\Scripts\python.exe -m pytest -q` | **`358 passed`** (`85.29s`, `0` failures) | All pre-existing tests (API, auth, DB, RAG, 10 agents, LangGraph orchestration, Playwright/Playbook/PDF, Copilot, security, Hengyuan statute upgrade) + 7 new test functions in [`test_local_vision_service.py`](file:///C:/dev/prodapt/backend/tests/test_local_vision_service.py) covering scenarios 1–15 |
| **Frontend Unit & Component Tests** | `npm test -- --run` | **`17 test files / 146 tests passed`** (`27.72s`) | All UI components + new [`LocalVisionUI.test.jsx`](file:///C:/dev/prodapt/frontend/src/test/LocalVisionUI.test.jsx) |
| **Frontend Linter** | `npm run lint` | **`0 errors`** (`33` pre-existing warnings across `64` files) | Complete React frontend codebase |
| **Frontend Production Build** | `npm run build` | **`built in 5.96s`** (`2,336` modules) | Vite production bundle generation |

### Backend Local Vision Scenarios Verified (`tests/test_local_vision_service.py`)
1. Ollama unavailable, model missing, and healthy readiness (`/api/products/vision/status`).
2. Single-image local analysis & deterministic SHA-256 disk cache hit (`CACHED_AI_GENERATED`).
3. Multiple uploaded images & non-18 multi-view adaptive grid cropping (`3x2` synthetic -> `6` views + real Hengyuan PNG -> dynamic multi-view segmentation).
4. Corrupt file rejection (`PROCESSING_FAILED`) and unsupported file format rejection.
5. Memory-error/OOM handling, per-view HTTP timeout handling, and selective retry of failed views only (never re-running succeeded views -> `PARTIAL_ANALYSIS` or recovered `LOCAL_AI_GENERATED`).
6. Document vs. image discrepancy flagging while preserving document-extracted truth.
7. Provider priority fallback (`ollama` -> `gemini`/`groq` when local unavailable) and total unavailability (`VISION_UNAVAILABLE` without fabricated observations).

---

## 7. Changed Files Inventory

- Backend configuration & LLM cooldowns:
  - [`backend/app/config/config.py`](file:///C:/dev/prodapt/backend/app/config/config.py)
  - [`backend/app/llm.py`](file:///C:/dev/prodapt/backend/app/llm.py)
- Local vision service, consolidation & API:
  - [`backend/app/services/local_vision_service.py`](file:///C:/dev/prodapt/backend/app/services/local_vision_service.py)
  - [`backend/app/services/product_profile_service.py`](file:///C:/dev/prodapt/backend/app/services/product_profile_service.py)
  - [`backend/app/api/products.py`](file:///C:/dev/prodapt/backend/app/api/products.py)
- Frontend API & Image Intelligence panel:
  - [`frontend/src/api/endpoints.js`](file:///C:/dev/prodapt/frontend/src/api/endpoints.js)
  - [`frontend/src/pages/ProductProfilerPage.jsx`](file:///C:/dev/prodapt/frontend/src/pages/ProductProfilerPage.jsx)
- Tests & repository hygiene:
  - [`backend/tests/conftest.py`](file:///C:/dev/prodapt/backend/tests/conftest.py)
  - [`backend/tests/test_local_vision_service.py`](file:///C:/dev/prodapt/backend/tests/test_local_vision_service.py)
  - [`frontend/src/test/LocalVisionUI.test.jsx`](file:///C:/dev/prodapt/frontend/src/test/LocalVisionUI.test.jsx)
  - [`.gitignore`](file:///C:/dev/prodapt/.gitignore)
- Report:
  - [`docs/PRODAPT_LOCAL_VISION_INTEGRATION_REPORT.md`](file:///C:/dev/prodapt/docs/PRODAPT_LOCAL_VISION_INTEGRATION_REPORT.md)

---

## 8. Known Limitations & Optional Future Improvements

1. **CPU Inference Latency on Large Multi-View Contact Sheets:** On AMD Ryzen 7 7730U CPU (`~11.5 t/s`), analyzing 18 distinct views cold takes multiple minutes (`2,179.62s` when initial views trigger retries; subsequent runs take `1.12s` via disk cache). While frontend extraction timeout was raised to `300s`, production deployments with many-panel sheets can optionally move multi-view extraction into a background task/job polling endpoint or test `OLLAMA_IGPU_ENABLE=1` to evaluate whether AMD Radeon Vega Vulkan acceleration improves throughput cleanly without system memory instability.
2. **Memory Margin:** With `qwen3-vl:2b` loaded on CPU (`~1.66 GiB`), free RAM dropped to `0.61 GiB` under load. Operators should keep `OLLAMA_MAX_LOADED_MODELS=1` and `OLLAMA_NUM_PARALLEL=1` on 16 GB Windows machines and close unnecessary memory-heavy browser tabs before cold multi-view runs.
