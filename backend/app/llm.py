"""
backend/app/llm.py
==================
Single LLM wrapper used by every Prodapt agent and the AI Copilot.

Features
--------
- Provider priority controlled by LLM_PRIMARY / LLM_FALLBACK env vars.
  Defaults: primary=gemini, fallback=groq.
- Tiered model resolution:
    - "capable" tier (default for structured agent extraction): GEMINI_TEXT_MODEL / GROQ_MODEL
      or cached runtime discovery.
    - "fast" tier (conversational Copilot): GEMINI_FAST_MODEL / GROQ_FAST_MODEL or fast defaults
      ("gemini-2.0-flash" / "llama-3.1-8b-instant") without blocking on model-list calls.
- Connection/client reuse per API key for lower latency.
- Real token streaming (`stream_text`) + plain text (`generate_text`) + structured JSON (`generate_structured`).
- Fast-fail on quota and invalid credential errors (skips pointless backoff sleeps).
- Zero secret exposure: never prints or logs API keys.
"""

from __future__ import annotations

from contextvars import ContextVar
import hashlib
import json
import logging
import os
import random
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

# Load .env from backend/ directory if available
load_dotenv(Path(__file__).parent.parent / ".env", override=False)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants & Configuration Helpers
# ---------------------------------------------------------------------------

_CACHE_DIR = Path(__file__).parent.parent / ".llm_cache"
_MAX_RETRIES = 2
_BACKOFF_BASE = 0.5  # seconds (bounded jittered backoff for transient 503/network)
_DEFAULT_QUOTA_COOLDOWN_SECONDS = 60.0
_QUOTA_PHRASES = frozenset(
    [
        "quota",
        "daily limit",
        "rate limit",
        "rate_limit",
        "rate limit exceeded",
        "resource_exhausted",
        "too many requests",
        "429",
    ]
)
_AUTH_ERROR_PHRASES = frozenset(
    [
        "api_key_invalid",
        "invalid_api_key",
        "api key not valid",
        "permission_denied",
        "unauthorized",
        "forbidden",
        "invalid api key",
        "authentication",
        "401",
        "403",
    ]
)
_PERMANENT_REQUEST_PHRASES = frozenset(
    [
        "not_found",
        "model_not_found",
        "is not found",
        "does not exist",
        "unsupported model",
        "invalid_request_error",
        "404",
    ]
)
_TRANSIENT_OVERLOAD_PHRASES = frozenset(
    [
        "503",
        "504",
        "unavailable",
        "deadline_exceeded",
        "timed out",
        "timeout",
        "overloaded",
    ]
)

_DEFAULT_GEMINI_FAST_MODEL = "gemini-2.0-flash"
_DEFAULT_GROQ_FAST_MODEL = "llama-3.1-8b-instant"

T = TypeVar("T", bound=BaseModel)

_client_lock = threading.Lock()
_gemini_clients: Dict[str, Any] = {}
_groq_clients: Dict[str, Any] = {}
_cooldown_lock = threading.Lock()
_provider_cooldowns: Dict[str, float] = {}
_native_schema_lock = threading.Lock()
_native_schema_incompatible: set[str] = set()
_provider_semaphore = threading.BoundedSemaphore(
    max(1, int(os.getenv("LLM_MAX_CONCURRENCY", "4") or "4"))
)


def reset_provider_cooldowns() -> None:
    """Clear in-process provider quota cooldowns (primarily for testing)."""
    with _cooldown_lock:
        _provider_cooldowns.clear()


def _redact_secrets(text: Any) -> str:
    cleaned = str(text or "")
    for env_key in ("GEMINI_API_KEY", "GROQ_API_KEY", "TAVILY_API_KEY"):
        secret = os.environ.get(env_key, "").strip()
        if secret and len(secret) > 4:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = re.sub(r"\b(AIza[0-9A-Za-z_-]{16,}|gsk_[0-9A-Za-z]{16,}|tvly-[0-9A-Za-z_-]{16,})\b", "[REDACTED]", cleaned)
    return cleaned


class LLMError(Exception):
    """Raised when all providers and repair attempts are exhausted."""
    pass


