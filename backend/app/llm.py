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

_DEFAULT_GEMINI_FAST_MODEL = "gemini-3.1-flash-lite"
_DEFAULT_GROQ_FAST_MODEL = "openai/gpt-oss-20b"
_GEMINI_RETIRED_MODELS = frozenset(
    {"gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-4-hydrogen"}
)
_GROQ_RETIRED_MODELS = frozenset(
    {"llama-3.1-8b-instant", "llama3-8b-8192", "mixtral-8x7b-32768", "gemma2-9b-it"}
)

T = TypeVar("T", bound=BaseModel)

_client_lock = threading.Lock()
_gemini_clients: Dict[str, Any] = {}
_groq_clients: Dict[str, Any] = {}
_cooldown_lock = threading.Lock()
_provider_cooldowns: Dict[str, float] = {}
_provider_daily_exhausted: Dict[str, bool] = {}
_provider_last_error: Dict[str, str] = {}
_provider_stats: Dict[str, Dict[str, int]] = {}
_invalid_models: Dict[str, set[str]] = {"gemini": set(), "groq": set()}
_verified_models_cache: Dict[str, tuple[float, List[str]]] = {}
_provider_last_request_ts: Dict[str, float] = {}
_provider_token_log: Dict[str, List[tuple[float, int]]] = {"gemini": [], "groq": []}
_native_schema_lock = threading.Lock()
_native_schema_incompatible: set[str] = set()
_demo_seq = os.getenv("LLM_DEMO_SEQUENTIAL", "0").strip().lower() in {"1", "true", "yes"}
_provider_semaphore = threading.BoundedSemaphore(
    1 if _demo_seq else max(1, int(os.getenv("LLM_MAX_CONCURRENCY", "2") or "2"))
)
_per_prov_limit = 1 if _demo_seq else max(1, int(os.getenv("LLM_PROVIDER_MAX_CONCURRENCY", "1") or "1"))
_provider_semaphores: Dict[str, threading.BoundedSemaphore] = {
    "gemini": threading.BoundedSemaphore(_per_prov_limit),
    "groq": threading.BoundedSemaphore(_per_prov_limit),
}
_call_telemetry_ctx: ContextVar[Optional[Dict[str, Any]]] = ContextVar("_call_telemetry_ctx", default=None)


def _record_stat(provider: str, metric: str, delta: int = 1) -> None:
    with _cooldown_lock:
        bucket = _provider_stats.setdefault(
            provider,
            {
                "requests": 0,
                "succeeded": 0,
                "cached_hits": 0,
                "quota_failures": 0,
                "est_prompt_tokens": 0,
                "est_output_tokens": 0,
            },
        )
        bucket[metric] = int(bucket.get(metric, 0)) + delta


def reset_provider_cooldowns() -> None:
    """Clear in-process provider quota cooldowns, invalid model caches, and token windows."""
    with _cooldown_lock:
        _provider_cooldowns.clear()
        _provider_daily_exhausted.clear()
        _provider_last_error.clear()
        _provider_stats.clear()
        _invalid_models["gemini"].clear()
        _invalid_models["groq"].clear()
        _verified_models_cache.clear()
        _provider_last_request_ts.clear()
        _provider_token_log["gemini"].clear()
        _provider_token_log["groq"].clear()
        _gemini_model_cooldowns.clear()
        _groq_model_cooldowns.clear()


def get_provider_availability() -> Dict[str, Any]:
    """Return non-secret live provider quota, cooldown, and token consumption status."""
    now = time.monotonic()
    primary = _get_primary_provider()
    fallback = _get_fallback_provider()
    with _cooldown_lock:
        providers_info: Dict[str, Any] = {}
        for pname, env_key in (("gemini", "GEMINI_API_KEY"), ("groq", "GROQ_API_KEY")):
            raw_key = os.getenv(env_key, "").strip()
            configured = bool(raw_key and raw_key not in {"stub-key", "CHANGE_ME"})
            until = _provider_cooldowns.get(pname)
            remaining = max(0, int(round(until - now))) if until and until > now else 0
            daily_exh = bool(_provider_daily_exhausted.get(pname, False)) and remaining > 0
            providers_info[pname] = {
                "configured": configured,
                "in_cooldown": remaining > 0,
                "cooldown_remaining_seconds": remaining,
                "daily_quota_exhausted": daily_exh,
                "available": configured and remaining == 0,
                "last_error": _provider_last_error.get(pname),
                "stats": dict(_provider_stats.get(pname, {})),
            }
        tavily_raw = os.getenv("TAVILY_API_KEY", "").strip()
        return {
            "primary_provider": primary,
            "fallback_provider": fallback,
            "cache_enabled": _is_cache_enabled(),
            "sequential_demo_mode": _demo_seq,
            "invalid_models": {k: sorted(v) for k, v in _invalid_models.items()},
            "providers": providers_info,
            "tavily_configured": bool(tavily_raw and tavily_raw not in {"stub-key", "CHANGE_ME"}),
        }


