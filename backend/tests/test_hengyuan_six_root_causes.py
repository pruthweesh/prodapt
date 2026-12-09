"""Regression tests verifying fixes for the six root causes behind inaccurate Hengyuan reports."""

from __future__ import annotations

from decimal import Decimal
import uuid

import pytest

from app import llm
from app.agents.base import AgentExecutionMode, AgentExecutionMeta, AgentExecutionProvenance, AgentValidationError, apply_execution_provenance
from app.agents.location_recommender.agent import _build_seven_dimensions, run_location_recommender
from app.agents.location_recommender.schemas import LocationRecommenderInput
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.knowledge_document import DocumentType
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.models.product_asset import AssetKind, ExtractionStatus, ProductAsset
from app.models.user import User
from app.orchestration.nodes import _resolve_location_fields
from app.services import playbook_service, product_profile_service
from app.services.geography_service import infer_target_country
from app.services.text_extraction_service import _normalize_pdf_layout_page
from app.tools.web_research import _is_noisy_or_off_domain_result, assess_external_source_quality


def test_geography_resolves_england_to_uk_never_india():
    assert infer_target_country("Epping Forest, England") == "United Kingdom"
    assert infer_target_country("London, England") == "United Kingdom"
    assert infer_target_country("Rajasthan, India") == "India"
    assert infer_target_country("Mumbai, Maharashtra") == "India"


def test_pdf_layout_table_and_illustrative_provenance_preserved():
    layout_sample = (
        "READ THIS FIRST — DATA PROVENANCE AND ANALYSIS RULES\n"
        "The source dossier deliberately contains fictional sample data.\n"
        "Never collapse these distinctions: extracted != verified.\n\n"
        "5. Product Overview\n"
        "   Product Name                Traditional Chinese Guardian Deity Marble Statue\n"
        "   Product Category            Sculpture and decorative artwork\n"
        "   Manufacturing Country       China\n"
        "   Product Dimensions          1,200 × 520 × 400 mm (H × W × D)\n"
        "   Product Weight              Approx. 380 kg total\n\n"
        "12. Commercial Information\n"
        "   Selling Price (Wholesale)   CNY 26,000 per unit — ILLUSTRATIVE SAMPLE VALUE — NOT VERIFIED.\n"
        "   Selling Price (Retail)      CNY 38,000 per unit — ILLUSTRATIVE SAMPLE VALUE — NOT VERIFIED.\n"
        "   Manufacturing Cost          CNY 17,430 per unit — ILLUSTRATIVE SAMPLE VALUE — NOT VERIFIED.\n\n"
        "25. Product Adaptation Possibilities\n"
        "   Dimensions                  Smaller tabletop version\n"
        "   Colour                      Alternative stone tone\n"
    )
    normalized, t_cnt, c_cnt, headings = _normalize_pdf_layout_page(layout_sample)
    assert t_cnt >= 3
    assert c_cnt >= 16
    assert any("Product Overview" in h for h in headings)

    extracted = product_profile_service._heuristic_extract_from_text(normalized)
    assert extracted["name"] == "Traditional Chinese Guardian Deity Marble Statue"
    assert extracted["category"] == "Sculpture and decorative artwork"
    assert extracted["origin_country"] == "China"
    assert extracted["dimensions"] == "1,200 × 520 × 400 mm (H × W × D)"
    assert extracted["currency"] == "CNY"
    assert extracted["production_cost"] == 17430.0
    assert extracted["wholesale_price"] == 26000.0
    assert extracted["base_price"] == 38000.0
    assert extracted["_doc_is_illustrative"] is True
    # Section 25 planning noise must NOT pollute custom attributes
    custom_attrs = extracted.get("custom_attributes") or {}
    assert "never_collapse_these_distinctions" not in custom_attrs
    assert "colour" not in custom_attrs


