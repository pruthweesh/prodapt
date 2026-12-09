"""
backend/tests/test_provider_orchestration.py
=============================================
Controlled unit & concurrency tests for provider verification, shared concurrency
scheduling, intelligent retry/failover, cooldown recovery, token optimization, and
per-agent telemetry & provenance distinction (LIVE_LLM / CACHED_LLM / DETERMINISTIC_FALLBACK).

Covers controlled verification cases A–F without consuming live API quota.
"""

from __future__ import annotations

import concurrent.futures
import threading
import time
from typing import Optional
from unittest.mock import patch

import pytest
from pydantic import BaseModel

from app import llm
from app.agents.base import (
    AgentExecutionMeta,
    AgentExecutionMode,
    apply_execution_provenance,
    format_unified_context_for_agent,
    invoke_agent_llm,
    reset_last_agent_llm_trace,
)
from app.services import llm_service
from app.services.product_profile_service import _LLMExtractedProductFields


class _DummyOut(BaseModel):
    summary: str
    score: int = 85


class _DummyAgentOutput(BaseModel):
    execution: AgentExecutionMeta
    confidence: str = "MEDIUM"
    execution_provenance: Optional[object] = None


@pytest.fixture(autouse=True)
def _clean_provider_state(monkeypatch):
    llm.reset_provider_cooldowns()
    llm_service._service_cache.clear()
    reset_last_agent_llm_trace()
    monkeypatch.setenv("LLM_CACHE", "0")
    monkeypatch.setenv("LLM_DEMO_SEQUENTIAL", "0")
    monkeypatch.setenv("LLM_MIN_REQUEST_INTERVAL_SECONDS", "0")
    monkeypatch.setenv("LLM_MAX_TPM_WAIT_SECONDS", "0")
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gem-key")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    yield
    llm.reset_provider_cooldowns()
    llm_service._service_cache.clear()
    reset_last_agent_llm_trace()


def test_case_a_single_agent_gemini_live_telemetry(monkeypatch):
    """Case A: Single agent invocation succeeds on Gemini and populates LIVE_LLM telemetry."""
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")
    monkeypatch.setenv("GEMINI_TEXT_MODEL", "gemini-3.5-flash")

    def _fake_gem_for_model(model, prompt, system, schema):
        llm._record_token_usage("gemini", 120, 45, 165)
        return {"summary": "Gemini verified assessment", "score": 91}

    with patch("app.llm.verify_provider_models", return_value=["gemini-3.5-flash", "gemini-3.1-flash-lite"]), patch(
        "app.llm._call_gemini_for_model", side_effect=_fake_gem_for_model
    ):
        parsed, fb = invoke_agent_llm(
            prompt="Analyze market readiness for marble craft exports.",
            schema=_DummyOut,
            system_prompt="Return concise JSON.",
        )

    assert fb is None
    assert parsed is not None
    assert parsed.score == 91

    agent_out = _DummyAgentOutput(
        execution=AgentExecutionMeta(
            agent_name="market_opportunity_analyst",
            execution_status="completed",
            execution_mode=AgentExecutionMode.AI_GROUNDED,
            duration_ms=12,
            llm_used=True,
        )
    )
    apply_execution_provenance(agent_out, kb_chunks_count=2, kb_independent_count=2, kb_confidence="MEDIUM")
    prov = agent_out.execution_provenance
    assert prov.agent_name == "market_opportunity_analyst"
    assert prov.final_execution_mode == "LIVE_LLM"
    assert prov.provenance_status == "LIVE_AI_GENERATED"
    assert prov.primary_provider == "gemini"
    assert prov.actual_provider_used == "gemini"
    assert prov.actual_model == "gemini-3.5-flash"
    assert prov.attempt_count >= 1
    assert prov.total_token_usage == 165
    assert prov.response_status in {"SUCCESS", "OK"}
    assert prov.validation_status == "PASSED"


def test_case_b_single_agent_groq_live_telemetry(monkeypatch):
    """Case B: Single agent invocation succeeds on Groq with verified openai/gpt-oss-120b model."""
    monkeypatch.setenv("LLM_PRIMARY", "groq")
    monkeypatch.setenv("LLM_FALLBACK", "gemini")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")

    def _fake_groq_for_model(model, prompt, system, schema):
        llm._record_token_usage("groq", 150, 60, 210)
        return {"summary": "Groq verified assessment", "score": 88}

    with patch("app.llm.verify_provider_models", return_value=["openai/gpt-oss-120b", "openai/gpt-oss-20b"]), patch(
        "app.llm._call_groq_for_model", side_effect=_fake_groq_for_model
    ):
        parsed, fb = invoke_agent_llm(
            prompt="Evaluate Indian luxury stone sculpture demand.",
            schema=_DummyOut,
            system_prompt="Return concise JSON.",
        )

    assert fb is None
    assert parsed is not None

    agent_out = _DummyAgentOutput(
        execution=AgentExecutionMeta(
            agent_name="cultural_pattern_analyzer",
            execution_status="completed",
            execution_mode=AgentExecutionMode.AI_GROUNDED,
            duration_ms=15,
            llm_used=True,
        )
    )
    apply_execution_provenance(agent_out, kb_chunks_count=1, kb_independent_count=1, kb_confidence="MEDIUM")
    prov = agent_out.execution_provenance
    assert prov.final_execution_mode == "LIVE_LLM"
    assert prov.primary_provider == "groq"
    assert prov.actual_provider_used == "groq"
    assert prov.actual_model == "openai/gpt-oss-120b"
    assert prov.total_token_usage == 210


