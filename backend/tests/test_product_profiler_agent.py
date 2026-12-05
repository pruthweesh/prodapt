"""Phase 4 tests for Product Profiler Agent and shared agent execution framework."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agents.base import (
    AgentExecutionMode,
    AgentNotFoundError,
    AgentPersistenceError,
    AgentRetrievalError,
    AgentValidationError,
    FieldProvenance,
    persist_agent_output,
)
from app.agents.product_profiler import (
    ProductProfilerInput,
    ReadinessStatus,
    run_product_profiler,
)
from app.agents.product_profiler.agent import _LLMProfilerEnrichment
from app.models.agent_output import AgentExecutionStatus
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from app.models.knowledge_document import DocumentCategory
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.schemas.common import Assumption, Confidence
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


def _ingest_txt(db_session, kb_id, text: str, title: str, storage_dir: Path, *, state: str | None = None):
    return knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_id,
        filename=f"{title.lower().replace(' ', '_')}.txt",
        content=text.encode("utf-8"),
        content_type="text/plain",
        title=title,
        category=DocumentCategory.REGULATIONS,
        state=state,
        country="India",
        storage_dir=storage_dir,
        embedding_provider_name="none",
    )


def test_product_profiler_valid_packaged_food_and_kb_integration(db_session, kb_a, kb_b, tmp_path):
    _ingest_txt(
        db_session,
        kb_a.id,
        "Ragi millet biscuits in Karnataka face FSSAI nutritional labelling rules and strong health-snack demand.",
        "Karnataka Millet Cultural & Regulatory",
        tmp_path,
        state="Karnataka",
    )
    _ingest_txt(
        db_session,
        kb_b.id,
        "Ragi Crunch Biscuit expansion lessons: 30g trial packs and Kannada labels improved retail adoption.",
        "Ragi Biscuit Success Case",
        tmp_path,
        state="Karnataka",
    )

    mock_enrichment = _LLMProfilerEnrichment(
        inferred_subcategory="Millet Biscuits",
        additional_attributes=["millet-based", "everyday snack"],
        target_segments=["health-conscious families", "school snack buyers"],
        market_positioning_summary="Affordable health-positioned millet biscuit.",
        cultural_considerations=["High millet familiarity in South India."],
        regulatory_considerations=["FSSAI nutritional labelling mandatory."],
        strengths=["Low entry price point at INR 10."],
        limitations=["Shelf-life sensitivity in humid regions."],
        expansion_opportunities=["Launch 30g trial pack in Karnataka."],
        assumptions=[
            Assumption(field="positioning", assumption="mass market", confidence=Confidence.medium)
        ],
    )

    payload = ProductProfilerInput(
        name="Ragi Crunch Biscuit",
        product_type="HARD",
        category="Biscuits",
        description="Millet-based crunchy biscuit for everyday family snacking.",
        ingredients_or_materials=["Ragi flour", "Jaggery", "Vegetable oil"],
        product_attributes=["baked", "millet-rich"],
        packaging_details="50g laminated pouch",
        current_target_audience="Families in Tamil Nadu",
        existing_market="Tamil Nadu",
        current_selling_price=Decimal("10.00"),
        currency="INR",
        dietary_characteristics=["vegetarian"],
        certifications=["FSSAI"],
    )

    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        return_value=mock_enrichment,
    ):
        out = run_product_profiler(db_session, payload)

    assert out.product_profile.name == "Ragi Crunch Biscuit"
    assert out.product_profile.product_type == ProductType.HARD
    assert out.expansion_readiness.status == ReadinessStatus.READY_FOR_LOCATION_ANALYSIS
    assert out.expansion_readiness.ready_for_location_analysis is True
    assert out.ingredients_and_materials.provenance == FieldProvenance.USER_SUPPLIED
    assert out.market_positioning["price_positioning"].value == "mass_market_entry"
    assert out.evidence.kb_a_count >= 1
    assert out.evidence.kb_b_count >= 1
    assert len(out.citations) >= 2
    assert out.execution.execution_mode == AgentExecutionMode.AI_GROUNDED
    assert out.execution.llm_used is True


def test_product_profiler_readiness_and_anti_fabrication_rules(db_session):
    # 1. Missing essential fields -> NOT_ENOUGH_INFORMATION
    out_missing_ess = run_product_profiler(
        db_session,
        ProductProfilerInput(name="Mystery Snack"),
    )
    assert out_missing_ess.expansion_readiness.status == ReadinessStatus.NOT_ENOUGH_INFORMATION
    assert out_missing_ess.expansion_readiness.ready_for_location_analysis is False

    # 2. Missing/vague description -> NEEDS_CLARIFICATION
    out_clarify = run_product_profiler(
        db_session,
        ProductProfilerInput(name="Millet Bite", product_type="HARD", category="Snacks", description="short"),
    )
    assert out_clarify.expansion_readiness.status == ReadinessStatus.NEEDS_CLARIFICATION
    assert out_clarify.expansion_readiness.ready_for_location_analysis is False

    # 3. Missing optional fields (no ingredients, no price, no certs) + unverified dietary claim
    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        side_effect=LLMServiceError("No API key"),
    ):
        out_opt = run_product_profiler(
            db_session,
            ProductProfilerInput(
                name="Millet Bite",
                product_type="HARD",
                category="Snacks",
                description="Crunchy baked millet snack designed for urban commuters.",
                dietary_characteristics=["gluten-free"],
            ),
        )

    assert out_opt.expansion_readiness.status == ReadinessStatus.READY_WITH_MISSING_INFORMATION
    assert out_opt.expansion_readiness.ready_for_location_analysis is True
    assert out_opt.ingredients_and_materials.value == "unknown"
    assert out_opt.ingredients_and_materials.provenance == FieldProvenance.UNKNOWN
    assert out_opt.market_positioning["price_positioning"].value == "unknown"
    assert out_opt.market_positioning["price_positioning"].provenance == FieldProvenance.UNKNOWN
    assert out_opt.product_profile.certifications == []
    assert out_opt.dietary_attributes[0].value == "unverified"
    assert out_opt.dietary_attributes[0].provenance == FieldProvenance.UNKNOWN
    assert any("unverified" in w for w in out_opt.warnings)
    assert out_opt.confidence == EvidenceConfidence.INSUFFICIENT
    assert out_opt.execution.execution_mode == AgentExecutionMode.DETERMINISTIC_FALLBACK


def test_product_profiler_rejects_unsupported_type_and_category(db_session):
    with pytest.raises(AgentValidationError):
        run_product_profiler(
            db_session,
            ProductProfilerInput(
                name="Bad Type Item",
                product_type="CRYPTO",
                category="Snacks",
                description="Invalid product type test.",
            ),
        )

    with pytest.raises(AgentValidationError):
        run_product_profiler(
            db_session,
            ProductProfilerInput(
                name="Off Scope Item",
                product_type="HARD",
                category="Weapons",
                description="Invalid category test.",
            ),
        )


def test_product_profiler_malformed_llm_output_triggers_safe_fallback(db_session, kb_a, tmp_path):
    _ingest_txt(
        db_session,
        kb_a.id,
        "Spiced buttermilk beverage compliance requires FSSAI dairy labelling.",
        "Dairy Beverage Rules",
        tmp_path,
    )
    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        side_effect=ValidationError.from_exception_data("BadModel", []),
    ):
        out = run_product_profiler(
            db_session,
            ProductProfilerInput(
                name="Masala Chaas",
                product_type="HARD",
                category="Beverages",
                description="Ready-to-drink spiced buttermilk beverage in 200ml cartons.",
            ),
        )
    assert out.execution.execution_mode == AgentExecutionMode.DETERMINISTIC_FALLBACK
    assert out.execution.llm_used is False
    assert any("fallback" in w.lower() for w in out.warnings)


def test_shared_framework_retrieval_failure_and_persistence_dedup(db_session):
    prod = Product(
        name="Test Spice Mix",
        product_type=ProductType.HARD,
        category="Spices",
        description="Traditional roasted spice blend for home cooking.",
    )
    db_session.add(prod)
    db_session.flush()
    job = PipelineJob(product_id=prod.id, status=JobStatus.RUNNING)
    db_session.add(job)
    db_session.commit()

    # Retrieval failure raises AgentRetrievalError cleanly
    with patch(
        "app.agents.base.knowledge_retrieval_service.retrieve_knowledge",
        side_effect=RuntimeError("DB timeout"),
    ):
        with pytest.raises(AgentRetrievalError):
            run_product_profiler(
                db_session,
                ProductProfilerInput(product_id=prod.id),
            )

    # Persistence with request_id deduplication preserves single row on retry
    with patch(
        "app.agents.base.llm_service.generate_structured_output",
        side_effect=LLMServiceError("offline"),
    ):
        out_1 = run_product_profiler(
            db_session,
            ProductProfilerInput(
                product_id=prod.id,
                job_id=job.id,
                persist_output=True,
                request_id="req-unique-1",
            ),
        )
        out_2 = run_product_profiler(
            db_session,
            ProductProfilerInput(
                product_id=prod.id,
                job_id=job.id,
                persist_output=True,
                request_id="req-unique-1",
            ),
        )
    assert out_1.execution.agent_output_id is not None
    assert out_1.execution.agent_output_id == out_2.execution.agent_output_id

    # Unknown job_id raises AgentNotFoundError
    with pytest.raises(AgentNotFoundError):
        persist_agent_output(
            db_session,
            job_id=uuid4(),
            agent_name="product_profiler",
            status=AgentExecutionStatus.COMPLETED,
            output_data={},
            confidence="LOW",
            rationale="test",
        )
