"""Phase 4 tests for Location Recommender Agent, scoring engine, and agent API endpoints."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agents.base import AgentExecutionMode, AgentValidationError
from app.agents.location_recommender import (
    LocationRecommenderInput,
    ScoringWeights,
    rank_scored_candidates,
    run_location_recommender,
    score_candidate_location,
)
from app.agents.location_recommender.agent import _LLMLocationSynthesis
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from app.models.knowledge_document import DocumentCategory
from app.models.product import Product, ProductType
from app.services import knowledge_ingestion_service
from app.services.evidence_assessment_service import EvidenceConfidence
from app.services.llm_service import LLMServiceError


@pytest.fixture()
def kb_a(db_session) -> KnowledgeBase:
    kb = KnowledgeBase(
        name=f"KB-A-{uuid4().hex[:8]}",
        display_name="Regional Intelligence KB",
        knowledge_type=KnowledgeBaseType.KB_A,
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()
    db_session.refresh(kb)
    return kb


@pytest.fixture()
def kb_b(db_session) -> KnowledgeBase:
    kb = KnowledgeBase(
        name=f"KB-B-{uuid4().hex[:8]}",
        display_name="Product Success Cases KB",
        knowledge_type=KnowledgeBaseType.KB_B,
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()
    db_session.refresh(kb)
    return kb


def _ingest_state_doc(
    db_session,
    kb_id,
    *,
    state: str,
    title: str,
    text: str,
    storage_dir: Path,
):
    return knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_id,
        filename=f"{state.lower()}_{uuid4().hex[:6]}.txt",
        content=text.encode("utf-8"),
        content_type="text/plain",
        title=title,
        category=DocumentCategory.REGULATIONS,
        state=state,
        country="India",
        storage_dir=storage_dir,
        embedding_provider_name="none",
    )


def test_location_recommender_scope_dedup_exclusions_and_ranking(db_session, kb_a, kb_b, tmp_path):
    # Seed rich KB-A and KB-B evidence for Karnataka and lighter evidence for Kerala
    _ingest_state_doc(
        db_session,
        kb_a.id,
        state="Karnataka",
        title="Karnataka Millet Market & Regulation",
        text=(
            "Karnataka has strong consumer demand and growth for millet biscuits. "
            "Cultural taste preference and Kannada labelling rules under FSSAI apply. "
            "Price fit for INR 10 mass market packs is strong with moderate competition gap. "
            "Seasonal festival demand peaks during Dasara."
        ),
        storage_dir=tmp_path,
    )
    _ingest_state_doc(
        db_session,
        kb_b.id,
        state="Karnataka",
        title="Karnataka Biscuit Expansion Case",
        text="Millet biscuit launch in Bengaluru succeeded with 30g trial pack and Kannada packaging.",
        storage_dir=tmp_path,
    )
    _ingest_state_doc(
        db_session,
        kb_a.id,
        state="Kerala",
        title="Kerala Biscuit Cultural Notes",
        text="Kerala consumers prefer traditional snacks; Malayalam label compliance is required.",
        storage_dir=tmp_path,
    )

    mock_syn = _LLMLocationSynthesis(
        why_selected="Strong KB-A demand and KB-B precedent for millet biscuits.",
        matching_attributes=["Biscuits", "millet"],
        supporting_findings=["FSSAI and Kannada labelling documented."],
        cultural_considerations=["High millet familiarity."],
        regulatory_considerations=["FSSAI labelling mandatory."],
        product_adaptation_suggestions=["Add Kannada pack label."],
        distribution_considerations=["General trade kirana network in Bengaluru."],
        risks=["Humidity-sensitive packaging."],
    )

    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        return_value=mock_syn,
    ):
        out = run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Ragi Crunch Biscuit",
                product_category="Biscuits",
                product_type="HARD",
                product_attributes=["millet", "baked"],
                target_states=["Karnataka", "karnataka", "Kerala", "Telangana"],
                excluded_locations=["Telangana"],
            ),
        )

    assert out.insufficient_evidence is False
    # Duplicate Karnataka removed and Telangana excluded
    assert out.candidate_locations == ["Karnataka", "Kerala"]
    assert len(out.recommendations) == 2
    assert out.recommendations[0].location == "Karnataka"
    assert out.recommendations[0].rank == 1
    assert out.recommendations[0].overall_suitability_score is not None
    assert out.recommendations[0].evidence_coverage > out.recommendations[1].evidence_coverage
    assert len(out.citations) >= 2
    assert out.execution.execution_mode == AgentExecutionMode.AI_GROUNDED


def test_location_recommender_rejects_out_of_scope_and_invalid_weights(db_session):
    with pytest.raises(AgentValidationError):
        run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Ragi Biscuit",
                product_category="Biscuits",
                target_states=["California"],
            ),
        )

    with pytest.raises(ValidationError):
        ScoringWeights(
            category_demand=0.0,
            cultural_fit=0.0,
            price_fit=0.0,
            competition_gap=0.0,
            regulatory_ease=0.0,
            seasonal_fit=0.0,
        )


def test_location_recommender_empty_candidates_and_insufficient_evidence(db_session):
    # Empty candidate set after exclusions
    out_empty = run_location_recommender(
        db_session,
        LocationRecommenderInput(
            product_name="Ragi Biscuit",
            product_category="Biscuits",
            excluded_locations=["Karnataka", "Kerala", "Telangana"],
        ),
    )
    assert out_empty.candidate_locations == []
    assert out_empty.recommendations == []
    assert out_empty.insufficient_evidence is True
    assert out_empty.confidence == EvidenceConfidence.INSUFFICIENT

    # Valid candidates but zero KB evidence -> insufficient_evidence=True (no fabricated ranking)
    out_no_ev = run_location_recommender(
        db_session,
        LocationRecommenderInput(
            product_name="Ragi Biscuit",
            product_category="Biscuits",
        ),
    )
    assert out_no_ev.insufficient_evidence is True
    assert out_no_ev.recommendations == []
    assert out_no_ev.confidence == EvidenceConfidence.INSUFFICIENT
    assert out_no_ev.execution.execution_mode == AgentExecutionMode.INSUFFICIENT_EVIDENCE


def test_scoring_engine_missing_criteria_and_deterministic_ranking():
    scored_empty = score_candidate_location(
        location="Karnataka",
        chunks=[],
        weights=ScoringWeights(),
    )
    assert scored_empty.overall_suitability_score is None
    assert scored_empty.evidence_coverage == 0.0
    assert all(cs.available is False and cs.raw_score is None for cs in scored_empty.criterion_scores)

    ranked = rank_scored_candidates([scored_empty])
    assert ranked[0].location == "Karnataka"


def test_phase4_agent_api_endpoints(client, db_session, kb_a, tmp_path):
    _ingest_state_doc(
        db_session,
        kb_a.id,
        state="Karnataka",
        title="Karnataka Spice Export & Snack Rules",
        text="Karnataka demand for spice snacks is growing; FSSAI labelling compliance is mandatory.",
        storage_dir=tmp_path,
    )

    from app.models.user import User

    owner = db_session.query(User).first()
    prod = Product(
        owner_id=owner.id if owner else None,
        name=f"Spice Crunch-{uuid4().hex[:6]}",
        product_type=ProductType.HARD,
        category="Snacks",
        description="Roasted spice snack made with traditional South Indian spices.",
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    # 1. Product Profiler API success (LLM unavailable -> deterministic fallback 200)
    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        side_effect=LLMServiceError("offline"),
    ):
        prof_resp = client.post(
            "/api/agents/product-profiler/analyze",
            json={"product_id": str(prod.id)},
        )
    assert prof_resp.status_code == 200
    prof_body = prof_resp.json()
    assert prof_body["execution"]["execution_mode"] == "DETERMINISTIC_FALLBACK"
    assert "storage_path" not in prof_resp.text

    # 2. Product Profiler API validation failure (unsupported product_type -> 422)
    bad_prof = client.post(
        "/api/agents/product-profiler/analyze",
        json={"name": "Bad", "product_type": "UNSUPPORTED", "category": "Snacks"},
    )
    assert bad_prof.status_code == 422

    # 3. Unknown product_id -> 404
    not_found_prof = client.post(
        "/api/agents/product-profiler/analyze",
        json={"product_id": str(uuid4())},
    )
    assert not_found_prof.status_code == 404

    # 4. Location Recommender API success (LLM unavailable -> deterministic fallback 200)
    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        side_effect=LLMServiceError("offline"),
    ):
        rec_resp = client.post(
            "/api/agents/location-recommender/recommend",
            json={"product_id": str(prod.id)},
        )
    assert rec_resp.status_code == 200
    rec_body = rec_resp.json()
    assert rec_body["insufficient_evidence"] is False
    assert rec_body["recommendations"][0]["location"] == "Karnataka"

    # 5. Location Recommender API validation failure (out-of-scope state -> 422)
    bad_rec = client.post(
        "/api/agents/location-recommender/recommend",
        json={"product_id": str(prod.id), "target_states": ["Texas"]},
    )
    assert bad_rec.status_code == 422
