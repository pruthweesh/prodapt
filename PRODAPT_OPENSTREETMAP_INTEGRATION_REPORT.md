# PRODAPT — OpenStreetMap + Leaflet Integration Report

**Date:** 2026-12-04  
**Project Directory:** `C:\dev\prodapt`  
**Scope:** Real interactive OpenStreetMap (`leaflet` + `react-leaflet`) integration across Market Expansion location picking and results coordinate verification, policy-compliant OSM Nominatim reverse geocoding, city-accurate forward search, full regression validation, and live Chromium verification.

---

## 1. Existing Architecture Inspected

- **Frontend Map & Location Selection:** Inspected [`InteractiveLocationPicker.jsx`](file:///c:/dev/prodapt/frontend/src/components/map/InteractiveLocationPicker.jsx), [`GeoIntelligenceMap.jsx`](file:///c:/dev/prodapt/frontend/src/components/map/GeoIntelligenceMap.jsx), [`MarketExpansionPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/MarketExpansionPage.jsx), [`StrategyResultsView.jsx`](file:///c:/dev/prodapt/frontend/src/components/expansion/StrategyResultsView.jsx), [`LocationsPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/LocationsPage.jsx), [`main.jsx`](file:///c:/dev/prodapt/frontend/src/main.jsx), [`index.css`](file:///c:/dev/prodapt/frontend/src/index.css), [`package.json`](file:///c:/dev/prodapt/frontend/package.json), and [`frontend/.env.example`](file:///c:/dev/prodapt/frontend/.env.example). Previously, without `VITE_MAPBOX_ACCESS_TOKEN`, Step 3 rendered an offline SVG India coordinate overlay and Step 5 rendered a Mapbox-token-missing panel.
- **Backend Location Services & Config:** Inspected [`location_lookup_service.py`](file:///c:/dev/prodapt/backend/app/services/location_lookup_service.py), [`locations.py`](file:///c:/dev/prodapt/backend/app/api/locations.py), [`config.py`](file:///c:/dev/prodapt/backend/app/config/config.py), [`test_product_experience_upgrade.py`](file:///c:/dev/prodapt/backend/tests/test_product_experience_upgrade.py), and [`conftest.py`](file:///c:/dev/prodapt/backend/tests/conftest.py). Previously, forward search returned state-level centroid coordinates for all cities in a state, and `POST /api/locations/reverse` fell back solely to Indian state bounding boxes when Mapbox was unconfigured.

---

## 2. Existing Location Features Preserved

- Manual multi-field location entry (`country`, `state`, `district`, `city`, `area`)
- Curated Indian state/city forward location search (`GET /api/locations/search`) for Kerala, Coimbatore, Bengaluru, Madurai, Assam, etc.
- Multiple location selection, editing (`city`, `district`, `postal_code`), reordering (up/down), and removal
- Mandatory location toggle and lock behavior
- Strategy A (`DISCOVER_BEST_MARKETS`) preserving all `PREFERRED` locations alongside `AI_DISCOVERED` candidates (`backend/app/agents/location_recommender/agent.py`)
- Strategy B (`MANDATORY_TARGET_LOCATION`) preserving the exact mandatory target (`Guwahati, Assam`) and HTTP `422` validation on empty targets
- Existing 10-agent LangGraph pipeline and AI Copilot untouched in agent count and orchestration graph
- Previous 4 bug fixes verified intact (`location_recommender/agent.py`, `AppShell.jsx`, `StrategyResultsView.jsx`, `ProductProfilerPage.jsx`)

---

## 3. Dependencies Installed & Compatibility

Installed in `C:\dev\prodapt\frontend` (`npm install leaflet react-leaflet`, 0 vulnerabilities, full compatibility with React `^19.3.1` and Vite `^8.3.4`):
- `leaflet`: `^1.9.4`
- `react-leaflet`: `^5.0.0`

Leaflet base stylesheet imported once in [`main.jsx`](file:///c:/dev/prodapt/frontend/src/main.jsx): `import 'leaflet/dist/leaflet.css'`.

---

## 4. Files Created & Modified

### Created
- [`frontend/src/components/map/LocationMap.jsx`](file:///c:/dev/prodapt/frontend/src/components/map/LocationMap.jsx) — Reusable controlled React Leaflet OpenStreetMap component (`MapContainer`, `TileLayer`, `Marker`, `CircleMarker`, `Popup`, `useMapEvents`, `useMap`)
- [`frontend/src/test/LocationMap.test.jsx`](file:///c:/dev/prodapt/frontend/src/test/LocationMap.test.jsx) — Automated component unit test suite (`5` test cases)
- [`PRODAPT_OPENSTREETMAP_INTEGRATION_REPORT.md`](file:///c:/dev/prodapt/PRODAPT_OPENSTREETMAP_INTEGRATION_REPORT.md) — This report

### Modified
- [`frontend/package.json`](file:///c:/dev/prodapt/frontend/package.json) & [`frontend/package-lock.json`](file:///c:/dev/prodapt/frontend/package-lock.json) — Added `leaflet` and `react-leaflet`
- [`frontend/src/main.jsx`](file:///c:/dev/prodapt/frontend/src/main.jsx) — Imported `leaflet/dist/leaflet.css` once globally
- [`frontend/.env.example`](file:///c:/dev/prodapt/frontend/.env.example) — Documented optional `VITE_MAP_TILE_URL=https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`
- [`frontend/src/components/map/InteractiveLocationPicker.jsx`](file:///c:/dev/prodapt/frontend/src/components/map/InteractiveLocationPicker.jsx) — Replaced Mapbox/SVG map with live `<LocationMap>`, ID-based location operations, instant map-click selection + async reverse-geocoding enrichment, duplicate prevention, search auto-focus, empty-result & network fallback messaging
- [`frontend/src/components/expansion/StrategyResultsView.jsx`](file:///c:/dev/prodapt/frontend/src/components/expansion/StrategyResultsView.jsx) — Wired read-only `<LocationMap interactive={false} />` in Step 5 Geographic Verification when no Mapbox token is set; fixed `<Card action={...}>` prop so `"Open Expansion Playbook"` renders reliably in both Strategy A and Strategy B headers
- [`frontend/src/pages/MarketExpansionPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/MarketExpansionPage.jsx) — Fixed `<Card action={...}>` props on `"Guided Market Expansion"` and `"Analysis Progress"` cards
- [`frontend/src/pages/ProductProfilerPage.jsx`](file:///c:/dev/prodapt/frontend/src/pages/ProductProfilerPage.jsx) — Fixed remaining `<Card action={...}>` props on form, summary, and extraction review cards
- [`frontend/src/test/ProductExperienceUpgrade.test.jsx`](file:///c:/dev/prodapt/frontend/src/test/ProductExperienceUpgrade.test.jsx) — Updated picker test to verify real OpenStreetMap click selection & Nominatim enrichment flow
- [`backend/app/config/config.py`](file:///c:/dev/prodapt/backend/app/config/config.py) — Added `ENABLE_NOMINATIM_REVERSE_GEOCODING`, `NOMINATIM_BASE_URL`, `NOMINATIM_USER_AGENT`
- [`backend/app/services/location_lookup_service.py`](file:///c:/dev/prodapt/backend/app/services/location_lookup_service.py) — Added city-accurate coordinates in `INDIA_STATE_CATALOG` plus policy-compliant Nominatim reverse geocoding with bounded coordinate cache, 1 req/sec rate limiter, `User-Agent`, and honest `coordinate_retention` fallback
- [`backend/tests/conftest.py`](file:///c:/dev/prodapt/backend/tests/conftest.py) — Isolated automated tests from live outbound Nominatim (`ENABLE_NOMINATIM_REVERSE_GEOCODING=0` default in test fixture)
- [`backend/tests/test_product_experience_upgrade.py`](file:///c:/dev/prodapt/backend/tests/test_product_experience_upgrade.py) — Added verification for Coimbatore coordinates, invalid `422` coordinate bounds, Nominatim reverse geocoding + cache hit + `429` graceful fallback

---

## 5. Map Architecture & Tile Configuration

- **Initial Viewport:** Centered on India (`DEFAULT_INDIA_CENTER = [22.5937, 78.9629]`, `DEFAULT_INDIA_ZOOM = 5`), with `scrollWheelZoom`, drag/pan, zoom buttons, `"Fit All Markers"` bounds fitting, and `"India View"` reset control.
- **Asset Packaging:** Explicitly imports `marker-icon.png`, `marker-icon-2x.png`, and `marker-shadow.png` from `leaflet/dist/images/*` into `L.icon` so Vite production bundles resolve marker icons cleanly.
- **Controlled Props:** `LocationMap` receives `locations`, `selectedLocationId`, `focusCoordinates`, `onMapClick`, `onMarkerClick`, `onRemoveLocation`, `interactive`, and optional `tileUrl`—never duplicating parent location state.
- **Configurable Tile Server & Attribution:** Uses `import.meta.env.VITE_MAP_TILE_URL || 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'` with visible `'© OpenStreetMap contributors'` attribution and non-blocking `loading` / `tileerror` UI states. Uses public OSM standard tiles for low-volume development/demonstration only and allows swapping tile providers via environment variable without code changes.
- **CSS Layering:** Wrapped inside `relative isolate z-0` so Leaflet map panes never bleed over `AppShell`'s sticky top header or search dropdowns (`z-40`).

---

## 6. Search Integration & Reverse Geocoding

- **Forward Search (`GET /api/locations/search`):** Uses existing catalog search updated with city-level coordinates (`Bengaluru: 12.9716, 77.5946`, `Coimbatore: 11.0168, 76.9558`, `Madurai: 9.9252, 78.1198`, `Kochi: 9.9312, 76.2673`, `Guwahati: 26.1445, 91.7362`, etc.). Selecting any result adds it to state (with duplicate detection), highlights its marker, and calls `map.flyTo` to focus on the selected coordinates. Public Nominatim is **not** queried for autocomplete.
- **Reverse Geocoding (`POST /api/locations/reverse`):**
  - Authenticated endpoint (`get_current_user`), strict numeric coordinate bounds (`latitude` `-90..90`, `longitude` `-180..180`), no unrestricted URL proxy.
  - Enforces Nominatim Usage Policy: max **1 outbound request per second** via `_nominatim_lock`, explicit `User-Agent` header (`ProdaptMarketExpansion/1.0 (+https://openstreetmap.org)`), and an in-memory 24-hour LRU coordinate cache (`round(lat, 5), round(lon, 5)`, max `256` entries) preventing repeated calls for identical clicks.
  - **Live Verification:** Confirmed live HTTP `200` resolutions against public Nominatim (`(9.9312, 76.2673)` -> `"Kochi, Ernakulam, Kerala, India"`, `postal_code: "682507"`; `(12.9716, 77.5946)` -> `"Bengaluru, Bengaluru Urban, Karnataka, India"`), cache hit reuse, and graceful `coordinate_retention` fallback preserving 6-decimal coordinates on `429` or unreachable errors.

---

## 7. Verification & Regression Results

All automated checks below were re-executed after the final source edits:

| Suite / Check | Command & Scope | Result |
| :--- | :--- | :--- |
| **Backend Compile & Deps** | `.\.venv\Scripts\python.exe -m compileall -q app` & `pip check` | **PASS** (exit `0`, `No broken requirements found.`) |
| **Backend Test Suite** | `.\.venv\Scripts\python.exe -m pytest -q -ra` | **PASS** — **`300 passed`**, `941` warnings (`48.24s`) |
| **Frontend Test Suite** | `npm test -- --run` (Vitest) | **PASS** — **`13 test files, 132 tests passed`** (`9.62s`, includes `5` new `LocationMap` tests) |
| **Frontend Lint** | `npm run lint` (`oxlint`) | **PASS** — **`0 errors`**, `29` warnings (`58 files`, `140ms`) |
| **Frontend Production Build** | `npm run build` (`vite build`) | **PASS** — **`2334 modules transformed`**, built in `1.53s` (CSS `103.92 kB`, JS `2,663.32 kB`) |
| **Git Hygiene** | `git status --short` & `git diff --check` | **PASS** — exit `0`, changes unstaged and uncommitted |

### Live Browser Verification (`http://localhost:5173`, real Chromium)

Verified via live Chromium browser (`BROWSER_HOST_FACTS`: `visited_origins: http://localhost:5173`, `blocked_origins: none`, latest screenshot [final_step_66.png](file:///C:/Users/PRUTHWEESH/.gemini/antigravity/brain/1ae4f83e-4d24-49fb-96e3-751c7325146d/browser_evidence/d40d76fa-9b6f-4643-9ddc-d5babff26f8e/final_step_66.png)), zero console errors:

1. **Market Expansion & Live OSM Tiles:** `[data-testid="osm-leaflet-map"]` rendered immediately on Step 3 with **`8 / 8`** loaded `*.tile.openstreetmap.org` `<img>` tiles (`complete === true && naturalWidth > 0`, HTTP `200`, `0` failed tile requests) and visible `"Leaflet © OpenStreetMap contributors"` attribution — **PASS**.
2. **Zoom, Drag & Map Click + Live Nominatim:** Zoom-in shifted tiles (`z5` -> `z6`), mouse drag panned map transform (`translate3d(-67px, -45px, 0px)`), direct map click dropped a marker and `POST /api/locations/reverse` resolved HTTP `200` -> `Mohla-Manpur-Ambagarh Chowki, Chhattisgarh, India` (`20.737325, 80.714182`) — **PASS**.
3. **Search Focusing, Multiple Markers, Fit All & Manual Entry:** Searched `Coimbatore` and `Bengaluru` (incrementing to `3 pinned markers`, focusing map to `z10`), tested `Fit All Markers` and `India View`, added manual entry `Madurai, Tamil Nadu` (`4` candidate items), edited postal code, moved item up, opened `<Popup>` cleanly, and deleted `Coimbatore` (markers synchronized `3 -> 2`) — **PASS**.
4. **Strategy A & Strategy B Results + Playbook + OSM Results Map:**
   - Strategy A (`94d70c34-d165-44ba-b51d-0d254b919749`): Displayed both preferred markets (`#1 Kerala`, `#2 Tamil Nadu`) alongside AI-discovered (`#3 Telangana`, `#4 Maharashtra`) and rendered `[data-testid="strategy-results-osm-map"]` (`8 / 8` OSM tiles, `0` Mapbox warnings) — **PASS**.
   - Strategy B (`f2d032f7-4a0b-4ea9-ba07-8c3910fbaa2d`): Preserved mandatory `Assam` / `Guwahati`, rendered modification cards cleanly without empty colons, rendered `[data-testid="strategy-results-osm-map"]` (`8 / 8` OSM tiles), rendered `"Open Expansion Playbook"` button after fixing `<Card action={...}>` prop naming (`actions=` -> `action=`) and navigated cleanly to `/playbook?jobId=f2d032f7-4a0b-4ea9-ba07-8c3910fbaa2d` (17 sections) — **PASS**.
5. **Mobile Responsive (`390x844`):** Compact single-line header (`"Prodapt Workspace"`, `64px` high, `0` vertical overlap onto content below), stacked search/map/manual form with `4 / 4` loaded OSM tiles and `0` horizontal overflow — **PASS**.
6. **Temporary E2E Cleanup:** Removed temporary `osm_e2e_*` user (`1`), product (`1`), jobs (`2`), playbook (`1`), KB (`1`), KB docs (`4`), and scratch credentials (`preserved_users=1, remaining_test=0`).

---

## 8. Known Limitations & Local Setup

- **Public OSM Tile & Nominatim Usage Policy:** Standard public `tile.openstreetmap.org` tiles and `nominatim.openstreetmap.org` are configured strictly for low-volume local development/demonstration (`<= 1 req/sec` reverse geocoding, `User-Agent`, cached). Production deployments should configure `VITE_MAP_TILE_URL` to a dedicated/commercial or self-hosted OSM tile server and consider self-hosted Nominatim or Pelias.
- **Unmapped Manual Entries:** Manually typed cities/districts without map click or catalog coordinate match remain listed in Selected Candidate Locations (`latitude: null, longitude: null`) and are intentionally omitted from map pins rather than guessing coordinates.
- **Running Locally:**
  1. Start PostgreSQL/PostGIS and Redis (`docker compose up -d`).
  2. Start Backend & Celery in `C:\dev\prodapt\backend` (`uvicorn main:app --host 127.0.0.1 --port 8000` and `celery -A app.celery_app.celery worker --pool=solo --loglevel=info`).
  3. Start Frontend in `C:\dev\prodapt\frontend` (`npm run dev -- --host localhost --port 5173`), optionally setting `VITE_MAP_TILE_URL` in `frontend/.env.local`.
