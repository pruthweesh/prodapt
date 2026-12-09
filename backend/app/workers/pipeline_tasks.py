"""Celery tasks for background pipeline execution.

This module registers the ``execute_pipeline`` Celery task.  It:

1. Loads the PipelineJob and Product from the database.
2. Builds an initial PipelineState.
3. Compiles and invokes the LangGraph pipeline graph.
4. Persists the final status (COMPLETED / FAILED) and state metadata back to
   the PipelineJob row.
5. Handles retries with exponential backoff + optional jitter for transient
   errors, capped by settings.PIPELINE_MAX_RETRIES.

A scoped-rerun task is also provided which restricts graph execution to only
the requested agents and their transitive downstream dependents.
"""

from __future__ import annotations

import logging
import math
import random
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from celery import Task
from celery.exceptions import MaxRetriesExceededError, Retry
from sqlalchemy.orm import Session

from ..celery_app import celery
from ..config.config import settings
from ..models.pipeline_job import JobStatus, PipelineJob
from ..models.product import Product
from ..orchestration.exceptions import (
    OrchestrationNotFoundError,
    TransientOrchestrationError,
    classify_error_retryability,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_session() -> Session:
    """Create a fresh SQLAlchemy session for this task execution."""
    from ..database import get_session_factory

    return get_session_factory()()


def _load_job_and_product(db: Session, job_id: str):
    """Return (PipelineJob, Product) or raise OrchestrationNotFoundError."""
    job = db.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
    if job is None:
        raise OrchestrationNotFoundError(f"PipelineJob {job_id} not found.")

    product = db.query(Product).filter(Product.id == job.product_id).first()
    if product is None:
        raise OrchestrationNotFoundError(f"Product {job.product_id} not found for job {job_id}.")

    return job, product


def _mark_job_running(db: Session, job: PipelineJob) -> None:
    job.status = JobStatus.RUNNING
    job.started_at = _utcnow()
    db.commit()


def _mark_job_completed(db: Session, job: PipelineJob, final_state: Dict[str, Any]) -> None:
    job.finished_at = _utcnow()
    failed = final_state.get("failed_agents") or []
    if failed:
        job.status = JobStatus.FAILED
        job.current_stage = "failed"
        agent_errors = final_state.get("agent_errors") or {}
        first_err = ""
        for name in failed:
            err_entry = agent_errors.get(name) or {}
            msg = str(err_entry.get("error") or "").strip()
            if msg:
                first_err = f" ({name}: {msg[:300]})"
                break
        job.error_message = f"Agents failed: {', '.join(failed)}{first_err}"[:2000]
    else:
        job.status = JobStatus.COMPLETED
        job.current_stage = "completed"
        job.error_message = None
    _merge_pipeline_metadata(db, job, final_state)
    db.commit()


def _mark_job_failed(db: Session, job: PipelineJob, error_msg: str, final_state: Optional[Dict[str, Any]] = None) -> None:
    job_id = job.id
    safe_msg = error_msg[:2000]  # guard against oversized messages
    try:
        try:
            db.rollback()
        except Exception:
            pass
        fresh_job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
        target_job = fresh_job or job
        target_job.status = JobStatus.FAILED
        target_job.finished_at = _utcnow()
        target_job.error_message = safe_msg
        if final_state:
            _merge_pipeline_metadata(db, target_job, final_state)
        db.commit()
        return
    except Exception as exc:
        logger.warning(
            "[job=%s] Failed to persist failure status on primary session (%s); retrying on clean session.",
            job_id,
            type(exc).__name__,
        )

    fallback_db = _get_session()
    try:
        target_job = fallback_db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
        if target_job is not None:
            target_job.status = JobStatus.FAILED
            target_job.finished_at = _utcnow()
            target_job.error_message = safe_msg
            if final_state:
                _merge_pipeline_metadata(fallback_db, target_job, final_state)
            fallback_db.commit()
    finally:
        try:
            fallback_db.close()
        except Exception:
            pass


def _merge_pipeline_metadata(db: Session, job: PipelineJob, state: Dict[str, Any]) -> None:
    """Persist orchestration state summary into pipeline_metadata JSON column."""
    summary = {
        "completed_agents": state.get("completed_agents") or [],
        "failed_agents": state.get("failed_agents") or [],
        "skipped_agents": state.get("skipped_agents") or [],
        "agent_errors": state.get("agent_errors") or {},
        "execution_metadata": state.get("execution_metadata") or {},
    }
    existing = dict(job.pipeline_metadata or {})
    existing.update(summary)
    job.pipeline_metadata = existing


def _compute_retry_countdown(attempt: int) -> float:
    """Compute exponential backoff with optional jitter."""
    base = settings.PIPELINE_RETRY_BACKOFF_BASE_SECONDS
    max_delay = settings.PIPELINE_RETRY_BACKOFF_MAX_SECONDS
    delay = min(base * (2 ** attempt), max_delay)
    if settings.PIPELINE_ENABLE_JITTER:
        delay = delay * (0.5 + random.random() * 0.5)
    return delay


def _build_product_input(
    product: Product,
    unified_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extract serializable product fields, confirmed profile provenance, custom attributes, and asset notes."""
    raw_type = getattr(product, "product_type", None)
    product_type_val = raw_type.value if hasattr(raw_type, "value") else (str(raw_type) if raw_type else None)

    existing_market = getattr(product, "existing_market", None)
    if not existing_market:
        markets = getattr(product, "current_markets", None)
        if isinstance(markets, list) and markets:
            existing_market = ", ".join(str(m) for m in markets if m)

    meta = dict(getattr(product, "product_metadata", None) or {})
    td = dict(getattr(product, "type_details", None) or {})
    confirmed = dict(getattr(product, "confirmed_profile", None) or {})
    confirmed_fields = dict(confirmed.get("fields") or {})
    uc = unified_context if isinstance(unified_context, dict) else {}
    uc_confirmed = dict(uc.get("confirmed_facts") or {})
    uc_approved = dict(uc.get("approved_extracted_facts") or {})
    uc_unconfirmed = dict(uc.get("unconfirmed_extracted_facts") or {})

    def _cf(key: str, default: Any = None) -> Any:
        entry = confirmed_fields.get(key)
        if isinstance(entry, dict) and entry.get("value") not in (None, "", []):
            return entry["value"]
        for src_map in (uc_confirmed, uc_approved, uc_unconfirmed, meta, td):
            if src_map.get(key) not in (None, "", []):
                return src_map[key]
        return default

    assets_list = list(getattr(product, "assets", None) or [])
    image_notes = [
        f"{a.role_or_category} ({a.original_filename}): {a.extracted_text or 'uploaded image (vision not extracted)'}"
        for a in assets_list
        if str(getattr(a.asset_kind, "value", a.asset_kind)) == "IMAGE"
    ]
    doc_notes = [
        f"{a.original_filename}: {(a.extracted_text or '')[:300]}"
        for a in assets_list
        if str(getattr(a.asset_kind, "value", a.asset_kind)) == "DOCUMENT" and a.extracted_text
    ]

    additional: Dict[str, Any] = {}
    for extra_k in (
        "brand_name",
        "company_name",
        "origin_country",
        "origin_location",
        "wholesale_price",
        "package_size",
        "dimensions",
        "weight",
        "production_cost",
        "production_capacity",
        "minimum_order_quantity",
        "lead_time",
        "distribution_model",
        "sales_channels",
        "export_info",
        "market_positioning",
        "competitors",
        "ingredient_proportions",
        "nutritional_info",
        "allergens",
        "shelf_life",
        "storage_conditions",
    ):
        v = _cf(extra_k)
        if v not in (None, "", []):
            additional[extra_k] = v
    if image_notes:
        additional["uploaded_product_images"] = image_notes[:6]
    if doc_notes:
        additional["uploaded_document_excerpts"] = doc_notes[:4]
    if uc.get("commercial_financials"):
        additional["commercial_financials"] = uc["commercial_financials"]
    if uc.get("image_intelligence"):
        additional["image_intelligence"] = uc["image_intelligence"]
    if uc.get("extraction_manifest"):
        additional["extraction_manifest"] = uc["extraction_manifest"]
    if uc.get("custom_attributes"):
        additional["custom_attributes"] = [
            {
                "name": a.get("name"),
                "value": a.get("value"),
                "provenance_tier": a.get("provenance_tier"),
                "verified": a.get("verified"),
            }
            for a in uc.get("custom_attributes", [])[:20]
            if isinstance(a, dict)
        ]
    elif isinstance(meta.get("custom_attributes"), dict) and meta["custom_attributes"]:
        additional["custom_attributes"] = [
            {"name": k, "value": v, "provenance_tier": "USER_CONFIRMED", "verified": True}
            for k, v in list(meta["custom_attributes"].items())[:20]
        ]
    if uc.get("missing_information"):
        additional["missing_information"] = uc["missing_information"]
    if uc.get("contradictions"):
        additional["contradictions"] = uc["contradictions"]
    if uc.get("impacted_analyses"):
        additional["impacted_analyses"] = uc["impacted_analyses"]

    cert_raw = _cf("certifications")
    diet_raw = _cf("dietary_attributes")
    if isinstance(cert_raw, str):
        cert_raw = [x.strip() for x in cert_raw.split(",") if x.strip()]
    if isinstance(diet_raw, str):
        diet_raw = [x.strip() for x in diet_raw.split(",") if x.strip()]

    custom_attr_strings = []
    for attr in additional.get("custom_attributes") or []:
        if isinstance(attr, dict) and attr.get("name") and attr.get("value") is not None:
            custom_attr_strings.append(f"{attr['name']}: {attr['value']}")

    manual_curr_flag = bool(meta.get("manual_currency") or getattr(product, "base_price", None) is not None)
    resolved_price = getattr(product, "base_price", None) or _cf("base_price")
    resolved_curr = (
        getattr(product, "currency", None)
        if manual_curr_flag and getattr(product, "currency", None)
        else (_cf("currency") or getattr(product, "currency", None))
    )

    resolved_existing_market = existing_market
    if not resolved_existing_market:
        resolved_existing_market = _cf("origin_location") or _cf("origin_country")

    return {
        "product_id": str(product.id),
        "name": _cf("name") or product.name,
        "category": getattr(product, "category", None) or _cf("category"),
        "subcategory": getattr(product, "subcategory", None) or _cf("subcategory"),
        "description": getattr(product, "description", None) or _cf("description"),
        "product_type": product_type_val,
        "ingredients_or_materials": getattr(product, "ingredients_or_materials", None) or _cf("ingredients_or_materials"),
        "product_attributes": custom_attr_strings or None,
        "current_selling_price": resolved_price,
        "currency": resolved_curr,
        "existing_market": resolved_existing_market,
        "packaging_details": _cf("packaging_materials") or _cf("package_size") or _cf("dimensions"),
        "current_target_audience": _cf("target_customers"),
        "manufacturing_or_sourcing": _cf("manufacturing_info"),
        "certifications": cert_raw if isinstance(cert_raw, list) else None,
        "dietary_characteristics": diet_raw if isinstance(diet_raw, list) else None,
        "additional_info": additional or None,
    }


# ---------------------------------------------------------------------------
# Celery tasks
# ---------------------------------------------------------------------------


@celery.task(
    bind=True,
    name="prodapt.execute_pipeline",
    max_retries=None,  # We manage retries manually using settings
    acks_late=True,
    reject_on_worker_lost=True,
)
def execute_pipeline(
    self: Task,
    job_id: str,
    active_agents: Optional[List[str]] = None,
    execution_mode: str = "full",
    extra_state: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Execute the full (or scoped) Prodapt multi-agent pipeline for a given job.

    Args:
        job_id: UUID string of the PipelineJob to execute.
        active_agents: If provided, only these agents (and their skipped peers)
            are eligible for execution.  Used for scoped reruns.
        execution_mode: ``"full"`` | ``"rerun"`` | ``"retry"``
        extra_state: Optional state values to merge into the initial state
            (e.g. pre-computed agent_outputs for a partial rerun).

    Returns:
        A summary dict with job_id, status, completed/failed agents.
    """
    attempt = self.request.retries
    logger.info(
        "[job=%s] execute_pipeline started (attempt=%d, mode=%s)",
        job_id, attempt, execution_mode,
    )

    db: Optional[Session] = None
    job: Optional[PipelineJob] = None
    final_state: Dict[str, Any] = {}

    try:
        db = _get_session()
        job, product = _load_job_and_product(db, job_id)

        if job.status == JobStatus.CANCELLED:
            logger.info("[job=%s] Job is CANCELLED; skipping pipeline execution.", job_id)
            return {
                "job_id": job_id,
                "status": "cancelled",
                "completed_agents": [],
                "failed_agents": [],
                "skipped_agents": [],
            }

        # Only transition to RUNNING on the first attempt
        if attempt == 0:
            _mark_job_running(db, job)

        # Build the initial pipeline state
        from ..orchestration.graph import build_initial_state, build_pipeline_graph
        from ..services.product_context_service import build_unified_product_context

        job_meta = dict(job.pipeline_metadata or {})
        raw_selected_locations = list(
            getattr(job, "selected_locations", None) or job_meta.get("selected_locations") or []
        )
        expansion_strategy = (
            getattr(job, "expansion_strategy", None)
            or job_meta.get("expansion_strategy")
            or ("MANDATORY_TARGET_LOCATION" if job_meta.get("target_state") else "DISCOVER_BEST_MARKETS")
        )
        allow_ai_discovery = bool(job_meta.get("allow_ai_discovery", True))

        if expansion_strategy == "DISCOVER_BEST_MARKETS":
            # Strategy A discovers markets independently and must ignore leftover mandatory targets
            selected_state = None
            selected_city = None
            selected_locations = [
                {**loc, "is_mandatory": False}
                for loc in raw_selected_locations
                if isinstance(loc, dict) and not loc.get("is_mandatory")
            ]
        else:
            selected_state = job_meta.get("target_state")
            selected_city = job_meta.get("target_city")
            selected_locations = raw_selected_locations

        unified_ctx = build_unified_product_context(
            db,
            product=product,
            job=job,
            target_locations=selected_locations or None,
            include_external_research=False,
        )
        product_input = _build_product_input(product, unified_context=unified_ctx)

        target_locations: List[str] = []
        for loc in selected_locations:
            if not isinstance(loc, dict):
                continue
            st = (
                (loc.get("state") or "").strip()
                or (loc.get("city") or "").strip()
                or (loc.get("country") or "").strip()
            )
            if st and st not in target_locations:
                target_locations.append(st)
        if selected_state and selected_state not in target_locations:
            target_locations.insert(0, selected_state)

        from ..services.geography_service import infer_target_country

        doc_ids = [
            str(a.get("id"))
            for a in (unified_ctx.get("assets") or [])
            if isinstance(a, dict) and str(a.get("kind") or "").upper() == "DOCUMENT" and a.get("id")
        ]
        img_ids = [
            str(a.get("id"))
            for a in (unified_ctx.get("assets") or [])
            if isinstance(a, dict) and str(a.get("kind") or "").upper() == "IMAGE" and a.get("id")
        ]
        mand_country = None
        mand_region = None
        if expansion_strategy == "MANDATORY_TARGET_LOCATION":
            first_loc = next((x for x in selected_locations if isinstance(x, dict)), {}) if selected_locations else {}
            mand_region = (first_loc.get("state") or selected_state or "").strip() or None
            raw_c = (first_loc.get("country") or "").strip()
            if raw_c:
                mand_country = infer_target_country(raw_c, explicit_country=raw_c)
            elif mand_region or selected_city:
                mand_country = infer_target_country(mand_region or selected_city, state=mand_region, default="") or None

        initial_state = build_initial_state(
            job_id=job_id,
            product_id=str(product.id),
            product_input=product_input,
            unified_context=unified_ctx,
            expansion_strategy=expansion_strategy,
            allow_ai_discovery=allow_ai_discovery,
            selected_locations=selected_locations,
            target_locations=target_locations,
            selected_state=selected_state,
            selected_city=selected_city,
            selected_target_country=mand_country,
            selected_target_region=mand_region,
            selected_target_city=selected_city,
            source_document_ids=doc_ids,
            image_asset_ids=img_ids,
            product_context_version=unified_ctx.get("profile_version"),
            execution_mode=execution_mode,
            active_execution_agents=active_agents,
        )

        # On scoped rerun without pre-populated extra_state, preserve latest completed non-rerun outputs.
        if (
            execution_mode == "rerun"
            and active_agents is not None
            and not (extra_state or {}).get("agent_outputs")
        ):
            from ..models.agent_output import AgentExecutionStatus, AgentOutput

            preserved_rows = (
                db.query(AgentOutput)
                .filter(
                    AgentOutput.job_id == UUID(job_id),
                    AgentOutput.status == AgentExecutionStatus.COMPLETED,
                )
                .order_by(AgentOutput.created_at.desc())
                .all()
            )
            preserved_outputs: Dict[str, Any] = {}
            for row in preserved_rows:
                if row.agent_name not in active_agents and row.output_data:
                    if row.agent_name not in preserved_outputs:
                        preserved_outputs[row.agent_name] = row.output_data
            if preserved_outputs:
                initial_state["agent_outputs"] = preserved_outputs
                initial_state["completed_agents"] = list(preserved_outputs.keys())

        # Merge any extra state (e.g., previously completed agent outputs)
        if extra_state:
            for key, val in extra_state.items():
                if val is not None:
                    initial_state[key] = val  # type: ignore[literal-required]

        # Compile the graph; each node execution uses its own isolated DB session
        graph = build_pipeline_graph(db=db, active_agents=active_agents)
        final_state = graph.invoke(initial_state)

        # Persist final outcome
        _mark_job_completed(db, job, final_state)

        summary = {
            "job_id": job_id,
            "status": "failed" if (final_state.get("failed_agents") or []) else "completed",
            "completed_agents": final_state.get("completed_agents") or [],
            "failed_agents": final_state.get("failed_agents") or [],
            "skipped_agents": final_state.get("skipped_agents") or [],
        }
        logger.info("[job=%s] Pipeline finished: %s", job_id, summary)
        return summary

    except (OrchestrationNotFoundError, ValueError) as exc:
        # Non-retryable – mark job failed immediately
        logger.error("[job=%s] Non-retryable error: %s", job_id, exc)
        if db and job:
            try:
                _mark_job_failed(db, job, str(exc), final_state or None)
            except Exception:
                logger.exception("[job=%s] Could not persist failure status", job_id)
        raise

    except TransientOrchestrationError as exc:
        # Explicitly transient – retry with backoff
        countdown = _compute_retry_countdown(attempt)
        logger.warning(
            "[job=%s] Transient error (attempt=%d, retry in %.1fs): %s",
            job_id, attempt, countdown, exc,
        )
        if attempt >= settings.PIPELINE_MAX_RETRIES:
            if db and job:
                try:
                    _mark_job_failed(db, job, f"Max retries ({settings.PIPELINE_MAX_RETRIES}) exceeded: {exc}", final_state or None)
                except Exception:
                    pass
            raise
        raise self.retry(exc=exc, countdown=countdown)

    except Exception as exc:
        retryable = classify_error_retryability(exc)
        countdown = _compute_retry_countdown(attempt)
        if retryable and attempt < settings.PIPELINE_MAX_RETRIES:
            logger.warning(
                "[job=%s] Retryable error (attempt=%d, retry in %.1fs): %s",
                job_id, attempt, countdown, exc,
            )
            raise self.retry(exc=exc, countdown=countdown)

        logger.exception("[job=%s] Fatal pipeline error", job_id)
        if db and job:
            try:
                _mark_job_failed(db, job, str(exc)[:2000], final_state or None)
            except Exception:
                logger.exception("[job=%s] Could not persist failure status", job_id)
        raise

    finally:
        if db:
            try:
                db.close()
            except Exception:
                pass


@celery.task(
    bind=True,
    name="prodapt.rerun_pipeline_agents",
    max_retries=None,
    acks_late=True,
    reject_on_worker_lost=True,
)
def rerun_pipeline_agents(
    self: Task,
    job_id: str,
    requested_agents: List[str],
    include_downstream: bool = True,
) -> Dict[str, Any]:
    """Scoped rerun task.

    Computes the minimal set of agents to re-execute (requested + transitive
    downstream dependents), loads previously completed outputs into state, then
    delegates to execute_pipeline for execution.

    Args:
        job_id: UUID string of the job to rerun.
        requested_agents: Which agents the caller wants to re-trigger.
        include_downstream: If True, transitive dependents are also invalidated.

    Returns:
        Same summary as execute_pipeline.
    """
    logger.info("[job=%s] rerun_pipeline_agents: %s", job_id, requested_agents)

    db: Optional[Session] = None
    try:
        db = _get_session()
        job, product = _load_job_and_product(db, job_id)

        # Determine completed agents from stored metadata
        meta = job.pipeline_metadata or {}
        previously_completed: List[str] = meta.get("completed_agents", [])

        # Load previously completed agent outputs from AgentOutput rows
        from ..models.agent_output import AgentExecutionStatus, AgentOutput
        from ..orchestration.registry import compute_rerun_scope

        scope = compute_rerun_scope(
            requested_agents,
            include_downstream=include_downstream,
            completed_agents=previously_completed,
        )

        # Build extra_state with agent_outputs for agents NOT in the rerun scope
        preserved_rows = (
            db.query(AgentOutput)
            .filter(
                AgentOutput.job_id == UUID(job_id),
                AgentOutput.status == AgentExecutionStatus.COMPLETED,
            )
            .order_by(AgentOutput.created_at.desc())
            .all()
        )

        # Build a dict of name -> most recent output for agents not being rerun
        preserved_outputs: Dict[str, Any] = {}
        for row in preserved_rows:
            if row.agent_name not in scope and row.output_data:
                # Keep the most recent (rows ordered by created_at desc ideally)
                if row.agent_name not in preserved_outputs:
                    preserved_outputs[row.agent_name] = row.output_data

        extra_state: Dict[str, Any] = {}
        if preserved_outputs:
            extra_state["agent_outputs"] = preserved_outputs
            extra_state["completed_agents"] = list(preserved_outputs.keys())

        # Update job status back to RUNNING
        job.status = JobStatus.RUNNING
        job.started_at = _utcnow()
        job.error_message = None
        job.finished_at = None
        db.commit()

    except Exception as exc:
        logger.exception("[job=%s] rerun setup failed: %s", job_id, exc)
        raise
    finally:
        if db:
            db.close()

    # Delegate to execute_pipeline with scoped active_agents
    return execute_pipeline(
        job_id=job_id,
        active_agents=scope,
        execution_mode="rerun",
        extra_state=extra_state,
    )
