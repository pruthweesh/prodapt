"""Regression tests for pipeline SQLAlchemy session safety, concurrency, and failure recovery."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401 - register all ORM models
from app.agents.product_profiler.agent import _LLMProfilerEnrichment
from app.agents.location_recommender.agent import _LLMLocationSynthesis
from app.agents.cultural_analyst.agent import _LLMCulturalSynthesis
from app.agents.geo_intelligence.agent import _LLMGeoSynthesis
from app.agents.success_analog_advisor.agent import _LLMAnalogSynthesis
from app.agents.creative_modifier.agent import _LLMCreativeSynthesis
from app.agents.visual_adaptation.agent import _LLMVisualSynthesis
from app.agents.compliance_validator.agent import _LLMComplianceNotes
from app.agents.risk_simulator.agent import _LLMRiskNotes
from app.agents.business_growth_optimizer.agent import _LLMGrowthSynthesis
from app.database import Base, create_engine_for_url, get_db
from app.llm import LLMError
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_citation import KnowledgeCitation
from app.models.knowledge_document import (
    DocumentCategory,
    DocumentProcessingStatus,
    DocumentType,
    KnowledgeDocument,
    SourceType,
)
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.orchestration.graph import build_initial_state, build_pipeline_graph
from app.orchestration.nodes import _persist_failure, _update_job_stage
from app.services import knowledge_ingestion_service, llm_service, playbook_service
from app.services.copilot_service import create_conversation, send_message
from app.schemas.copilot import CopilotConversationCreateRequest, CopilotMessageCreateRequest
from app.workers.pipeline_tasks import _mark_job_failed, execute_pipeline
from main import app


def _make_file_db(tmp_path: Path, name: str = "pipeline_test.db"):
    db_path = tmp_path / name
    engine = create_engine_for_url(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return engine, SessionLocal


def _seed_product_and_kb(db: Session, tmp_path: Path, *, product_name: str = "pot") -> tuple[Product, PipelineJob]:
    from app.models.user import User

    owner = db.query(User).first()
    prod = Product(
        owner_id=owner.id if owner else None,
        name=f"{product_name}-{uuid.uuid4().hex[:6]}",
        product_type=ProductType.HARD,
        category="Packaged Food",
        description="Millet snack pot crafted for regional retail markets in India.",
        ingredients_or_materials=["Ragi flour", "Jaggery"],
        base_price=Decimal("20.00"),
        currency="INR",
    )
    db.add(prod)
    db.flush()

    kb_a = KnowledgeBase(
        name=f"KB-A-{uuid.uuid4().hex[:6]}",
        display_name="Regional Intelligence KB",
        knowledge_type=KnowledgeBaseType.KB_A,
        is_active=True,
    )
    kb_b = KnowledgeBase(
        name=f"KB-B-{uuid.uuid4().hex[:6]}",
        display_name="Product Analogs KB",
        knowledge_type=KnowledgeBaseType.KB_B,
        is_active=True,
    )
    db.add(kb_a)
    db.add(kb_b)
    db.flush()

    knowledge_ingestion_service.ingest_uploaded_document(
        db=db,
        knowledge_base_id=kb_a.id,
        filename="karnataka_food_guide.txt",
        content=(
            "Karnataka packaged food retail shows strong Bengaluru demand for millet snacks during Dasara. "
            "FSSAI nutritional and allergen labeling is mandatory for packaged food."
        ).encode("utf-8"),
        content_type="text/plain",
        title="Karnataka Packaged Food Guide",
        category=DocumentCategory.REGULATIONS,
        state="Karnataka",
        country="India",
        storage_dir=tmp_path / "kb_a",
        embedding_provider_name="none",
    )
    knowledge_ingestion_service.ingest_uploaded_document(
        db=db,
        knowledge_base_id=kb_b.id,
        filename="millet_analog_case.txt",
        content=(
            "Ragi Gold Snack succeeded in Karnataka general retail and Bengaluru supermarkets at INR 20. "
            "Kannada front-of-pack callouts improved trial adoption."
        ).encode("utf-8"),
        content_type="text/plain",
        title="Karnataka Millet Analog Case",
        category=DocumentCategory.MARKET_CONDITIONS,
        state="Karnataka",
        country="India",
        storage_dir=tmp_path / "kb_b",
        embedding_provider_name="none",
    )

    job = PipelineJob(
        owner_id=prod.owner_id,
        product_id=prod.id,
        status=JobStatus.PENDING,
        pipeline_metadata={"target_state": "Karnataka", "target_city": "Bengaluru"},
    )
    db.add(job)
    db.commit()
    db.refresh(prod)
    db.refresh(job)
    return prod, job


def _mock_structured_router(prompt: str, schema, system: str | None = None, **_kwargs):
    if schema is _LLMProfilerEnrichment:
        return _LLMProfilerEnrichment(
            inferred_subcategory="Millet Snacks",
            additional_attributes=["baked"],
            target_segments=["Urban families"],
            market_positioning_summary="Affordable millet snack",
        )
    if schema is _LLMLocationSynthesis:
        return _LLMLocationSynthesis(why_selected="Strong Karnataka demand and analog evidence.")
    if schema is _LLMCulturalSynthesis:
        return _LLMCulturalSynthesis(language_notes=["Kannada callouts helpful"])
    if schema is _LLMGeoSynthesis:
        return _LLMGeoSynthesis(distribution_notes=["Bengaluru general trade and modern retail"])
    if schema is _LLMAnalogSynthesis:
        return _LLMAnalogSynthesis(overall_assessment="Strong analog match in Karnataka.")
    if schema is _LLMCreativeSynthesis:
        return _LLMCreativeSynthesis(
            localized_product_name="Pot Millet Bites",
            localized_tagline="Wholesome Karnataka crunch",
            creative_rationale="Grounded in Karnataka millet retail preference.",
        )
    if schema is _LLMVisualSynthesis:
        return _LLMVisualSynthesis(visual_rationale="Clean warm earth tones for millet snack.")
    if schema is _LLMComplianceNotes:
        return _LLMComplianceNotes(additional_corrective_actions=["Add FSSAI batch number"])
    if schema is _LLMRiskNotes:
        return _LLMRiskNotes(additional_mitigations=["Use moisture-barrier pouches"])
    if schema is _LLMGrowthSynthesis:
        return _LLMGrowthSynthesis(
            overall_business_assessment="Viable Karnataka launch once FSSAI checks pass.",
            market_entry_priorities=["Finalize FSSAI label", "Launch Bengaluru kirana pilot"],
        )
    raise AssertionError(f"Unexpected schema {schema}")


def test_parallel_nodes_receive_independent_sessions_and_close_them(tmp_path):
    engine, SessionLocal = _make_file_db(tmp_path, "sessions.db")
    caller_db = SessionLocal()
    observed_session_ids: list[int] = []
    closed_sessions: list[int] = []
    kept_sessions: list[Session] = []
    lock = threading.Lock()

    def _tracked_factory():
        sess = SessionLocal()
        with lock:
            kept_sessions.append(sess)
        orig_close = sess.close

        def _wrapped_close():
            with lock:
                closed_sessions.append(id(sess))
            orig_close()

        sess.close = _wrapped_close  # type: ignore[method-assign]
        return sess

    def _recording_node(name: str):
        def _fn(state, db: Session):
            with lock:
                observed_session_ids.append(id(db))
            time.sleep(0.03)
            return {
                "completed_agents": [name],
                "agent_outputs": {name: {}},
                "execution_metadata": {},
            }

        return _fn

    try:
        from app.orchestration import graph as graph_mod

        fake_registry = {name: _recording_node(name) for name in graph_mod.NODE_FN_REGISTRY}
        with patch.object(graph_mod, "NODE_FN_REGISTRY", fake_registry):
            compiled = build_pipeline_graph(db=caller_db, session_factory=_tracked_factory)
            res = compiled.invoke(
                build_initial_state(
                    job_id=str(uuid.uuid4()),
                    product_id=str(uuid.uuid4()),
                    product_input={"name": "pot", "category": "Packaged Food", "product_type": "HARD"},
                )
            )

        assert len(res["completed_agents"]) == 10
        assert len(observed_session_ids) == 10
        # Every node invocation got its own distinct Session (never the caller session)
        assert len(set(observed_session_ids)) == 10
        assert id(caller_db) not in observed_session_ids
        assert set(closed_sessions) == set(observed_session_ids)
    finally:
        caller_db.close()
        engine.dispose()


def test_concurrent_parallel_agent_db_and_citation_access_no_rollback_conflict(tmp_path):
    engine, SessionLocal = _make_file_db(tmp_path, "concurrent_real.db")
    setup_db = SessionLocal()
    try:
        prod, job = _seed_product_and_kb(setup_db, tmp_path, product_name="pot")
        # Run full 10-agent pipeline with mocked structured LLM outputs across concurrent branches
        with (
            patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()),
            patch("app.agents.base.llm_service.generate_structured_output", side_effect=_mock_structured_router),
        ):
            summary = execute_pipeline(job_id=str(job.id))

        assert summary["status"] == "completed"
        assert len(summary["completed_agents"]) == 10
        assert summary["failed_agents"] == []

        verify_db = SessionLocal()
        try:
            refreshed_job = verify_db.query(PipelineJob).filter(PipelineJob.id == job.id).first()
            assert refreshed_job is not None
            assert refreshed_job.status == JobStatus.COMPLETED
            assert refreshed_job.current_stage == "completed"
            assert refreshed_job.error_message is None

            outputs = verify_db.query(AgentOutput).filter(AgentOutput.job_id == job.id).all()
            assert len(outputs) == 10
            assert all(o.status == AgentExecutionStatus.COMPLETED for o in outputs)
            assert verify_db.query(KnowledgeCitation).count() >= 2
        finally:
            verify_db.close()
    finally:
        setup_db.close()
        engine.dispose()


def test_llm_unavailable_credential_errors_trigger_deterministic_fallback_without_secrets(tmp_path):
    engine, SessionLocal = _make_file_db(tmp_path, "llm_fallback.db")
    setup_db = SessionLocal()
    try:
        _, job = _seed_product_and_kb(setup_db, tmp_path, product_name="pot")
        with (
            patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()),
            patch.object(llm_service.settings, "GEMINI_API_KEY", None),
            patch(
                "app.services.llm_service.generate_structured",
                side_effect=LLMError("gemini: 400 API_KEY_INVALID; groq: 401 invalid_api_key"),
            ),
        ):
            summary = execute_pipeline(job_id=str(job.id))

        assert summary["status"] == "completed"
        assert len(summary["completed_agents"]) == 10
        assert summary["failed_agents"] == []

        verify_db = SessionLocal()
        try:
            outputs = verify_db.query(AgentOutput).filter(AgentOutput.job_id == job.id).all()
            assert len(outputs) == 10
            assert all(o.status == AgentExecutionStatus.COMPLETED for o in outputs)
        finally:
            verify_db.close()
    finally:
        setup_db.close()
        engine.dispose()


def test_persist_failure_and_mark_job_failed_recover_from_broken_session(tmp_path):
    engine, SessionLocal = _make_file_db(tmp_path, "recovery.db")
    db = SessionLocal()
    try:
        _, job = _seed_product_and_kb(db, tmp_path, product_name="pot")

        # 1. _persist_failure succeeds even when primary session commit fails
        with patch.object(db, "commit", side_effect=RuntimeError("simulated commit failure")):
            _persist_failure(db, str(job.id), "location_recommender", "Original agent error preserved")

        # 2. _mark_job_failed falls back to a fresh session when primary session fails
        with (
            patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()),
            patch.object(db, "commit", side_effect=RuntimeError("primary session broken")),
        ):
            _mark_job_failed(db, job, "Original pipeline error", None)

        check_db = SessionLocal()
        try:
            refreshed = check_db.query(PipelineJob).filter(PipelineJob.id == job.id).first()
            assert refreshed is not None
            assert refreshed.status == JobStatus.FAILED
            assert refreshed.error_message == "Original pipeline error"

            rows = check_db.query(AgentOutput).filter(AgentOutput.job_id == job.id).all()
            assert len(rows) == 1
            assert rows[0].agent_name == "location_recommender"
            assert rows[0].status == AgentExecutionStatus.FAILED
            assert rows[0].error_message == "Original agent error preserved"
        finally:
            check_db.close()
    finally:
        db.close()
        engine.dispose()


def test_partial_failure_retry_and_scoped_rerun_lifecycle(tmp_path):
    engine, SessionLocal = _make_file_db(tmp_path, "retry_rerun.db")
    setup_db = SessionLocal()
    try:
        prod, job = _seed_product_and_kb(setup_db, tmp_path, product_name="pot")

        # First execution: simulate failure only in compliance_validator
        with (
            patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()),
            patch("app.agents.base.llm_service.generate_structured_output", side_effect=_mock_structured_router),
            patch(
                "app.agents.compliance_validator.run_compliance_validator",
                side_effect=RuntimeError("Compliance engine error"),
            ),
        ):
            fail_summary = execute_pipeline(job_id=str(job.id))

        assert fail_summary["status"] == "failed"
        assert "compliance_validator" in fail_summary["failed_agents"]
        assert "product_profiler" in fail_summary["completed_agents"]

        check_db = SessionLocal()
        try:
            failed_job = check_db.query(PipelineJob).filter(PipelineJob.id == job.id).first()
            assert failed_job is not None
            assert failed_job.status == JobStatus.FAILED
            assert "compliance_validator" in (failed_job.error_message or "")

            # Failed job must NOT produce a full playbook without allow_partial
            with pytest.raises(playbook_service.PlaybookIncompletePipelineError):
                playbook_service.generate_playbook_for_job(check_db, job.id, allow_partial=False)
        finally:
            check_db.close()

        # Scoped rerun of compliance_validator -> business_growth_optimizer preserves upstream outputs
        with (
            patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()),
            patch("app.agents.base.llm_service.generate_structured_output", side_effect=_mock_structured_router),
        ):
            rerun_summary = execute_pipeline(
                job_id=str(job.id),
                active_agents=["compliance_validator", "business_growth_optimizer"],
                execution_mode="rerun",
            )

        assert rerun_summary["status"] == "completed"
        assert rerun_summary["failed_agents"] == []
        assert "compliance_validator" in rerun_summary["completed_agents"]
        assert "business_growth_optimizer" in rerun_summary["completed_agents"]

        # Job is now COMPLETED and full playbook generation succeeds
        pb_db = SessionLocal()
        try:
            pb = playbook_service.generate_playbook_for_job(pb_db, job.id)
            assert pb.completion_status.value == "COMPLETE"
            assert len(pb.available_agents) == 10
        finally:
            pb_db.close()

        # Retry endpoint resets job metadata cleanly and completes when re-invoked
        def _override_get_db():
            s = SessionLocal()
            try:
                yield s
            finally:
                s.close()

        app.dependency_overrides[get_db] = _override_get_db
        try:
            with TestClient(app) as http_client:
                reg = http_client.post(
                    "/api/auth/register",
                    json={
                        "email": "retry-owner@prodapt.test",
                        "full_name": "Retry Owner",
                        "password": "RetryPassword123!",
                    },
                )
                assert reg.status_code == 201
                owner_id = uuid.UUID(reg.json()["user"]["id"])
                owner_db = SessionLocal()
                try:
                    p_row = owner_db.query(Product).filter(Product.id == prod.id).first()
                    j_row = owner_db.query(PipelineJob).filter(PipelineJob.id == job.id).first()
                    if p_row:
                        p_row.owner_id = owner_id
                    if j_row:
                        j_row.owner_id = owner_id
                    owner_db.commit()
                finally:
                    owner_db.close()

                with (
                    patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()),
                    patch("app.agents.base.llm_service.generate_structured_output", side_effect=_mock_structured_router),
                ):
                    retry_resp = http_client.post(f"/api/pipelines/{job.id}/retry", json={"force": True})
                assert retry_resp.status_code == 200
        finally:
            app.dependency_overrides.clear()
    finally:
        setup_db.close()
        engine.dispose()


def test_playbook_404_409_do_not_log_misleading_db_rollback_error(client, db_session, caplog, tmp_path):
    prod, job = _seed_product_and_kb(db_session, tmp_path, product_name="pot")
    job.status = JobStatus.FAILED
    job.error_message = "Pipeline failed cleanly"
    db_session.commit()

    caplog.set_level(logging.ERROR, logger="app.database")

    # 404 when playbook does not exist yet
    r_get = client.get(f"/api/playbooks/pipelines/{job.id}")
    assert r_get.status_code == 404

    # 409 when trying to generate playbook for FAILED job with no outputs
    r_gen = client.post(f"/api/playbooks/pipelines/{job.id}/generate", json={"allow_partial": True})
    assert r_gen.status_code == 409

    assert "Database transaction failed, rolled back" not in caplog.text


def test_copilot_fallback_works_when_all_llm_providers_fail(db_session, tmp_path):
    prod, job = _seed_product_and_kb(db_session, tmp_path, product_name="pot")
    job.status = JobStatus.COMPLETED
    db_session.commit()

    conv = create_conversation(
        db_session,
        CopilotConversationCreateRequest(
            product_id=prod.id,
            job_id=job.id,
            title="Pot launch question",
            target_location="Karnataka",
        ),
    )

    with patch(
        "app.services.llm_service.generate_structured",
        side_effect=LLMError("gemini: 400 API_KEY_INVALID; groq: 401 invalid_api_key"),
    ):
        turn = send_message(
            db_session,
            conv.id,
            CopilotMessageCreateRequest(
                content="What should we know about launching in Karnataka?",
                client_request_id="req-fallback-1",
            ),
        )

    assert turn.assistant_message.answer_status == "llm_unavailable_fallback"
    assert "unavailable" in turn.assistant_message.content.lower()
    assert len(turn.assistant_message.citations) >= 1


def test_celery_worker_configuration_and_cancelled_job_safety(tmp_path):
    from app.celery_app import celery

    assert celery.conf.worker_pool == "solo"
    assert celery.conf.task_serializer == "json"
    assert "prodapt.execute_pipeline" in celery.tasks
    assert "prodapt.rerun_pipeline_agents" in celery.tasks

    engine, SessionLocal = _make_file_db(tmp_path, "cancelled.db")
    db = SessionLocal()
    try:
        _, job = _seed_product_and_kb(db, tmp_path, product_name="pot")
        job.status = JobStatus.CANCELLED
        db.commit()

        with patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: SessionLocal()):
            res = execute_pipeline(job_id=str(job.id))

        assert res["status"] == "cancelled"
        verify_db = SessionLocal()
        try:
            refreshed = verify_db.query(PipelineJob).filter(PipelineJob.id == job.id).first()
            assert refreshed is not None
            assert refreshed.status == JobStatus.CANCELLED
        finally:
            verify_db.close()
    finally:
        db.close()
        engine.dispose()
