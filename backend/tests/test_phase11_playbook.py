"""Comprehensive tests for Phase 11 Expansion Playbook & PDF Export."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest

from app.config import settings
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.expansion_playbook import ExpansionPlaybook
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.orchestration.registry import AGENT_ORDER
from app.services import playbook_pdf_service, playbook_service
from app.services.playbook_pdf_service import PlaybookPdfError, resolve_safe_pdf_path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sample_agent_payloads() -> dict[str, dict]:
    cit_id = str(uuid4())
    sample_citation = {
        "id": cit_id,
        "citation_key": "KB-A-001",
        "source_title": "FSSAI Packaged Food Labeling Rules",
        "source_url": "https://fssai.gov.in/labeling",
        "publisher": "FSSAI",
        "publication_date": "2025-01-15",
        "source_type": "REGULATORY_DOCUMENT",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }
    return {
        "product_profiler": {
            "product_profile": {"name": "Millet Bites", "category": "Packaged Snacks"},
            "product_attributes": [
                {"label": "Format", "value": "Baked Crunch", "provenance": "USER_PROVIDED"}
            ],
            "ingredients_and_materials": {
                "label": "Ingredients",
                "value": ["Ragi", "Jaggery", "Cardamom"],
                "provenance": "USER_PROVIDED",
            },
            "packaging_characteristics": {
                "label": "Packaging",
                "value": "50g nitrogen-flushed pouch",
                "provenance": "USER_PROVIDED",
            },
            "expansion_opportunities": ["Urban health-snack demand in South India"],
            "assumptions": [
                {"field": "shelf_life", "assumption": "6 months ambient", "confidence": "medium"}
            ],
            "citations": [sample_citation],
        },
        "location_recommender": {
            "recommendations": [
                {
                    "rank": 1,
                    "location": "Karnataka",
                    "suggested_cities": ["Bengaluru", "Mysuru"],
                    "overall_suitability_score": 0.84,
                    "evidence_coverage": 0.9,
                    "confidence": "HIGH",
                    "why_selected": "Strong millet snack adoption & retail density.",
                    "supporting_findings": ["High modern-trade penetration in Bengaluru"],
                }
            ],
            "insufficient_evidence": False,
        },
        "cultural_analyst": {
            "target_location": "Karnataka",
            "overall_cultural_compatibility": "HIGH_COMPATIBILITY",
            "compatibility_score": 0.86,
            "confidence": "HIGH",
            "language_considerations": [
                {
                    "finding": "Kannada front-of-pack subtitle",
                    "explanation": "Improves tier-2 city recall.",
                    "provenance": "KNOWLEDGE_BASE_SUPPORTED",
                    "is_verified_observation": True,
                }
            ],
        },
        "geo_intelligence": {
            "target_location": "Karnataka",
            "gis_provider_status": "USER_COORDINATES_ONLY",
            "coordinates_available": True,
            "suitability_status": "SUITABLE",
            "overall_geo_score": 0.78,
            "confidence": "MEDIUM",
            "distribution_and_accessibility": ["Bengaluru FMCG cold/dry hubs accessible"],
            "criterion_scores": [
                {
                    "criterion": "accessibility_and_logistics",
                    "available": True,
                    "data_origin": "USER_PROVIDED",
                    "raw_score": 0.8,
                    "rationale": "Highway & metro hub connectivity.",
                }
            ],
            "opportunities": ["Koramangala & Indiranagar specialty grocers"],
        },
        "success_analog_advisor": {
            "target_location": "Karnataka",
            "overall_assessment": "Strong precedent for millet-based snacks.",
            "analogs_found": 1,
            "recommended_analogs": [
                {
                    "case_name": "Soulfull Ragi Bites",
                    "original_market": "Bengaluru",
                    "documented_outcome": "DOCUMENTED_SUCCESS",
                    "similarity_score": 0.88,
                    "confidence": "HIGH",
                    "transferable_lessons": ["Small trial packs drive kirana velocity"],
                }
            ],
            "documented_success_factors": ["Trial pack pricing under INR 20"],
            "localization_lessons": ["Highlight traditional Karnataka ragi heritage"],
        },
        "creative_modifier": {
            "target_location": "Karnataka",
            "target_language": "Kannada",
            "localized_product_names": [
                {
                    "localized_content": "Ragi Crunch Bites (ರಾಗಿ ಬೈಟ್ಸ್)",
                    "target_language": "Kannada",
                    "reason_for_adaptation": "Regional familiarity",
                    "confidence": "MEDIUM",
                    "human_review_needed": True,
                }
            ],
            "marketing_taglines": [
                {
                    "localized_content": "Healthy crunch every day & night!",
                    "target_language": "English/Kannada",
                    "confidence": "MEDIUM",
                    "human_review_needed": True,
                }
            ],
            "unsupported_claims_detected": [
                {"claim_text": "Cures diabetes", "claim_category": "HEALTH", "reason": "No clinical proof"}
            ],
            "human_review_requirements": ["Native Kannada copywriter review"],
        },
        "visual_adaptation": {
            "visual_mode": "DESIGN_RECOMMENDATION_ONLY",
            "image_generated": False,
            "visual_recommendations": [
                {
                    "aspect": "Color Palette",
                    "proposed_visual_change": "Warm earthy terracotta & gold accents",
                    "reason_for_change": "Signals natural millet heritage",
                    "confidence": "MEDIUM",
                    "provenance": "MODEL_INFERENCE",
                    "human_review_required": True,
                }
            ],
            "cultural_sensitivities_flagged": [],
            "human_review_requirements": ["Print proof check"],
        },
        "compliance_validator": {
            "overall_compliance_status": "COMPLIANT_WITH_WARNINGS",
            "requirements_evaluated": 2,
            "confidence": "HIGH",
            "critical_issues": [],
            "high_priority_issues": [],
            "non_compliant_items": [],
            "partially_compliant_items": [],
            "human_review_items": [
                {
                    "requirement_name": "FSSAI Front-of-Pack Nutrition",
                    "domain": "FOOD_LABELLING",
                    "compliance_status": "REQUIRES_HUMAN_REVIEW",
                    "severity": "HIGH",
                    "recommended_corrective_action": "Verify per-100g panel before printing",
                    "source_document": "FSSAI Compendium",
                }
            ],
            "corrective_actions": ["Remove unverified health claims & verify FSSAI license number"],
            "warnings": ["Mandatory FSSAI regulatory review required before launch."],
            "citations": [sample_citation],
        },
        "risk_simulator": {
            "overall_risk_assessment": {
                "overall_risk_level": "MEDIUM",
                "total_risks_identified": 1,
                "critical_count": 0,
                "high_count": 0,
                "launch_blockers": [],
                "summary": "Manageable operational and compliance risks.",
                "ordinal_framework_note": "Deterministic ordinal matrix (not statistical).",
            },
            "risks": [
                {
                    "risk_id": "RISK-01",
                    "category": "REGULATORY_COMPLIANCE",
                    "description": "Delayed FSSAI label approval",
                    "likelihood": "MEDIUM",
                    "impact": "HIGH",
                    "overall_severity": "MEDIUM",
                    "recommended_mitigation": "Submit artwork 4 weeks pre-launch",
                    "residual_risk": "LOW",
                    "monitoring_indicators": ["FSSAI approval turnaround days"],
                }
            ],
            "scenarios": [
                {
                    "scenario_name": "Distributor Onboarding Delay",
                    "is_illustrative": True,
                    "is_statistical_forecast": False,
                    "assumptions": ["30-day kirana onboarding lag"],
                    "recommended_contingency": "Start with D2C + modern trade pilot",
                }
            ],
            "warnings": ["Illustrative scenarios are qualitative only."],
        },
        "business_growth_optimizer": {
            "overall_business_assessment": "Strong fit for phased Bengaluru launch.",
            "launch_readiness": "CONDITIONAL_ON_COMPLIANCE",
            "confidence": "MEDIUM",
            "pricing_recommendations": [
                {
                    "channel": "modern_trade",
                    "recommended_price": "45.00",
                    "currency": "INR",
                    "comparable_count": 2,
                    "confidence": "MEDIUM",
                    "rationale": "Aligned with regional millet snack comparables.",
                },
                {
                    "channel": "quick_commerce",
                    "recommended_price": None,
                    "currency": "INR",
                    "comparable_count": 0,
                    "confidence": "LOW",
                    "rationale": "No verified comparables; price not guessed.",
                },
            ],
            "competitor_price_comparisons": [
                {
                    "competitor_name": "Competitor A",
                    "channel": "modern_trade",
                    "observed_price": "40.00",
                    "currency": "INR",
                    "normalized_price_per_base_unit": "0.80",
                    "is_recent": True,
                    "is_verified_comparable": True,
                }
            ],
            "profitability_metrics": {
                "available": True,
                "currency": "INR",
                "selling_price": "45.00",
                "total_unit_cogs": "25.00",
                "gross_margin_pct": "44.44",
            },
            "break_even_analysis": {
                "available": False,
                "reason_if_unavailable": "Fixed costs not supplied.",
            },
            "financial_scenarios": [
                {
                    "scenario_name": "Base Illustrative",
                    "is_illustrative_scenario": True,
                    "assumed_selling_price": "45.00",
                    "assumed_unit_cost": "25.00",
                    "gross_margin_pct": "44.44",
                    "note": "Illustrative unit margin only.",
                }
            ],
            "distribution_strategy": [
                {
                    "channel": "modern_trade",
                    "suitability": "HIGH",
                    "confidence": "HIGH",
                    "reason": "Strong urban discovery.",
                }
            ],
            "launch_sequence": ["Complete FSSAI review", "Launch Bengaluru pilot"],
            "short_term_actions": [{"description": "Onboard 20 modern trade stores", "priority": "HIGH"}],
            "long_term_actions": [{"description": "Expand to Mysuru", "priority": "MEDIUM"}],
            "growth_opportunities": [{"description": "Festive combo packs", "priority": "MEDIUM"}],
        },
    }


def _seed_pipeline(
    db_session,
    *,
    job_status: JobStatus = JobStatus.COMPLETED,
    agents_to_seed: list[str] | None = None,
    with_citations: bool = True,
    with_financials: bool = True,
) -> tuple[Product, PipelineJob]:
    from app.models.user import User

    owner = db_session.query(User).first()
    owner_id = owner.id if owner else None

    product = Product(
        owner_id=owner_id,
        name=f"Millet Bites {uuid4().hex[:6]}",
        product_type=ProductType.HARD,
        category="Packaged Snacks",
        description="Baked millet snacks.",
        base_price=45,
        currency="INR",
    )
    db_session.add(product)
    db_session.flush()

    job = PipelineJob(
        owner_id=owner_id,
        product_id=product.id,
        status=job_status,
        pipeline_metadata={"target_state": "Karnataka", "target_city": "Bengaluru"},
    )
    db_session.add(job)
    db_session.flush()

    payloads = _sample_agent_payloads()
    if not with_citations:
        for p in payloads.values():
            p.pop("citations", None)
    if not with_financials:
        payloads["business_growth_optimizer"]["profitability_metrics"] = {
            "available": False,
            "currency": "INR",
            "missing_inputs": ["manufacturing_cost"],
        }
        payloads["business_growth_optimizer"]["pricing_recommendations"] = []

    selected = agents_to_seed if agents_to_seed is not None else list(AGENT_ORDER)
    for agent_name in selected:
        db_session.add(
            AgentOutput(
                job_id=job.id,
                agent_name=agent_name,
                status=AgentExecutionStatus.COMPLETED,
                output_data=payloads[agent_name],
                confidence="HIGH",
            )
        )
    db_session.commit()
    return product, job


# ---------------------------------------------------------------------------
# Playbook generation tests
# ---------------------------------------------------------------------------


def test_generate_complete_playbook_with_all_17_sections(db_session):
    product, job = _seed_pipeline(db_session)
    pb = playbook_service.generate_playbook_for_job(db_session, job.id)

    assert pb.completion_status.value == "COMPLETE"
    assert pb.product_id == product.id
    assert pb.target_location == "Bengaluru, Karnataka"
    assert len(pb.sections) == 17
    assert pb.missing_agents == []
    assert pb.missing_sections == []
    assert len(pb.citations) == 1
    assert pb.citations[0].citation_key == "KB-A-001"
    assert pb.human_review_required is True
    # Section 10 preserves illustrative flag & missing break-even
    s10 = pb.sections[9]
    assert s10.section_key == "pricing_financial_analysis"
    assert any(t.is_illustrative for t in s10.tables)
    assert any("Fixed costs" in note for note in s10.missing_data_notes)
    # Section 13 preserves illustrative risk scenarios
    s13 = pb.sections[12]
    assert any(t.is_illustrative for t in s13.tables)


def test_generate_partial_playbook_when_optional_agents_missing(db_session):
    _, job = _seed_pipeline(
        db_session,
        job_status=JobStatus.COMPLETED,
        agents_to_seed=["product_profiler", "location_recommender"],
    )
    pb = playbook_service.generate_playbook_for_job(db_session, job.id)

    assert pb.completion_status.value == "PARTIAL"
    assert "cultural_analyst" in pb.missing_agents
    assert "Cultural and Consumer Insights" in pb.missing_sections
    assert "Risk Assessment and Mitigation" in pb.missing_sections


def test_failed_pipeline_rejected_unless_allow_partial(db_session):
    _, job = _seed_pipeline(
        db_session,
        job_status=JobStatus.FAILED,
        agents_to_seed=["product_profiler"],
    )
    with pytest.raises(playbook_service.PlaybookIncompletePipelineError):
        playbook_service.generate_playbook_for_job(db_session, job.id, allow_partial=False)

    partial = playbook_service.generate_playbook_for_job(db_session, job.id, allow_partial=True)
    assert partial.completion_status.value == "PARTIAL"
    assert partial.available_agents == ["product_profiler"]


def test_missing_citations_and_missing_financial_data_handled_honestly(db_session):
    _, job = _seed_pipeline(
        db_session,
        with_citations=False,
        with_financials=False,
    )
    pb = playbook_service.generate_playbook_for_job(db_session, job.id)
    assert pb.citations == []
    assert any("No Knowledge Base citations" in lim for lim in pb.limitations)
    s10 = pb.sections[9]
    assert any("manufacturing_cost" in note for note in s10.missing_data_notes)


def test_duplicate_requests_and_regeneration(db_session):
    _, job = _seed_pipeline(db_session)
    pb1 = playbook_service.generate_playbook_for_job(db_session, job.id)
    pb2 = playbook_service.generate_playbook_for_job(db_session, job.id, regenerate=False)
    assert pb1.playbook_id == pb2.playbook_id
    assert pb2.version == 1
    assert db_session.query(ExpansionPlaybook).filter(ExpansionPlaybook.job_id == job.id).count() == 1

    pb3 = playbook_service.generate_playbook_for_job(db_session, job.id, regenerate=True)
    assert pb3.playbook_id == pb1.playbook_id
    assert pb3.version == 2


# ---------------------------------------------------------------------------
# PDF generation & security tests
# ---------------------------------------------------------------------------


def test_pdf_export_valid_multipage_special_chars_and_regional_text(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PLAYBOOK_STORAGE_DIR", str(tmp_path))
    _, job = _seed_pipeline(db_session)
    pb = playbook_service.generate_playbook_for_job(db_session, job.id)

    filename, pdf_path, size_bytes, font_limitations = playbook_pdf_service.export_playbook_pdf(
        db_session, pb.playbook_id
    )
    assert filename.startswith("prodapt_playbook_")
    assert filename.endswith(".pdf")
    assert pdf_path.exists()
    assert size_bytes > 2000
    assert pdf_path.read_bytes().startswith(b"%PDF-1.")
    # Kannada characters in creative_modifier trigger documented font limitation rather than crash
    assert any("non-Latin" in msg for msg in font_limitations)


def test_pdf_path_traversal_rejected():
    with pytest.raises(PlaybookPdfError):
        resolve_safe_pdf_path("../secret.pdf")
    with pytest.raises(PlaybookPdfError):
        resolve_safe_pdf_path("subdir/evil.pdf")


def test_pdf_cleanup_after_failure(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PLAYBOOK_STORAGE_DIR", str(tmp_path))
    _, job = _seed_pipeline(db_session)
    pb = playbook_service.generate_playbook_for_job(db_session, job.id)

    with patch(
        "app.services.playbook_pdf_service.SimpleDocTemplate.build",
        side_effect=RuntimeError("Simulated PDF failure"),
    ):
        with pytest.raises(PlaybookPdfError):
            playbook_pdf_service.export_playbook_pdf(db_session, pb.playbook_id)

    # No orphan temp or target PDF files should remain
    assert list(Path(tmp_path).iterdir()) == []


# ---------------------------------------------------------------------------
# FastAPI endpoint integration tests
# ---------------------------------------------------------------------------


def test_playbook_api_full_lifecycle_and_errors(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "PLAYBOOK_STORAGE_DIR", str(tmp_path))
    product, job = _seed_pipeline(db_session)

    # Invalid UUID -> 422
    assert client.get("/api/playbooks/not-a-uuid").status_code == 422

    # Missing pipeline -> 404
    assert client.post(f"/api/playbooks/pipelines/{uuid4()}/generate", json={}).status_code == 404

    # Incomplete pipeline -> 409
    pending_job = PipelineJob(
        product_id=product.id,
        owner_id=product.owner_id,
        status=JobStatus.RUNNING,
    )
    db_session.add(pending_job)
    db_session.commit()
    assert (
        client.post(f"/api/playbooks/pipelines/{pending_job.id}/generate", json={}).status_code
        == 409
    )

    # Valid generation -> 201
    gen_resp = client.post(f"/api/playbooks/pipelines/{job.id}/generate", json={})
    assert gen_resp.status_code == 201
    pb_data = gen_resp.json()
    pb_id = pb_data["playbook_id"]
    assert pb_data["completion_status"] == "COMPLETE"
    assert len(pb_data["sections"]) == 17

    # Ownership check with wrong product_id -> 403
    assert client.get(f"/api/playbooks/{pb_id}?product_id={uuid4()}").status_code == 403

    # Retrieval by playbook ID & job ID
    assert client.get(f"/api/playbooks/{pb_id}").status_code == 200
    assert client.get(f"/api/playbooks/pipelines/{job.id}").status_code == 200

    # List playbooks
    list_resp = client.get(f"/api/playbooks/?product_id={product.id}")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Regenerate
    regen_resp = client.post(f"/api/playbooks/{pb_id}/regenerate", json={})
    assert regen_resp.status_code == 200
    assert regen_resp.json()["version"] == 2

    # Export PDF & Download PDF
    exp_resp = client.post(f"/api/playbooks/{pb_id}/export/pdf")
    assert exp_resp.status_code == 200
    exp_data = exp_resp.json()
    assert exp_data["content_type"] == "application/pdf"
    assert exp_data["size_bytes"] > 1000

    dl_resp = client.get(f"/api/playbooks/{pb_id}/pdf")
    assert dl_resp.status_code == 200
    assert dl_resp.headers["content-type"].startswith("application/pdf")
    assert dl_resp.content.startswith(b"%PDF-1.")
