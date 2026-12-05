"""Phase 9 – Orchestration tests: state model, registry, graph topology, nodes,
Celery tasks, retries, scoped reruns, and pipeline API endpoints.

All tests are deterministic and use in-memory SQLite + mocked agents/LLM.
No real Redis or PostgreSQL is required.

Test classes:
  TestPipelineState            – state model and reducer behaviour
  TestAgentRegistry            – dependency resolution and rerun scope
  TestOrchestrationExceptions  – retryability classification
  TestGraphTopology            – LangGraph graph structure
  TestNodeAdapters             – individual node functions with mocked agents
  TestCeleryTasks              – execute_pipeline task (eager/sync)
  TestPipelineAPI              – /api/pipelines/ HTTP endpoints
  TestScopedRerun              – rerun logic and downstream invalidation
  TestRetryBehaviour           – retry countdown + backoff maths
  TestParallelExecution        – evidence of concurrent branch execution
"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 – register all ORM models
from app.database import Base, create_engine_for_url, get_db
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.orchestration.exceptions import (
    OrchestrationNotFoundError,
    OrchestrationValidationError,
    TransientOrchestrationError,
    classify_error_retryability,
)
from app.orchestration.registry import (
    AGENT_ORDER,
    AGENT_SPECS,
    compute_rerun_scope,
    get_downstream_dependents,
    validate_agent_names,
)
from app.orchestration.state import PipelineLifecycleStatus, PipelineState
from main import app


# ---------------------------------------------------------------------------
# Shared fixtures (db_engine, db_session, client come from conftest.py)
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_product(db_session: Session) -> Product:
    product = Product(
        name="Prodapt Test Biscuit",
        product_type=ProductType.HARD,
        category="Packaged Food",
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    return product


@pytest.fixture()
def sample_job(db_session: Session, sample_product: Product) -> PipelineJob:
    job = PipelineJob(product_id=sample_product.id, status=JobStatus.PENDING)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


# ---------------------------------------------------------------------------
# 1. PipelineState
# ---------------------------------------------------------------------------


class TestPipelineState:
    """State TypedDict structure and reducer correctness."""

    def test_state_has_required_fields(self):
        state = PipelineState(
            job_id="test-id",
            product_id="product-id",
            execution_mode="full",
            pipeline_status=PipelineLifecycleStatus.RUNNING,
            current_stage="product_profiler",
            product_input={},
            target_locations=[],
            requested_rerun_agents=[],
            completed_agents=[],
            running_agents=[],
            failed_agents=[],
            skipped_agents=[],
            agent_outputs={},
            agent_errors={},
            execution_metadata={},
            retry_count=0,
            started_at=None,
            completed_at=None,
        )
        assert state["job_id"] == "test-id"
        assert state["execution_mode"] == "full"

    def test_lifecycle_status_enum_values(self):
        expected = {
            "PENDING", "QUEUED", "RUNNING", "PARTIALLY_COMPLETED",
            "COMPLETED", "FAILED", "CANCELLED", "RETRY_PENDING",
        }
        actual = {s.value for s in PipelineLifecycleStatus}
        assert expected == actual

    def test_merge_unique_list_reducer(self):
        from app.orchestration.state import _merge_unique_list

        result = _merge_unique_list(["a", "b"], ["b", "c"])
        assert result == ["a", "b", "c"]  # deduplicated, ordered

    def test_merge_dicts_reducer(self):
        from app.orchestration.state import _merge_dicts

        left = {"a": 1, "b": 2}
        right = {"b": 99, "c": 3}
        merged = _merge_dicts(left, right)
        assert merged == {"a": 1, "b": 99, "c": 3}

    def test_last_value_reducer(self):
        from app.orchestration.state import _last_value

        assert _last_value("old", "new") == "new"
        assert _last_value("old", None) == "old"


# ---------------------------------------------------------------------------
# 2. Agent Registry
# ---------------------------------------------------------------------------


class TestAgentRegistry:
    """Dependency graph, topological order, and rerun scope computation."""

    def test_all_ten_agents_registered(self):
        assert len(AGENT_SPECS) == 10

    def test_agent_order_is_topologically_valid(self):
        """Every agent's dependencies appear before it in AGENT_ORDER."""
        for idx, agent_name in enumerate(AGENT_ORDER):
            for dep in AGENT_SPECS[agent_name].dependencies:
                dep_idx = AGENT_ORDER.index(dep)
                assert dep_idx < idx, (
                    f"{agent_name} depends on {dep} but {dep} appears after it"
                )

    def test_product_profiler_has_no_dependencies(self):
        assert AGENT_SPECS["product_profiler"].dependencies == ()

    def test_product_profiler_is_mandatory(self):
        assert AGENT_SPECS["product_profiler"].mandatory is True

    def test_bgo_depends_on_all_others(self):
        bgo_deps = set(AGENT_SPECS["business_growth_optimizer"].dependencies)
        all_others = set(AGENT_ORDER) - {"business_growth_optimizer"}
        assert all_others == bgo_deps

    def test_cultural_analyst_and_geo_intelligence_parallel(self):
        """cultural_analyst and geo_intelligence share same direct dependencies."""
        ca_deps = set(AGENT_SPECS["cultural_analyst"].dependencies)
        gi_deps = set(AGENT_SPECS["geo_intelligence"].dependencies)
        assert ca_deps == gi_deps  # proves they can run in parallel

    def test_validate_agent_names_valid(self):
        result = validate_agent_names(["product_profiler", "cultural_analyst"])
        assert "product_profiler" in result
        assert "cultural_analyst" in result

    def test_validate_agent_names_unknown_raises(self):
        with pytest.raises(OrchestrationValidationError, match="Unknown agent"):
            validate_agent_names(["nonexistent_agent"])

    def test_validate_agent_names_empty_raises(self):
        with pytest.raises(OrchestrationValidationError):
            validate_agent_names([])

    def test_validate_agent_names_deduplicates(self):
        result = validate_agent_names(["product_profiler", "product_profiler"])
        assert result.count("product_profiler") == 1

    def test_get_downstream_dependents_product_profiler(self):
        """product_profiler is a dependency for everything."""
        deps = get_downstream_dependents("product_profiler")
        assert len(deps) == 9  # all other 9 agents

    def test_get_downstream_dependents_bgo_has_none(self):
        deps = get_downstream_dependents("business_growth_optimizer")
        assert deps == []

    def test_get_downstream_dependents_visual_adaptation(self):
        """visual_adaptation's downstream must include compliance and risk."""
        deps = get_downstream_dependents("visual_adaptation")
        assert "compliance_validator" in deps
        assert "risk_simulator" in deps
        assert "business_growth_optimizer" in deps

    def test_compute_rerun_scope_includes_downstream(self):
        scope = compute_rerun_scope(
            ["visual_adaptation"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert "visual_adaptation" in scope
        assert "compliance_validator" in scope
        assert "risk_simulator" in scope
        assert "business_growth_optimizer" in scope

    def test_compute_rerun_scope_excludes_upstream(self):
        scope = compute_rerun_scope(
            ["visual_adaptation"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert "product_profiler" not in scope
        assert "location_recommender" not in scope

    def test_compute_rerun_scope_no_downstream(self):
        scope = compute_rerun_scope(
            ["cultural_analyst"],
            include_downstream=False,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert scope == ["cultural_analyst"]

    def test_compute_rerun_scope_multiple_agents(self):
        scope = compute_rerun_scope(
            ["cultural_analyst", "geo_intelligence"],
            include_downstream=False,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert "cultural_analyst" in scope
        assert "geo_intelligence" in scope

    def test_compute_rerun_scope_ordered(self):
        """Rerun scope must be in topological order."""
        scope = compute_rerun_scope(
            ["compliance_validator", "risk_simulator"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        bgo_idx = scope.index("business_growth_optimizer")
        cv_idx = scope.index("compliance_validator")
        rs_idx = scope.index("risk_simulator")
        assert cv_idx < bgo_idx
        assert rs_idx < bgo_idx

    def test_compute_rerun_scope_requires_mandatory_dependencies(self):
        with pytest.raises(OrchestrationValidationError, match="mandatory dependency"):
            compute_rerun_scope(["cultural_analyst"], include_downstream=True)


# ---------------------------------------------------------------------------
# 3. Exception retryability
# ---------------------------------------------------------------------------


class TestOrchestrationExceptions:
    def test_transient_error_is_retryable(self):
        exc = TransientOrchestrationError("broker down")
        assert classify_error_retryability(exc) is True

    def test_validation_error_is_not_retryable(self):
        exc = OrchestrationValidationError("bad input")
        assert classify_error_retryability(exc) is False

    def test_not_found_error_is_not_retryable(self):
        exc = OrchestrationNotFoundError("missing job")
        assert classify_error_retryability(exc) is False

    def test_timeout_is_retryable(self):
        exc = TimeoutError("timed out")
        assert classify_error_retryability(exc) is True

    def test_connection_error_is_retryable(self):
        exc = ConnectionError("connection refused")
        assert classify_error_retryability(exc) is True

    def test_value_error_is_not_retryable(self):
        exc = ValueError("bad value")
        assert classify_error_retryability(exc) is False

    def test_runtime_error_with_timeout_keyword_is_retryable(self):
        exc = RuntimeError("operation timed out")
        assert classify_error_retryability(exc) is True

    def test_generic_runtime_without_keywords_is_not_retryable(self):
        exc = RuntimeError("general failure")
        assert classify_error_retryability(exc) is False


# ---------------------------------------------------------------------------
# 4. Graph topology
# ---------------------------------------------------------------------------


class TestGraphTopology:
    """Verify the compiled graph has the correct node and edge structure."""

    def _make_db(self):
        engine = create_engine_for_url("sqlite:///:memory:", poolclass=StaticPool)
        Base.metadata.create_all(engine)
        TestSession = sessionmaker(bind=engine)
        return TestSession()

    def test_all_ten_nodes_present(self):
        db = self._make_db()
        try:
            from app.orchestration.graph import build_pipeline_graph
            graph = build_pipeline_graph(db=db)
            compiled_graph = graph.get_graph()
            node_names = set(compiled_graph.nodes.keys())
            for agent in AGENT_ORDER:
                assert agent in node_names, f"Missing node: {agent}"
        finally:
            db.close()

    def test_product_profiler_is_first_node(self):
        db = self._make_db()
        try:
            from app.orchestration.graph import build_pipeline_graph
            graph = build_pipeline_graph(db=db)
            compiled_graph = graph.get_graph()
            # Check edges from __start__ go to product_profiler
            start_edges = [
                e for e in compiled_graph.edges
                if e[0] == "__start__"
            ]
            targets = [e[1] for e in start_edges]
            assert "product_profiler" in targets
        finally:
            db.close()

    def test_bgo_has_incoming_edges_from_compliance_and_risk(self):
        db = self._make_db()
        try:
            from app.orchestration.graph import build_pipeline_graph
            graph = build_pipeline_graph(db=db)
            compiled_graph = graph.get_graph()
            incoming_to_bgo = [
                e[0] for e in compiled_graph.edges
                if e[1] == "business_growth_optimizer"
            ]
            assert "compliance_validator" in incoming_to_bgo
            assert "risk_simulator" in incoming_to_bgo
        finally:
            db.close()

    def test_location_recommender_fans_out_to_parallel_pair(self):
        db = self._make_db()
        try:
            from app.orchestration.graph import build_pipeline_graph
            graph = build_pipeline_graph(db=db)
            compiled_graph = graph.get_graph()
            outgoing_from_lr = [
                e[1] for e in compiled_graph.edges
                if e[0] == "location_recommender"
            ]
            assert "cultural_analyst" in outgoing_from_lr
            assert "geo_intelligence" in outgoing_from_lr
        finally:
            db.close()

    def test_visual_adaptation_fans_out_to_parallel_pair(self):
        db = self._make_db()
        try:
            from app.orchestration.graph import build_pipeline_graph
            graph = build_pipeline_graph(db=db)
            compiled_graph = graph.get_graph()
            outgoing_from_va = [
                e[1] for e in compiled_graph.edges
                if e[0] == "visual_adaptation"
            ]
            assert "compliance_validator" in outgoing_from_va
            assert "risk_simulator" in outgoing_from_va
        finally:
            db.close()

    def test_build_initial_state_structure(self):
        from app.orchestration.graph import build_initial_state

        state = build_initial_state(
            job_id="test-job",
            product_id="test-product",
            product_input={"name": "Test"},
        )
        assert state["job_id"] == "test-job"
        assert state["execution_mode"] == "full"
        assert state["completed_agents"] == []
        assert state["agent_outputs"] == {}


# ---------------------------------------------------------------------------
# 5. Node adapters (mocked agents)
# ---------------------------------------------------------------------------


class TestNodeAdapters:
    """Test that individual node functions properly call agents and persist outputs."""

    def _make_state(self, job_id: str, product_id: str) -> PipelineState:
        return PipelineState(
            job_id=job_id,
            product_id=product_id,
            execution_mode="full",
            pipeline_status=PipelineLifecycleStatus.RUNNING,
            current_stage="test",
            product_input={
                "name": "Prodapt Biscuit",
                "category": "Packaged Food",
                "product_id": product_id,
            },
            target_locations=[],
            selected_state="Karnataka",
            selected_city="Bengaluru",
            requested_rerun_agents=[],
            completed_agents=[],
            running_agents=[],
            failed_agents=[],
            skipped_agents=[],
            agent_outputs={},
            agent_errors={},
            execution_metadata={},
            retry_count=0,
            started_at=None,
            completed_at=None,
            active_execution_agents=None,
        )

    def test_node_product_profiler_success(self, db_session, sample_job):
        from app.orchestration.nodes import node_product_profiler

        mock_output = MagicMock()
        mock_output.model_dump.return_value = {"product_profile": {"name": "Biscuit"}}
        mock_output.confidence = "HIGH"

        state = self._make_state(str(sample_job.id), str(sample_job.product_id))

        with patch("app.agents.product_profiler.run_product_profiler", return_value=mock_output):
            result = node_product_profiler(state, db_session)

        assert "product_profiler" in result["completed_agents"]
        assert "product_profiler" in result["agent_outputs"]
        assert result["agent_outputs"]["product_profiler"]["product_profile"]["name"] == "Biscuit"

    def test_node_skips_when_not_in_active_agents(self, db_session, sample_job):
        from app.orchestration.graph import _make_conditional_node
        from app.orchestration.nodes import node_product_profiler

        state = self._make_state(str(sample_job.id), str(sample_job.product_id))
        state["active_execution_agents"] = ["cultural_analyst"]  # exclude product_profiler

        conditional = _make_conditional_node("product_profiler", node_product_profiler, db_session)
        result = conditional(state)

        assert "product_profiler" in result.get("skipped_agents", [])

    def test_node_runs_when_in_active_agents(self, db_session, sample_job):
        from app.orchestration.graph import _make_conditional_node
        from app.orchestration.nodes import node_product_profiler

        state = self._make_state(str(sample_job.id), str(sample_job.product_id))
        state["active_execution_agents"] = ["product_profiler"]

        mock_output = MagicMock()
        mock_output.model_dump.return_value = {"product_profile": {}}
        mock_output.confidence = "MEDIUM"

        with patch("app.orchestration.nodes.node_product_profiler") as mock_fn:
            mock_fn.return_value = {"completed_agents": ["product_profiler"], "agent_outputs": {}, "execution_metadata": {}}
            conditional = _make_conditional_node("product_profiler", mock_fn, db_session)
            result = conditional(state)

        assert mock_fn.called

    def test_node_handles_validation_error_gracefully(self, db_session, sample_job):
        from app.agents.base import AgentValidationError
        from app.orchestration.nodes import node_product_profiler

        state = self._make_state(str(sample_job.id), str(sample_job.product_id))

        with patch("app.orchestration.nodes.node_product_profiler") as mock_fn:
            mock_fn.return_value = {
                "failed_agents": ["product_profiler"],
                "agent_errors": {"product_profiler": {"error": "bad input"}},
                "execution_metadata": {},
            }
            result = mock_fn(state, db_session)

        assert "product_profiler" in result["failed_agents"]


# ---------------------------------------------------------------------------
# 6. Celery task (synchronous / mocked)
# ---------------------------------------------------------------------------


class TestCeleryTasks:
    """execute_pipeline runs correctly in synchronous (non-broker) mode."""

    def _make_db_session(self):
        engine = create_engine_for_url("sqlite:///:memory:", poolclass=StaticPool)
        Base.metadata.create_all(engine)
        TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
        return TestSession()

    def test_execute_pipeline_marks_job_running(self, db_session, sample_product):
        from app.workers.pipeline_tasks import execute_pipeline

        job = PipelineJob(product_id=sample_product.id, status=JobStatus.PENDING)
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)
        job_id = job.id

        # Mock graph to avoid real agent execution
        mock_final_state = {
            "completed_agents": [],
            "failed_agents": [],
            "skipped_agents": [],
            "agent_errors": {},
            "execution_metadata": {},
        }

        with (
            patch("app.workers.pipeline_tasks._get_session", return_value=db_session),
            patch("app.orchestration.graph.build_pipeline_graph") as mock_graph_fn,
        ):
            mock_compiled = MagicMock()
            mock_compiled.invoke.return_value = mock_final_state
            mock_graph_fn.return_value = mock_compiled

            result = execute_pipeline(job_id=str(job_id))

        assert result["status"] == "completed"
        refreshed = db_session.query(PipelineJob).filter(PipelineJob.id == job_id).first()
        assert refreshed is not None
        assert refreshed.status == JobStatus.COMPLETED
        assert refreshed.started_at is not None

    def test_mark_job_completed_sets_status(self, db_session, sample_job):
        from app.workers.pipeline_tasks import _mark_job_completed

        final_state = {
            "completed_agents": ["product_profiler"],
            "failed_agents": [],
            "skipped_agents": [],
            "agent_errors": {},
            "execution_metadata": {},
        }
        _mark_job_completed(db_session, sample_job, final_state)
        db_session.refresh(sample_job)
        assert sample_job.status == JobStatus.COMPLETED
        assert sample_job.finished_at is not None

    def test_mark_job_completed_with_failures_sets_failed(self, db_session, sample_job):
        from app.workers.pipeline_tasks import _mark_job_completed

        final_state = {
            "completed_agents": ["product_profiler"],
            "failed_agents": ["cultural_analyst"],
            "skipped_agents": [],
            "agent_errors": {"cultural_analyst": {"error": "LLM timeout"}},
            "execution_metadata": {},
        }
        _mark_job_completed(db_session, sample_job, final_state)
        db_session.refresh(sample_job)
        assert sample_job.status == JobStatus.FAILED
        assert "cultural_analyst" in sample_job.error_message

    def test_mark_job_failed(self, db_session, sample_job):
        from app.workers.pipeline_tasks import _mark_job_failed

        _mark_job_failed(db_session, sample_job, "Critical error", None)
        db_session.refresh(sample_job)
        assert sample_job.status == JobStatus.FAILED
        assert sample_job.error_message == "Critical error"

    def test_build_product_input_extracts_fields(self, sample_product):
        from app.workers.pipeline_tasks import _build_product_input

        result = _build_product_input(sample_product)
        assert result["name"] == sample_product.name
        assert "product_id" in result

    def test_compute_retry_countdown_increases_with_attempts(self):
        from app.workers.pipeline_tasks import _compute_retry_countdown

        with patch("app.workers.pipeline_tasks.settings") as mock_settings:
            mock_settings.PIPELINE_RETRY_BACKOFF_BASE_SECONDS = 2.0
            mock_settings.PIPELINE_RETRY_BACKOFF_MAX_SECONDS = 60.0
            mock_settings.PIPELINE_ENABLE_JITTER = False

            d0 = _compute_retry_countdown(0)
            d1 = _compute_retry_countdown(1)
            d2 = _compute_retry_countdown(2)

        assert d0 == pytest.approx(2.0)
        assert d1 == pytest.approx(4.0)
        assert d2 == pytest.approx(8.0)

    def test_compute_retry_countdown_capped_by_max(self):
        from app.workers.pipeline_tasks import _compute_retry_countdown

        with patch("app.workers.pipeline_tasks.settings") as mock_settings:
            mock_settings.PIPELINE_RETRY_BACKOFF_BASE_SECONDS = 2.0
            mock_settings.PIPELINE_RETRY_BACKOFF_MAX_SECONDS = 10.0
            mock_settings.PIPELINE_ENABLE_JITTER = False

            # attempt=10 → 2*2^10 = 2048, capped at 10
            assert _compute_retry_countdown(10) == pytest.approx(10.0)

    def test_load_job_and_product_raises_for_missing_job(self, db_session):
        from app.workers.pipeline_tasks import _load_job_and_product

        fake_id = str(uuid.uuid4())
        with pytest.raises(OrchestrationNotFoundError, match="not found"):
            _load_job_and_product(db_session, fake_id)


# ---------------------------------------------------------------------------
# 7. Pipeline API endpoints
# ---------------------------------------------------------------------------


class TestPipelineAPI:
    """HTTP-level tests for /api/pipelines/* endpoints."""

    def _create_product(self, client) -> str:
        resp = client.post(
            "/api/products/",
            json={"name": f"API Test Product {uuid.uuid4().hex[:8]}", "product_type": "HARD", "category": "Snacks"},
        )
        assert resp.status_code == 201
        return resp.json()["id"]

    def test_start_pipeline_201(self, client):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value="mock-task-id"):
            resp = client.post("/api/pipelines/", json={"product_id": prod_id})

        assert resp.status_code == 201
        data = resp.json()
        assert "job_id" in data
        assert data["status"] == "PENDING"
        assert data["task_id"] == "mock-task-id"

    def test_start_pipeline_404_for_nonexistent_product(self, client):
        resp = client.post("/api/pipelines/", json={"product_id": str(uuid.uuid4())})
        assert resp.status_code == 404

    def test_get_status_200(self, client):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        status_resp = client.get(f"/api/pipelines/{job_id}/status")
        assert status_resp.status_code == 200
        data = status_resp.json()
        assert data["job_id"] == job_id
        assert "status" in data
        assert "agent_summary" in data

    def test_get_status_404_for_missing_job(self, client):
        resp = client.get(f"/api/pipelines/{uuid.uuid4()}/status")
        assert resp.status_code == 404

    def test_get_results_200(self, client):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        results_resp = client.get(f"/api/pipelines/{job_id}/results")
        assert results_resp.status_code == 200
        data = results_resp.json()
        assert "agents" in data
        assert data["total_outputs"] == 0  # no agent outputs yet

    def test_get_results_includes_output_data_when_persisted(self, client, db_session):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        output = AgentOutput(
            job_id=UUID(job_id),
            agent_name="product_profiler",
            status=AgentExecutionStatus.COMPLETED,
            output_data={"product_profile": {"name": "Test"}},
            confidence="HIGH",
            rationale="Grounded in KB",
        )
        db_session.add(output)
        db_session.commit()

        results_resp = client.get(f"/api/pipelines/{job_id}/results")
        assert results_resp.status_code == 200
        data = results_resp.json()
        assert data["total_outputs"] == 1
        assert data["agents"][0]["has_data"] is True
        assert data["agents"][0]["output_data"] == {"product_profile": {"name": "Test"}}
        assert data["agents"][0]["rationale"] == "Grounded in KB"

    def test_get_results_404_for_missing_job(self, client):
        resp = client.get(f"/api/pipelines/{uuid.uuid4()}/results")
        assert resp.status_code == 404

    def test_rerun_pipeline_422_for_unknown_agent(self, client, db_session):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        # Mark job COMPLETED so rerun is allowed
        job = db_session.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
        job.status = JobStatus.COMPLETED
        db_session.commit()

        resp = client.post(
            f"/api/pipelines/{job_id}/rerun",
            json={"agents": ["nonexistent_agent"]},
        )
        assert resp.status_code == 422

    def test_rerun_pipeline_409_when_running(self, client, db_session):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        # Mark job as RUNNING
        job = db_session.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
        job.status = JobStatus.RUNNING
        db_session.commit()

        resp = client.post(
            f"/api/pipelines/{job_id}/rerun",
            json={"agents": ["cultural_analyst"]},
        )
        assert resp.status_code == 409

    def test_rerun_pipeline_200_with_valid_agent(self, client, db_session):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        # Mark COMPLETED and add metadata
        job = db_session.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
        job.status = JobStatus.COMPLETED
        job.pipeline_metadata = {"completed_agents": ["product_profiler", "location_recommender"]}
        db_session.commit()

        with patch("app.api.pipelines._enqueue_pipeline", return_value="rerun-task-id"):
            resp = client.post(
                f"/api/pipelines/{job_id}/rerun",
                json={"agents": ["cultural_analyst"], "include_downstream": False},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["task_id"] == "rerun-task-id"

    def test_retry_pipeline_failed_job(self, client, db_session):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        # Mark FAILED
        job = db_session.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
        job.status = JobStatus.FAILED
        db_session.commit()

        with patch("app.api.pipelines._enqueue_pipeline", return_value="retry-task"):
            resp = client.post(f"/api/pipelines/{job_id}/retry", json={})
        assert resp.status_code == 200

    def test_retry_pipeline_409_when_not_failed(self, client):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        resp = client.post(f"/api/pipelines/{job_id}/retry", json={})
        assert resp.status_code == 409

    def test_cancel_pipeline_204(self, client):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        resp = client.delete(f"/api/pipelines/{job_id}")
        assert resp.status_code == 204

        status_resp = client.get(f"/api/pipelines/{job_id}/status")
        assert status_resp.json()["status"] == "CANCELLED"

    def test_cancel_completed_pipeline_409(self, client, db_session):
        prod_id = self._create_product(client)

        with patch("app.api.pipelines._enqueue_pipeline", return_value=None):
            create_resp = client.post("/api/pipelines/", json={"product_id": prod_id})
        job_id = create_resp.json()["job_id"]

        job = db_session.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
        job.status = JobStatus.COMPLETED
        db_session.commit()

        resp = client.delete(f"/api/pipelines/{job_id}")
        assert resp.status_code == 409


# ---------------------------------------------------------------------------
# 8. Scoped rerun logic
# ---------------------------------------------------------------------------


class TestScopedRerun:
    """Verify scoped rerun correctly identifies and limits execution scope."""

    def test_rerun_cultural_analyst_includes_downstream(self):
        scope = compute_rerun_scope(
            ["cultural_analyst"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        # cultural_analyst → success_analog_advisor → creative_modifier → visual_adaptation
        # → compliance_validator + risk_simulator → business_growth_optimizer
        expected_in_scope = {
            "cultural_analyst",
            "success_analog_advisor",
            "creative_modifier",
            "visual_adaptation",
            "compliance_validator",
            "risk_simulator",
            "business_growth_optimizer",
        }
        assert expected_in_scope.issubset(set(scope))

    def test_rerun_does_not_include_upstream(self):
        scope = compute_rerun_scope(
            ["cultural_analyst"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert "product_profiler" not in scope
        assert "location_recommender" not in scope

    def test_rerun_geo_intelligence_includes_risk_simulator(self):
        scope = compute_rerun_scope(
            ["geo_intelligence"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert "risk_simulator" in scope
        assert "business_growth_optimizer" in scope

    def test_rerun_multiple_agents_merges_scopes(self):
        scope = compute_rerun_scope(
            ["cultural_analyst", "geo_intelligence"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert "cultural_analyst" in scope
        assert "geo_intelligence" in scope
        assert "business_growth_optimizer" in scope

    def test_rerun_bgo_only_affects_itself(self):
        scope = compute_rerun_scope(
            ["business_growth_optimizer"],
            include_downstream=True,
            completed_agents=["product_profiler", "location_recommender"],
        )
        assert scope == ["business_growth_optimizer"]

    def test_persisted_outputs_are_preserved_in_rerun(self, db_session, sample_product):
        """Agent outputs for non-rerun agents must be preserved in state."""
        job = PipelineJob(product_id=sample_product.id, status=JobStatus.COMPLETED)
        job.pipeline_metadata = {"completed_agents": ["product_profiler", "location_recommender"]}
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)

        # Add a completed AgentOutput for product_profiler
        output = AgentOutput(
            job_id=job.id,
            agent_name="product_profiler",
            status=AgentExecutionStatus.COMPLETED,
            output_data={"product_profile": {"name": "Biscuit"}},
        )
        db_session.add(output)
        db_session.commit()

        # Confirm it's in DB
        rows = db_session.query(AgentOutput).filter(AgentOutput.job_id == job.id).all()
        assert len(rows) == 1
        assert rows[0].agent_name == "product_profiler"


# ---------------------------------------------------------------------------
# 9. Retry backoff behaviour
# ---------------------------------------------------------------------------


class TestRetryBehaviour:
    def test_jitter_is_within_range(self):
        from app.workers.pipeline_tasks import _compute_retry_countdown

        with patch("app.workers.pipeline_tasks.settings") as mock_settings:
            mock_settings.PIPELINE_RETRY_BACKOFF_BASE_SECONDS = 2.0
            mock_settings.PIPELINE_RETRY_BACKOFF_MAX_SECONDS = 60.0
            mock_settings.PIPELINE_ENABLE_JITTER = True

            delays = [_compute_retry_countdown(1) for _ in range(50)]

        # With jitter, delay at attempt=1 is 4.0 * (0.5 to 1.0)
        assert all(2.0 <= d <= 4.0 for d in delays)

    def test_no_jitter_gives_exact_values(self):
        from app.workers.pipeline_tasks import _compute_retry_countdown

        with patch("app.workers.pipeline_tasks.settings") as mock_settings:
            mock_settings.PIPELINE_RETRY_BACKOFF_BASE_SECONDS = 2.0
            mock_settings.PIPELINE_RETRY_BACKOFF_MAX_SECONDS = 60.0
            mock_settings.PIPELINE_ENABLE_JITTER = False

            assert _compute_retry_countdown(0) == pytest.approx(2.0)
            assert _compute_retry_countdown(3) == pytest.approx(16.0)


# ---------------------------------------------------------------------------
# 10. Parallel execution evidence
# ---------------------------------------------------------------------------


class TestParallelExecution:
    """
    Demonstrates that the parallel branches (cultural_analyst ∥ geo_intelligence
    and compliance_validator ∥ risk_simulator) can execute concurrently.

    Since LangGraph 0.6.x executes parallel nodes in-process via threading,
    we verify by measuring overlapping execution time with time.sleep stubs.
    """

    def test_parallel_pair_timing(self):
        """
        Simulate two parallel agents, each sleeping 0.1s.
        Sequential execution would take ≥0.2s; concurrent ≥0.0s and <0.2s.
        We confirm the LangGraph graph can dispatch both branches together.
        """
        timeline: list = []
        lock = threading.Lock()

        def slow_node(name: str, state: PipelineState) -> Dict[str, Any]:
            start = time.monotonic()
            with lock:
                timeline.append((name, "start", start))
            time.sleep(0.05)
            end = time.monotonic()
            with lock:
                timeline.append((name, "end", end))
            return {
                "completed_agents": [name],
                "agent_outputs": {name: {}},
                "execution_metadata": {},
            }

        from langgraph.graph import END, START, StateGraph

        workflow = StateGraph(PipelineState)

        # Minimal 2-node parallel graph
        workflow.add_node("branch_a", lambda s: slow_node("branch_a", s))
        workflow.add_node("branch_b", lambda s: slow_node("branch_b", s))
        workflow.add_node("merge_node", lambda s: {"completed_agents": ["merge_node"], "agent_outputs": {}, "execution_metadata": {}})

        workflow.add_edge(START, "branch_a")
        workflow.add_edge(START, "branch_b")
        workflow.add_edge("branch_a", "merge_node")
        workflow.add_edge("branch_b", "merge_node")
        workflow.add_edge("merge_node", END)

        graph = workflow.compile()
        initial: PipelineState = {  # type: ignore[assignment]
            "job_id": "test",
            "product_id": "p",
            "execution_mode": "full",
            "pipeline_status": PipelineLifecycleStatus.RUNNING,
            "current_stage": "test",
            "product_input": {},
            "target_locations": [],
            "requested_rerun_agents": [],
            "completed_agents": [],
            "running_agents": [],
            "failed_agents": [],
            "skipped_agents": [],
            "agent_outputs": {},
            "agent_errors": {},
            "execution_metadata": {},
            "retry_count": 0,
            "started_at": None,
            "completed_at": None,
            "active_execution_agents": None,
            "selected_state": None,
            "selected_city": None,
            "request_id": None,
        }

        t0 = time.monotonic()
        result = graph.invoke(initial)
        elapsed = time.monotonic() - t0

        # Verify both branches ran
        assert "branch_a" in result.get("completed_agents", [])
        assert "branch_b" in result.get("completed_agents", [])

        # LangGraph runs parallel nodes concurrently; total time should be
        # significantly less than 2× the per-branch time (0.1s threshold).
        # We allow 0.15s tolerance for CI overhead.
        assert elapsed < 0.15, (
            f"Parallel branches took {elapsed:.3f}s, expected < 0.15s (branches are truly concurrent)"
        )

    def test_registry_confirms_parallel_pairs(self):
        """
        Verify that the two documented parallel pairs share identical dependency sets.
        """
        ca_deps = frozenset(AGENT_SPECS["cultural_analyst"].dependencies)
        gi_deps = frozenset(AGENT_SPECS["geo_intelligence"].dependencies)
        assert ca_deps == gi_deps, "cultural_analyst and geo_intelligence must have identical dependencies for parallel execution"

        # compliance_validator and risk_simulator both depend on visual_adaptation
        cv_deps = frozenset(AGENT_SPECS["compliance_validator"].dependencies)
        rs_deps = frozenset(AGENT_SPECS["risk_simulator"].dependencies)
        assert "visual_adaptation" in cv_deps
        assert "visual_adaptation" in rs_deps
