"""
backend/app/llm.py
==================
Single LLM wrapper used by every Prodapt agent.

Public API
----------
    result = generate_structured(prompt, MyPydanticSchema, system="You are…")

Features
--------
- Provider priority controlled by LLM_PRIMARY / LLM_FALLBACK env vars.
  Defaults: primary=gemini, fallback=groq.
- Model names read from GROQ_MODEL / GEMINI_TEXT_MODEL env vars.
  If unset, dynamically discovered at runtime by listing available models.
- Native structured output first:
    - Gemini: GenerateContentConfig(response_mime_type="application/json", response_schema=schema)
    - Groq: response_format={"type": "json_object"}
- Structured output fallback:
    - If native structured output is rejected or fails to produce valid JSON,
      falls back to prompting for JSON with schema in system prompt,
      extracting JSON from the response text (fences, substring), and validating.
- Schema validation retry/repair:
    - If validation fails, tries up to 2 repair attempts sending the error back.
- Provider fallback:
    - If primary provider fails (network, rate limit, invalid response, schema
      validation error after repairs), logs error and tries fallback provider.
    - If both fail, raises custom LLMError with details from both attempts.
- On-disk response cache:
    - If LLM_CACHE=1, keyed by SHA-256(provider + model + prompt + system + schema_name).
    - Stored in backend/.llm_cache/ (git-ignored).
- Zero secret exposure:
    - Never prints or logs API keys or credentials.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

# Load .env from backend/ directory if available
load_dotenv(Path(__file__).parent.parent / ".env", override=False)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants & Configuration Helpers
# ---------------------------------------------------------------------------

_CACHE_DIR = Path(__file__).parent.parent / ".llm_cache"
_MAX_RETRIES = 3
_BACKOFF_BASE = 2.0  # seconds
_QUOTA_PHRASES = frozenset(
    ["quota", "daily limit", "rate limit exceeded", "resource_exhausted"]
)

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Raised when all providers and repair attempts are exhausted."""
    pass


def _is_cache_enabled() -> bool:
    return os.getenv("LLM_CACHE", "0").strip() == "1"


def _get_primary_provider() -> str:
    return os.getenv("LLM_PRIMARY", "gemini").lower().strip()


def _get_fallback_provider() -> str:
    return os.getenv("LLM_FALLBACK", "groq").lower().strip()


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


def _discover_groq_model() -> str:
    global _groq_model_cache
    override = os.getenv("GROQ_MODEL", "").strip()
    if override:
        return override
    if _groq_model_cache:
        return _groq_model_cache

    from groq import Groq

    client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
    try:
        model_ids = [m.id for m in (client.models.list().data or []) if m.id]
    except Exception:
        model_ids = []

    preference = ("llama3-8b", "llama-3", "gemma", "mixtral")

    def _score(mid: str) -> int:
        for i, kw in enumerate(preference):
            if kw in mid.lower():
                return i
        return len(preference)

    model_ids.sort(key=_score)
    _groq_model_cache = model_ids[0] if model_ids else "llama3-8b-8192"
    return _groq_model_cache


def _call_groq_native(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    from groq import Groq

    client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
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
        timeout=30,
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
    from groq import Groq

    client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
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
        timeout=30,
    )
    text = resp.choices[0].message.content or ""
    return _extract_json(text)


def _call_groq(prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    model = _discover_groq_model()
    try:
        return _call_groq_native(prompt, system, schema, model)
    except Exception as native_err:
        logger.warning(
            "Groq native structured output failed (%s). Falling back to JSON text extraction.",
            type(native_err).__name__,
        )
        return _call_groq_text_fallback(prompt, system, schema, model)


# ---------------------------------------------------------------------------
# Provider: Gemini
# ---------------------------------------------------------------------------

_gemini_model_cache: Optional[str] = None
_GEMINI_TEXT_KEYWORDS = ("flash", "gemini-2.0", "gemini-1.5")


def _discover_gemini_model() -> str:
    global _gemini_model_cache
    override = os.getenv("GEMINI_TEXT_MODEL", "").strip()
    if override:
        return override
    if _gemini_model_cache:
        return _gemini_model_cache

    from google import genai

    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))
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
        and "image" not in (m.name or "").lower()
    ]
    if not candidates:
        candidates = [
            m
            for m in models
            if hasattr(m, "supported_actions")
            and "generateContent" in (m.supported_actions or [])
        ]
    candidates.sort(key=lambda m: m.name or "", reverse=True)
    _gemini_model_cache = candidates[0].name if candidates else "gemini-2.0-flash"
    return _gemini_model_cache