def test_case_c_shared_per_provider_concurrency_bounds(monkeypatch):
    """Case C: Multiple concurrent agents respect per-provider semaphore limit (max active == 1)."""
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")
    lock = threading.Lock()
    active_count = {"n": 0, "max_seen": 0}

    def _slow_gem(model, prompt, system, schema):
        with lock:
            active_count["n"] += 1
            active_count["max_seen"] = max(active_count["max_seen"], active_count["n"])
        time.sleep(0.03)
        with lock:
            active_count["n"] -= 1
        return {"summary": f"ok-{prompt[-4:]}", "score": 80}

    with patch("app.llm.verify_provider_models", return_value=["gemini-3.5-flash"]), patch(
        "app.llm._call_gemini_for_model", side_effect=_slow_gem
    ):
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [
                pool.submit(
                    llm.generate_structured,
                    f"Concurrent agent prompt {idx}",
                    _DummyOut,
                    "Return JSON",
                )
                for idx in range(4)
            ]
            results = [f.result(timeout=10) for f in futs]

    assert len(results) == 4
    assert active_count["max_seen"] == 1


def test_case_d_simulated_429_and_503_failover(monkeypatch):
    """Case D: Simulated 503 overload and 429 rate-limit trigger bounded backoff, cooldown, and failover."""
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")

    gem_calls = {"n": 0}

    def _gem_503_then_429(model, prompt, system, schema):
        gem_calls["n"] += 1
        if gem_calls["n"] == 1:
            raise RuntimeError("503 UNAVAILABLE high demand")
        raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded for day; try again in 30s")

    def _groq_ok(model, prompt, system, schema):
        llm._record_token_usage("groq", 100, 40, 140)
        return {"summary": "Recovered on Groq after Gemini 503/429", "score": 84}

    with patch("app.llm.time.sleep", return_value=None), patch(
        "app.llm.verify_provider_models",
        side_effect=lambda p: ["gemini-3.5-flash"] if p == "gemini" else ["openai/gpt-oss-120b"],
    ), patch("app.llm._call_gemini_for_model", side_effect=_gem_503_then_429), patch(
        "app.llm._call_groq_for_model", side_effect=_groq_ok
    ):
        parsed, fb = invoke_agent_llm(
            prompt="Analyze regulatory readiness.",
            schema=_DummyOut,
            system_prompt="Return JSON.",
        )

    assert fb is None
    assert parsed is not None
    assert "Groq" in parsed.summary
    avail = llm.get_provider_availability()
    assert avail["providers"]["gemini"]["in_cooldown"] is True
    assert avail["providers"]["groq"]["in_cooldown"] is False


def test_case_e_invalid_model_404_blacklisted_without_retry(monkeypatch):
    """Case E: Invalid 404 model is marked invalid immediately, retired models excluded, and never retried."""
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")
    monkeypatch.setenv("GEMINI_TEXT_MODEL", "gemini-nonexistent-99")

    seen_models = []

    def _gem_404_on_bad_model(model, prompt, system, schema):
        seen_models.append(model)
        if model == "gemini-nonexistent-99":
            raise RuntimeError("404 NOT_FOUND: models/gemini-nonexistent-99 is not found")
        return {"summary": f"Succeeded on {model}", "score": 90}

    with patch("app.llm.verify_provider_models", return_value=["gemini-3.5-flash", "gemini-3.1-flash-lite"]), patch(
        "app.llm._call_gemini_for_model", side_effect=_gem_404_on_bad_model
    ):
        r1 = llm.generate_structured("Prompt 1", _DummyOut, "JSON")
        r2 = llm.generate_structured("Prompt 2", _DummyOut, "JSON")

    assert r1.score == 90
    assert r2.score == 90
    # Second call should skip gemini-nonexistent-99 completely!
    assert seen_models.count("gemini-nonexistent-99") == 1
    assert "gemini-nonexistent-99" in llm._invalid_models["gemini"]
    candidates = llm._candidate_gemini_models()
    for retired in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-4-hydrogen"):
        assert retired not in candidates


def test_case_f_provider_cooldown_recovery(monkeypatch):
    """Case F: Provider automatically recovers once cooldown monotonic deadline expires."""
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")

    with llm._cooldown_lock:
        llm._provider_cooldowns["gemini"] = time.monotonic() - 1.0
        llm._provider_daily_exhausted["gemini"] = True

    assert llm._is_provider_in_cooldown("gemini") is False
    seq = llm._resolve_provider_sequence()
    assert seq[0] == "gemini"
    avail = llm.get_provider_availability()
    assert avail["providers"]["gemini"]["in_cooldown"] is False
    assert avail["providers"]["gemini"]["daily_quota_exhausted"] is False


