"""LangGraph StateGraph workflow construction for the Prodapt 10-agent pipeline.

Topology (per master document):
  START
    → product_profiler
    → location_recommender
    → [cultural_analyst ∥ geo_intelligence]  (parallel fan-out)
    → success_analog_advisor
    → creative_modifier
    → visual_adaptation
    → [compliance_validator ∥ risk_simulator]  (parallel fan-out)
    → business_growth_optimizer
    → END

Parallel branches are achieved by having multiple edges from the same source
node to multiple target nodes.  LangGraph executes them concurrently via its
internal send mechanism when the graph is invoked.

Each node execution acquires and closes its own independent SQLAlchemy Session
from the caller's Engine/session_factory so synchronous Sessions are never
shared concurrently across parallel threads.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .nodes import NODE_FN_REGISTRY
from .state import PipelineState

logger = logging.getLogger(__name__)


def _resolve_session_factory(
    db: Optional[Session],
    session_factory: Optional[Callable[[], Session]],
) -> Tuple[Optional[Callable[[], Session]], Optional[threading.Lock]]:
    """Return an independent per-node session factory and optional StaticPool guard."""
    if session_factory is not None:
        return session_factory, None

    if db is not None and hasattr(db, "get_bind"):
        try:
            bind = db.get_bind()
        except Exception:
            bind = None
        if isinstance(bind, (Engine, Connection)):
            engine = bind.engine if isinstance(bind, Connection) else bind
            factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
            # In-memory SQLite StaticPool shares a single DBAPI connection across threads.
            static_lock = threading.Lock() if isinstance(engine.pool, StaticPool) else None
            return factory, static_lock

    return None, None


# ---------------------------------------------------------------------------
# Scoped-rerun filtering wrapper
# ---------------------------------------------------------------------------


def _make_conditional_node(
    agent_name: str,
    inner_fn: Callable[[PipelineState, Session], Dict[str, Any]],
    db: Optional[Session] = None,
    *,
    session_factory: Optional[Callable[[], Session]] = None,
    static_lock: Optional[threading.Lock] = None,
) -> Callable[[PipelineState], Dict[str, Any]]:
    """Wrap a node function with rerun filtering and an isolated per-node DB session."""
    resolved_factory, resolved_lock = _resolve_session_factory(db, session_factory)
    effective_lock = static_lock or resolved_lock

    def _run_with_isolated_session(state: PipelineState) -> Dict[str, Any]:
        if resolved_factory is None:
            return inner_fn(state, db)  # type: ignore[arg-type]

        node_db = resolved_factory()
        try:
            return inner_fn(state, node_db)
        finally:
            try:
                node_db.close()
            except Exception:
                logger.warning("Failed to close isolated DB session for node %s", agent_name)

    def _node(state: PipelineState) -> Dict[str, Any]:
        active = state.get("active_execution_agents")
        if active is not None and agent_name not in active:
            logger.info("[job=%s] Skipping %s (not in active execution scope)", state.get("job_id"), agent_name)
            return {"skipped_agents": [agent_name]}

        if effective_lock is not None:
            with effective_lock:
                return _run_with_isolated_session(state)
        return _run_with_isolated_session(state)

    _node.__name__ = f"node_{agent_name}"
    return _node


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------


def build_pipeline_graph(
    db: Optional[Session] = None,
    active_agents: Optional[List[str]] = None,
    session_factory: Optional[Callable[[], Session]] = None,
):
    """Build and compile the LangGraph StateGraph for the full pipeline.

    Args:
        db: Caller SQLAlchemy session (used to derive the bound Engine when
            ``session_factory`` is not explicitly provided).
        active_agents: If provided, only these agents will execute; others are
            skipped (used for scoped reruns).
        session_factory: Optional callable returning a fresh SQLAlchemy Session
            for each node invocation.

    Returns:
        A compiled LangGraph graph ready for `graph.invoke(initial_state)`.
    """
    from langgraph.graph import END, START, StateGraph

    resolved_factory, static_lock = _resolve_session_factory(db, session_factory)
    workflow = StateGraph(PipelineState)

    # Register all ten nodes; each invocation gets its own isolated Session
    for agent_name, fn in NODE_FN_REGISTRY.items():
        node_fn = _make_conditional_node(
            agent_name,
            fn,
            db,
            session_factory=resolved_factory,
            static_lock=static_lock,
        )
        workflow.add_node(agent_name, node_fn)

    # Define the sequential + parallel topology
    # Stage 1: product profiler (always first)
    workflow.add_edge(START, "product_profiler")

    # Stage 2: location recommender (sequential after profiler)
    workflow.add_edge("product_profiler", "location_recommender")

    # Stage 3: cultural_analyst ∥ geo_intelligence (parallel after location_recommender)
    workflow.add_edge("location_recommender", "cultural_analyst")
    workflow.add_edge("location_recommender", "geo_intelligence")

    # Stage 4: success_analog_advisor (needs cultural_analyst; geo_intelligence is independent input)
    workflow.add_edge("cultural_analyst", "success_analog_advisor")
    workflow.add_edge("geo_intelligence", "success_analog_advisor")

    # Stage 5: creative_modifier (needs success_analog_advisor)
    workflow.add_edge("success_analog_advisor", "creative_modifier")

    # Stage 6: visual_adaptation (needs creative_modifier)
    workflow.add_edge("creative_modifier", "visual_adaptation")

    # Stage 7: compliance_validator ∥ risk_simulator (parallel after visual_adaptation)
    workflow.add_edge("visual_adaptation", "compliance_validator")
    workflow.add_edge("visual_adaptation", "risk_simulator")

    # Stage 8: business_growth_optimizer (needs both compliance and risk)
    workflow.add_edge("compliance_validator", "business_growth_optimizer")
    workflow.add_edge("risk_simulator", "business_growth_optimizer")

    # Terminal edge
    workflow.add_edge("business_growth_optimizer", END)

    return workflow.compile()


# ---------------------------------------------------------------------------
# State initialization helper
# ---------------------------------------------------------------------------


def build_initial_state(
    *,
    job_id: str,
    product_id: str,
    product_input: Dict[str, Any],
    unified_context: Optional[Dict[str, Any]] = None,
    expansion_strategy: Optional[str] = None,
    allow_ai_discovery: bool = True,
    selected_locations: Optional[List[Dict[str, Any]]] = None,
    target_locations: Optional[List[str]] = None,
    selected_state: Optional[str] = None,
    selected_city: Optional[str] = None,
    selected_target_country: Optional[str] = None,
    selected_target_region: Optional[str] = None,
    selected_target_city: Optional[str] = None,
    source_document_ids: Optional[List[str]] = None,
    image_asset_ids: Optional[List[str]] = None,
    product_context_version: Optional[str] = None,
    execution_mode: str = "full",
    requested_rerun_agents: Optional[List[str]] = None,
    active_execution_agents: Optional[List[str]] = None,
) -> PipelineState:
    """Build a fully-initialized PipelineState dict for a new pipeline run."""
    from .state import PipelineLifecycleStatus

    return PipelineState(
        job_id=job_id,
        analysis_run_id=job_id,
        product_id=product_id,
        request_id=None,
        execution_mode=execution_mode,
        pipeline_status=PipelineLifecycleStatus.RUNNING,
        current_stage="initializing",
        product_input=product_input,
        unified_context=unified_context,
        product_context_version=product_context_version or (unified_context or {}).get("profile_version"),
        source_document_ids=list(source_document_ids or []),
        image_asset_ids=list(image_asset_ids or []),
        expansion_strategy=expansion_strategy or "DISCOVER_BEST_MARKETS",
        allow_ai_discovery=allow_ai_discovery,
        selected_locations=selected_locations or [],
        target_locations=target_locations or [],
        selected_target_country=selected_target_country,
        selected_target_region=selected_target_region,
        selected_target_city=selected_target_city or selected_city,
        selected_state=selected_state,
        selected_city=selected_city,
        active_execution_agents=active_execution_agents,
        requested_rerun_agents=requested_rerun_agents or [],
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