def _get_max_output_tokens() -> int:
    raw = os.getenv("LLM_MAX_OUTPUT_TOKENS", "2048").strip()
    try:
        return max(256, min(8192, int(raw)))
    except ValueError:
        return 2048


def _get_max_retries() -> int:
    raw = os.getenv("LLM_MAX_RETRIES", str(_MAX_RETRIES)).strip()
    try:
        return max(1, min(5, int(raw)))
    except ValueError:
        return _MAX_RETRIES


def _get_min_request_interval(provider: str) -> float:
    raw = os.getenv("LLM_MIN_REQUEST_INTERVAL_SECONDS", "").strip()
    if raw:
        try:
            return max(0.0, min(10.0, float(raw)))
        except ValueError:
            pass
    return 0.75 if provider == "groq" else 0.35


def _get_groq_tpm_limit() -> int:
    raw = os.getenv("LLM_GROQ_TPM_LIMIT", "7200").strip()
    try:
        return max(500, int(raw))
    except ValueError:
        return 7200


def _compact_json_schema_str(schema: Type[T]) -> str:
    """Strip verbose schema metadata and whitespace to lower prompt token consumption."""
    try:
        raw_obj = schema.model_json_schema()

        def _strip(node: Any) -> Any:
            if isinstance(node, dict):
                return {
                    k: _strip(v)
                    for k, v in node.items()
                    if k != "title"
                }
            if isinstance(node, list):
                return [_strip(x) for x in node]
            return node

        return json.dumps(_strip(raw_obj), separators=(",", ":"), ensure_ascii=False)
    except Exception:
        return json.dumps(schema.model_json_schema(), separators=(",", ":"), ensure_ascii=False)


def _record_token_usage(provider: str, prompt_tok: int = 0, completion_tok: int = 0, total_tok: int = 0) -> None:
    eff_total = total_tok or (prompt_tok + completion_tok)
    if eff_total > 0:
        now = time.monotonic()
        with _cooldown_lock:
            log = _provider_token_log.setdefault(provider, [])
            log.append((now, eff_total))
            cutoff = now - 60.0
            _provider_token_log[provider] = [(ts, t) for ts, t in log if ts >= cutoff]
    tel = _call_telemetry_ctx.get()
    if isinstance(tel, dict):
        if prompt_tok > 0:
            tel["actual_prompt_tokens"] = int(tel.get("actual_prompt_tokens") or 0) + prompt_tok
        if completion_tok > 0:
            tel["actual_completion_tokens"] = int(tel.get("actual_completion_tokens") or 0) + completion_tok
        if eff_total > 0:
            tel["actual_total_tokens"] = int(tel.get("actual_total_tokens") or 0) + eff_total


def _current_tpm_used(provider: str) -> int:
    now = time.monotonic()
    cutoff = now - 60.0
    with _cooldown_lock:
        log = [(ts, t) for ts, t in _provider_token_log.get(provider, []) if ts >= cutoff]
        _provider_token_log[provider] = log
        return sum(t for _, t in log)


def _get_max_tpm_wait_seconds() -> float:
    raw = os.getenv("LLM_MAX_TPM_WAIT_SECONDS", "48.0").strip()
    try:
        return max(0.0, min(65.0, float(raw)))
    except ValueError:
        return 48.0


def _pace_and_budget_provider(provider: str, est_tokens: int) -> None:
    """Enforce per-provider request spacing and TPM headroom guard before hitting network."""
    # Check Groq TPM budget to avoid avoidable HTTP 429 failures
    if provider == "groq":
        limit = _get_groq_tpm_limit()
        used = _current_tpm_used("groq")
        if used > 0 and (used + est_tokens) > limit:
            with _cooldown_lock:
                log = _provider_token_log.get("groq", [])
                oldest_ts = min((ts for ts, _ in log), default=time.monotonic())
                wait_needed = max(0.0, 60.5 - (time.monotonic() - oldest_ts))
            gem_key = os.getenv("GEMINI_API_KEY", "").strip()
            gem_unavailable = (
                not gem_key
                or gem_key in {"stub-key", "CHANGE_ME"}
                or _is_provider_in_cooldown("gemini")
            )
            max_wait = _get_max_tpm_wait_seconds() if gem_unavailable else 3.5
            if wait_needed <= max_wait and wait_needed > 0:
                logger.info(
                    "Groq TPM window (%d + %d > %d); pacing %.1fs for window reset.",
                    used,
                    est_tokens,
                    limit,
                    wait_needed,
                )
                time.sleep(wait_needed)
            elif wait_needed <= 0:
                pass
            else:
                # Signal rate limit cleanly so scheduler rotates/waits without burning request
                raise RuntimeError(
                    f"429 Groq local TPM budget guard: used={used} + est={est_tokens} > limit={limit}. Try again in {min(wait_needed, 45.0):.1f}s"
                )
    min_gap = _get_min_request_interval(provider)
    if min_gap > 0:
        with _cooldown_lock:
            last_ts = _provider_last_request_ts.get(provider, 0.0)
            elapsed = time.monotonic() - last_ts
            sleep_for = max(0.0, min_gap - elapsed) if last_ts > 0 else 0.0
            _provider_last_request_ts[provider] = time.monotonic() + sleep_for
        if sleep_for > 0:
            time.sleep(sleep_for)