def test_commercial_financials_retain_cny_and_illustrative_classification(db_session):
    user = User(email="qa_prov@example.com", password_hash="x", full_name="QA")
    db_session.add(user)
    db_session.commit()

    prod = Product(
        owner_id=user.id,
        name="Traditional Chinese Guardian Deity Marble Statue",
        product_type=ProductType.HARD,
        category="Handcrafted Sculpture",
        currency="USD",
        product_metadata={"auto_named_from_documents": True},
    )
    db_session.add(prod)
    db_session.commit()

    asset = ProductAsset(
        product_id=prod.id,
        owner_id=user.id,
        asset_kind=AssetKind.DOCUMENT,
        role_or_category="dossier",
        original_filename="HENGYUAN_Dossier.pdf",
        stored_filename="d.pdf",
        mime_type="application/pdf",
        file_extension=".pdf",
        size_bytes=1024,
        sha256_hash="a" * 64,
        extraction_status=ExtractionStatus.EXTRACTED,
        extracted_text=(
            "FICTIONAL TEST DOSSIER — ILLUSTRATIVE SAMPLE VALUE — NOT VERIFIED.\n"
            "Manufacturing Country: China\n"
            "Manufacturing Cost: CNY 17,430\n"
            "Selling Price (Wholesale): CNY 26,000\n"
            "Selling Price (Retail): CNY 38,000\n"
        ),
    )
    db_session.add(asset)
    db_session.commit()

    snap = product_profile_service.extract_and_consolidate_profile(db_session, product=prod, run_extraction=True)
    cf = snap["commercial_financials"]
    assert cf["currency"] == "CNY"
    assert cf["manufacturing_cost"]["original_amount"] == 17430.0
    assert cf["manufacturing_cost"]["original_currency"] == "CNY"
    assert cf["wholesale_price"]["original_amount"] == 26000.0
    assert cf["retail_price"]["original_amount"] == 38000.0
    assert cf["is_illustrative"] is True
    assert cf["provenance_classification"] == "ILLUSTRATIVE_SAMPLE_VALUE"
    assert snap["fields"]["production_cost"]["provenance_classification"] == "ILLUSTRATIVE_SAMPLE_VALUE"
    assert snap["fields"]["production_cost"]["is_illustrative"] is True


def test_strategy_a_strips_leftover_indian_states_and_strategy_b_blocks_mismatch(db_session, monkeypatch):
    monkeypatch.setattr("app.config.settings.ENABLE_COPILOT_EXTERNAL_RESEARCH", False)
    user = User(email="qa_strat@example.com", password_hash="x", full_name="QA")
    db_session.add(user)
    db_session.commit()

    prod = Product(
        owner_id=user.id,
        name="Traditional Chinese Guardian Deity Marble Statue",
        product_type=ProductType.HARD,
        category="Handcrafted Sculpture",
        currency="CNY",
        current_markets=["China"],
        ingredients_or_materials=["Natural marble", "Hardwood base"],
        product_metadata={"origin_country": "China"},
    )
    db_session.add(prod)
    db_session.commit()

    # Strategy A should drop stale Indian state ('Gujarat') for Chinese-origin CNY sculpture
    out_a = run_location_recommender(
        db_session,
        LocationRecommenderInput(
            product_id=prod.id,
            product_name=prod.name,
            product_category=prod.category,
            target_states=["Gujarat"],
            expansion_strategy="DISCOVER_BEST_MARKETS",
            flexible_geography=True,
            allow_ai_discovery=True,
        ),
    )
    assert out_a.recommendations
    assert all(r.country != "India" or "Gujarat" != r.location for r in out_a.recommendations)
    assert all(r.location != "Gujarat" for r in out_a.recommendations)

    # Strategy B mismatched explicit country vs mandatory location must fail validation loudly
    with pytest.raises(AgentValidationError, match="contradicting selected target country"):
        run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_id=prod.id,
                product_name=prod.name,
                product_category=prod.category,
                expansion_strategy="MANDATORY_TARGET_LOCATION",
                selected_locations=[{"state": "Epping Forest, England", "country": "India", "is_mandatory": True}],
                flexible_geography=True,
            ),
        )

    # Node resolver must also fail on mismatched Strategy B downstream country
    bad_state = {
        "expansion_strategy": "MANDATORY_TARGET_LOCATION",
        "selected_target_country": "India",
        "selected_state": "Epping Forest, England",
        "selected_city": None,
        "target_locations": ["Epping Forest, England"],
        "agent_outputs": {},
    }
    with pytest.raises(AgentValidationError, match="Target country mismatch"):
        _resolve_location_fields(bad_state)


def test_supplier_directories_cannot_prove_demand_and_offtopic_noise_filtered():
    assert _is_noisy_or_off_domain_result(
        url="https://example.com/toys",
        title="Best Marble Run Set",
        snippet="Colorful plastic marble race toy set for toddlers.",
        category="Marble Sculpture",
        product_name="Traditional Chinese Guardian Marble Statue",
    ) is True

    ass = assess_external_source_quality(
        url="https://www.made-in-china.com/showroom/statue-supplier.html",
        title="China Marble Statue Supplier Wholesale",
        snippet="Buy marble guardian statue demand wholesale MOQ 10 pcs.",
        product_name="Traditional Chinese Guardian Marble Statue",
    )
    assert ass["authority_category"] == "COMMERCIAL_INFORMATION"
    assert any("NOT consumer demand" in lim for lim in ass["limitations"])

    dims = _build_seven_dimensions(
        location="Singapore",
        cand_country="Singapore",
        kb_chunks=[],
        ext_sources=[
            {
                "title": "China Marble Statue Wholesale Supplier",
                "url": "https://www.made-in-china.com/statue",
                "authority_category": "COMMERCIAL_INFORMATION",
                "relevant_claim": "Wholesale stone sculpture demand and supply offer.",
                "snippet": "Stone sculpture market supplier directory.",
            }
        ],
        reg_summary="Import tariff check",
        supply_focus="Fragile crating",
        risk_focus="Breakage risk",
    )
    demand_dim = next(d for d in dims if d.dimension == "market_demand")
    assert demand_dim.status != "SUPPORTED"


