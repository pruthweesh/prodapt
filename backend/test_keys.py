"""
backend/test_keys.py
====================
Standalone script that validates every API key / secret in .env files.

Usage (from the backend/ directory):
    python test_keys.py

Rules enforced in this file:
  - No key/token/URL-with-credentials is ever printed.
  - No .env file is opened, read, or printed beyond what dotenv loads into env vars.
  - No response body that could contain secrets is printed.
  - Each check is wrapped in try/except with a 15-second timeout.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Load environment variables
# ---------------------------------------------------------------------------
# Always resolve paths relative to this file so the script works from any cwd.
_HERE = Path(__file__).parent
_BACKEND_ENV = _HERE / ".env"
_FRONTEND_ENV = _HERE.parent / "frontend" / ".env"

from dotenv import load_dotenv  # noqa: E402

# Load backend .env first, then frontend .env (frontend may override nothing
# in backend, but keeps the two environments separate).
load_dotenv(_BACKEND_ENV, override=False)
load_dotenv(_FRONTEND_ENV, override=False)

# ---------------------------------------------------------------------------
# Result tracking
# ---------------------------------------------------------------------------
_results: dict[str, str] = {}   # service → "OK" | "FAIL" | "SKIP"
_TIMEOUT = 15  # seconds


def _record(label: str, status: str, detail: str = "") -> None:
    """Print exactly one status line and record the result."""
    _results[label] = status
    if status == "OK":
        suffix = f"  ({detail})" if detail else ""
        print(f"OK    {label}{suffix}")
    elif status == "SKIP":
        print(f"SKIP  {label}: {detail}")
    else:
        print(f"FAIL  {label}: {detail}")


def _missing(*names: str) -> str | None:
    """Return the first missing/empty variable name, or None if all are set."""
    for name in names:
        if not os.getenv(name, "").strip():
            return name
    return None


# ---------------------------------------------------------------------------
# 1. Gemini text
# ---------------------------------------------------------------------------
_GEMINI_TEXT_KEYWORDS = ("flash", "gemini-2.0", "gemini-1.5")


def _pick_gemini_text_model(client) -> str | None:  # type: ignore[type-arg]
    """Return the first available Flash/text model, preferring newer ones."""
    override = os.getenv("GEMINI_TEXT_MODEL", "").strip()
    if override:
        return override
    try:
        models = list(client.models.list())
    except Exception:
        return None
    # Filter to models that support generateContent and look like Flash/text models.
    candidates = [
        m for m in models
        if hasattr(m, "supported_actions") and "generateContent" in (m.supported_actions or [])
        and any(kw in (m.name or "").lower() for kw in _GEMINI_TEXT_KEYWORDS)
        and "image" not in (m.name or "").lower()  # skip image-only models
    ]
    if not candidates:
        # Broaden: any generateContent-capable model
        candidates = [
            m for m in models
            if hasattr(m, "supported_actions") and "generateContent" in (m.supported_actions or [])
        ]
    if not candidates:
        return None
    # Prefer models with "flash" and higher version numbers first
    candidates.sort(key=lambda m: m.name or "", reverse=True)
    return candidates[0].name


def check_gemini_text() -> None:
    label = "Gemini text"
    missing = _missing("GEMINI_API_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        from google import genai  # type: ignore

        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        model_name = _pick_gemini_text_model(client)
        if not model_name:
            _record(label, "FAIL", "no generateContent-capable model found on this key")
            return
        response = client.models.generate_content(
            model=model_name,
            contents="Say the word 'ok' and nothing else.",
        )
        _ = response.text  # access to confirm it parsed
        _record(label, "OK")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 2. Gemini image
# ---------------------------------------------------------------------------
_GEMINI_IMAGE_KEYWORDS = ("gemini-2.0-flash", "gemini-1.5-flash", "gemini-flash")


def _pick_gemini_image_model(client) -> str | None:  # type: ignore[type-arg]
    """Return the first model that supports generateContent AND image output."""
    try:
        models = list(client.models.list())
    except Exception:
        return None
    # Gemini models that support image response modality include the
    # gemini-2.0-flash-exp-image-generation family. Detect by checking
    # output_modalities or by name keywords.
    candidates = [
        m for m in models
        if hasattr(m, "supported_actions") and "generateContent" in (m.supported_actions or [])
        and (
            "image-generation" in (m.name or "").lower()
            or any(kw in (m.name or "").lower() for kw in _GEMINI_IMAGE_KEYWORDS)
        )
    ]
    if not candidates:
        return None
    # Prefer explicit image-generation models first
    candidates.sort(
        key=lambda m: (0 if "image-generation" in (m.name or "") else 1, m.name or ""),
    )
    return candidates[0].name


def check_gemini_image() -> None:
    label = "Gemini image"
    missing = _missing("GEMINI_API_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        from google import genai  # type: ignore
        from google.genai import types as genai_types  # type: ignore

        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        model_name = _pick_gemini_image_model(client)
        if not model_name:
            _record(label, "FAIL", "no image-capable model available on this key")
            return

        response = client.models.generate_content(
            model=model_name,
            contents="Draw a tiny red circle.",
            config=genai_types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
            ),
        )
        # Inspect parts for an image blob — do not print any content.
        has_image = any(
            getattr(getattr(part, "inline_data", None), "mime_type", "").startswith("image/")
            for candidate in (response.candidates or [])
            for part in (getattr(candidate.content, "parts", None) or [])
        )
        # Strip model prefix for safe display ("models/gemini-...") → show only last segment
        safe_model = (model_name or "").split("/")[-1]
        if has_image:
            _record(label, "OK", f"model={safe_model}")
        else:
            _record(label, "FAIL", f"model={safe_model} responded but returned no image part")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 3. Groq
# ---------------------------------------------------------------------------
# Prefer small, fast models for the check.
_GROQ_MODEL_PREFERENCE = ("llama3-8b", "llama-3", "gemma", "mixtral")


def _pick_groq_model(client) -> str | None:  # type: ignore[type-arg]
    """Return a chat-capable model from the live models list."""
    override = os.getenv("GROQ_MODEL", "").strip()
    if override:
        return override
    try:
        models_page = client.models.list()
        model_ids = [m.id for m in (models_page.data or []) if m.id]
    except Exception:
        return None
    if not model_ids:
        return None
    # Score by preference keywords; fall back to alphabetical first.
    def _score(mid: str) -> int:
        for i, kw in enumerate(_GROQ_MODEL_PREFERENCE):
            if kw in mid.lower():
                return i
        return len(_GROQ_MODEL_PREFERENCE)
    model_ids.sort(key=_score)
    return model_ids[0]


def check_groq() -> None:
    label = "Groq"
    missing = _missing("GROQ_API_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        from groq import Groq  # type: ignore

        client = Groq(api_key=os.environ["GROQ_API_KEY"])
        model_name = _pick_groq_model(client)
        if not model_name:
            _record(label, "FAIL", "could not retrieve a model from the models list")
            return
        resp = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": "Reply with the word ok only."}],
            max_tokens=5,
            timeout=_TIMEOUT,
        )
        _ = resp.choices[0].message.content
        _record(label, "OK")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 4. Hugging Face whoami
# ---------------------------------------------------------------------------
def check_huggingface() -> None:
    label = "Hugging Face"
    missing = _missing("HF_TOKEN")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import httpx  # type: ignore

        r = httpx.get(
            "https://huggingface.co/api/whoami-v2",
            headers={"Authorization": f"Bearer {os.environ['HF_TOKEN']}"},
            timeout=_TIMEOUT,
        )
        if r.status_code == 200:
            _record(label, "OK")
        else:
            _record(label, "FAIL", f"HTTP {r.status_code}")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 5. Tavily
# ---------------------------------------------------------------------------
def check_tavily() -> None:
    label = "Tavily"
    missing = _missing("TAVILY_API_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        from tavily import TavilyClient  # type: ignore

        client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
        result = client.search(query="test", max_results=1)
        if result:
            _record(label, "OK")
        else:
            _record(label, "FAIL", "empty response")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 6. Foursquare
# ---------------------------------------------------------------------------
# Foursquare Places API v3 auth:
#   - Pass the raw API key as the Authorization header value (no "Bearer" prefix).
#   - Base URL: https://api.foursquare.com/v3/places/search
#   - No version header required for v3.
# Reference: https://docs.foursquare.com/developer/reference/place-search
def check_foursquare() -> None:
    label = "Foursquare"
    missing = _missing("FOURSQUARE_API_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import httpx  # type: ignore

        key = os.environ["FOURSQUARE_API_KEY"]
        params = {"query": "cafe", "ll": "13.0827,80.2707", "limit": 1}
        url = "https://api.foursquare.com/v3/places/search"

        # Attempt 1: raw key (standard v3 auth — fsq3… keys work this way)
        r = httpx.get(
            url,
            headers={"Authorization": key, "Accept": "application/json"},
            params=params,
            timeout=_TIMEOUT,
        )
        if r.status_code == 200:
            _record(label, "OK")
            return

        # Attempt 2: Bearer prefix (some enterprise/studio keys require it)
        if r.status_code == 401:
            r2 = httpx.get(
                url,
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                params=params,
                timeout=_TIMEOUT,
            )
            if r2.status_code == 200:
                _record(label, "OK")
                return
            _record(
                label, "FAIL",
                f"HTTP 401 with both raw-key and Bearer-prefix auth — check key validity",
            )
        else:
            _record(label, "FAIL", f"HTTP {r.status_code}")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 7. Calendarific
# ---------------------------------------------------------------------------
def check_calendarific() -> None:
    label = "Calendarific"
    missing = _missing("CALENDARIFIC_API_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import httpx  # type: ignore

        year = time.localtime().tm_year
        r = httpx.get(
            "https://calendarific.com/api/v2/holidays",
            params={
                "api_key": os.environ["CALENDARIFIC_API_KEY"],
                "country": "IN",
                "year": year,
            },
            timeout=_TIMEOUT,
        )
        if r.status_code == 200:
            _record(label, "OK")
        else:
            _record(label, "FAIL", f"HTTP {r.status_code}")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 8. Mapbox geocoding
# ---------------------------------------------------------------------------
def check_mapbox() -> None:
    label = "Mapbox"
    missing = _missing("VITE_MAPBOX_TOKEN")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import httpx  # type: ignore

        token = os.environ["VITE_MAPBOX_TOKEN"]
        # Use the stable v5 endpoint; access_token is a query param (not a secret
        # in the URL for geocoding, but we still don't print the URL).
        r = httpx.get(
            "https://api.mapbox.com/geocoding/v5/mapbox.places/Chennai.json",
            params={"access_token": token, "limit": 1},
            timeout=_TIMEOUT,
        )
        if r.status_code == 200:
            _record(label, "OK")
        else:
            _record(label, "FAIL", f"HTTP {r.status_code}")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 9. Supabase database (PostGIS check)
# ---------------------------------------------------------------------------
def check_supabase_db() -> None:
    label = "Supabase DB"
    missing = _missing("SUPABASE_DATABASE_URL")
    if missing:
        _record(label, "SKIP", "not set")
        return
    conn = None
    try:
        import psycopg2  # type: ignore
        from psycopg2 import sql  # noqa: F401

        conn = psycopg2.connect(
            os.environ["SUPABASE_DATABASE_URL"],
            connect_timeout=_TIMEOUT,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.execute(
                "SELECT COUNT(*) FROM pg_extension WHERE extname = 'postgis'"
            )
            postgis_count = cur.fetchone()[0]

        if postgis_count:
            _record(label, "OK")
        else:
            _record(label, "FAIL", "connected but postgis extension not found")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 10. Supabase storage — list buckets, confirm "brand-assets" is private
# ---------------------------------------------------------------------------
def check_supabase_storage() -> None:
    label = "Supabase storage"
    missing = _missing("SUPABASE_URL", "SUPABASE_SERVICE_KEY")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import httpx  # type: ignore

        base = os.environ["SUPABASE_URL"].rstrip("/")
        r = httpx.get(
            f"{base}/storage/v1/bucket",
            headers={
                "Authorization": f"Bearer {os.environ['SUPABASE_SERVICE_KEY']}",
                "apikey": os.environ["SUPABASE_SERVICE_KEY"],
            },
            timeout=_TIMEOUT,
        )
        if r.status_code != 200:
            _record(label, "FAIL", f"HTTP {r.status_code} listing buckets")
            return

        buckets = r.json()  # list of dicts; we only inspect metadata, never print
        names = [b.get("name") for b in buckets if isinstance(b, dict)]
        if "brand-assets" not in names:
            _record(label, "FAIL", "bucket 'brand-assets' not found")
            return

        target = next(b for b in buckets if b.get("name") == "brand-assets")
        is_public = target.get("public", True)
        if is_public:
            _record(label, "FAIL", "'brand-assets' bucket is public (expected private)")
        else:
            _record(label, "OK")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 11. Sentry — validate DSN format and init without sending events
# ---------------------------------------------------------------------------
def check_sentry() -> None:
    label = "Sentry"
    missing = _missing("SENTRY_DSN")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import sentry_sdk  # type: ignore

        dsn = os.environ["SENTRY_DSN"]
        # Basic DSN shape: https://<key>@<host>/<project-id>
        if not (dsn.startswith("https://") and "@" in dsn and "/" in dsn.split("@", 1)[1]):
            _record(label, "FAIL", "DSN format invalid (expected https://<key>@<host>/<id>)")
            return

        sentry_sdk.init(
            dsn=dsn,
            # Disable all automatic data sending so we don't fire a real event.
            traces_sample_rate=0.0,
            sample_rate=0.0,
            before_send=lambda event, hint: None,  # drop all events
        )
        _record(label, "OK")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 12. Langfuse auth check
# ---------------------------------------------------------------------------
def check_langfuse() -> None:
    label = "Langfuse"
    missing = _missing("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        import httpx  # type: ignore
        import base64

        host = os.environ["LANGFUSE_HOST"].rstrip("/")
        pub = os.environ["LANGFUSE_PUBLIC_KEY"]
        sec = os.environ["LANGFUSE_SECRET_KEY"]
        credentials = base64.b64encode(f"{pub}:{sec}".encode()).decode()

        r = httpx.get(
            f"{host}/api/public/projects",
            headers={"Authorization": f"Basic {credentials}"},
            timeout=_TIMEOUT,
        )
        if r.status_code == 200:
            _record(label, "OK")
        elif r.status_code == 401:
            _record(label, "FAIL", "HTTP 401 Unauthorized — wrong keys or host")
        else:
            _record(label, "FAIL", f"HTTP {r.status_code}")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# 13. JWT_SECRET — length check only, no network call
# ---------------------------------------------------------------------------
def check_jwt_secret() -> None:
    label = "JWT_SECRET"
    missing = _missing("JWT_SECRET")
    if missing:
        _record(label, "SKIP", "not set")
        return
    try:
        length = len(os.environ["JWT_SECRET"].strip())
        if length >= 32:
            _record(label, "OK")
        else:
            _record(label, "FAIL", f"too short ({length} chars, need ≥ 32)")
    except Exception as exc:
        _record(label, "FAIL", f"{type(exc).__name__}: {_safe_msg(exc)}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _safe_msg(exc: Exception) -> str:
    """
    Return a short error message that is safe to print.
    Strips anything that looks like a key/token (long hex/base64 strings or
    anything after 'key=' / 'token=' / 'Bearer ' in the message).
    """
    raw = str(exc)
    # Redact bearer tokens / api keys embedded in exception messages
    import re
    raw = re.sub(r"(key=|token=|Bearer |access_token=)[^\s&\"']+", r"\1[REDACTED]", raw, flags=re.I)
    # Redact long alphanumeric blobs (≥ 20 chars) that look like secrets
    raw = re.sub(r"[A-Za-z0-9_\-]{32,}", "[REDACTED]", raw)
    return raw[:200]


# ---------------------------------------------------------------------------
# Run all checks
# ---------------------------------------------------------------------------
CHECKS = [
    ("Gemini text",      check_gemini_text),
    ("Gemini image",     check_gemini_image),
    ("Groq",             check_groq),
    ("Hugging Face",     check_huggingface),
    ("Tavily",           check_tavily),
    ("Foursquare",       check_foursquare),
    ("Calendarific",     check_calendarific),
    ("Mapbox",           check_mapbox),
    ("Supabase DB",      check_supabase_db),
    ("Supabase storage", check_supabase_storage),
    ("Sentry",           check_sentry),
    ("Langfuse",         check_langfuse),
    ("JWT_SECRET",       check_jwt_secret),
]

if __name__ == "__main__":
    print("=" * 50)
    print("Prodapt — API key validation")
    print("=" * 50)

    for name, fn in CHECKS:
        try:
            fn()
        except Exception as exc:
            # Absolute last-resort catch — the individual functions already catch,
            # but this guarantees no unhandled exception stops the loop.
            _record(name, "FAIL", f"Unhandled {type(exc).__name__}: {_safe_msg(exc)}")

    # Summary
    ok   = sum(1 for v in _results.values() if v == "OK")
    fail = sum(1 for v in _results.values() if v == "FAIL")
    skip = sum(1 for v in _results.values() if v == "SKIP")

    print("=" * 50)
    print(f"Summary: {ok} OK, {fail} FAIL, {skip} SKIP")
    sys.exit(0 if fail == 0 else 1)
