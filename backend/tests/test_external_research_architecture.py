"""Regression tests for External Research Architecture Correction across all 10 agents and Playbook."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from uuid import uuid4

from pydantic import SecretStr
import pytest

from app.agents.compliance_validator import ComplianceValidatorInput, OverallComplianceStatus, run_compliance_validator
from app.agents.cultural_analyst import CulturalAnalystInput, CulturalCompatibility, run_cultural_analyst
from app.agents.geo_intelligence import GeoDataOrigin, GeoIntelligenceInput, run_geo_intelligence
from app.agents.product_profiler import ProductProfilerInput, run_product_profiler
from app.agents.success_analog_advisor import SuccessAnalogAdvisorInput, run_success_analog_advisor
from app.config.config import settings
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from app.models.knowledge_document import DocumentCategory
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.orchestration.graph import build_pipeline_graph
from app.services import knowledge_ingestion_service, playbook_service
from app.tools.web_research import (
    classify_external_freshness,
    get_external_research_config_status,
    research_for_agent_role,
    reset_web_research_cache,
)


def _enable_fake_tavily(monkeypatch: pytest.MonkeyPatch, results: List[Dict[str, Any]] | None = None, *, exc: Exception | None = None):
    """Enable external research and patch tavily.TavilyClient with deterministic responses."""
    reset_web_research_cache()
    monkeypatch.setenv("ENABLE_COPILOT_EXTERNAL_RESEARCH", "1")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-unit-test-key")
    monkeypatch.setattr(settings, "ENABLE_COPILOT_EXTERNAL_RESEARCH", True)
    monkeypatch.setattr(settings, "TAVILY_API_KEY", SecretStr("tvly-unit-test-key"))

    captured_calls: List[Dict[str, Any]] = []

    class _FakeTavilyClient:
        def __init__(self, api_key: str):
            self.api_key = api_key

        def search(self, query: str, max_results: int = 3, search_depth: str = "basic", timeout: float = 12.0, **kwargs):
            captured_calls.append(
                {
                    "query": query,
                    "max_results": max_results,
                    "search_depth": search_depth,
                    "timeout": timeout,
                }
            )
            if exc is not None:
                raise exc
            return {"results": results if results is not None else []}

    monkeypatch.setattr("tavily.TavilyClient", _FakeTavilyClient)
    return captured_calls


def _sample_product_profile(db_session):
    return run_product_profiler(
        db_session,
        ProductProfilerInput(
            name="AquaPure UV Membrane Filter",
            product_type="HARD",
            category="Water Purifiers",
            subcategory="Home Filtration",
            description="Compact countertop water purifier engineered for hard-water households.",
            ingredients_or_materials=["Hollow Fiber Membrane", "Activated Carbon Block"],
            selling_price="6499",
            currency="INR",
        ),
    )


def _seed_kb_doc(db_session, kb_type: KnowledgeBaseType, *, state: str, category: DocumentCategory, title: str, text: str, tmp_path):
    kb = KnowledgeBase(
        name=f"{kb_type.value}-{uuid4().hex[:6]}",
        display_name=f"{kb_type.value} Test",
        knowledge_type=kb_type,
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()
    db_session.refresh(kb)
    return knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb.id,
        filename=f"{kb_type.value}_{uuid4().hex[:6]}.txt",
        content=text.encode("utf-8"),
        content_type="text/plain",
        title=title,
        category=category,
        state=state,
        country="India",
        storage_dir=tmp_path,
        embedding_provider_name="none",
    )


# 1. Empty KB-A + successful external research -> Cultural Analyst, Geo-Intelligence, Compliance Validator continue
def test_empty_kb_a_still_runs_external_research_for_cultural_geo_compliance(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=20)).strftime("%Y-%m-%d")
    calls = _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "Kerala Appliance Labeling and Malayalam Consumer Norms",
                "url": "https://bis.gov.in/standards/water-purifier-kerala",
                "content": "BIS IS 14724 applies to household water purifiers in Kerala; Malayalam packaging inserts boost retail trust.",
                "score": 0.92,
                "published_date": recent_iso,
            },
            {
                "title": "Kochi Retail Logistics & Distribution Corridors",
                "url": "https://ibef.org/industry/kerala-retail-hubs",
                "content": "Ernakulam and Kozhikode serve as primary FMCG and appliance distribution corridors across Kerala.",
                "score": 0.88,
                "published_date": recent_iso,
            },
        ],
    )
    profile = _sample_product_profile(db_session)

    cult_out = run_cultural_analyst(
        db_session,
        CulturalAnalystInput(product_profile=profile, state="Kerala", city="Kochi", flexible_geography=True),
    )
    assert cult_out.overall_cultural_compatibility != CulturalCompatibility.INSUFFICIENT_EVIDENCE
    assert cult_out.external_research_notes is not None
    assert cult_out.external_research_notes["status"] == "OK"
    assert len(cult_out.external_research_notes["sources"]) >= 1
    assert len(cult_out.consumer_behavior) >= 1

    geo_out = run_geo_intelligence(
        db_session,
        GeoIntelligenceInput(
            product_profile=profile,
            state="Kerala",
            city="Kochi",
            latitude=9.9312,
            longitude=76.2673,
            flexible_geography=True,
        ),
    )
    assert geo_out.suitability_status != "INSUFFICIENT_EVIDENCE"
    assert geo_out.external_research_notes is not None
    assert geo_out.external_research_notes["status"] == "OK"
    assert any(i.data_origin == GeoDataOrigin.EXTERNAL_WEB_EVIDENCE for i in geo_out.geographic_indicators)
    assert len(geo_out.distribution_and_accessibility) >= 1

    comp_out = run_compliance_validator(
        db_session,
        ComplianceValidatorInput(product_profile=profile, state="Kerala", city="Kochi", flexible_geography=True),
    )
    assert comp_out.overall_compliance_status != OverallComplianceStatus.INSUFFICIENT_EVIDENCE
    assert comp_out.external_research_notes is not None
    assert comp_out.external_research_notes["status"] == "OK"
    assert any("external" in (item.domain or "").lower() or "external" in item.explanation.lower() for item in comp_out.human_review_items)
    assert len(calls) >= 3


# 2. Empty KB-B + successful external research -> Success-Analog Advisor continues with external benchmark records
def test_empty_kb_b_still_runs_external_research_for_success_analog_advisor(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=15)).strftime("%Y-%m-%d")
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "Water Purifier Brand Expansion Case Study in South India",
                "url": "https://economictimes.indiatimes.com/industry/water-purifier-kerala-case-study",
                "content": "Countertop RO brands succeeded in Kerala via service-first dealer networks and regional warranty hubs.",
                "score": 0.90,
                "published_date": recent_iso,
            }
        ],
    )
    profile = _sample_product_profile(db_session)
    analog_out = run_success_analog_advisor(
        db_session,
        SuccessAnalogAdvisorInput(product_profile=profile, state="Kerala", city="Kochi", flexible_geography=True),
    )
    assert analog_out.execution.execution_mode.value != "INSUFFICIENT_EVIDENCE"
    assert analog_out.external_research_notes is not None
    assert analog_out.external_research_notes["status"] == "OK"
    assert len(analog_out.external_research_notes["sources"]) >= 1
    assert len(analog_out.transferable_strategies) >= 1
    assert len(analog_out.localization_lessons) >= 1
    assert "Kerala" in " ".join(analog_out.transferable_strategies)


# 3. Both KB and external research available -> Combined context, citations, and external_research_notes
def test_kb_and_external_research_combine_cleanly(db_session, monkeypatch, tmp_path):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d")
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "Karnataka Urban Home Appliance Adoption Trends",
                "url": "https://ibef.org/industry/karnataka-appliances",
                "content": "Bengaluru buyers strongly prefer ISI-certified water purification appliances.",
                "score": 0.91,
                "published_date": recent_iso,
            }
        ],
    )
    _seed_kb_doc(
        db_session,
        KnowledgeBaseType.KB_A,
        state="Karnataka",
        category=DocumentCategory.CULTURE,
        title="Karnataka Consumer Behavior Brief",
        text="Urban Karnataka consumers value Kannada instructions alongside English product labels and energy ratings.",
        tmp_path=tmp_path,
    )
    profile = _sample_product_profile(db_session)
    cult_out = run_cultural_analyst(
        db_session,
        CulturalAnalystInput(product_profile=profile, state="Karnataka", city="Bengaluru", flexible_geography=True),
    )
    assert len(cult_out.citations) >= 1
    assert cult_out.external_research_notes is not None
    assert cult_out.external_research_notes["status"] == "OK"
    assert len(cult_out.external_research_notes["sources"]) == 1
    assert len(cult_out.language_considerations) >= 1


# 4. Both KB and external research unavailable -> Honest INSUFFICIENT_EVIDENCE without fabricated claims
def test_both_kb_and_external_unavailable_returns_insufficient_evidence(db_session, monkeypatch):
    _enable_fake_tavily(monkeypatch, results=[])  # Empty KB + NO_RESULTS from Tavily
    profile = _sample_product_profile(db_session)

    cult_out = run_cultural_analyst(
        db_session,
        CulturalAnalystInput(product_profile=profile, state="Sikkim", flexible_geography=True),
    )
    assert cult_out.overall_cultural_compatibility == CulturalCompatibility.INSUFFICIENT_EVIDENCE
    assert cult_out.compatibility_score is None
    assert cult_out.external_research_notes is not None
    assert cult_out.external_research_notes["status"] == "NO_RESULTS"

    geo_out = run_geo_intelligence(
        db_session,
        GeoIntelligenceInput(product_profile=profile, state="Sikkim", flexible_geography=True),
    )
    assert geo_out.suitability_status == "INSUFFICIENT_EVIDENCE"
    assert geo_out.overall_geo_score is None

    analog_out = run_success_analog_advisor(
        db_session,
        SuccessAnalogAdvisorInput(product_profile=profile, state="Sikkim", flexible_geography=True),
    )
    assert analog_out.execution.execution_mode.value == "INSUFFICIENT_EVIDENCE"
    assert analog_out.recommended_analogs == []
    assert any("insufficient" in w.lower() or "no" in w.lower() for w in analog_out.warnings)

    comp_out = run_compliance_validator(
        db_session,
        ComplianceValidatorInput(product_profile=profile, state="Sikkim", flexible_geography=True),
    )
    assert comp_out.overall_compliance_status == OverallComplianceStatus.INSUFFICIENT_EVIDENCE


# 5. All 10 agents preserve standardized external_research_notes in outputs
def test_all_10_agents_preserve_standardized_external_research_notes(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=12)).strftime("%Y-%m-%d")
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "Maharashtra Smart Home Appliance Market Brief",
                "url": "https://ibef.org/industry/maharashtra-home-appliances",
                "content": "Pune and Mumbai households adopt UV water purifiers priced INR 6000 to INR 8000 with ISI labeling.",
                "score": 0.93,
                "published_date": recent_iso,
            }
        ],
    )
    prod = Product(
        name="AquaPure Countertop Purifier",
        product_type=ProductType.HARD,
        category="Home Appliances",
        subcategory="Water Purifiers",
        description="Compact purifier with activated carbon and UV sterilization.",
        ingredients_or_materials=["Activated Carbon", "ABS Housing"],
        base_price=6499,
        currency="INR",
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    job = PipelineJob(product_id=prod.id, status=JobStatus.RUNNING, current_stage="product_profiler")
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    initial_state = {
        "job_id": str(job.id),
        "product_id": str(prod.id),
        "product_input": {
            "product_id": str(prod.id),
            "name": prod.name,
            "product_type": "HARD",
            "category": prod.category,
            "description": prod.description,
            "ingredients_or_materials": prod.ingredients_or_materials,
            "selling_price": "6499",
            "currency": "INR",
        },
        "target_locations": ["Maharashtra"],
        "completed_agents": [],
        "failed_agents": [],
        "skipped_agents": [],
        "agent_outputs": {},
        "agent_errors": {},
        "execution_metadata": {},
    }
    graph = build_pipeline_graph(db=db_session)
    final_state = graph.invoke(initial_state)

    assert len(final_state["completed_agents"]) == 10
    expected_agents = {
        "product_profiler",
        "location_recommender",
        "cultural_analyst",
        "success_analog_advisor",
        "creative_modifier",
        "visual_adaptation",
        "geo_intelligence",
        "compliance_validator",
        "risk_simulator",
        "business_growth_optimizer",
    }
    assert set(final_state["agent_outputs"].keys()) == expected_agents
    for agent_name in expected_agents:
        notes = final_state["agent_outputs"][agent_name].get("external_research_notes")
        assert isinstance(notes, dict), f"{agent_name} missing standardized external_research_notes"
        assert notes.get("status") == "OK"
        assert notes.get("query")
        assert notes.get("retrieved_at")
        assert len(notes.get("sources") or []) >= 1
        src = notes["sources"][0]
        assert src.get("url")
        assert src.get("publisher")
        assert src.get("freshness_status") == "CURRENT"


# 6. Missing source URLs -> excluded & missing_url_count incremented
def test_missing_source_urls_excluded_and_counted(monkeypatch):
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {"title": "Missing URL Entry", "url": "", "content": "Unverified claim with no link.", "score": 0.9},
            {"title": "Valid Entry", "url": "https://ibef.org/valid-link", "content": "Verified report claim.", "score": 0.8},
        ],
    )
    bundle = research_for_agent_role("cultural_analyst", product_name="Tea", category="Beverages", location="Kerala")
    assert bundle.status == "OK"
    assert bundle.missing_url_count == 1
    assert len(bundle.results) == 1
    assert bundle.results[0].url == "https://ibef.org/valid-link"
    assert any("missing source urls" in lim.lower() for lim in bundle.evidence_limitations)


# 7. Unknown publication dates -> UNKNOWN_DATE and explicit limitation
def test_unknown_publication_date_marked_with_limitation(monkeypatch):
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {"title": "Undated Blog", "url": "https://example.com/undated", "content": "Regional consumer trend summary.", "score": 0.8}
        ],
    )
    bundle = research_for_agent_role("cultural_analyst", product_name="Tea", category="Beverages", location="Kerala")
    assert bundle.unknown_date_count == 1
    assert bundle.results[0].freshness_status == "UNKNOWN_DATE"
    assert any("lack a publication date" in lim.lower() for lim in bundle.evidence_limitations)


# 8. Stale external market sources -> POTENTIALLY_OUTDATED and warning
def test_stale_market_source_marked_potentially_outdated(monkeypatch):
    old_market_date = (datetime.now(timezone.utc) - timedelta(days=900)).strftime("%Y-%m-%d")
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "Old Retail Blog",
                "url": "https://exampleblog.com/retail-2023",
                "content": "Market share figures from older consumer survey.",
                "score": 0.85,
                "published_date": old_market_date,
            }
        ],
    )
    bundle = research_for_agent_role("location_recommender", product_name="Purifier", category="Appliances", location="Delhi")
    assert bundle.stale_source_count == 1
    assert bundle.results[0].freshness_status == "POTENTIALLY_OUTDATED"
    assert any("outdated" in w.lower() for w in bundle.warnings)


# 9. Old authoritative regulatory sources -> OLD_AUTHORITATIVE (not rejected as POTENTIALLY_OUTDATED)
def test_old_official_regulatory_source_preserved_as_old_authoritative():
    status, note, age_days = classify_external_freshness(
        "2019-06-01",
        source_type="OFFICIAL_REGULATORY",
        agent_role="compliance_validator",
        retrieved_dt=datetime(2026, 12, 4, tzinfo=timezone.utc),
    )
    assert status == "OLD_AUTHORITATIVE"
    assert age_days is not None and age_days > 2000
    assert "authoritative" in note.lower() or "amendment" in note.lower()


# 10. Conflicting external sources -> contradiction_detected=True and warning
def test_conflicting_external_sources_flagged_explicitly(monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "Budget Pricing Report",
                "url": "https://source-a.example.com/price-low",
                "content": "Entry countertop purifiers retail at INR 2000 and BIS certification is mandatory.",
                "score": 0.9,
                "published_date": recent_iso,
            },
            {
                "title": "Premium Pricing Report",
                "url": "https://source-b.example.com/price-high",
                "content": "Countertop purifiers retail at INR 9500 across metro dealers; BIS mark is not mandatory for accessories.",
                "score": 0.88,
                "published_date": recent_iso,
            },
        ],
    )
    bundle = research_for_agent_role("business_growth_optimizer", product_name="Purifier", category="Appliances", location="Maharashtra")
    assert bundle.contradiction_detected is True
    assert any("diverge" in w.lower() or "opposing" in w.lower() or "contradict" in w.lower() for w in bundle.warnings)


# 11. Duplicate external URL consolidation across single query & across multiple agents in Playbook
def test_duplicate_external_urls_consolidated_across_query_and_playbook(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
    _enable_fake_tavily(
        monkeypatch,
        results=[
            {
                "title": "IBEF Shared Report Copy 1",
                "url": "https://ibef.org/industry/retail/",
                "content": "Organized retail grows steadily across metro cities.",
                "score": 0.92,
                "published_date": recent_iso,
            },
            {
                "title": "IBEF Shared Report Copy 2",
                "url": "HTTPS://ibef.org/industry/retail",
                "content": "Duplicate URL without trailing slash.",
                "score": 0.85,
                "published_date": recent_iso,
            },
        ],
    )
    bundle = research_for_agent_role("cultural_analyst", product_name="Tea", category="Beverages", location="Kerala")
    assert len(bundle.results) == 1

    # Also test cross-agent citation deduplication in playbook_service._collect_citations
    outputs = {
        "product_profiler": {
            "external_research_notes": {
                "sources": [
                    {
                        "title": "Shared Retail Brief",
                        "url": "https://ibef.org/industry/retail/",
                        "publisher": "ibef.org",
                        "published_date": recent_iso,
                        "source_classification": "INDUSTRY_RESEARCH",
                    }
                ]
            }
        },
        "cultural_analyst": {
            "external_research_notes": {
                "sources": [
                    {
                        "title": "Shared Retail Brief",
                        "url": "https://ibef.org/industry/retail",
                        "publisher": "ibef.org",
                        "published_date": recent_iso,
                        "source_classification": "INDUSTRY_RESEARCH",
                    }
                ]
            }
        },
    }
    citations = playbook_service._collect_citations(outputs)
    ext_cits = [c for c in citations if c.citation_key.startswith("EXT-")]
    assert len(ext_cits) == 1
    assert ext_cits[0].agent_sources == ["product_profiler", "cultural_analyst"]


# 12. Playbook Section 2 custom attribute deduplication preserving USER_SUPPLIED provenance
def test_playbook_section2_deduplicates_custom_attributes(db_session):
    prod = Product(
        name="Industrial RO Plant",
        product_type=ProductType.HARD,
        category="Water Treatment",
        description="Commercial reverse osmosis filtration system.",
        base_price=48000,
        currency="INR",
        product_metadata={"custom_attributes": {"Membrane Capacity": "500 LPH"}},
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    job = PipelineJob(product_id=prod.id, status=JobStatus.COMPLETED, current_stage="completed")
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    pp_payload = {
        "product_profile": {
            "category": "Water Treatment",
            "description": "Commercial reverse osmosis filtration system.",
            "custom_attributes": {"membrane_capacity": "500 LPH", "frame_material": "SS 304"},
        },
        "product_attributes": [
            {
                "name": "user_attribute",
                "value": "Membrane Capacity: 500 LPH",
                "provenance": "USER_SUPPLIED",
            },
            {
                "name": "user_attribute",
                "value": "Warranty: 24 Months",
                "provenance": "USER_SUPPLIED",
            },
        ],
    }
    db_session.add(
        AgentOutput(
            job_id=job.id,
            agent_name="product_profiler",
            status=AgentExecutionStatus.COMPLETED,
            output_data=pp_payload,
            confidence="MEDIUM",
        )
    )
    db_session.commit()

    pb = playbook_service.generate_playbook_for_job(db_session, job.id, allow_partial=True)
    sec2 = next(s for s in pb.sections if s.section_number == 2)
    membrane_items = [i for i in sec2.items if "membrane" in i.label.lower() or "membrane" in str(i.value).lower()]
    assert len(membrane_items) == 1
    assert membrane_items[0].label == "Membrane Capacity"
    assert membrane_items[0].value == "500 LPH"
    assert membrane_items[0].provenance == "USER_SUPPLIED"
    # Non-duplicate user_attribute still retained
    assert any("Warranty: 24 Months" in str(i.value) for i in sec2.items)
    # Non-duplicate doc custom attribute retained
    assert any(i.label == "Frame Material" and i.value == "SS 304" for i in sec2.items)


# 13. Status differentiation: DISABLED, API_KEY_MISSING, TIMEOUT, RATE_LIMITED, PROVIDER_UNAVAILABLE, NO_RESULTS
def test_external_research_status_differentiation(monkeypatch):
    # DISABLED
    reset_web_research_cache()
    monkeypatch.setenv("ENABLE_COPILOT_EXTERNAL_RESEARCH", "0")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setattr(settings, "ENABLE_COPILOT_EXTERNAL_RESEARCH", False)
    monkeypatch.setattr(settings, "TAVILY_API_KEY", None)
    assert get_external_research_config_status() == (False, "DISABLED")
    b_dis = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food")
    assert b_dis.status == "DISABLED"

    # API_KEY_MISSING
    reset_web_research_cache()
    monkeypatch.setenv("ENABLE_COPILOT_EXTERNAL_RESEARCH", "1")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setattr(settings, "ENABLE_COPILOT_EXTERNAL_RESEARCH", True)
    monkeypatch.setattr(settings, "TAVILY_API_KEY", None)
    assert get_external_research_config_status() == (False, "API_KEY_MISSING")
    b_key = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food")
    assert b_key.status == "API_KEY_MISSING"

    # TIMEOUT
    _enable_fake_tavily(monkeypatch, exc=TimeoutError("request timed out"))
    b_to = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food")
    assert b_to.status == "TIMEOUT"

    # RATE_LIMITED
    _enable_fake_tavily(monkeypatch, exc=RuntimeError("HTTP 429 rate limit exceeded"))
    b_rl = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food")
    assert b_rl.status == "RATE_LIMITED"

    # PROVIDER_UNAVAILABLE
    _enable_fake_tavily(monkeypatch, exc=RuntimeError("upstream connection reset"))
    b_unavail = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food")
    assert b_unavail.status == "PROVIDER_UNAVAILABLE"

    # NO_RESULTS
    _enable_fake_tavily(monkeypatch, results=[])
    b_empty = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food")
    assert b_empty.status == "NO_RESULTS"