def test_cached_llm_vs_fallback_provenance_distinction(monkeypatch, tmp_path):
    """Verify service cache reports CACHED_LLM and exhausted failure reports DETERMINISTIC_FALLBACK."""
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")
    monkeypatch.setenv("LLM_CACHE", "1")
    monkeypatch.setattr(llm, "_CACHE_DIR", tmp_path)
    with patch("app.llm.verify_provider_models", return_value=["gemini-3.5-flash"]), patch(
        "app.llm._call_gemini_for_model",
        return_value={"summary": "Cached live result", "score": 87},
    ) as mock_gem:
        first, _ = invoke_agent_llm(prompt="Same cache prompt", schema=_DummyOut, system_prompt="JSON")
        assert first is not None
        assert mock_gem.call_count == 1

        second, _ = invoke_agent_llm(prompt="Same cache prompt", schema=_DummyOut, system_prompt="JSON")
        assert second is not None
        assert mock_gem.call_count == 1  # Zero network call on cache hit

    cached_out = _DummyAgentOutput(
        execution=AgentExecutionMeta(
            agent_name="domain_analyzer",
            execution_status="completed",
            execution_mode=AgentExecutionMode.AI_GROUNDED,
            duration_ms=2,
            llm_used=True,
        )
    )
    apply_execution_provenance(cached_out, kb_chunks_count=1, kb_independent_count=1, kb_confidence="MEDIUM")
    assert cached_out.execution_provenance.final_execution_mode == "CACHED_LLM"
    assert cached_out.execution_provenance.provenance_status == "CACHED_AI_GENERATED"
    assert cached_out.execution_provenance.response_status == "CACHED_HIT"

    # Now simulate exhausted provider fallback
    fallback_out = _DummyAgentOutput(
        execution=AgentExecutionMeta(
            agent_name="risk_simulator",
            execution_status="completed",
            execution_mode=AgentExecutionMode.DETERMINISTIC_FALLBACK,
            duration_ms=4,
            llm_used=False,
            llm_fallback_reason="Provider quota exhausted (429).",
        )
    )
    apply_execution_provenance(
        fallback_out,
        kb_chunks_count=1,
        kb_independent_count=1,
        kb_confidence="MEDIUM",
    )
    assert fallback_out.execution_provenance.final_execution_mode == "DETERMINISTIC_FALLBACK"
    assert fallback_out.execution_provenance.fallback_used is True


def test_prompt_and_extraction_schema_optimization():
    """Verify field coercion avoids Groq repair loops and context formatter deduplicates keys."""
    extracted = _LLMExtractedProductFields.model_validate(
        {
            "product_name": "Traditional Chinese Guardian Deity Marble Statue",
            "weight": 380,
            "selling_price": "CNY 38,000",
            "wholesale_price": "26000",
            "production_cost": "17,430",
            "sales_channels": ["Specialist Art Galleries", "Luxury Hospitality"],
            "ingredients_or_materials": "Light grey-white marble; Hardwood base, Metal accents",
        }
    )
    assert extracted.weight == "380"
    assert extracted.selling_price == 38000.0
    assert extracted.wholesale_price == 26000.0
    assert extracted.production_cost == 17430.0
    assert "Specialist Art Galleries" in (extracted.sales_channels or "")
    assert len(extracted.ingredients_or_materials) == 3

    unified = {
        "profile_status": "DOCUMENT_PARSED",
        "profile_version": 2,
        "confirmed_facts": {"product_name": "Guardian Statue", "origin_country": "China", "weight": "380 kg"},
        "approved_extracted_facts": {"product_name": "Guardian Statue Duplicate", "dimensions": "1200x520x400 mm"},
        "unconfirmed_extracted_facts": {"weight": "380 kg duplicate", "capacity": "40 units/month"},
        "custom_attributes": [
            {"name": "origin_country", "value": "China duplicate", "authoritative_provenance": "ILLUSTRATIVE_SAMPLE_VALUE"},
            {"name": "sculpture_style", "value": "Traditional Fujian carving", "authoritative_provenance": "ILLUSTRATIVE_SAMPLE_VALUE"},
        ],
        "field_sources": {
            "weight": {"authoritative_provenance": "ILLUSTRATIVE_SAMPLE_VALUE"},
            "capacity": {"authoritative_provenance": "ILLUSTRATIVE_SAMPLE_VALUE"},
        },
        "commercial_financials": {
            "currency": "CNY",
            "manufacturing_cost_amount": 17430,
            "wholesale_price_amount": 26000,
            "retail_price_amount": 38000,
        },
        "missing_information": ["HS Code", "Target Indian Importer"],
    }
    rendered = format_unified_context_for_agent(unified)
    assert "Guardian Statue Duplicate" not in rendered
    assert "380 kg duplicate" not in rendered
    assert "China duplicate" not in rendered
    assert "ILLUSTRATIVE_SAMPLE_VALUE" in rendered
    assert "currency=CNY, manufacturing_cost=17430, wholesale_price=26000, retail_price=38000" in rendered
    assert "HS Code" in rendered