def _acquire_provider_slots(provider: str, est_tokens: int):
    """Acquire shared global and per-provider concurrency permits safely."""
    _provider_semaphore.acquire()
    prov_sem = _provider_semaphores.get(provider)
    if prov_sem is not None:
        prov_sem.acquire()
    try:
        _pace_and_budget_provider(provider, est_tokens)
    except Exception:
        if prov_sem is not None:
            prov_sem.release()
        _provider_semaphore.release()
        raise


def _release_provider_slots(provider: str) -> None:
    prov_sem = _provider_semaphores.get(provider)
    if prov_sem is not None:
        try:
            prov_sem.release()
        except ValueError:
            pass
    try:
        _provider_semaphore.release()
    except ValueError:
        pass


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
_groq_model_cooldowns: Dict[str, float] = {}
_groq_last_used_model: Optional[str] = None
_GROQ_FALLBACK_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")


def verify_provider_models(provider: str, *, force_refresh: bool = False) -> List[str]:
    """Query live provider model catalog safely (cached 300s), filtering out retired models."""
    now = time.monotonic()
    with _cooldown_lock:
        cached = _verified_models_cache.get(provider)
        if cached and not force_refresh and (now - cached[0]) < 300.0:
            return list(cached[1])

    models_out: List[str] = []
    if provider == "groq":
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        if api_key and api_key != "stub-key":
            try:
                client = _get_groq_client(api_key)
                raw = [m.id for m in (client.models.list(timeout=5).data or []) if getattr(m, "id", None)]
                models_out = [
                    m for m in raw
                    if m not in _GROQ_RETIRED_MODELS
                    and not any(bad in m.lower() for bad in ("whisper", "guard", "orpheus"))
                ]
            except Exception:
                models_out = []
    elif provider == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if api_key and api_key != "stub-key":
            try:
                client = _get_gemini_client(api_key)
                models_out = [
                    str(m.name).removeprefix("models/")
                    for m in client.models.list()
                    if hasattr(m, "supported_actions")
                    and "generateContent" in (m.supported_actions or [])
                    and str(getattr(m, "name", "")).removeprefix("models/") not in _GEMINI_RETIRED_MODELS
                    and not any(bad in str(getattr(m, "name", "")).lower() for bad in ("image", "tts", "embedding", "robotics", "computer-use", "nano-banana", "lyria", "transcribe"))
                ]
            except Exception:
                models_out = []

    if models_out:
        with _cooldown_lock:
            _verified_models_cache[provider] = (now, list(models_out))
    return models_out


def _discover_groq_model(tier: str = "capable") -> str:
    global _groq_model_cache
    verified = verify_provider_models("groq")
    invalid = _invalid_models.get("groq", set())
    if tier == "fast":
        fast_override = os.getenv("GROQ_FAST_MODEL", "").strip()
        if fast_override and fast_override not in invalid and fast_override not in _GROQ_RETIRED_MODELS:
            if not verified or fast_override in verified:
                return fast_override
    override = os.getenv("GROQ_MODEL", "").strip()
    if override and override not in invalid and override not in _GROQ_RETIRED_MODELS:
        if not verified or override in verified:
            return override
    if _groq_model_cache and _groq_model_cache not in invalid:
        return _groq_model_cache

    model_ids = [m for m in verified if m not in invalid]
    if not model_ids:
        return _DEFAULT_GROQ_FAST_MODEL if tier == "fast" else _GROQ_FALLBACK_MODELS[0]

    preference = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")

    def _score(mid: str) -> int:
        for i, kw in enumerate(preference):
            if kw == mid:
                return i
        return len(preference)

    model_ids.sort(key=_score)
    _groq_model_cache = model_ids[0]
    return _groq_model_cache


def _candidate_groq_models(tier: str = "capable") -> List[str]:
    primary = _discover_groq_model(tier=tier)
    now = time.monotonic()
    invalid = _invalid_models.get("groq", set())
    verified = verify_provider_models("groq")
    raw = [primary, *_GROQ_FALLBACK_MODELS, *verified[:4]]
    deduped: List[str] = []
    for m in raw:
        clean = (m or "").strip()
        if clean and clean not in invalid and clean not in _GROQ_RETIRED_MODELS and clean not in deduped:
            if not verified or clean in verified:
                deduped.append(clean)
    healthy = [m for m in deduped if _groq_model_cooldowns.get(m, 0.0) <= now]
    return healthy or deduped or [_DEFAULT_GROQ_FAST_MODEL]


