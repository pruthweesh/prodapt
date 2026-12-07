"""Location search, policy-compliant OSM Nominatim reverse geocoding, and India boundary fallback."""

from __future__ import annotations

from collections import OrderedDict
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..config.config import settings

logger = logging.getLogger(__name__)

# Reference administrative centers & approximate bounding boxes for India MVP + expanded states.
# Cities carry their own coordinates so forward search focuses the map on the exact selected city.
INDIA_STATE_CATALOG: List[Dict[str, Any]] = [
    {
        "state": "Karnataka",
        "country": "India",
        "lat": 12.9716,
        "lon": 77.5946,
        "bbox": (11.5, 18.5, 74.0, 78.6),
        "cities": [
            {"name": "Bengaluru", "lat": 12.9716, "lon": 77.5946},
            {"name": "Mysuru", "lat": 12.2958, "lon": 76.6394},
            {"name": "Hubballi", "lat": 15.3647, "lon": 75.1240},
            {"name": "Mangaluru", "lat": 12.9141, "lon": 74.8560},
        ],
    },
    {
        "state": "Kerala",
        "country": "India",
        "lat": 9.9312,
        "lon": 76.2673,
        "bbox": (8.2, 12.8, 74.8, 77.4),
        "cities": [
            {"name": "Kochi", "lat": 9.9312, "lon": 76.2673},
            {"name": "Thiruvananthapuram", "lat": 8.5241, "lon": 76.9366},
            {"name": "Kozhikode", "lat": 11.2588, "lon": 75.7804},
            {"name": "Thrissur", "lat": 10.5276, "lon": 76.2144},
        ],
    },
    {
        "state": "Telangana",
        "country": "India",
        "lat": 17.3850,
        "lon": 78.4867,
        "bbox": (15.8, 19.9, 77.2, 81.3),
        "cities": [
            {"name": "Hyderabad", "lat": 17.3850, "lon": 78.4867},
            {"name": "Warangal", "lat": 17.9689, "lon": 79.5941},
            {"name": "Nizamabad", "lat": 18.6725, "lon": 78.0941},
            {"name": "Karimnagar", "lat": 18.4386, "lon": 79.1288},
        ],
    },
    {
        "state": "Tamil Nadu",
        "country": "India",
        "lat": 13.0827,
        "lon": 80.2707,
        "bbox": (8.0, 13.6, 76.2, 80.4),
        "cities": [
            {"name": "Chennai", "lat": 13.0827, "lon": 80.2707},
            {"name": "Coimbatore", "lat": 11.0168, "lon": 76.9558},
            {"name": "Madurai", "lat": 9.9252, "lon": 78.1198},
            {"name": "Salem", "lat": 11.6643, "lon": 78.1460},
        ],
    },
    {
        "state": "Maharashtra",
        "country": "India",
        "lat": 19.0760,
        "lon": 72.8777,
        "bbox": (15.6, 22.1, 72.6, 80.9),
        "cities": [
            {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777},
            {"name": "Pune", "lat": 18.5204, "lon": 73.8567},
            {"name": "Nagpur", "lat": 21.1458, "lon": 79.0882},
            {"name": "Nashik", "lat": 19.9975, "lon": 73.7898},
        ],
    },
    {
        "state": "Delhi",
        "country": "India",
        "lat": 28.6139,
        "lon": 77.2090,
        "bbox": (28.4, 28.9, 76.8, 77.4),
        "cities": [
            {"name": "New Delhi", "lat": 28.6139, "lon": 77.2090},
            {"name": "South Delhi", "lat": 28.5273, "lon": 77.2177},
            {"name": "Dwarka", "lat": 28.5921, "lon": 77.0460},
        ],
    },
    {
        "state": "Gujarat",
        "country": "India",
        "lat": 23.0225,
        "lon": 72.5714,
        "bbox": (20.1, 24.7, 68.1, 74.5),
        "cities": [
            {"name": "Ahmedabad", "lat": 23.0225, "lon": 72.5714},
            {"name": "Surat", "lat": 21.1702, "lon": 72.8311},
            {"name": "Vadodara", "lat": 22.3072, "lon": 73.1812},
            {"name": "Rajkot", "lat": 22.3039, "lon": 70.8022},
        ],
    },
    {
        "state": "West Bengal",
        "country": "India",
        "lat": 22.5726,
        "lon": 88.3639,
        "bbox": (21.5, 27.2, 85.8, 89.9),
        "cities": [
            {"name": "Kolkata", "lat": 22.5726, "lon": 88.3639},
            {"name": "Siliguri", "lat": 26.7271, "lon": 88.3953},
            {"name": "Howrah", "lat": 22.5958, "lon": 88.2636},
            {"name": "Durgapur", "lat": 23.5204, "lon": 87.3119},
        ],
    },
    {
        "state": "Uttar Pradesh",
        "country": "India",
        "lat": 26.8467,
        "lon": 80.9462,
        "bbox": (23.8, 30.4, 77.0, 84.6),
        "cities": [
            {"name": "Lucknow", "lat": 26.8467, "lon": 80.9462},
            {"name": "Noida", "lat": 28.5355, "lon": 77.3910},
            {"name": "Kanpur", "lat": 26.4499, "lon": 80.3319},
            {"name": "Varanasi", "lat": 25.3176, "lon": 82.9739},
        ],
    },
    {
        "state": "Rajasthan",
        "country": "India",
        "lat": 26.9124,
        "lon": 75.7873,
        "bbox": (23.0, 30.2, 69.5, 78.3),
        "cities": [
            {"name": "Jaipur", "lat": 26.9124, "lon": 75.7873},
            {"name": "Udaipur", "lat": 24.5854, "lon": 73.7125},
            {"name": "Jodhpur", "lat": 26.2389, "lon": 73.0243},
            {"name": "Kota", "lat": 25.2138, "lon": 75.8648},
        ],
    },
    {
        "state": "Punjab",
        "country": "India",
        "lat": 30.9010,
        "lon": 75.8573,
        "bbox": (29.5, 32.5, 73.8, 76.9),
        "cities": [
            {"name": "Chandigarh", "lat": 30.7333, "lon": 76.7794},
            {"name": "Ludhiana", "lat": 30.9010, "lon": 75.8573},
            {"name": "Amritsar", "lat": 31.6340, "lon": 74.8723},
            {"name": "Jalandhar", "lat": 31.3260, "lon": 75.5762},
        ],
    },
    {
        "state": "Himachal Pradesh",
        "country": "India",
        "lat": 31.1048,
        "lon": 77.1734,
        "bbox": (30.3, 33.2, 75.6, 79.0),
        "cities": [
            {"name": "Shimla", "lat": 31.1048, "lon": 77.1734},
            {"name": "Manali", "lat": 32.2432, "lon": 77.1892},
            {"name": "Dharamshala", "lat": 32.2190, "lon": 76.3234},
        ],
    },
    {
        "state": "Haryana",
        "country": "India",
        "lat": 28.4595,
        "lon": 77.0266,
        "bbox": (27.6, 30.9, 74.4, 77.6),
        "cities": [
            {"name": "Gurugram", "lat": 28.4595, "lon": 77.0266},
            {"name": "Faridabad", "lat": 28.4089, "lon": 77.3178},
            {"name": "Panipat", "lat": 29.3909, "lon": 76.9635},
        ],
    },
    {
        "state": "Madhya Pradesh",
        "country": "India",
        "lat": 22.7196,
        "lon": 75.8577,
        "bbox": (21.1, 26.9, 74.0, 82.8),
        "cities": [
            {"name": "Indore", "lat": 22.7196, "lon": 75.8577},
            {"name": "Bhopal", "lat": 23.2599, "lon": 77.4126},
            {"name": "Gwalior", "lat": 26.2183, "lon": 78.1828},
            {"name": "Jabalpur", "lat": 23.1815, "lon": 79.9864},
        ],
    },
    {
        "state": "Andhra Pradesh",
        "country": "India",
        "lat": 17.6868,
        "lon": 83.2185,
        "bbox": (12.6, 19.1, 76.7, 84.8),
        "cities": [
            {"name": "Visakhapatnam", "lat": 17.6868, "lon": 83.2185},
            {"name": "Vijayawada", "lat": 16.5062, "lon": 80.6480},
            {"name": "Tirupati", "lat": 13.6288, "lon": 79.4192},
        ],
    },
    {
        "state": "Odisha",
        "country": "India",
        "lat": 20.2961,
        "lon": 85.8245,
        "bbox": (17.8, 22.6, 81.4, 87.5),
        "cities": [
            {"name": "Bhubaneswar", "lat": 20.2961, "lon": 85.8245},
            {"name": "Cuttack", "lat": 20.4625, "lon": 85.8830},
            {"name": "Rourkela", "lat": 22.2604, "lon": 84.8536},
        ],
    },
    {
        "state": "Assam",
        "country": "India",
        "lat": 26.1445,
        "lon": 91.7362,
        "bbox": (24.1, 28.0, 89.7, 96.0),
        "cities": [
            {"name": "Guwahati", "lat": 26.1445, "lon": 91.7362},
            {"name": "Silchar", "lat": 24.8333, "lon": 92.7789},
            {"name": "Dibrugarh", "lat": 27.4728, "lon": 94.9120},
        ],
    },
    {
        "state": "Goa",
        "country": "India",
        "lat": 15.4909,
        "lon": 73.8278,
        "bbox": (14.8, 15.8, 73.6, 74.4),
        "cities": [
            {"name": "Panaji", "lat": 15.4909, "lon": 73.8278},
            {"name": "Margao", "lat": 15.2832, "lon": 73.9862},
            {"name": "Vasco da Gama", "lat": 15.3982, "lon": 73.8113},
        ],
    },
    {
        "state": "Bihar",
        "country": "India",
        "lat": 25.5941,
        "lon": 85.1376,
        "bbox": (24.3, 27.5, 83.3, 88.3),
        "cities": [
            {"name": "Patna", "lat": 25.5941, "lon": 85.1376},
            {"name": "Gaya", "lat": 24.7914, "lon": 85.0002},
            {"name": "Muzaffarpur", "lat": 26.1209, "lon": 85.3647},
        ],
    },
]