def test_gemini_intra_provider_model_failover(monkeypatch):
    from pydantic import BaseModel

    class DummyOut(BaseModel):
        ok: bool

    monkeypatch.setenv("GEMINI_TEXT_MODEL", "gemini-4-hydrogen")
    llm._gemini_model_cooldowns.clear()
    llm._invalid_models["gemini"].clear()
    called_models = []

    def fake_for_model(model, prompt, system, schema):
        called_models.append(model)
        if model == "gemini-4-hydrogen":
            raise RuntimeError("503 UNAVAILABLE: currently experiencing high demand")
        return {"ok": True}

    monkeypatch.setattr(llm, "_call_gemini_for_model", fake_for_model)
    res = llm._call_gemini("test", None, DummyOut)
    assert res == {"ok": True}
    assert called_models == ["gemini-4-hydrogen", "gemini-3.5-flash"]


def test_playbook_quality_gate_rejects_unqualified_complete_on_vision_unavailable(db_session):
    from tests.test_phase11_playbook import _seed_pipeline

    product, job = _seed_pipeline(db_session, with_citations=False, with_financials=True)
    # Attach an unprocessed/vision-unavailable image asset
    img_asset = ProductAsset(
        product_id=product.id,
        owner_id=product.owner_id,
        asset_kind=AssetKind.IMAGE,
        role_or_category="reference",
        original_filename="statue_18views.png",
        stored_filename="s.png",
        mime_type="image/png",
        file_extension=".png",
        size_bytes=5000,
        sha256_hash="b" * 64,
        extraction_status=ExtractionStatus.UNSUPPORTED_VISION,
        vision_used=False,
        extracted_fields={"_visual_analysis": {"views_detected": 18, "views_succeeded": 0, "views_failed": 18, "processing_status": "VISION_UNAVAILABLE"}},
        extraction_error="Ollama unreachable",
    )
    db_session.add(img_asset)
    # Mark external research citations with retrieved_at only (no published_date) to verify date guard
    lr_row = db_session.query(AgentOutput).filter(AgentOutput.job_id == job.id, AgentOutput.agent_name == "location_recommender").first()
    data = dict(lr_row.output_data)
    data["external_research_notes"] = {
        "sources": [
            {
                "title": "TradeIndia Listing",
                "url": "https://www.tradeindia.com/statues",
                "publisher": "tradeindia.com",
                "retrieved_at": "2026-12-09T10:00:00Z",
                "published_date": None,
                "authority_category": "COMMERCIAL_INFORMATION",
                "quality_label": "LOW",
                "freshness_status": "UNKNOWN_DATE",
                "verification_state": "SEARCH_RESULT_ONLY",
            }
        ]
    }
    lr_row.output_data = data
    db_session.commit()

    pb = playbook_service.generate_playbook_for_job(db_session, job.id, regenerate=True)
    # Quality gate must refuse unqualified COMPLETE when uploaded 18-view vision is unavailable
    assert pb.completion_status.value != "COMPLETE"
    assert pb.completion_status.value == "PARTIAL"
    assert any("vision" in lim.lower() or "18" in lim for lim in pb.limitations)
    # Publication date must NEVER be populated from retrieved_at
    assert pb.citations[0].publication_date is None
    assert pb.citations[0].retrieved_at == "2026-12-09T10:00:00Z"


def test_agent_provenance_validation_status():
    from app.services.evidence_assessment_service import EvidenceConfidence

    class FakeOut:
        def __init__(self):
            self.confidence = EvidenceConfidence.MEDIUM
            self.external_research_notes = {"status": "OK", "sources": [{"url": "https://made-in-china.com/a", "authority_category": "COMMERCIAL_INFORMATION", "quality_label": "LOW"}]}
            self.execution = AgentExecutionMeta(
                agent_name="location_recommender",
                execution_status="completed",
                execution_mode=AgentExecutionMode.DETERMINISTIC_FALLBACK,
                duration_ms=10,
                llm_used=False,
                llm_fallback_reason="Provider unavailable",
            )
            self.execution_provenance = None

    obj = FakeOut()
    apply_execution_provenance(obj, kb_chunks_count=0, uses_deterministic_rules=True)
    assert obj.execution_provenance.validation_status == "FALLBACK_ONLY"
    assert any("Deterministic fallback active" in msg for msg in obj.execution_provenance.validation_issues)
