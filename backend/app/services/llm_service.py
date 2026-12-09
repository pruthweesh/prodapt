"""Service layer wrapping the existing app.llm structured generation."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, Iterator, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from ..config.config import settings
from ..llm import (
    LLMError,
    clear_last_llm_trace,
    generate_structured,
    generate_text,
    get_last_llm_trace,
    stream_text,
)

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMServiceError(RuntimeError):
    """Controlled service-level exception for LLM provider or validation failures."""


def _sanitize_error_message(message: Any) -> str:
    """Remove any configured API key values from error strings before surfacing."""
    sanitized = str(message or "")
    for secret in (settings.GEMINI_API_KEY, settings.GROQ_API_KEY):
        if secret is not None:
            raw = secret.get_secret_value()
            if raw:
                sanitized = sanitized.replace(raw, "[REDACTED]")
    return sanitized


def _normalize_for_cache(value: Any) -> Any:
    """Convert nested dicts, lists, sets, and Pydantic models to JSON-safe structures."""
    if isinstance(value, BaseModel):
        return _normalize_for_cache(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(k): _normalize_for_cache(v) for k, v in sorted(value.items(), key=lambda item: str(item[0]))}
    if isinstance(value, (list, tuple)):
        return [_normalize_for_cache(item) for item in value]
    if isinstance(value, (set, frozenset)):
        normalized_items = [_normalize_for_cache(item) for item in value]
        return sorted(normalized_items, key=lambda item: json.dumps(item, sort_keys=True, default=str))
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise TypeError(f"Unsupported type for cache key: {type(value).__name__}")


def build_cache_key(
    schema: Type[T],
    prompt: str,
    system: Optional[str] = None,
    cache_context: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """Build a deterministic SHA-256 cache key, or return None if input cannot be keyed safely."""
    try:
        payload = {
            "schema": f"{schema.__module__}.{schema.__qualname__}",
            "prompt": prompt,
            "system": system or "",
            "context": _normalize_for_cache(cache_context or {}),
        }
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    except Exception:
        logger.debug("Skipping service-level LLM cache because input could not be keyed safely.")
        return None


_service_cache: Dict[str, BaseModel] = {}


def clear_service_cache() -> None:
    """Clear the in-process service-level LLM cache (primarily for tests)."""
    _service_cache.clear()


def get_last_llm_invocation_trace() -> Optional[Dict[str, Any]]:
    """Return provider/model provenance of the latest structured generation call without secrets."""
    return get_last_llm_trace()


def clear_last_llm_invocation_trace() -> None:
    """Clear thread/async-local structured generation trace."""
    clear_last_llm_trace()


def generate_structured_output(
    prompt: str,
    schema: Type[T],
    system: Optional[str] = None,
    *,
    use_cache: Optional[bool] = None,
    cache_context: Optional[Dict[str, Any]] = None,
) -> T:
    """Generate and validate a structured Pydantic output using app.llm.generate_structured."""
    cache_enabled = (
        use_cache if use_cache is not None else str(settings.LLM_CACHE).strip() == "1"
    )
    cache_key: Optional[str] = None
    if cache_enabled:
        cache_key = build_cache_key(schema, prompt, system, cache_context)
        if cache_key and cache_key in _service_cache:
            cached = _service_cache[cache_key]
            if isinstance(cached, schema):
                from ..llm import _get_primary_provider, _last_llm_trace

                req_est = max(1, (len(prompt) + len(system or "")) // 4)
                _last_llm_trace.set(
                    {
                        "llm_attempted": True,
                        "llm_succeeded": True,
                        "primary_provider": _get_primary_provider(),
                        "llm_provider": "service_cache",
                        "actual_provider_used": "service_cache",
                        "llm_model": "cached",
                        "actual_model": "cached",
                        "attempt_count": 0,
                        "request_token_estimate": req_est,
                        "response_token_usage": 0,
                        "total_token_usage": 0,
                        "response_status": "CACHED_HIT",
                        "retry_reason": None,
                        "cached": True,
                        "quota_exhausted": False,
                        "daily_quota_exhausted": False,
                        "fallback_used": False,
                        "error_summary": None,
                    }
                )
                return cached

    try:
        raw_result = generate_structured(prompt=prompt, schema=schema, system=system)
    except LLMError as exc:
        safe_msg = _sanitize_error_message(str(exc))
        lowered = safe_msg.lower()
        hint = ""
        if any(tok in lowered for tok in ("api_key_invalid", "invalid_api_key", "401", "stub-key", "api key not valid")):
            hint = " (Check GEMINI_API_KEY and GROQ_API_KEY in backend/.env)"
        logger.warning("LLM provider error in llm_service: %s", safe_msg)
        raise LLMServiceError(f"LLM generation failed: {safe_msg}{hint}") from exc
    except Exception as exc:
        safe_msg = _sanitize_error_message(str(exc))
        logger.exception("Unexpected error in llm_service")
        raise LLMServiceError(f"Unexpected LLM service failure: {safe_msg}") from exc

    try:
        validated = raw_result if isinstance(raw_result, schema) else schema.model_validate(raw_result)
    except (ValidationError, ValueError, TypeError) as exc:
        logger.warning("Structured output validation failed for %s: %s", schema.__name__, exc)
        raise LLMServiceError(f"Invalid structured output for {schema.__name__}.") from exc

    if cache_enabled and cache_key is not None:
        _service_cache[cache_key] = validated

    return validated


def _translate_llm_exception(exc: Exception) -> LLMServiceError:
    safe_msg = _sanitize_error_message(str(exc))
    lowered = safe_msg.lower()
    hint = ""
    if any(tok in lowered for tok in ("api_key_invalid", "invalid_api_key", "401", "stub-key", "api key not valid")):
        hint = " (Check GEMINI_API_KEY and GROQ_API_KEY in backend/.env)"
    logger.warning("LLM provider error in llm_service: %s", safe_msg)
    return LLMServiceError(f"LLM generation failed: {safe_msg}{hint}")


def stream_text_output(
    prompt: str,
    system: Optional[str] = None,
    *,
    tier: str = "fast",
    timeout_seconds: Optional[float] = None,
) -> Iterator[str]:
    """Stream natural-language tokens safely with secret redaction on errors."""
    try:
        for chunk in stream_text(
            prompt=prompt,
            system=system,
            tier=tier,
            timeout_seconds=timeout_seconds or settings.COPILOT_STREAM_TIMEOUT_SECONDS,
        ):
            if chunk:
                yield _sanitize_error_message(chunk)
    except LLMError as exc:
        raise _translate_llm_exception(exc) from exc
    except Exception as exc:
        safe_msg = _sanitize_error_message(str(exc))
        logger.exception("Unexpected streaming error in llm_service")
        raise LLMServiceError(f"Unexpected LLM streaming failure: {safe_msg}") from exc


def generate_text_output(
    prompt: str,
    system: Optional[str] = None,
    *,
    tier: str = "fast",
    timeout_seconds: Optional[float] = None,
) -> str:
    """Generate natural-language text via fast-tier LLM routing."""
    try:
        raw = generate_text(
            prompt=prompt,
            system=system,
            tier=tier,
            timeout_seconds=timeout_seconds or settings.LLM_TIMEOUT_SECONDS,
        )
        return _sanitize_error_message(raw)
    except LLMError as exc:
        raise _translate_llm_exception(exc) from exc
    except Exception as exc:
        safe_msg = _sanitize_error_message(str(exc))
        logger.exception("Unexpected text-generation error in llm_service")
        raise LLMServiceError(f"Unexpected LLM text failure: {safe_msg}") from exc