INTERNATIONAL_LOCATION_CATALOG: List[Dict[str, Any]] = [
    {"country": "Singapore", "state": None, "lat": 1.3521, "lon": 103.8198, "cities": [{"name": "Singapore", "lat": 1.3521, "lon": 103.8198}]},
    {"country": "Japan", "state": "Tokyo", "lat": 35.6762, "lon": 139.6503, "cities": [{"name": "Tokyo", "lat": 35.6762, "lon": 139.6503}, {"name": "Yokohama", "lat": 35.4437, "lon": 139.6380}]},
    {"country": "Japan", "state": "Osaka", "lat": 34.6937, "lon": 135.5023, "cities": [{"name": "Osaka", "lat": 34.6937, "lon": 135.5023}, {"name": "Kyoto", "lat": 35.0116, "lon": 135.7681}]},
    {"country": "United States", "state": "New York", "lat": 40.7128, "lon": -74.0060, "cities": [{"name": "New York", "lat": 40.7128, "lon": -74.0060}]},
    {"country": "United States", "state": "California", "lat": 34.0522, "lon": -118.2437, "cities": [{"name": "Los Angeles", "lat": 34.0522, "lon": -118.2437}, {"name": "San Francisco", "lat": 37.7749, "lon": -122.4194}]},
    {"country": "United Kingdom", "state": "England", "lat": 51.5072, "lon": -0.1276, "cities": [{"name": "London", "lat": 51.5072, "lon": -0.1276}, {"name": "Manchester", "lat": 53.4808, "lon": -2.2426}]},
    {"country": "Germany", "state": "Berlin", "lat": 52.5200, "lon": 13.4050, "cities": [{"name": "Berlin", "lat": 52.5200, "lon": 13.4050}, {"name": "Munich", "lat": 48.1351, "lon": 11.5820}, {"name": "Hamburg", "lat": 53.5511, "lon": 9.9937}]},
    {"country": "France", "state": "Ile-de-France", "lat": 48.8566, "lon": 2.3522, "cities": [{"name": "Paris", "lat": 48.8566, "lon": 2.3522}]},
    {"country": "France", "state": "Auvergne-Rhone-Alpes", "lat": 45.7640, "lon": 4.8357, "cities": [{"name": "Lyon", "lat": 45.7640, "lon": 4.8357}, {"name": "Marseille", "lat": 43.2965, "lon": 5.3698}]},
    {"country": "United Arab Emirates", "state": "Dubai", "lat": 25.2048, "lon": 55.2708, "cities": [{"name": "Dubai", "lat": 25.2048, "lon": 55.2708}, {"name": "Abu Dhabi", "lat": 24.4539, "lon": 54.3773}]},
    {"country": "Indonesia", "state": "DKI Jakarta", "lat": -6.2088, "lon": 106.8456, "cities": [{"name": "Jakarta", "lat": -6.2088, "lon": 106.8456}, {"name": "Bandung", "lat": -6.9175, "lon": 107.6191}]},
    {"country": "Indonesia", "state": "East Java", "lat": -7.2575, "lon": 112.7521, "cities": [{"name": "Surabaya", "lat": -7.2575, "lon": 112.7521}, {"name": "Denpasar", "lat": -8.6705, "lon": 115.2126}]},
    {"country": "Vietnam", "state": "Ho Chi Minh", "lat": 10.8231, "lon": 106.6297, "cities": [{"name": "Ho Chi Minh City", "lat": 10.8231, "lon": 106.6297}, {"name": "Hanoi", "lat": 21.0285, "lon": 105.8542}]},
    {"country": "Thailand", "state": "Bangkok", "lat": 13.7563, "lon": 100.5018, "cities": [{"name": "Bangkok", "lat": 13.7563, "lon": 100.5018}, {"name": "Chiang Mai", "lat": 18.7883, "lon": 98.9853}]},
    {"country": "Malaysia", "state": "Kuala Lumpur", "lat": 3.1390, "lon": 101.6869, "cities": [{"name": "Kuala Lumpur", "lat": 3.1390, "lon": 101.6869}, {"name": "Penang", "lat": 5.4141, "lon": 100.3288}]},
    {"country": "South Korea", "state": "Seoul", "lat": 37.5665, "lon": 126.9780, "cities": [{"name": "Seoul", "lat": 37.5665, "lon": 126.9780}, {"name": "Busan", "lat": 35.1796, "lon": 129.0756}]},
    {"country": "Taiwan", "state": "Taipei", "lat": 25.0330, "lon": 121.5654, "cities": [{"name": "Taipei", "lat": 25.0330, "lon": 121.5654}, {"name": "Taichung", "lat": 24.1477, "lon": 120.6736}]},
    {"country": "Hong Kong", "state": "Hong Kong", "lat": 22.3193, "lon": 114.1694, "cities": [{"name": "Hong Kong", "lat": 22.3193, "lon": 114.1694}]},
    {"country": "Australia", "state": "New South Wales", "lat": -33.8688, "lon": 151.2093, "cities": [{"name": "Sydney", "lat": -33.8688, "lon": 151.2093}]},
    {"country": "Australia", "state": "Victoria", "lat": -37.8136, "lon": 144.9631, "cities": [{"name": "Melbourne", "lat": -37.8136, "lon": 144.9631}, {"name": "Brisbane", "lat": -27.4698, "lon": 153.0251}]},
    {"country": "Brazil", "state": "Sao Paulo", "lat": -23.5505, "lon": -46.6333, "cities": [{"name": "Sao Paulo", "lat": -23.5505, "lon": -46.6333}, {"name": "Rio de Janeiro", "lat": -22.9068, "lon": -43.1729}]},
    {"country": "South Africa", "state": "Gauteng", "lat": -26.2041, "lon": 28.0473, "cities": [{"name": "Johannesburg", "lat": -26.2041, "lon": 28.0473}, {"name": "Pretoria", "lat": -25.7479, "lon": 28.2293}]},
    {"country": "South Africa", "state": "Western Cape", "lat": -33.9249, "lon": 18.4241, "cities": [{"name": "Cape Town", "lat": -33.9249, "lon": 18.4241}, {"name": "Durban", "lat": -29.8587, "lon": 31.0218}]},
    {"country": "Canada", "state": "Ontario", "lat": 43.6532, "lon": -79.3832, "cities": [{"name": "Toronto", "lat": 43.6532, "lon": -79.3832}, {"name": "Vancouver", "lat": 49.2827, "lon": -123.1207}]},
    {"country": "Netherlands", "state": "North Holland", "lat": 52.3676, "lon": 4.9041, "cities": [{"name": "Amsterdam", "lat": 52.3676, "lon": 4.9041}, {"name": "Rotterdam", "lat": 51.9244, "lon": 4.4777}]},
    {"country": "Italy", "state": "Lombardy", "lat": 45.4642, "lon": 9.1900, "cities": [{"name": "Milan", "lat": 45.4642, "lon": 9.1900}, {"name": "Rome", "lat": 41.9028, "lon": 12.4964}]},
    {"country": "China", "state": "Fujian", "lat": 24.4798, "lon": 118.0894, "cities": [{"name": "Shanghai", "lat": 31.2304, "lon": 121.4737}, {"name": "Xiamen", "lat": 24.4798, "lon": 118.0894}, {"name": "Beijing", "lat": 39.9042, "lon": 116.4074}]},
]