def _call_gemini_native(
    prompt: str,
    system: Optional[str],
    schema: Type[T],
    model: str,
) -> dict:
    from google import genai
    from google.genai import types as genai_types

    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))
    config_kwargs: Dict[str, Any] = {
        "response_mime_type": "application/json",
        "response_schema": schema,
    }
    if system:
        config_kwargs["system_instruction"] = system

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
    from google import genai
    from google.genai import types as genai_types

    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))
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

    resp = client.models.generate_content(
        model=model,
        contents=full_prompt,
        config=genai_types.GenerateContentConfig(**config_kwargs),
    )
    text = resp.text or ""
    return _extract_json(text)


def _call_gemini(prompt: str, system: Optional[str], schema: Type[T]) -> dict:
    model = _discover_gemini_model()
    try:
        return _call_gemini_native(prompt, system, schema, model)
    except Exception as native_err:
        logger.warning(
            "Gemini native response_schema failed (%s). Falling back to JSON text extraction.",
            type(native_err).__name__,
        )
        return _call_gemini_text_fallback(prompt, system, schema, model)


# ---------------------------------------------------------------------------
# Dispatch & Retry Execution
# ---------------------------------------------------------------------------

_PROVIDERS: dict[str, Callable[[str, Optional[str], Type[Any]], dict]] = {
    "groq": _call_groq,
    "gemini": _call_gemini,
}


def _is_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(phrase in msg for phrase in _QUOTA_PHRASES)


def _call_provider_with_retry(
    provider: str,
    prompt: str,
    system: Optional[str],
    schema: Type[T],
) -> dict:
    fn = _PROVIDERS.get(provider)
    if fn is None:
        raise ValueError(f"Unknown LLM provider: {provider!r}")

    last_exc: Exception = RuntimeError("unreachable")
    for attempt in range(_MAX_RETRIES):
        try:
            return fn(prompt, system, schema)
        except Exception as exc:
            last_exc = exc
            if _is_quota_error(exc):
                logger.warning("LLM quota exhausted on %s — skipping retries.", provider)
                raise
            if attempt < _MAX_RETRIES - 1:
                sleep_secs = _BACKOFF_BASE ** attempt
                logger.warning(
                    "LLM call to %s failed (attempt %d/%d): %s. Retrying in %.1fs.",
                    provider, attempt + 1, _MAX_RETRIES, exc, sleep_secs,
                )
                time.sleep(sleep_secs)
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
# Public Entrypoint
# ---------------------------------------------------------------------------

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
    primary = _get_primary_provider()
    fallback = _get_fallback_provider()

    providers: List[str] = []
    for p in (primary, fallback):
        if p and p not in providers:
            providers.append(p)

    if not providers:
        providers = ["gemini", "groq"]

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
            return schema.model_validate(cached)
        except ValidationError:
            pass  # Incompatible cache; proceed to live call

    # 2. Provider execution with fallback
    errors: Dict[str, str] = {}
    for provider in providers:
        try:
            result = _execute_provider_with_repairs(provider, prompt, system, schema)
            # Write cache upon success
            _cache_write(ck, result.model_dump())
            return result
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {str(exc)}"
            errors[provider] = error_msg
            logger.warning("Provider %s failed: %s", provider, error_msg)

    # 3. All providers failed
    detail_lines = [f"{p}: {err}" for p, err in errors.items()]
    raise LLMError(f"All LLM providers failed. Details: {'; '.join(detail_lines)}")