def _call_groq_native(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    client = _get_groq_client(os.environ.get("GROQ_API_KEY", ""))
    messages = []
    schema_instruction = (
        "Respond strictly with JSON matching schema: "
        f"{_compact_json_schema_str(schema)}"
    )
    sys_content = f"{system}\n\n{schema_instruction}" if system else schema_instruction
    messages.append({"role": "system", "content": sys_content})
    messages.append({"role": "user", "content": prompt})

    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=_get_max_output_tokens(),
        timeout=_get_timeout_seconds(),
        response_format={"type": "json_object"},
    )
    usage = getattr(resp, "usage", None)
    if usage is not None:
        _record_token_usage(
            "groq",
            int(getattr(usage, "prompt_tokens", 0) or 0),
            int(getattr(usage, "completion_tokens", 0) or 0),
            int(getattr(usage, "total_tokens", 0) or 0),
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
        f"Respond ONLY with a single JSON object matching this schema:\n"
        f"{_compact_json_schema_str(schema)}\n"
        "No markdown or text outside the JSON."
    )
    messages = [
        {"role": "system", "content": schema_prompt},
        {"role": "user", "content": prompt},
    ]
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=_get_max_output_tokens(),
        timeout=_get_timeout_seconds(),
    )
    usage = getattr(resp, "usage", None)
    if usage is not None:
        _record_token_usage(
            "groq",
            int(getattr(usage, "prompt_tokens", 0) or 0),
            int(getattr(usage, "completion_tokens", 0) or 0),
            int(getattr(usage, "total_tokens", 0) or 0),
        )
    text = resp.choices[0].message.content or ""
    return _extract_json(text)