# Thread-safe Nominatim rate limiter (<= 1 req/sec) and coordinate/forward response caches
_nominatim_lock = threading.Lock()
_last_nominatim_call_ts: float = 0.0
_nominatim_cache: "OrderedDict[Tuple[float, float], Tuple[float, Dict[str, Any]]]" = OrderedDict()
_forward_nominatim_cache: "OrderedDict[Tuple[str, int], Tuple[float, Dict[str, Any]]]" = OrderedDict()
_NOMINATIM_CACHE_MAX = 256
_NOMINATIM_CACHE_TTL_SECONDS = 86400.0


def reset_reverse_geocode_cache() -> None:
    """Clear in-memory Nominatim coordinate & search caches (primarily for automated tests)."""
    global _last_nominatim_call_ts
    with _nominatim_lock:
        _nominatim_cache.clear()
        _forward_nominatim_cache.clear()
        _last_nominatim_call_ts = 0.0


def _mapbox_token() -> Optional[str]:
    tok = (os.getenv("MAPBOX_ACCESS_TOKEN") or os.getenv("VITE_MAPBOX_ACCESS_TOKEN") or "").strip()
    return tok or None


def _is_nominatim_enabled() -> bool:
    raw = os.getenv("ENABLE_NOMINATIM_REVERSE_GEOCODING")
    if raw is not None:
        return raw.strip().lower() not in {"0", "false", "no", "off"}
    return bool(settings.ENABLE_NOMINATIM_REVERSE_GEOCODING)


