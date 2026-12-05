"""Unit tests for app.services.llm_service."""

from unittest.mock import patch

import pytest
from pydantic import BaseModel, SecretStr

from app.llm import LLMError
from app.services import llm_service
from app.services.llm_service import LLMServiceError, build_cache_key, clear_service_cache


class _SampleOutput(BaseModel):
    title: str
    score: int


class _NestedInput(BaseModel):
    tags: list[str]
    meta: dict[str, str]


@pytest.fixture(autouse=True)
def _clean_cache():
    clear_service_cache()
    yield
    clear_service_cache()


def test_generate_structured_output_forwards_and_validates():
    expected = _SampleOutput(title="Test Product", score=95)
    with patch("app.services.llm_service.generate_structured", return_value=expected) as mock_gen:
        result = llm_service.generate_structured_output(
            prompt="Analyze product",
            schema=_SampleOutput,
            system="Be concise",
            use_cache=False,
        )

    assert result == expected
    mock_gen.assert_called_once_with(
        prompt="Analyze product",
        schema=_SampleOutput,
        system="Be concise",
    )


def test_provider_failure_translates_error_and_redacts_secrets():
    with (
        patch.object(llm_service.settings, "GEMINI_API_KEY", SecretStr("secret-gemini-123")),
        patch(
            "app.services.llm_service.generate_structured",
            side_effect=LLMError("Auth failed with key secret-gemini-123"),
        ),
    ):
        with pytest.raises(LLMServiceError) as exc_info:
            llm_service.generate_structured_output(
                prompt="Analyze",
                schema=_SampleOutput,
                use_cache=False,
            )

    assert "secret-gemini-123" not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


def test_invalid_structured_output_raises_service_error_and_is_not_cached():
    with patch(
        "app.services.llm_service.generate_structured",
        return_value={"title": "Missing score"},
    ) as mock_gen:
        with pytest.raises(LLMServiceError):
            llm_service.generate_structured_output(
                prompt="Analyze",
                schema=_SampleOutput,
                use_cache=True,
            )
        with pytest.raises(LLMServiceError):
            llm_service.generate_structured_output(
                prompt="Analyze",
                schema=_SampleOutput,
                use_cache=True,
            )

    assert mock_gen.call_count == 2


def test_cache_hit_with_nested_dicts_lists_and_pydantic_models():
    expected = _SampleOutput(title="Cached", score=88)
    context = {
        "nested": {"list": [1, 2, {"a": "b"}], "set": {"x", "y"}},
        "model": _NestedInput(tags=["fmcg", "india"], meta={"region": "TN"}),
    }

    with patch("app.services.llm_service.generate_structured", return_value=expected) as mock_gen:
        first = llm_service.generate_structured_output(
            prompt="Cache test",
            schema=_SampleOutput,
            use_cache=True,
            cache_context=context,
        )
        second = llm_service.generate_structured_output(
            prompt="Cache test",
            schema=_SampleOutput,
            use_cache=True,
            cache_context=context,
        )

    assert first == expected
    assert second == expected
    assert mock_gen.call_count == 1


def test_unhashable_custom_cache_context_bypasses_cache_safely():
    class _Opaque:
        pass

    key = build_cache_key(_SampleOutput, "prompt", cache_context={"bad": _Opaque()})
    assert key is None

    expected = _SampleOutput(title="NoCrash", score=77)
    with patch("app.services.llm_service.generate_structured", return_value=expected) as mock_gen:
        res1 = llm_service.generate_structured_output(
            prompt="prompt",
            schema=_SampleOutput,
            use_cache=True,
            cache_context={"bad": _Opaque()},
        )
        res2 = llm_service.generate_structured_output(
            prompt="prompt",
            schema=_SampleOutput,
            use_cache=True,
            cache_context={"bad": _Opaque()},
        )

    assert res1 == expected
    assert res2 == expected
    assert mock_gen.call_count == 2