def _call_groq_for_model(model: str, prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    try:
        return _call_groq_native(prompt, system, schema, model)
    except Exception as native_err:
        if _is_non_retryable_auth_error(native_err) or _is_quota_error(native_err) or _is_permanent_request_error(native_err):
            raise
        logger.warning(
            "Groq native structured output failed on %s (%s). Switching to JSON text extraction.",
            model,
            type(native_err).__name__,
        )
        return _call_groq_text_fallback(prompt, system, schema, model)


def _call_groq(prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    global _groq_last_used_model
    models = _candidate_groq_models(tier="capable")
    last_err: Optional[Exception] = None
    tel = _call_telemetry_ctx.get()
    for idx, model in enumerate(models):
        try:
            res = _call_groq_for_model(model, prompt, system, schema)
            _groq_last_used_model = model
            if isinstance(tel, dict):
                tel["actual_model"] = model
            return res
        except Exception as exc:
            last_err = exc
            if _is_non_retryable_auth_error(exc):
                raise
            is_invalid = _is_permanent_request_error(exc)
            if is_invalid:
                _invalid_models.setdefault("groq", set()).add(model)
            is_model_quota_or_overload = _is_transient_overload_error(exc) or (_is_quota_error(exc) and not _is_daily_quota_error(exc))
            if (is_invalid or is_model_quota_or_overload) and idx < len(models) - 1:
                if is_model_quota_or_overload:
                    _groq_model_cooldowns[model] = time.monotonic() + 65.0
                if isinstance(tel, dict):
                    tel["retry_reason"] = f"Groq model '{model}' {type(exc).__name__} -> failover to '{models[idx + 1]}'"
                logger.warning(
                    "Groq model '%s' failed (%s); failing over within Groq to '%s'.",
                    model,
                    type(exc).__name__,
                    models[idx + 1],
                )
                continue
            raise
    if last_err is not None:
        raise last_err
    raise RuntimeError("No verified Groq model candidates available.")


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
    client = _get_groq_client(api_key)
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    models = _candidate_groq_models(tier=tier)
    last_err: Optional[Exception] = None
    for idx, model in enumerate(models):
        emitted = False
        try:
            stream = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=_get_max_output_tokens(),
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
                    emitted = True
                    yield content
            return
        except Exception as exc:
            last_err = exc
            if emitted or _is_non_retryable_auth_error(exc):
                raise
            is_invalid = _is_permanent_request_error(exc)
            if is_invalid:
                _invalid_models.setdefault("groq", set()).add(model)
            is_model_err = is_invalid or _is_transient_overload_error(exc) or (_is_quota_error(exc) and not _is_daily_quota_error(exc))
            if is_model_err and idx < len(models) - 1:
                if not is_invalid:
                    _groq_model_cooldowns[model] = time.monotonic() + 65.0
                continue
            raise
    if last_err is not None:
        raise last_err


# ---------------------------------------------------------------------------
# Provider: Gemini
# ---------------------------------------------------------------------------

_gemini_model_cache: Optional[str] = None
_gemini_model_cooldowns: Dict[str, float] = {}
_gemini_last_used_model: Optional[str] = None
_GEMINI_TEXT_KEYWORDS = ("gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-3.6-flash", "gemini-flash-lite-latest", "flash")
_GEMINI_FALLBACK_MODELS = ("gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-3.5-flash-lite")


def _discover_gemini_model(tier: str = "capable") -> str:
    global _gemini_model_cache
    verified = verify_provider_models("gemini")
    invalid = _invalid_models.get("gemini", set())
    if tier == "fast":
        fast_override = os.getenv("GEMINI_FAST_MODEL", "").strip()
        if fast_override and fast_override not in invalid and fast_override not in _GEMINI_RETIRED_MODELS:
            if not verified or fast_override in verified:
                return fast_override
    override = os.getenv("GEMINI_TEXT_MODEL", "").strip()
    if override and override not in invalid and override not in _GEMINI_RETIRED_MODELS:
        if not verified or override in verified:
            return override
    if _gemini_model_cache and _gemini_model_cache not in invalid:
        return _gemini_model_cache
    if tier == "fast":
        return _DEFAULT_GEMINI_FAST_MODEL

    if verified:
        for kw in _GEMINI_TEXT_KEYWORDS:
            match = next((m for m in verified if kw in m.lower() and m not in invalid), None)
            if match:
                _gemini_model_cache = match
                return match
        _gemini_model_cache = verified[0]
        return _gemini_model_cache
    return _GEMINI_FALLBACK_MODELS[0]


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
        "max_output_tokens": _get_max_output_tokens(),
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
    um = getattr(resp, "usage_metadata", None)
    if um is not None:
        _record_token_usage(
            "gemini",
            int(getattr(um, "prompt_token_count", 0) or 0),
            int(getattr(um, "candidates_token_count", 0) or 0),
            int(getattr(um, "total_token_count", 0) or 0),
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
        "Respond ONLY with JSON matching schema:\n"
        f"{_compact_json_schema_str(schema)}"
    )
    config_kwargs: Dict[str, Any] = {
        "response_mime_type": "application/json",
        "max_output_tokens": _get_max_output_tokens(),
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
    um = getattr(resp, "usage_metadata", None)
    if um is not None:
        _record_token_usage(
            "gemini",
            int(getattr(um, "prompt_token_count", 0) or 0),
            int(getattr(um, "candidates_token_count", 0) or 0),
            int(getattr(um, "total_token_count", 0) or 0),
        )
    text = resp.text or ""
    return _extract_json(text)


def _candidate_gemini_models(tier: str = "capable") -> List[str]:
    override = os.getenv("GEMINI_TEXT_MODEL", "").strip() if tier != "fast" else os.getenv("GEMINI_FAST_MODEL", "").strip()
    primary = _discover_gemini_model(tier=tier)
    now = time.monotonic()
    invalid = _invalid_models.get("gemini", set())
    raw = [override, primary, *_GEMINI_FALLBACK_MODELS] if override else [primary, *_GEMINI_FALLBACK_MODELS]
    deduped: List[str] = []
    for m in raw:
        clean = (m or "").strip()
        if clean and clean not in invalid and clean not in deduped:
            deduped.append(clean)
    healthy = [m for m in deduped if _gemini_model_cooldowns.get(m, 0.0) <= now]
    return healthy or deduped or [_DEFAULT_GEMINI_FAST_MODEL]


def _call_gemini_for_model(model: str, prompt: str, system: Optional[str], schema: Type[T]) -> dict:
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
            raise
        logger.warning(
            "Gemini native response_schema incompatible for %s (%s). Switching to JSON text extraction.",
            schema.__name__,
            type(native_err).__name__,
        )
        return _call_gemini_text_fallback(prompt, system, schema, model)


def _call_gemini(prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    global _gemini_last_used_model
    models = _candidate_gemini_models(tier="capable")
    last_err: Optional[Exception] = None
    tel = _call_telemetry_ctx.get()
    for idx, model in enumerate(models):
        try:
            res = _call_gemini_for_model(model, prompt, system, schema)
            _gemini_last_used_model = model
            if isinstance(tel, dict):
                tel["actual_model"] = model
            return res
        except Exception as exc:
            last_err = exc
            if _is_non_retryable_auth_error(exc):
                raise
            is_invalid = _is_permanent_request_error(exc)
            if is_invalid:
                _invalid_models.setdefault("gemini", set()).add(model)
            msg_low = str(exc).lower()
            is_model_level_issue = (
                is_invalid
                or _is_transient_overload_error(exc)
                or (_is_quota_error(exc) and not _is_daily_quota_error(exc))
                or ("404" in msg_low or "not found" in msg_low or "high demand" in msg_low or "503" in msg_low)
            )
            if is_model_level_issue and idx < len(models) - 1:
                if not is_invalid:
                    _gemini_model_cooldowns[model] = time.monotonic() + 180.0
                if isinstance(tel, dict):
                    tel["retry_reason"] = f"Gemini model '{model}' {type(exc).__name__} -> failover to '{models[idx + 1]}'"
                logger.warning(
                    "Gemini model '%s' failed (%s); failing over within Gemini to '%s'.",
                    model,
                    type(exc).__name__,
                    models[idx + 1],
                )
                continue
            raise
    if last_err is not None:
        raise last_err
    raise RuntimeError("No Gemini model candidates available.")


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
    client = _get_gemini_client(api_key)
    config_kwargs: Dict[str, Any] = {"max_output_tokens": _get_max_output_tokens()}
    if system:
        config_kwargs["system_instruction"] = system
    timeout_ms = int(_get_timeout_seconds(timeout_seconds) * 1000)
    try:
        config_kwargs["http_options"] = genai_types.HttpOptions(timeout=timeout_ms)
    except Exception:
        pass

    config = genai_types.GenerateContentConfig(**config_kwargs)
    models = _candidate_gemini_models(tier=tier)
    last_err: Optional[Exception] = None
    for idx, model in enumerate(models):
        emitted = False
        try:
            stream = client.models.generate_content_stream(
                model=model,
                contents=prompt,
                config=config,
            )
            for chunk in stream:
                chunk_text = getattr(chunk, "text", None)
                if chunk_text:
                    emitted = True
                    yield chunk_text
            return
        except Exception as exc:
            last_err = exc
            if emitted or _is_non_retryable_auth_error(exc):
                raise
            is_invalid = _is_permanent_request_error(exc)
            if is_invalid:
                _invalid_models.setdefault("gemini", set()).add(model)
            is_model_err = is_invalid or _is_transient_overload_error(exc) or (_is_quota_error(exc) and not _is_daily_quota_error(exc))
            if is_model_err and idx < len(models) - 1:
                if not is_invalid:
                    _gemini_model_cooldowns[model] = time.monotonic() + 180.0
                continue
            raise
    if last_err is not None:
        raise last_err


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
    if _is_quota_error(exc):
        return False
    msg = str(exc).lower()
    for phrase in _AUTH_ERROR_PHRASES:
        if phrase.isdigit():
            if re.search(r"\b" + phrase + r"\b", msg):
                return True
        elif phrase in msg:
            return True
    return False


def _is_permanent_request_error(exc: Exception) -> bool:
    if _is_quota_error(exc):
        return False
    msg = str(exc).lower()
    for phrase in _PERMANENT_REQUEST_PHRASES:
        if phrase.isdigit():
            if re.search(r"\b" + phrase + r"\b", msg):
                return True
        elif phrase in msg:
            return True
    return False


def _is_transient_overload_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    name = type(exc).__name__.lower()
    return isinstance(exc, TimeoutError) or "timeout" in name or any(
        phrase in msg for phrase in _TRANSIENT_OVERLOAD_PHRASES
    )


def _is_daily_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    if any(p in msg for p in ("perday", "per day", "generaterequestsperday", "daily limit", "tpd", "rpd")):
        return True
    m = re.search(r"retry\s*(?:after|in|delay)?[:=\s]+(\d+(?:\.\d+)?)\s*s", msg, re.IGNORECASE)
    if m:
        try:
            if float(m.group(1)) >= 300.0:
                return True
        except ValueError:
            pass
    return False


def _extract_retry_after_seconds(exc: Exception) -> float:
    msg = str(exc)
    is_daily = _is_daily_quota_error(exc)
    m = re.search(r"retry\s*(?:after|in|delay)?[:=\s]+(\d+(?:\.\d+)?)\s*s", msg, re.IGNORECASE)
    if m:
        try:
            val = float(m.group(1))
            cap = 3600.0 if is_daily else 120.0
            return max(10.0, min(cap, val))
        except ValueError:
            pass
    return 1800.0 if is_daily else _DEFAULT_QUOTA_COOLDOWN_SECONDS


def _mark_provider_cooldown(provider: str, exc: Exception) -> None:
    secs = _extract_retry_after_seconds(exc)
    is_daily = _is_daily_quota_error(exc)
    until = time.monotonic() + secs
    with _cooldown_lock:
        _provider_cooldowns[provider] = max(_provider_cooldowns.get(provider, 0.0), until)
        if is_daily:
            _provider_daily_exhausted[provider] = True
        _provider_last_error[provider] = _redact_secrets(str(exc))[:180]


def _is_provider_in_cooldown(provider: str) -> bool:
    now = time.monotonic()
    with _cooldown_lock:
        until = _provider_cooldowns.get(provider)
        if until is None:
            return False
        if now >= until:
            _provider_cooldowns.pop(provider, None)
            _provider_daily_exhausted.pop(provider, None)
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

    est_tokens = max(1, (len(prompt) + len(system or "")) // 4)
    _record_stat(provider, "requests", 1)
    _record_stat(provider, "est_prompt_tokens", est_tokens)
    tel = _call_telemetry_ctx.get()
    max_retries = _get_max_retries()
    last_exc: Exception = RuntimeError("unreachable")

    for attempt in range(max_retries):
        if isinstance(tel, dict):
            tel["attempt_count"] = int(tel.get("attempt_count") or 0) + 1
        _acquire_provider_slots(provider, est_tokens)
        try:
            res = fn(prompt, system, schema)
            _record_stat(provider, "succeeded", 1)
            est_out = 0
            try:
                est_out = max(1, len(json.dumps(res, default=str)) // 4)
                _record_stat(provider, "est_output_tokens", est_out)
            except Exception:
                pass
            if isinstance(tel, dict) and not tel.get("actual_total_tokens"):
                _record_token_usage(provider, est_tokens, est_out, est_tokens + est_out)
            return res
        except Exception as exc:
            last_exc = exc
            if _is_non_retryable_auth_error(exc):
                with _cooldown_lock:
                    _provider_last_error[provider] = _redact_secrets(str(exc))[:180]
                if isinstance(tel, dict):
                    tel["response_status"] = "AUTH_ERROR"
                logger.warning("LLM credential/auth failure on %s — skipping retries.", provider)
                raise
            if _is_permanent_request_error(exc):
                with _cooldown_lock:
                    _provider_last_error[provider] = _redact_secrets(str(exc))[:180]
                if isinstance(tel, dict):
                    tel["response_status"] = "INVALID_MODEL_404"
                logger.warning("LLM permanent model/request error on %s — skipping retries.", provider)
                raise
            if _is_quota_error(exc):
                _record_stat(provider, "quota_failures", 1)
                msg_low = str(exc).lower()
                is_daily = _is_daily_quota_error(exc)
                m_short = re.search(r"try again in\s+(\d+(?:\.\d+)?)\s*s", msg_low)
                short_wait = float(m_short.group(1)) if m_short else None
                if (
                    not is_daily
                    and short_wait is not None
                    and short_wait <= 6.0
                    and attempt < max_retries - 1
                ):
                    sleep_secs = short_wait + 0.4
                    if isinstance(tel, dict):
                        tel["retry_reason"] = f"HTTP 429 rate limit on {provider}; waiting {sleep_secs:.1f}s"
                    logger.warning(
                        "LLM %s hit short per-minute TPM limit — waiting %.2fs before retry.",
                        provider, sleep_secs,
                    )
                    time.sleep(sleep_secs)
                    continue
                _mark_provider_cooldown(provider, exc)
                if isinstance(tel, dict):
                    tel["response_status"] = "DAILY_QUOTA_EXHAUSTED" if is_daily else "RATE_LIMIT_429"
                logger.warning("LLM %s quota exhausted on %s — cooling down cleanly without repeated retries.", "daily" if is_daily else "rate", provider)
                raise
            if attempt < max_retries - 1:
                sleep_secs = (_BACKOFF_BASE * (2 ** attempt)) + random.uniform(0.05, 0.25)
                if isinstance(tel, dict):
                    tel["retry_reason"] = f"Transient error on {provider} attempt {attempt + 1}: {type(exc).__name__}"
                logger.warning(
                    "LLM call to %s failed (attempt %d/%d): %s. Retrying in %.2fs.",
                    provider, attempt + 1, max_retries, _redact_secrets(exc), sleep_secs,
                )
                time.sleep(sleep_secs)
            elif _is_transient_overload_error(exc):
                _mark_provider_cooldown(provider, exc)
                if isinstance(tel, dict):
                    tel["response_status"] = "OVERLOAD_503"
                logger.warning(
                    "LLM provider %s unavailable/timed out after %d attempts — cooling down and falling back.",
                    provider, max_retries,
                )
        finally:
            _release_provider_slots(provider)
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
        return _groq_last_used_model or os.getenv("GROQ_MODEL") or _groq_model_cache or _DEFAULT_GROQ_FAST_MODEL
    if provider == "gemini":
        return _gemini_last_used_model or os.getenv("GEMINI_TEXT_MODEL") or _gemini_model_cache or _DEFAULT_GEMINI_FAST_MODEL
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
    req_est_tokens = max(1, (len(prompt) + len(system or "")) // 4)
    configured_primary = _get_primary_provider() or (providers[0] if providers else "gemini")

    # 1. Cache lookup (based on primary provider & model)
    primary_prov = providers[0]
    primary_model = (
        (os.getenv("GROQ_MODEL") or _groq_model_cache or _DEFAULT_GROQ_FAST_MODEL)
        if primary_prov == "groq"
        else (os.getenv("GEMINI_TEXT_MODEL") or _gemini_model_cache or _DEFAULT_GEMINI_FAST_MODEL)
    )
    ck = _cache_key(primary_prov, primary_model, prompt, system, schema_name)
    cached = _cache_read(ck)
    if cached is not None:
        try:
            validated = schema.model_validate(cached)
            _record_stat(primary_prov, "cached_hits", 1)
            _last_llm_trace.set(
                {
                    "llm_attempted": True,
                    "llm_succeeded": True,
                    "primary_provider": configured_primary,
                    "llm_provider": primary_prov,
                    "actual_provider_used": primary_prov,
                    "llm_model": primary_model,
                    "actual_model": primary_model,
                    "attempt_count": 0,
                    "request_token_estimate": req_est_tokens,
                    "response_token_usage": 0,
                    "total_token_usage": 0,
                    "response_status": "CACHED_HIT",
                    "retry_reason": None,
                    "cached": True,
                    "fallback_used": False,
                    "quota_exhausted": False,
                    "daily_quota_exhausted": False,
                    "error_summary": None,
                }
            )
            return validated
        except ValidationError:
            pass  # Incompatible cache; proceed to live call

    # 2. Provider execution with fallback
    errors: Dict[str, str] = {}
    tel_state: Dict[str, Any] = {"attempt_count": 0, "retry_reason": None, "response_status": None, "actual_model": None}
    tok = _call_telemetry_ctx.set(tel_state)
    try:
        for idx, provider in enumerate(providers):
            try:
                result = _execute_provider_with_repairs(provider, prompt, system, schema)
                _cache_write(ck, result.model_dump())
                eff_model = tel_state.get("actual_model") or _resolve_provider_model_label(provider)
                _last_llm_trace.set(
                    {
                        "llm_attempted": True,
                        "llm_succeeded": True,
                        "primary_provider": configured_primary,
                        "llm_provider": provider,
                        "actual_provider_used": provider,
                        "llm_model": eff_model,
                        "actual_model": eff_model,
                        "attempt_count": max(1, int(tel_state.get("attempt_count") or 1)),
                        "request_token_estimate": tel_state.get("actual_prompt_tokens") or req_est_tokens,
                        "response_token_usage": tel_state.get("actual_completion_tokens"),
                        "total_token_usage": tel_state.get("actual_total_tokens"),
                        "response_status": "SUCCESS",
                        "retry_reason": tel_state.get("retry_reason") or (
                            f"Cross-provider failover from {configured_primary}" if provider != configured_primary else None
                        ),
                        "cached": False,
                        "fallback_used": idx > 0 or provider != configured_primary,
                        "quota_exhausted": False,
                        "daily_quota_exhausted": False,
                        "error_summary": "; ".join(f"{p}: {e[:120]}" for p, e in errors.items()) if errors else None,
                    }
                )
                return result
            except Exception as exc:
                error_msg = _redact_secrets(f"{type(exc).__name__}: {str(exc)}")
                errors[provider] = error_msg
                logger.warning("Provider %s failed: %s", provider, error_msg)
    finally:
        _call_telemetry_ctx.reset(tok)

    # 3. All providers failed
    detail_lines = [f"{p}: {err}" for p, err in errors.items()]
    summary = _redact_secrets("; ".join(f"{p}: {err[:140]}" for p, err in errors.items()))
    summary_low = summary.lower()
    quota_flag = any(p in summary_low for p in _QUOTA_PHRASES) or "cooldown active" in summary_low
    daily_flag = any(p in summary_low for p in ("perday", "per day", "generaterequestsperday", "daily limit", "tpd", "rpd")) or any(_provider_daily_exhausted.get(p) for p in providers)
    _last_llm_trace.set(
        {
            "llm_attempted": True,
            "llm_succeeded": False,
            "primary_provider": configured_primary,
            "llm_provider": providers[0] if providers else None,
            "actual_provider_used": None,
            "llm_model": _resolve_provider_model_label(providers[0]) if providers else None,
            "actual_model": None,
            "attempt_count": int(tel_state.get("attempt_count") or 0),
            "request_token_estimate": req_est_tokens,
            "response_token_usage": None,
            "total_token_usage": None,
            "response_status": tel_state.get("response_status") or ("QUOTA_EXHAUSTED" if quota_flag else "FAILED"),
            "retry_reason": tel_state.get("retry_reason"),
            "cached": False,
            "fallback_used": True,
            "quota_exhausted": quota_flag,
            "daily_quota_exhausted": daily_flag,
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
    est_tokens = max(1, (len(prompt) + len(system or "")) // 4)
    max_retries = _get_max_retries()

    for provider in providers:
        stream_fn = _STREAM_PROVIDERS.get(provider)
        if stream_fn is None:
            errors[provider] = f"Unknown LLM provider: {provider!r}"
            continue

        if _is_provider_in_cooldown(provider):
            errors[provider] = "Quota cooldown active; skipped"
            continue

        for attempt in range(max_retries):
            emitted_any = False
            _acquire_provider_slots(provider, est_tokens)
            try:
                _record_stat(provider, "requests", 1)
                _record_stat(provider, "est_prompt_tokens", est_tokens)
                for token in stream_fn(prompt, system, tier=tier, timeout_seconds=timeout_seconds):
                    if token:
                        emitted_any = True
                        yield token
                if emitted_any:
                    _record_stat(provider, "succeeded", 1)
                    return
                errors[provider] = "Empty stream returned"
                break
            except Exception as exc:
                safe_err = _redact_secrets(f"{type(exc).__name__}: {str(exc)}")
                errors[provider] = safe_err
                logger.warning("Streaming provider %s failed (attempt %d/%d): %s", provider, attempt + 1, max_retries, safe_err)
                if emitted_any:
                    # Partial tokens already sent to caller; stop cascading to avoid stitched output
                    raise LLMError(
                        f"Streaming interrupted on {provider}: {safe_err}"
                    ) from exc
                if _is_non_retryable_auth_error(exc) or _is_permanent_request_error(exc):
                    break
                if _is_quota_error(exc):
                    _record_stat(provider, "quota_failures", 1)
                    _mark_provider_cooldown(provider, exc)
                    break
                if attempt < max_retries - 1:
                    time.sleep(0.35 + random.uniform(0.05, 0.2))
            finally:
                _release_provider_slots(provider)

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
        if _is_provider_in_cooldown(provider):
            errors[provider] = "Quota cooldown active; skipped"
            continue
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