def _forward_via_nominatim(query: str, *, limit: int = 5) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Query OSM Nominatim forward search globally with caching, throttling, hierarchy parsing, and warnings."""
    global _last_nominatim_call_ts
    if not _is_nominatim_enabled() or not query or len(query.strip()) < 3:
        return [], []
    norm_q = " ".join(query.strip().lower().split())
    cache_key = (norm_q, int(limit))
    with _nominatim_lock:
        hit = _forward_nominatim_cache.get(cache_key)
        if hit is not None:
            ts, cached_res = hit
            if time.monotonic() - ts < _NOMINATIM_CACHE_TTL_SECONDS:
                _forward_nominatim_cache.move_to_end(cache_key)
                return list(cached_res.get("results") or []), list(cached_res.get("warnings") or [])
            _forward_nominatim_cache.pop(cache_key, None)

        now = time.monotonic()
        elapsed = now - _last_nominatim_call_ts
        if _last_nominatim_call_ts > 0.0 and elapsed < 1.05:
            time.sleep(1.05 - elapsed)
        _last_nominatim_call_ts = time.monotonic()
        base_url = (os.getenv("NOMINATIM_BASE_URL") or settings.NOMINATIM_BASE_URL).rstrip("/")
        user_agent = os.getenv("NOMINATIM_USER_AGENT") or settings.NOMINATIM_USER_AGENT
        warn_msg: Optional[str] = None
        rows: Any = []
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(
                    f"{base_url}/search",
                    params={
                        "q": query.strip(),
                        "format": "jsonv2",
                        "addressdetails": 1,
                        "limit": limit,
                    },
                    headers={"User-Agent": user_agent, "Accept-Language": "en"},
                )
            if resp.status_code == 429:
                warn_msg = "Nominatim forward search rate-limited (HTTP 429); using catalog fallback."
            elif resp.status_code != 200:
                warn_msg = f"Nominatim forward search returned HTTP {resp.status_code}; using catalog fallback."
            else:
                rows = resp.json()
                if not isinstance(rows, list):
                    rows = []
        except Exception as exc:
            warn_msg = f"Nominatim forward search failed ({type(exc).__name__}); using catalog fallback."
            rows = []

    if warn_msg:
        return [], [warn_msg]

    out: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        addr = row.get("address") if isinstance(row.get("address"), dict) else {}
        country = addr.get("country")
        state = (
            addr.get("state")
            or addr.get("province")
            or addr.get("region")
            or addr.get("ISO3166-2-lvl4")
        )
        district = addr.get("state_district") or addr.get("county") or addr.get("district") or addr.get("department")
        city = (
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
            or addr.get("city_district")
            or addr.get("suburb")
        )
        try:
            lat_f = float(row.get("lat"))
            lon_f = float(row.get("lon"))
        except (TypeError, ValueError):
            continue
        label = ", ".join(p for p in (city, state, country) if p) or str(row.get("display_name") or query)[:160]
        importance = row.get("importance")
        ambig_item = bool(isinstance(importance, (int, float)) and importance < 0.25)
        out.append(
            {
                "label": label[:255],
                "country": country,
                "state": state,
                "district": district,
                "city": city,
                "latitude": round(lat_f, 6),
                "longitude": round(lon_f, 6),
                "importance": importance,
                "ambiguous": ambig_item,
                "source": "nominatim_search",
            }
        )
    if len(out) > 1 and len({(o.get("country"), o.get("state")) for o in out}) > 1:
        warnings.append(f"Multiple distinct administrative regions matched '{query}'; confirm intended destination.")
    elif not out:
        warnings.append(f"No live geocoding matches found for '{query}'.")
    with _nominatim_lock:
        _forward_nominatim_cache[cache_key] = (time.monotonic(), {"results": out, "warnings": warnings})
        while len(_forward_nominatim_cache) > _NOMINATIM_CACHE_MAX:
            _forward_nominatim_cache.popitem(last=False)
    return out, warnings


def search_locations(query: str, *, limit: int = 8) -> Dict[str, Any]:
    """Search Indian states/cities and international markets worldwide (with optional OSM Nominatim fallback)."""
    cleaned = (query or "").strip().lower()
    matches: List[Dict[str, Any]] = []

    for entry in INDIA_STATE_CATALOG:
        st = entry["state"]
        if not cleaned or cleaned in st.lower() or cleaned == "india":
            first_city = entry["cities"][0]["name"] if entry["cities"] else None
            matches.append(
                {
                    "label": f"{st}, {entry['country']}",
                    "country": entry["country"],
                    "state": st,
                    "district": None,
                    "city": first_city,
                    "latitude": entry["lat"],
                    "longitude": entry["lon"],
                    "source": "catalog",
                }
            )
        for city_obj in entry["cities"]:
            city_name = city_obj["name"]
            if not cleaned or cleaned in city_name.lower() or cleaned in st.lower():
                matches.append(
                    {
                        "label": f"{city_name}, {st}, {entry['country']}",
                        "country": entry["country"],
                        "state": st,
                        "district": city_name,
                        "city": city_name,
                        "latitude": city_obj["lat"],
                        "longitude": city_obj["lon"],
                        "source": "catalog",
                    }
                )

    for entry in INTERNATIONAL_LOCATION_CATALOG:
        country = entry["country"]
        st = entry.get("state")
        if not cleaned or cleaned in country.lower() or (st and cleaned in str(st).lower()):
            first_city = entry["cities"][0]["name"] if entry["cities"] else None
            matches.append(
                {
                    "label": country if not first_city else f"{first_city}, {country}",
                    "country": country,
                    "state": st or first_city,
                    "district": None,
                    "city": first_city,
                    "latitude": entry["lat"],
                    "longitude": entry["lon"],
                    "source": "global_catalog",
                }
            )
        for city_obj in entry["cities"]:
            city_name = city_obj["name"]
            if not cleaned or cleaned in city_name.lower() or cleaned in country.lower():
                matches.append(
                    {
                        "label": f"{city_name}, {country}",
                        "country": country,
                        "state": st or city_name,
                        "district": None,
                        "city": city_name,
                        "latitude": city_obj["lat"],
                        "longitude": city_obj["lon"],
                        "source": "global_catalog",
                    }
                )

    provider = "catalog"
    warnings: List[str] = []
    if cleaned and len(matches) < 3 and len(cleaned) >= 3:
        nom_hits, nom_warns = _forward_via_nominatim(query, limit=limit)
        warnings.extend(nom_warns)
        if nom_hits:
            matches.extend(nom_hits)
            provider = "catalog+nominatim"

    deduped: List[Dict[str, Any]] = []
    seen = set()
    for item in matches:
        key = item["label"].lower()
        if key not in seen:
            seen.add(key)
            deduped.append(item)
        if len(deduped) >= limit:
            break

    ambiguous = len(deduped) > 1 and len({(m.get("country"), m.get("state")) for m in deduped}) > 1
    return {
        "query": query,
        "provider": provider,
        "ambiguous": ambiguous,
        "warnings": list(dict.fromkeys(warnings)),
        "results": deduped,
    }


def _extract_mapbox_context(feature: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    country = state = district = city = None
    place_types = feature.get("place_type") or []
    text_val = feature.get("text")
    if "place" in place_types or "locality" in place_types:
        city = text_val
    if "district" in place_types:
        district = text_val
    if "region" in place_types:
        state = text_val
    if "country" in place_types:
        country = text_val
    for ctx in feature.get("context") or []:
        cid = str(ctx.get("id") or "")
        val = ctx.get("text")
        if cid.startswith("place.") and not city:
            city = val
        elif cid.startswith("district.") and not district:
            district = val
        elif cid.startswith("region.") and not state:
            state = val
        elif cid.startswith("country.") and not country:
            country = val
    return country, state, district, city


def _reverse_via_nominatim(latitude: float, longitude: float) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Query OpenStreetMap Nominatim in compliance with usage policy (max 1 req/sec, cached, User-Agent)."""
    global _last_nominatim_call_ts
    if not _is_nominatim_enabled():
        return None, None

    cache_key = (round(latitude, 5), round(longitude, 5))
    now = time.monotonic()

    with _nominatim_lock:
        cached = _nominatim_cache.get(cache_key)
        if cached is not None:
            cached_at, cached_payload = cached
            if now - cached_at < _NOMINATIM_CACHE_TTL_SECONDS:
                _nominatim_cache.move_to_end(cache_key)
                # Preserve exact user click coordinates while reusing resolved place fields
                return {
                    **cached_payload,
                    "latitude": round(latitude, 6),
                    "longitude": round(longitude, 6),
                }, None
            _nominatim_cache.pop(cache_key, None)

        # Policy: maximum 1 request per second to public Nominatim service
        elapsed = now - _last_nominatim_call_ts
        if _last_nominatim_call_ts > 0.0 and elapsed < 1.05:
            time.sleep(1.05 - elapsed)
        _last_nominatim_call_ts = time.monotonic()

        base_url = (os.getenv("NOMINATIM_BASE_URL") or settings.NOMINATIM_BASE_URL).rstrip("/")
        user_agent = os.getenv("NOMINATIM_USER_AGENT") or settings.NOMINATIM_USER_AGENT
        url = f"{base_url}/reverse"

        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(
                    url,
                    params={
                        "format": "jsonv2",
                        "lat": f"{latitude:.6f}",
                        "lon": f"{longitude:.6f}",
                        "zoom": 14,
                        "addressdetails": 1,
                    },
                    headers={
                        "User-Agent": user_agent,
                        "Accept-Language": "en",
                    },
                )
        except Exception as exc:
            logger.warning("OSM Nominatim reverse geocoding unavailable: %s", type(exc).__name__)
            return None, "OpenStreetMap reverse geocoding is currently unreachable; coordinates were preserved."

        if resp.status_code == 429:
            logger.warning("OSM Nominatim rate limit reached cleanly.")
            return None, "OpenStreetMap reverse geocoding rate limit reached; coordinates were preserved."

        if resp.status_code != 200:
            logger.warning("OSM Nominatim returned HTTP %s", resp.status_code)
            return None, "OpenStreetMap reverse geocoding could not resolve address; coordinates were preserved."

        try:
            data = resp.json()
        except ValueError:
            return None, "OpenStreetMap reverse geocoding returned invalid JSON; coordinates were preserved."

        if not isinstance(data, dict) or data.get("error"):
            return None, "No street/place record found at clicked coordinates; coordinates were preserved."

        addr = data.get("address") if isinstance(data.get("address"), dict) else {}
        country = addr.get("country")
        state = addr.get("state") or addr.get("region")
        district = addr.get("state_district") or addr.get("county")
        city = (
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("suburb")
            or addr.get("city_district")
            or addr.get("municipality")
        )
        postal_code = addr.get("postcode")

        concise_parts = [p for p in (city, district if district != city else None, state, country) if p]
        label = ", ".join(concise_parts) if concise_parts else (data.get("display_name") or f"Map Pin ({latitude:.4f}, {longitude:.4f})")

        result = {
            "resolved": bool(country or state or city),
            "provider": "nominatim",
            "label": label[:255],
            "country": country,
            "state": state,
            "district": district,
            "city": city,
            "postal_code": postal_code,
            "latitude": round(latitude, 6),
            "longitude": round(longitude, 6),
            "warning": None,
        }

        _nominatim_cache[cache_key] = (time.monotonic(), result)
        while len(_nominatim_cache) > _NOMINATIM_CACHE_MAX:
            _nominatim_cache.popitem(last=False)

        return result, None


