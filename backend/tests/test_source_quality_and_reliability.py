"""Tests for External Source Authority, Source Quality, Regulatory Safeguards, Agent Provenance, Playbook, and Copilot."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from unittest.mock import patch
from uuid import uuid4

from pydantic import BaseModel, SecretStr
import pytest

from app.agents.base import (
    AgentExecutionMode,
    ExecutionProvenanceMode,
    build_agent_execution_provenance,
    invoke_agent_llm,
)
from app.agents.compliance_validator import (
    ComplianceValidatorInput,
    OverallComplianceStatus,
    RegulatoryEvidenceStatus,
    RequirementComplianceStatus,
    run_compliance_validator,
)
from app.agents.cultural_analyst import CulturalAnalystInput, run_cultural_analyst
from app.agents.product_profiler import ProductProfilerInput, run_product_profiler
from app.config.config import settings
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.orchestration.graph import build_pipeline_graph
from app.schemas.copilot import CopilotConversationCreateRequest, CopilotMessageCreateRequest
from app.services import copilot_service, playbook_pdf_service, playbook_service
from app.services.evidence_assessment_service import EvidenceConfidence
from app.tools.web_research import (
    AUTHORITY_CATEGORIES,
    QUALITY_LABELS,
    VERIFICATION_STATES,
    assess_external_source_quality,
    classify_external_source,
    is_valid_http_url,
    normalize_external_url,
    research_for_agent_role,
    reset_web_research_cache,
)


def _mock_tavily(monkeypatch: pytest.MonkeyPatch, results: List[Dict[str, Any]]):
    reset_web_research_cache()
    monkeypatch.setenv("ENABLE_COPILOT_EXTERNAL_RESEARCH", "1")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-quality-key")
    monkeypatch.setattr(settings, "ENABLE_COPILOT_EXTERNAL_RESEARCH", True)
    monkeypatch.setattr(settings, "TAVILY_API_KEY", SecretStr("tvly-test-quality-key"))

    class _FakeTavilyClient:
        def __init__(self, api_key: str):
            self.api_key = api_key

        def search(self, query: str, max_results: int = 3, search_depth: str = "basic", timeout: float = 12.0, **kwargs):
            return {"results": results}

    monkeypatch.setattr("tavily.TavilyClient", _FakeTavilyClient)


# ---------------------------------------------------------------------------
# 1. Source Authority Classification (all 12 categories + conservative anti-spoof rules)
# ---------------------------------------------------------------------------


def test_authority_classification_all_categories_and_conservative_rules():
    assert set(AUTHORITY_CATEGORIES) >= {
        "OFFICIAL_GOVERNMENT",
        "OFFICIAL_REGULATORY",
        "OFFICIAL_STANDARDS_BODY",
        "OFFICIAL_COMPANY",
        "ACADEMIC_RESEARCH",
        "INDUSTRY_RESEARCH",
        "REPUTABLE_NEWS",
        "PROFESSIONAL_ASSOCIATION",
        "COMMERCIAL_INFORMATION",
        "GENERAL_WEB",
        "SOCIAL_MEDIA",
        "UNKNOWN",
    }
    assert classify_external_source("https://consumeraffairs.gov.in/acts")[0] == "OFFICIAL_GOVERNMENT"
    assert classify_external_source("https://www.fssai.gov.in/cms/labeling")[0] == "OFFICIAL_REGULATORY"
    assert classify_external_source("https://www.bis.gov.in/standards/is-10500")[0] == "OFFICIAL_STANDARDS_BODY"
    assert (
        classify_external_source(
            "https://aquapure.in/products/uv-filter",
            product_name="AquaPure UV Filter",
        )[0]
        == "OFFICIAL_COMPANY"
    )
    assert classify_external_source("https://www.iima.ac.in/research/retail-paper")[0] == "ACADEMIC_RESEARCH"
    assert classify_external_source("https://www.ibef.org/industry/fmcg-presentation")[0] == "INDUSTRY_RESEARCH"
    assert classify_external_source("https://www.reuters.com/world/india/retail")[0] == "REPUTABLE_NEWS"
    assert classify_external_source("https://ficci.in/sector-reports")[0] == "PROFESSIONAL_ASSOCIATION"
    assert classify_external_source("https://www.indiafilings.com/fssai-registration")[0] == "COMMERCIAL_INFORMATION"
    assert classify_external_source("https://www.linkedin.com/pulse/bis-guide")[0] == "SOCIAL_MEDIA"
    assert classify_external_source("https://artisanfoods.wordpress.com/blog")[0] == "GENERAL_WEB"
    assert classify_external_source("not-a-valid-url")[0] == "UNKNOWN"
    assert classify_external_source("")[0] == "UNKNOWN"

    # Anti-spoof: keyword-rich non-gov domains NEVER classify as OFFICIAL_*
    spoof_blog = classify_external_source(
        "https://india-government-official-regulation.com/bis-license",
        title="Official India Government Regulation Consultant",
        snippet="Hire our compliance consultancy services for fast approval.",
    )[0]
    assert spoof_blog == "COMMERCIAL_INFORMATION"
    spoof_web = classify_external_source(
        "https://india-regulation-notes.wordpress.com/official-government-rules",
        title="Government regulation notes for businesses",
        snippet="Editorial commentary on labeling.",
    )[0]
    assert spoof_web == "GENERAL_WEB"


# ---------------------------------------------------------------------------
# 2. Source Quality, Verification States, Tracking Params, Same-Publisher & Dates
# ---------------------------------------------------------------------------


def test_source_quality_labels_verification_states_and_rules():
    assert set(QUALITY_LABELS) == {"HIGH", "MEDIUM", "LOW", "UNVERIFIED"}
    assert set(VERIFICATION_STATES) == {
        "SEARCH_RESULT_ONLY",
        "PAGE_CONTENT_RETRIEVED",
        "METADATA_VERIFIED",
        "OFFICIAL_SOURCE_MATCHED",
    }
    now = datetime(2026, 12, 4, tzinfo=timezone.utc)

    # Current official regulatory domain with metadata -> HIGH
    q_official_curr = assess_external_source_quality(
        url="https://www.fssai.gov.in/cms/labeling-regulations",
        title="FSSAI Packaging & Labeling Regulations",
        snippet="Mandatory display rules apply.",
        published_date="2026-06-01",
        agent_role="compliance_validator",
        retrieved_dt=now,
    )
    assert q_official_curr["quality_label"] == "HIGH"
    assert q_official_curr["verification_state"] == "OFFICIAL_SOURCE_MATCHED"

    # Official without publication date -> capped at MEDIUM (cannot assume current)
    q_official_nodate = assess_external_source_quality(
        url="https://www.fssai.gov.in/cms/undated",
        title="FSSAI Notice",
        snippet="Food safety requirement.",
        published_date=None,
        agent_role="compliance_validator",
        retrieved_dt=now,
    )
    assert q_official_nodate["freshness_status"] == "UNKNOWN_DATE"
    assert q_official_nodate["quality_label"] == "MEDIUM"

    # Older official regulation -> OLD_AUTHORITATIVE + MEDIUM pending amendment check
    q_official_old = assess_external_source_quality(
        url="https://bis.gov.in/standards/is-1998",
        title="IS 1998 Standard",
        snippet="Historical standard.",
        published_date="2018-01-01",
        agent_role="compliance_validator",
        retrieved_dt=now,
    )
    assert q_official_old["freshness_status"] == "OLD_AUTHORITATIVE"
    assert q_official_old["quality_label"] == "MEDIUM"

    # Commercial compliance website -> always LOW even if recent
    q_comm = assess_external_source_quality(
        url="https://www.indiafilings.com/learn/fssai-rules",
        title="Apply Online FSSAI Consultant",
        snippet="We help register licenses.",
        published_date="2026-11-20",
        agent_role="compliance_validator",
        retrieved_dt=now,
    )
    assert q_comm["authority_category"] == "COMMERCIAL_INFORMATION"
    assert q_comm["quality_label"] == "LOW"

    # LinkedIn / social media -> always UNVERIFIED
    q_social = assess_external_source_quality(
        url="https://www.linkedin.com/pulse/bis-isi-mark",
        title="BIS Guide on LinkedIn",
        snippet="Consultancy commentary on BIS licensing.",
        published_date="2026-11-20",
        retrieved_dt=now,
    )
    assert q_social["authority_category"] == "SOCIAL_MEDIA"
    assert q_social["quality_label"] == "UNVERIFIED"

    # PAGE_CONTENT_RETRIEVED vs SEARCH_RESULT_ONLY
    q_page = assess_external_source_quality(
        url="https://www.ibef.org/industry/fmcg",
        title="IBEF FMCG",
        snippet="FMCG demand grows.",
        published_date="2026-10-01",
        raw_content_retrieved=True,
        retrieved_dt=now,
    )
    assert q_page["verification_state"] == "PAGE_CONTENT_RETRIEVED"


def test_tracking_params_invalid_urls_and_same_publisher_dedup(monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
    assert normalize_external_url("https://www.ibef.org/report?utm_source=google&fbclid=123") == normalize_external_url(
        "https://ibef.org/report/"
    )
    assert is_valid_http_url("https://fssai.gov.in/rules") is True
    assert is_valid_http_url("javascript:alert(1)") is False
    assert is_valid_http_url("not a url") is False

    _mock_tavily(
        monkeypatch,
        results=[
            {"title": "Missing URL", "url": "", "content": "No link claim."},
            {"title": "Invalid URL", "url": "not-a-valid-host", "content": "Broken link claim."},
            {
                "title": "IBEF Page 1",
                "url": "https://www.ibef.org/industry/fmcg?utm_source=x",
                "content": "FMCG report part 1.",
                "published_date": recent_iso,
            },
            {
                "title": "IBEF Page 1 Tracking Dup",
                "url": "https://ibef.org/industry/fmcg/?fbclid=abc",
                "content": "FMCG report tracking copy.",
                "published_date": recent_iso,
            },
            {
                "title": "IBEF Page 2 Same Publisher",
                "url": "https://ibef.org/industry/retail-india",
                "content": "Retail report from same publisher.",
                "published_date": recent_iso,
            },
        ],
    )
    bundle = research_for_agent_role("cultural_analyst", product_name="Tea", category="Food", location="Kerala")
    assert bundle.missing_url_count == 1
    assert bundle.invalid_url_count == 1
    assert len(bundle.results) == 2
    assert bundle.independent_publisher_count == 1
    assert any("independent publisher" in lim.lower() or "same-publisher" in lim.lower() for lim in bundle.evidence_limitations)


# ---------------------------------------------------------------------------
# 3. Regulatory Evidence Safeguards (Section 6 & 12)
# ---------------------------------------------------------------------------


def test_compliance_validator_blocks_commercial_and_social_from_passing(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d")
    _mock_tavily(
        monkeypatch,
        results=[
            {
                "title": "BIS Consultant Blog",
                "url": "https://www.indiafilings.com/bis-certification",
                "content": "Products are compliant once ISI application is filed.",
                "published_date": recent_iso,
                "score": 0.95,
            },
            {
                "title": "LinkedIn Compliance Article",
                "url": "https://www.linkedin.com/pulse/appliance-rules",
                "content": "Compliance rules summary.",
                "published_date": recent_iso,
                "score": 0.9,
            },
        ],
    )
    profile = run_product_profiler(
        db_session,
        ProductProfilerInput(
            name="AquaPure UV Purifier",
            product_type="HARD",
            category="Home Appliances",
            description="Countertop water purifier.",
        ),
    )
    comp_out = run_compliance_validator(
        db_session,
        ComplianceValidatorInput(product_profile=profile, state="Kerala", flexible_geography=True),
    )
    assert comp_out.overall_compliance_status == OverallComplianceStatus.REQUIRES_HUMAN_REVIEW
    assert comp_out.confidence in {EvidenceConfidence.LOW, EvidenceConfidence.INSUFFICIENT}
    assert comp_out.compliance_score is None
    assert any(
        item.regulatory_evidence_status == RegulatoryEvidenceStatus.UNVERIFIED_CLAIM
        and item.compliance_status == RequirementComplianceStatus.REQUIRES_HUMAN_REVIEW
        for item in comp_out.human_review_items
    )
    assert any("not been independently established" in w.lower() for w in comp_out.warnings)


# ---------------------------------------------------------------------------
# 4. Agent Execution Provenance Across LLM Success, Fallback, and Rule/Insufficient Modes
# ---------------------------------------------------------------------------


def test_all_10_agents_execution_provenance_on_llm_success_and_fallback(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
    _mock_tavily(
        monkeypatch,
        results=[
            {
                "title": "FSSAI Compliance Update",
                "url": "https://www.fssai.gov.in/notifications/2026",
                "content": "Official labeling standard update.",
                "published_date": recent_iso,
                "score": 0.94,
            }
        ],
    )
    prod = Product(
        name="Millet Crunch",
        product_type=ProductType.HARD,
        category="Snacks",
        description="Baked millet snack.",
        ingredients_or_materials=["Foxtail Millet", "Rock Salt"],
        base_price=120,
        currency="INR",
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    job = PipelineJob(product_id=prod.id, status=JobStatus.RUNNING, current_stage="product_profiler")
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    state = {
        "job_id": str(job.id),
        "product_id": str(prod.id),
        "product_input": {
            "product_id": str(prod.id),
            "name": prod.name,
            "product_type": "HARD",
            "category": prod.category,
            "description": prod.description,
            "ingredients_or_materials": prod.ingredients_or_materials,
            "selling_price": "120",
            "currency": "INR",
        },
        "target_locations": ["Kerala"],
        "completed_agents": [],
        "failed_agents": [],
        "skipped_agents": [],
        "agent_outputs": {},
        "agent_errors": {},
        "execution_metadata": {},
    }

    # Case A: LLM fails -> DETERMINISTIC_FALLBACK / INSUFFICIENT_EVIDENCE across all 10 agents
    fb_state = build_pipeline_graph(db=db_session).invoke(dict(state))
    assert len(fb_state["completed_agents"]) == 10
    for agent_name, payload in fb_state["agent_outputs"].items():
        ep = payload.get("execution_provenance")
        assert isinstance(ep, dict), f"{agent_name} missing execution_provenance"
        assert ep["execution_mode"] in {
            ExecutionProvenanceMode.DETERMINISTIC_FALLBACK.value,
            ExecutionProvenanceMode.INSUFFICIENT_EVIDENCE.value,
            ExecutionProvenanceMode.RULE_BASED.value,
        }
        assert ep["llm_succeeded"] is False
        assert ep["generated_at"]

    # Case B: LLM succeeds cleanly (trace captured through llm_service wrapper)
    class _DummySchema(BaseModel):
        msg: str

    with patch("app.llm._resolve_provider_sequence", return_value=["groq"]), patch(
        "app.llm._execute_provider_with_repairs",
        return_value=_DummySchema(msg="ok"),
    ):
        res, err = invoke_agent_llm(prompt="hi", schema=_DummySchema, system_prompt="sys")
        assert err is None and res.msg == "ok"
        prov_ok = build_agent_execution_provenance(
            execution_mode=AgentExecutionMode.AI_GROUNDED,
            llm_used=True,
            kb_chunks_count=2,
            kb_independent_count=2,
            kb_confidence="HIGH",
        )
        assert prov_ok.execution_mode == ExecutionProvenanceMode.LLM_GENERATED
        assert prov_ok.llm_succeeded is True
        assert prov_ok.llm_provider == "groq"
        assert prov_ok.fallback_used is False
        assert prov_ok.source_quality == "HIGH"
        assert prov_ok.recommendation_reliability == "HIGH"


# ---------------------------------------------------------------------------
# 5. Confidence & Reliability Bounds + Playbook / PDF / Copilot Integration
# ---------------------------------------------------------------------------


def test_confidence_bounds_and_playbook_pdf_copilot_integration(db_session, monkeypatch):
    recent_iso = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
    _mock_tavily(
        monkeypatch,
        results=[
            {
                "title": "Commercial Regulatory Consultant",
                "url": "https://www.indiafilings.com/fssai-guide?utm_source=ads",
                "content": "Filing service for food businesses in Kerala.",
                "published_date": recent_iso,
                "score": 0.9,
            }
        ],
    )
    prod = Product(
        name="Spice Tea Mix",
        product_type=ProductType.HARD,
        category="Beverages",
        description="Instant spiced tea blend.",
        base_price=249,
        currency="INR",
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    job = PipelineJob(product_id=prod.id, status=JobStatus.COMPLETED, current_stage="completed")
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    # Simulate partial outputs with weak commercial external source + fallback
    cult_out = run_cultural_analyst(
        db_session,
        CulturalAnalystInput(product_id=prod.id, product_name=prod.name, product_type="HARD", product_category=prod.category, state="Kerala", persist_output=True, job_id=job.id, flexible_geography=True),
    )
    # Weak commercial-only external source cannot produce HIGH or MEDIUM confidence
    assert cult_out.confidence == EvidenceConfidence.LOW
    assert cult_out.execution_provenance is not None
    assert cult_out.execution_provenance.source_quality == "LOW"
    assert cult_out.execution_provenance.recommendation_reliability == "LOW"

    pb = playbook_service.generate_playbook_for_job(db_session, job.id, allow_partial=True)
    assert pb.agent_provenance.get("cultural_analyst", {}).get("fallback_used") is True
    assert pb.source_quality_summary["low_quality"] == 1
    assert any(c.authority_category == "COMMERCIAL_INFORMATION" and c.quality_label == "LOW" for c in pb.citations)

    # PDF export renders without breaking layout or raising errors
    filename, pdf_path, size_bytes, _lims = playbook_pdf_service.export_playbook_pdf(db_session, pb.playbook_id)
    assert filename.endswith(".pdf")
    assert size_bytes > 1000
    assert pdf_path.read_bytes().startswith(b"%PDF-")

    # Copilot preserves external citation quality metadata & handles LLM fallback honestly
    conv = copilot_service.create_conversation(
        db_session,
        CopilotConversationCreateRequest(
            product_id=prod.id,
            job_id=job.id,
            title="Reliability check",
            target_location="Kerala",
        ),
    )
    turn = copilot_service.send_message(
        db_session,
        conv.id,
        CopilotMessageCreateRequest(
            content="What are the compliance and market rules for Kerala?",
        ),
    )
    assert turn.assistant_message.answer_status == "llm_unavailable_fallback"
    web_cits = [c for c in turn.assistant_message.citations if c.knowledge_type == "WEB"]
    assert len(web_cits) >= 1
    assert web_cits[0].authority_category == "COMMERCIAL_INFORMATION"
    assert web_cits[0].quality_label == "LOW"
