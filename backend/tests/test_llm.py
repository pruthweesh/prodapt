"""
backend/tests/test_llm.py
=========================
Unit tests for backend/app/llm.py.
Mocks all external network/API calls using unittest.mock.
No real network calls or API keys are used.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel, Field

from app.llm import (
    LLMError,
    _cache_key,
    _extract_json,
    generate_structured,
)


# ---------------------------------------------------------------------------
# Simple Dummy Schema for testing
# ---------------------------------------------------------------------------

class SampleOutput(BaseModel):
    summary: str
    score: int = Field(ge=0, le=100)


# ---------------------------------------------------------------------------
# 1. JSON Extraction Tests
# ---------------------------------------------------------------------------

class TestJsonExtraction:
    def test_direct_valid_json(self):
        text = '{"summary": "All good", "score": 95}'
        assert _extract_json(text) == {"summary": "All good", "score": 95}

    def test_markdown_json_fence(self):
        text = (
            "Here is the requested output:\n"
            "```json\n"
            '{"summary": "Fenced output", "score": 80}\n'
            "```\n"
            "Hope this helps!"
        )
        assert _extract_json(text) == {"summary": "Fenced output", "score": 80}

    def test_markdown_unlabeled_fence(self):
        text = (
            "```\n"
            '{"summary": "Plain fence", "score": 70}\n'
            "```"
        )
        assert _extract_json(text) == {"summary": "Plain fence", "score": 70}

    def test_substring_curly_braces(self):
        text = 'Preamble text {"summary": "Embedded", "score": 60} and postscript notes.'
        assert _extract_json(text) == {"summary": "Embedded", "score": 60}

    def test_empty_or_malformed_raises_error(self):
        with pytest.raises(ValueError):
            _extract_json("not a json string at all")

        with pytest.raises(ValueError):
            _extract_json("")


# ---------------------------------------------------------------------------
# 2. Primary Provider Success Test
# ---------------------------------------------------------------------------

class TestPrimarySuccess:
    @patch("app.llm._call_provider_with_retry")
    def test_primary_gemini_success(self, mock_call, monkeypatch):
        monkeypatch.setenv("LLM_PRIMARY", "gemini")
        monkeypatch.setenv("LLM_FALLBACK", "groq")
        monkeypatch.setenv("LLM_CACHE", "0")

        mock_call.return_value = {"summary": "Primary success", "score": 90}

        result = generate_structured("Prompt test", SampleOutput)

        assert isinstance(result, SampleOutput)
        assert result.summary == "Primary success"
        assert result.score == 90
        # Called exactly once with provider 'gemini'
        assert mock_call.call_count == 1
        assert mock_call.call_args[0][0] == "gemini"


# ---------------------------------------------------------------------------
# 3. Fallback on Primary Failure Test
# ---------------------------------------------------------------------------

class TestFallbackOnPrimaryFailure:
    @patch("app.llm._call_provider_with_retry")
    def test_fallback_called_when_primary_fails(self, mock_call, monkeypatch):
        monkeypatch.setenv("LLM_PRIMARY", "gemini")
        monkeypatch.setenv("LLM_FALLBACK", "groq")
        monkeypatch.setenv("LLM_CACHE", "0")

        def side_effect(provider, prompt, system, schema):
            if provider == "gemini":
                raise RuntimeError("Gemini 503 Service Unavailable")
            if provider == "groq":
                return {"summary": "Fallback success", "score": 85}
            raise ValueError(f"Unexpected provider {provider}")

        mock_call.side_effect = side_effect

        result = generate_structured("Test prompt", SampleOutput)

        assert isinstance(result, SampleOutput)
        assert result.summary == "Fallback success"
        assert result.score == 85
        assert mock_call.call_count == 2


# ---------------------------------------------------------------------------
# 4. Both Providers Fail -> Raises LLMError with Details
# ---------------------------------------------------------------------------

class TestBothProvidersFail:
    @patch("app.llm._call_provider_with_retry")
    def test_raises_llm_error_with_both_details(self, mock_call, monkeypatch):
        monkeypatch.setenv("LLM_PRIMARY", "gemini")
        monkeypatch.setenv("LLM_FALLBACK", "groq")
        monkeypatch.setenv("LLM_CACHE", "0")

        def side_effect(provider, prompt, system, schema):
            if provider == "gemini":
                raise ConnectionError("Gemini connection timed out")
            if provider == "groq":
                raise RuntimeError("Groq 429 Rate limit exceeded")
            raise ValueError(f"Unknown provider: {provider}")

        mock_call.side_effect = side_effect

        with pytest.raises(LLMError) as exc_info:
            generate_structured("Failing prompt", SampleOutput)

        msg = str(exc_info.value)
        assert "All LLM providers failed" in msg
        assert "gemini" in msg
        assert "groq" in msg
        assert "Gemini connection timed out" in msg
        assert "Groq 429 Rate limit exceeded" in msg


# ---------------------------------------------------------------------------
# 5. Schema Validation & Repair Test
# ---------------------------------------------------------------------------

class TestValidationRepair:
    @patch("app.llm._call_provider_with_retry")
    def test_repair_succeeds_on_second_attempt(self, mock_call, monkeypatch):
        monkeypatch.setenv("LLM_PRIMARY", "gemini")
        monkeypatch.setenv("LLM_CACHE", "0")

        # First attempt returns invalid data (score out of bounds: 150 > 100)
        # Second attempt (repair 1) returns valid data
        calls = []

        def side_effect(provider, prompt, system, schema):
            calls.append(prompt)
            if len(calls) == 1:
                return {"summary": "Initial invalid", "score": 150}
            return {"summary": "Repaired valid", "score": 90}

        mock_call.side_effect = side_effect

        result = generate_structured("Initial prompt", SampleOutput)
        assert result.score == 90
        assert result.summary == "Repaired valid"
        assert len(calls) == 2
        assert "It failed schema validation" in calls[1]

    @patch("app.llm._call_provider_with_retry")
    def test_repair_exhausted_falls_back_to_next_provider(self, mock_call, monkeypatch):
        monkeypatch.setenv("LLM_PRIMARY", "gemini")
        monkeypatch.setenv("LLM_FALLBACK", "groq")
        monkeypatch.setenv("LLM_CACHE", "0")

        # Gemini returns invalid data across initial + 2 repair attempts (total 3 calls)
        # Groq succeeds on first try
        def side_effect(provider, prompt, system, schema):
            if provider == "gemini":
                return {"summary": "Still invalid", "score": -10}  # violates ge=0
            if provider == "groq":
                return {"summary": "Groq valid", "score": 75}
            raise ValueError(f"Unknown {provider}")

        mock_call.side_effect = side_effect

        result = generate_structured("Prompt with tricky schema", SampleOutput)
        assert result.summary == "Groq valid"
        assert result.score == 75
        # 1 initial + 2 repairs for Gemini, 1 for Groq = 4 calls
        assert mock_call.call_count == 4


# ---------------------------------------------------------------------------
# 6. Caching Behavior Tests
# ---------------------------------------------------------------------------

class TestCachingBehavior:
    def test_cache_miss_calls_provider_and_writes_cache(self, tmp_path, monkeypatch):
        monkeypatch.setenv("LLM_CACHE", "1")
        monkeypatch.setenv("LLM_PRIMARY", "gemini")
        monkeypatch.setattr("app.llm._CACHE_DIR", tmp_path)

        mock_call = MagicMock(return_value={"summary": "Cached result", "score": 99})

        with patch("app.llm._call_provider_with_retry", mock_call):
            result1 = generate_structured("Unique prompt 12345", SampleOutput)
            assert result1.summary == "Cached result"
            assert mock_call.call_count == 1

        # Second call with identical prompt should hit cache without calling provider
        mock_call_2 = MagicMock()
        with patch("app.llm._call_provider_with_retry", mock_call_2):
            result2 = generate_structured("Unique prompt 12345", SampleOutput)
            assert result2.summary == "Cached result"
            assert mock_call_2.call_count == 0

    def test_cache_disabled_does_not_use_cache(self, tmp_path, monkeypatch):
        monkeypatch.setenv("LLM_CACHE", "0")
        monkeypatch.setattr("app.llm._CACHE_DIR", tmp_path)

        mock_call = MagicMock(return_value={"summary": "No cache", "score": 88})

        with patch("app.llm._call_provider_with_retry", mock_call):
            generate_structured("Prompt A", SampleOutput)
            generate_structured("Prompt A", SampleOutput)
            assert mock_call.call_count == 2