def reverse_geocode_coordinates(latitude: float, longitude: float) -> Dict[str, Any]:
    """Reverse geocode clicked coordinates via Mapbox (if configured), OSM Nominatim, or India bounding-box retention.

    Never fabricates city/district names when external reverse geocoding is unavailable.
    """
    token = _mapbox_token()
    if token:
        try:
            url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{longitude},{latitude}.json"
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(url, params={"access_token": token, "types": "place,district,region,country"})
                if resp.status_code == 200:
                    data = resp.json()
                    feats = data.get("features") or []
                    if feats:
                        top = feats[0]
                        country, state, district, city = _extract_mapbox_context(top)
                        return {
                            "resolved": True,
                            "provider": "mapbox",
                            "label": top.get("place_name") or f"{latitude:.4f}, {longitude:.4f}",
                            "country": country or "India",
                            "state": state,
                            "district": district,
                            "city": city,
                            "postal_code": None,
                            "latitude": round(latitude, 6),
                            "longitude": round(longitude, 6),
                            "warning": None,
                        }
        except Exception as exc:
            logger.warning("Mapbox reverse geocoding failed cleanly: %s", type(exc).__name__)

    nominatim_res, nominatim_warning = _reverse_via_nominatim(latitude, longitude)
    if nominatim_res is not None:
        return nominatim_res

    # Honest bounding-box match ONLY for broad Indian state region without fabricating city/district
    best_state: Optional[str] = None
    best_dist = float("inf")
    for entry in INDIA_STATE_CATALOG:
        min_lat, max_lat, min_lon, max_lon = entry["bbox"]
        if min_lat <= latitude <= max_lat and min_lon <= longitude <= max_lon:
            dist = (latitude - entry["lat"]) ** 2 + (longitude - entry["lon"]) ** 2
            if dist < best_dist:
                best_dist = dist
                best_state = entry["state"]

    in_india = 6.0 <= latitude <= 37.5 and 68.0 <= longitude <= 97.5
    return {
        "resolved": bool(best_state),
        "provider": "coordinate_retention",
        "label": (
            f"Map Pin ({best_state}, {latitude:.4f}, {longitude:.4f})"
            if best_state
            else f"Map Pin ({latitude:.4f}, {longitude:.4f})"
        ),
        "country": "India" if in_india else None,
        "state": best_state,
        "district": None,
        "city": None,
        "postal_code": None,
        "latitude": round(latitude, 6),
        "longitude": round(longitude, 6),
        "warning": nominatim_warning or (
            "External reverse geocoding is not configured; coordinates were preserved. "
            "Please confirm or type the exact city/district if needed."
        ),
    }