def _is_cache_enabled() -> bool:
    return os.getenv("LLM_CACHE", "0").strip() == "1"


def _get_primary_provider() -> str:
    return os.getenv("LLM_PRIMARY", "gemini").lower().strip()


def _get_fallback_provider() -> str:
    return os.getenv("LLM_FALLBACK", "groq").lower().strip()


def _get_timeout_seconds(override: Optional[float] = None) -> float:
    if override is not None and override > 0:
        return float(override)
    raw = os.getenv("LLM_TIMEOUT_SECONDS", "25").strip()
    try:
        return max(2.0, float(raw))
    except ValueError:
        return 25.0


def _get_gemini_client(api_key: str):
    key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    with _client_lock:
        client = _gemini_clients.get(key_hash)
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
            _gemini_clients[key_hash] = client
        return client


def _get_groq_client(api_key: str):
    key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    with _client_lock:
        client = _groq_clients.get(key_hash)
        if client is None:
            from groq import Groq

            client = Groq(api_key=api_key, max_retries=0, timeout=_get_timeout_seconds())
            _groq_clients[key_hash] = client
        return client


# ---------------------------------------------------------------------------
# Cache Helpers
# ---------------------------------------------------------------------------

def _cache_key(
    provider: str,
    model: str,
    prompt: str,
    system: Optional[str],
    schema_name: str,
) -> str:
    raw = f"{provider}|{model}|{prompt}|{system or ''}|{schema_name}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cache_read(key: str) -> Optional[dict]:
    if not _is_cache_enabled():
        return None
    path = _CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _cache_write(key: str, data: dict) -> None:
    if not _is_cache_enabled():
        return
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (_CACHE_DIR / f"{key}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


# ---------------------------------------------------------------------------
# JSON Extraction Helper
# ---------------------------------------------------------------------------

def _extract_json(text: str) -> dict:
    """Extract valid JSON dictionary from raw response text."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Received empty response text from LLM")

    # 1. Direct JSON parse
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    # 2. Extract from markdown code fences: ```json ... ``` or ``` ... ```
    fence_matches = re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    for fence in fence_matches:
        try:
            parsed = json.loads(fence.strip())
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue

    # 3. Extract substring between first '{' and last '}'
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    raise ValueError(f"Could not extract valid JSON object from response: {text[:200]}")


# ---------------------------------------------------------------------------
# Provider: Groq
# ---------------------------------------------------------------------------

_groq_model_cache: Optional[str] = None


def _discover_groq_model(tier: str = "capable") -> str:
    global _groq_model_cache
    if tier == "fast":
        fast_override = os.getenv("GROQ_FAST_MODEL", "").strip()
        if fast_override:
            return fast_override
    override = os.getenv("GROQ_MODEL", "").strip()
    if override:
        return override
    if _groq_model_cache:
        return _groq_model_cache
    if tier == "fast":
        return _DEFAULT_GROQ_FAST_MODEL

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "stub-key":
        return _DEFAULT_GROQ_FAST_MODEL

    client = _get_groq_client(api_key)
    try:
        model_ids = [m.id for m in (client.models.list(timeout=5).data or []) if m.id]
    except Exception:
        model_ids = []

    preference = ("llama-3.3", "llama-3.1", "llama3-8b", "llama-3", "gemma", "mixtral")

    def _score(mid: str) -> int:
        for i, kw in enumerate(preference):
            if kw in mid.lower():
                return i
        return len(preference)

    model_ids.sort(key=_score)
    _groq_model_cache = model_ids[0] if model_ids else _DEFAULT_GROQ_FAST_MODEL
    return _groq_model_cache


def _call_groq_native(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    client = _get_groq_client(os.environ.get("GROQ_API_KEY", ""))
    messages = []
    schema_instruction = (
        "You must respond with a JSON object that satisfies this schema: "
        f"{schema.model_json_schema()}"
    )
    sys_content = f"{system}\n\n{schema_instruction}" if system else schema_instruction
    messages.append({"role": "system", "content": sys_content})
    messages.append({"role": "user", "content": prompt})

    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=4096,
        timeout=_get_timeout_seconds(),
        response_format={"type": "json_object"},
    )
    text = resp.choices[0].message.content or ""
    return _extract_json(text)


def _call_groq_text_fallback(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    client = _get_groq_client(os.environ.get("GROQ_API_KEY", ""))
    schema_prompt = (
        f"{system or ''}\n\n"
        f"You are a structured data extractor. You must respond ONLY with a single JSON object matching this schema:\n"
        f"{schema.model_json_schema()}\n"
        "Do not include any explanations, preamble, or commentary outside the JSON."
    )
    messages = [
        {"role": "system", "content": schema_prompt},
        {"role": "user", "content": prompt},
    ]
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=4096,
        timeout=_get_timeout_seconds(),
    )
    text = resp.choices[0].message.content or ""
    return _extract_json(text)


def _call_groq(prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    model = _discover_groq_model(tier="capable")
    try:
        return _call_groq_native(prompt, system, schema, model)
    except Exception as native_err:
        if _is_non_retryable_auth_error(native_err) or _is_quota_error(native_err):
            raise
        logger.warning(
            "Groq native structured output failed (%s). Falling back to JSON text extraction.",
            type(native_err).__name__,
        )
        return _call_groq_text_fallback(prompt, system, schema, model)


def _stream_groq_text(
    prompt: str,
    system: Optional[str],
    *,
    tier: str = "fast",
    timeout_seconds: Optional[float] = None,
) -> Iterator[str]:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "stub-key":
        raise LLMError("Groq API key is missing or placeholder.")
    model = _discover_groq_model(tier=tier)
    client = _get_groq_client(api_key)
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=2048,
        timeout=_get_timeout_seconds(timeout_seconds),
        stream=True,
    )
    for chunk in stream:
        choices = getattr(chunk, "choices", None) or []
        if not choices:
            continue
        delta = getattr(choices[0], "delta", None)
        content = getattr(delta, "content", None) if delta is not None else None
        if content:
            yield content


# ---------------------------------------------------------------------------
# Provider: Gemini
# ---------------------------------------------------------------------------

_gemini_model_cache: Optional[str] = None
_GEMINI_TEXT_KEYWORDS = ("flash", "gemini-2.0", "gemini-2.5", "gemini-1.5")


def _discover_gemini_model(tier: str = "capable") -> str:
    global _gemini_model_cache
    if tier == "fast":
        fast_override = os.getenv("GEMINI_FAST_MODEL", "").strip()
        if fast_override:
            return fast_override
    override = os.getenv("GEMINI_TEXT_MODEL", "").strip()
    if override:
        return override
    if _gemini_model_cache:
        return _gemini_model_cache
    if tier == "fast":
        return _DEFAULT_GEMINI_FAST_MODEL

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "stub-key":
        return _DEFAULT_GEMINI_FAST_MODEL

    client = _get_gemini_client(api_key)
    try:
        models = list(client.models.list())
    except Exception:
        models = []

    candidates = [
        m
        for m in models
        if hasattr(m, "supported_actions")
        and "generateContent" in (m.supported_actions or [])
        and any(kw in (m.name or "").lower() for kw in _GEMINI_TEXT_KEYWORDS)
        and not any(bad in (m.name or "").lower() for bad in ("image", "tts", "embedding", "robotics", "computer-use"))
    ]
    if not candidates:
        candidates = [
            m
            for m in models
            if hasattr(m, "supported_actions")
            and "generateContent" in (m.supported_actions or [])
        ]

    def _gemini_rank(m) -> tuple[int, int, str]:
        name = (m.name or "").lower()
        is_flash = 0 if "flash" in name else 1
        is_preview = 1 if any(p in name for p in ("preview", "exp", "thinking")) else 0
        return (is_flash, is_preview, name)

    candidates.sort(key=_gemini_rank)
    _gemini_model_cache = candidates[0].name if candidates else _DEFAULT_GEMINI_FAST_MODEL
    return _gemini_model_cache


def _schema_incompatible_with_native(schema: Type[T]) -> bool:
    schema_key = f"{schema.__module__}.{schema.__qualname__}"
    with _native_schema_lock:
        if schema_key in _native_schema_incompatible:
            return True
    try:
        raw_schema = json.dumps(schema.model_json_schema())
        # google-genai native response_schema rejects open additionalProperties objects
        if '"additionalProperties": true' in raw_schema or '"additionalProperties": {}' in raw_schema:
            with _native_schema_lock:
                _native_schema_incompatible.add(schema_key)
            return True
    except Exception:
        pass
    return False


def _mark_schema_incompatible_native(schema: Type[T]) -> None:
    schema_key = f"{schema.__module__}.{schema.__qualname__}"
    with _native_schema_lock:
        _native_schema_incompatible.add(schema_key)


def _call_gemini_native(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    from google.genai import types as genai_types

    client = _get_gemini_client(os.environ.get("GEMINI_API_KEY", ""))
    config_kwargs: Dict[str, Any] = {
        "response_mime_type": "application/json",
        "response_schema": schema,
    }
    if system:
        config_kwargs["system_instruction"] = system
    try:
        config_kwargs["http_options"] = genai_types.HttpOptions(
            timeout=int(_get_timeout_seconds() * 1000)
        )
    except Exception:
        pass

    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config=genai_types.GenerateContentConfig(**config_kwargs),
    )
    text = resp.text or ""
    return _extract_json(text)


def _call_gemini_text_fallback(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    from google.genai import types as genai_types

    client = _get_gemini_client(os.environ.get("GEMINI_API_KEY", ""))
    full_prompt = (
        f"{prompt}\n\n"
        "Respond with a single JSON object matching this schema. "
        "Output only the JSON — no explanation, no markdown fences.\n"
        f"Schema: {schema.model_json_schema()}"
    )
    config_kwargs: Dict[str, Any] = {
        "response_mime_type": "application/json",
    }
    if system:
        config_kwargs["system_instruction"] = system
    try:
        config_kwargs["http_options"] = genai_types.HttpOptions(
            timeout=int(_get_timeout_seconds() * 1000)
        )
    except Exception:
        pass

    resp = client.models.generate_content(
        model=model,
        contents=full_prompt,
        config=genai_types.GenerateContentConfig(**config_kwargs),
    )
    text = resp.text or ""
    return _extract_json(text)


def _call_gemini(prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    model = _discover_gemini_model(tier="capable")
    if _schema_incompatible_with_native(schema):
        return _call_gemini_text_fallback(prompt, system, schema, model)
    try:
        return _call_gemini_native(prompt, system, schema, model)
    except Exception as native_err:
        if (
            _is_non_retryable_auth_error(native_err)
            or _is_quota_error(native_err)
            or _is_permanent_request_error(native_err)
        ):
            raise
        err_lower = str(native_err).lower()
        if any(tok in err_lower for tok in ("schema", "invalid_argument", "additionalproperties", "400")):
            _mark_schema_incompatible_native(schema)
        else:
            # Transient 503/timeout: don't burn a second RPM call blindly here, let retry/fallback handle it
            raise
        logger.warning(
            "Gemini native response_schema incompatible for %s (%s). Switching to JSON text extraction.",
            schema.__name__,
            type(native_err).__name__,
        )
        return _call_gemini_text_fallback(prompt, system, schema, model)


def _stream_gemini_text(
    prompt: str,
    system: Optional[str],
    *,
    tier: str = "fast",
    timeout_seconds: Optional[float] = None,
) -> Iterator[str]:
    from google.genai import types as genai_types

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "stub-key":
        raise LLMError("Gemini API key is missing or placeholder.")
    model = _discover_gemini_model(tier=tier)
    client = _get_gemini_client(api_key)
    config_kwargs: Dict[str, Any] = {}
    if system:
        config_kwargs["system_instruction"] = system
    timeout_ms = int(_get_timeout_seconds(timeout_seconds) * 1000)
    try:
        config_kwargs["http_options"] = genai_types.HttpOptions(timeout=timeout_ms)
    except Exception:
        pass

    config = genai_types.GenerateContentConfig(**config_kwargs) if config_kwargs else None
    stream = client.models.generate_content_stream(
        model=model,
        contents=prompt,
        config=config,
    )
    for chunk in stream:
        chunk_text = getattr(chunk, "text", None)
        if chunk_text:
            yield chunk_text


# ---------------------------------------------------------------------------
# Dispatch & Retry Execution
# ---------------------------------------------------------------------------

_PROVIDERS: dict[str, Callable[[str, Optional[str], Type[Any]], dict]] = {
    "groq": _call_groq,
    "gemini": _call_gemini,
}

_STREAM_PROVIDERS: dict[str, Callable[..., Iterator[str]]] = {
    "groq": _stream_groq_text,
    "gemini": _stream_gemini_text,
}


def _is_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(phrase in msg for phrase in _QUOTA_PHRASES)


def _is_non_retryable_auth_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(phrase in msg for phrase in _AUTH_ERROR_PHRASES)


def _is_permanent_request_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(phrase in msg for phrase in _PERMANENT_REQUEST_PHRASES)


def _is_transient_overload_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    name = type(exc).__name__.lower()
    return isinstance(exc, TimeoutError) or "timeout" in name or any(
        phrase in msg for phrase in _TRANSIENT_OVERLOAD_PHRASES
    )


def _extract_retry_after_seconds(exc: Exception) -> float:
    msg = str(exc)
    m = re.search(r"retry\s*(?:after|in|delay)?[:=\s]+(\d+(?:\.\d+)?)\s*s", msg, re.IGNORECASE)
    if m:
        try:
            val = float(m.group(1))
            return max(10.0, min(120.0, val))
        except ValueError:
            pass
    return _DEFAULT_QUOTA_COOLDOWN_SECONDS


def _mark_provider_cooldown(provider: str, exc: Exception) -> None:
    secs = _extract_retry_after_seconds(exc)
    until = time.monotonic() + secs
    with _cooldown_lock:
        _provider_cooldowns[provider] = max(_provider_cooldowns.get(provider, 0.0), until)


def _is_provider_in_cooldown(provider: str) -> bool:
    now = time.monotonic()
    with _cooldown_lock:
        until = _provider_cooldowns.get(provider)
        if until is None:
            return False
        if now >= until:
            _provider_cooldowns.pop(provider, None)
            return False
        return True


def _resolve_provider_sequence() -> List[str]:
    primary = _get_primary_provider()
    fallback = _get_fallback_provider()
    raw: List[str] = []
    for p in (primary, fallback):
        if p and p not in raw:
            raw.append(p)
    base = raw or ["gemini", "groq"]
    healthy = [p for p in base if not _is_provider_in_cooldown(p)]
    cooling = [p for p in base if p not in healthy]
    # Prefer non-exhausted providers first; keep cooling providers last only if nothing else is healthy
    return healthy if healthy else cooling


def _call_provider_with_retry(
    provider: str,
    prompt: str,
    system: Optional[str],
    schema: Type[T],
) -> dict:
    fn = _PROVIDERS.get(provider)
    if fn is None:
        raise ValueError(f"Unknown LLM provider: {provider!r}")

    if _is_provider_in_cooldown(provider):
        raise RuntimeError(f"{provider} quota cooldown active; skipping repeated calls.")

    last_exc: Exception = RuntimeError("unreachable")
    for attempt in range(_MAX_RETRIES):
        try:
            with _provider_semaphore:
                return fn(prompt, system, schema)
        except Exception as exc:
            last_exc = exc
            if _is_non_retryable_auth_error(exc):
                logger.warning("LLM credential/auth failure on %s — skipping retries.", provider)
                raise
            if _is_permanent_request_error(exc):
                logger.warning("LLM permanent model/request error on %s — skipping retries.", provider)
                raise
            if _is_quota_error(exc):
                msg_low = str(exc).lower()
                m_short = re.search(r"try again in\s+(\d+(?:\.\d+)?)\s*s", msg_low)
                short_wait = float(m_short.group(1)) if m_short else None
                if (
                    short_wait is not None
                    and short_wait <= 6.0
                    and "per day" not in msg_low
                    and "tpd" not in msg_low
                    and attempt < _MAX_RETRIES - 1
                ):
                    sleep_secs = short_wait + 0.4
                    logger.warning(
                        "LLM %s hit short per-minute TPM limit — waiting %.2fs before retry.",
                        provider, sleep_secs,
                    )
                    time.sleep(sleep_secs)
                    continue
                _mark_provider_cooldown(provider, exc)
                logger.warning("LLM quota exhausted on %s — cooling down and falling back.", provider)
                raise
            if attempt < _MAX_RETRIES - 1:
                sleep_secs = (_BACKOFF_BASE * (2 ** attempt)) + random.uniform(0.05, 0.25)
                logger.warning(
                    "LLM call to %s failed (attempt %d/%d): %s. Retrying in %.2fs.",
                    provider, attempt + 1, _MAX_RETRIES, _redact_secrets(exc), sleep_secs,
                )
                time.sleep(sleep_secs)
            elif _is_transient_overload_error(exc):
                _mark_provider_cooldown(provider, exc)
                logger.warning(
                    "LLM provider %s unavailable/timed out after %d attempts — cooling down and falling back.",
                    provider, _MAX_RETRIES,
                )
    raise last_exc


def _execute_provider_with_repairs(
    provider: str,
    prompt: str,
    system: Optional[str],
    schema: Type[T],
) -> T:
    """
    Calls the provider with retry, validates against schema, and performs up to 2
    repair attempts if validation fails. Raises on failure.
    """
    raw = _call_provider_with_retry(provider, prompt, system, schema)

    try:
        return schema.model_validate(raw)
    except (ValidationError, ValueError) as err:
        last_val_err = err
        logger.warning(
            "Initial validation failed for provider %s: %s. Attempting repair (1/2).",
            provider, err,
        )

    # Repair attempts (up to 2)
    current_raw = raw
    for repair_num in range(1, 3):
        repair_prompt = (
            f"{prompt}\n\n"
            f"Your previous JSON output was:\n{json.dumps(current_raw, ensure_ascii=False)}\n\n"
            f"It failed schema validation with this error:\n{last_val_err}\n\n"
            "Please fix the error and return a corrected JSON object matching the schema."
        )
        try:
            current_raw = _call_provider_with_retry(provider, repair_prompt, system, schema)
            return schema.model_validate(current_raw)
        except (ValidationError, ValueError) as repair_err:
            last_val_err = repair_err
            logger.warning(
                "Repair attempt %d/2 failed for provider %s: %s",
                repair_num, provider, repair_err,
            )

    raise last_val_err


# ---------------------------------------------------------------------------
# Public Entrypoints
# ---------------------------------------------------------------------------

_last_llm_trace: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "_last_llm_trace",
    default=None,
)


def get_last_llm_trace() -> Optional[Dict[str, Any]]:
    """Return thread/async-local metadata about the most recent LLM call (no secrets)."""
    val = _last_llm_trace.get()
    return dict(val) if isinstance(val, dict) else None


def clear_last_llm_trace() -> None:
    """Clear the current thread/async-local LLM execution trace."""
    _last_llm_trace.set(None)


def _resolve_provider_model_label(provider: str) -> str:
    if provider == "groq":
        return os.getenv("GROQ_MODEL") or _groq_model_cache or _DEFAULT_GROQ_FAST_MODEL
    if provider == "gemini":
        return os.getenv("GEMINI_TEXT_MODEL") or _gemini_model_cache or _DEFAULT_GEMINI_FAST_MODEL
    return provider


def generate_structured(
    prompt: str,
    schema: Type[T],
    system: Optional[str] = None,
) -> T:
    """
    Generate a structured LLM response validated against `schema`.

    Provider fallback: tries LLM_PRIMARY first, then LLM_FALLBACK.
    Caching: if LLM_CACHE=1, returns cached response if hit.
    Raises LLMError if all providers fail.
    """
    providers = _resolve_provider_sequence()
    schema_name = schema.__name__

    # 1. Cache lookup (based on primary provider & model)
    primary_prov = providers[0]
    primary_model = (
        (os.getenv("GROQ_MODEL") or _groq_model_cache or "default")
        if primary_prov == "groq"
        else (os.getenv("GEMINI_TEXT_MODEL") or _gemini_model_cache or "default")
    )
    ck = _cache_key(primary_prov, primary_model, prompt, system, schema_name)
    cached = _cache_read(ck)
    if cached is not None:
        try:
            validated = schema.model_validate(cached)
            _last_llm_trace.set(
                {
                    "llm_attempted": True,
                    "llm_succeeded": True,
                    "llm_provider": primary_prov,
                    "llm_model": primary_model,
                    "cached": True,
                    "fallback_used": False,
                    "error_summary": None,
                }
            )
            return validated
        except ValidationError:
            pass  # Incompatible cache; proceed to live call

    # 2. Provider execution with fallback
    errors: Dict[str, str] = {}
    for idx, provider in enumerate(providers):
        try:
            result = _execute_provider_with_repairs(provider, prompt, system, schema)
            _cache_write(ck, result.model_dump())
            _last_llm_trace.set(
                {
                    "llm_attempted": True,
                    "llm_succeeded": True,
                    "llm_provider": provider,
                    "llm_model": _resolve_provider_model_label(provider),
                    "cached": False,
                    "fallback_used": idx > 0,
                    "error_summary": "; ".join(f"{p}: {e[:120]}" for p, e in errors.items()) if errors else None,
                }
            )
            return result
        except Exception as exc:
            error_msg = _redact_secrets(f"{type(exc).__name__}: {str(exc)}")
            errors[provider] = error_msg
            logger.warning("Provider %s failed: %s", provider, error_msg)

    # 3. All providers failed
    detail_lines = [f"{p}: {err}" for p, err in errors.items()]
    summary = _redact_secrets("; ".join(f"{p}: {err[:140]}" for p, err in errors.items()))
    _last_llm_trace.set(
        {
            "llm_attempted": True,
            "llm_succeeded": False,
            "llm_provider": providers[0] if providers else None,
            "llm_model": _resolve_provider_model_label(providers[0]) if providers else None,
            "cached": False,
            "fallback_used": True,
            "error_summary": summary[:280],
        }
    )
    raise LLMError(f"All LLM providers failed. Details: {'; '.join(detail_lines)}")


def stream_text(
    prompt: str,
    system: Optional[str] = None,
    *,
    tier: str = "fast",
    timeout_seconds: Optional[float] = None,
) -> Iterator[str]:
    """Stream plain-text tokens from primary provider with bounded retry & pre-token fallback."""
    providers = _resolve_provider_sequence()
    errors: Dict[str, str] = {}

    for provider in providers:
        stream_fn = _STREAM_PROVIDERS.get(provider)
        if stream_fn is None:
            errors[provider] = f"Unknown LLM provider: {provider!r}"
            continue

        if _is_provider_in_cooldown(provider):
            errors[provider] = "Quota cooldown active; skipped"
            continue

        for attempt in range(_MAX_RETRIES):
            emitted_any = False
            try:
                with _provider_semaphore:
                    for token in stream_fn(prompt, system, tier=tier, timeout_seconds=timeout_seconds):
                        if token:
                            emitted_any = True
                            yield token
                if emitted_any:
                    return
                errors[provider] = "Empty stream returned"
                break
            except Exception as exc:
                safe_err = _redact_secrets(f"{type(exc).__name__}: {str(exc)}")
                errors[provider] = safe_err
                logger.warning("Streaming provider %s failed (attempt %d/%d): %s", provider, attempt + 1, _MAX_RETRIES, safe_err)
                if emitted_any:
                    # Partial tokens already sent to caller; stop cascading to avoid stitched output
                    raise LLMError(
                        f"Streaming interrupted on {provider}: {safe_err}"
                    ) from exc
                if _is_non_retryable_auth_error(exc) or _is_permanent_request_error(exc):
                    break
                if _is_quota_error(exc):
                    _mark_provider_cooldown(provider, exc)
                    break
                if attempt < _MAX_RETRIES - 1:
                    time.sleep(0.35 + random.uniform(0.05, 0.2))

    detail_lines = [f"{p}: {err}" for p, err in errors.items()]
    raise LLMError(f"All streaming LLM providers failed. Details: {'; '.join(detail_lines)}")


def generate_text(
    prompt: str,
    system: Optional[str] = None,
    *,
    tier: str = "fast",
    timeout_seconds: Optional[float] = None,
) -> str:
    """Generate a complete plain-text response using fast-tier provider routing."""
    chunks = list(
        stream_text(
            prompt=prompt,
            system=system,
            tier=tier,
            timeout_seconds=timeout_seconds,
        )
    )
    text = "".join(chunks).strip()
    if not text:
        raise LLMError("LLM returned empty text response.")
    return text


def _call_gemini_vision(
    image_bytes: bytes,
    mime_type: str,
    prompt: str,
    system: Optional[str],
    schema: Type[T],
) -> dict:
    from google.genai import types as genai_types

    model = _discover_gemini_model(tier="capable")
    client = _get_gemini_client(os.environ.get("GEMINI_API_KEY", ""))
    full_prompt = (
        f"{prompt}\n\n"
        "Respond with a single JSON object matching this schema. "
        "Extract ONLY directly visible information from the image; return null or empty lists when unreadable. "
        "Output only valid JSON — no markdown fences.\n"
        f"Schema: {schema.model_json_schema()}"
    )
    config_kwargs: Dict[str, Any] = {"response_mime_type": "application/json"}
    if system:
        config_kwargs["system_instruction"] = system
    try:
        config_kwargs["http_options"] = genai_types.HttpOptions(
            timeout=int(_get_timeout_seconds() * 1000)
        )
    except Exception:
        pass

    img_part = genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    resp = client.models.generate_content(
        model=model,
        contents=[full_prompt, img_part],
        config=genai_types.GenerateContentConfig(**config_kwargs),
    )
    return _extract_json(resp.text or "")


def _call_groq_vision(
    image_bytes: bytes,
    mime_type: str,
    prompt: str,
    system: Optional[str],
    schema: Type[T],
) -> dict:
    import base64

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    client = _get_groq_client(api_key)
    model_ids = [m.id for m in (client.models.list(timeout=5).data or []) if getattr(m, "id", None)]
    vision_model = next(
        (m for m in model_ids if any(tok in m.lower() for tok in ("llama-4-scout", "llama-4-maverick", "vision"))),
        None,
    )
    if not vision_model:
        raise LLMError("No vision-capable Groq model is currently available.")

    b64 = base64.b64encode(image_bytes).decode("ascii")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append(
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"{prompt}\n\n"
                        "Extract ONLY directly visible text and details from the image as JSON matching:\n"
                        f"{schema.model_json_schema()}"
                    ),
                },
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
            ],
        }
    )
    resp = client.chat.completions.create(
        model=vision_model,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.1,
        timeout=_get_timeout_seconds(),
    )
    content = (resp.choices[0].message.content or "") if resp.choices else ""
    return _extract_json(content)


def generate_structured_from_image(
    image_bytes: bytes,
    mime_type: str,
    prompt: str,
    system: Optional[str],
    schema: Type[T],
) -> T:
    """Analyze a product image and validate response against Pydantic schema `schema`.

    Raises LLMError clearly if no vision-capable provider succeeds so callers never fake image parsing.
    """
    providers = _resolve_provider_sequence()
    if not providers:
        raise LLMError("No vision LLM provider configured (GEMINI_API_KEY / GROQ_API_KEY missing).")

    errors: Dict[str, str] = {}
    for provider in providers:
        try:
            with _provider_semaphore:
                if provider == "gemini":
                    raw = _call_gemini_vision(image_bytes, mime_type, prompt, system, schema)
                elif provider == "groq":
                    raw = _call_groq_vision(image_bytes, mime_type, prompt, system, schema)
                else:
                    raise LLMError(f"Unsupported vision provider '{provider}'.")
            return schema.model_validate(raw)
        except Exception as exc:
            if _is_quota_error(exc):
                _mark_provider_cooldown(provider, exc)
            errors[provider] = _redact_secrets(exc)

    detail_lines = [f"{p}: {err}" for p, err in errors.items()]
    raise LLMError(f"Vision extraction unavailable across providers: {'; '.join(detail_lines)}")
