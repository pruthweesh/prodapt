"""Pipeline orchestration API – Phase 9 endpoints.

Provides lifecycle management for multi-agent pipeline jobs:

  POST   /api/pipelines/                     → start a new pipeline job
  GET    /api/pipelines/{job_id}/status      → poll job status + agent progress
  GET    /api/pipelines/{job_id}/results     → retrieve all AgentOutput rows
  POST   /api/pipelines/{job_id}/rerun       → scoped agent rerun
  POST   /api/pipelines/{job_id}/retry       → retry a failed / stuck pipeline
  DELETE /api/pipelines/{job_id}             → cancel / mark abandoned

Background execution is dispatched to Celery.  When a Celery broker is not
reachable the task is executed synchronously (graceful degradation) so that
tests and development environments work without Redis.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional, Union
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from ..celery_app import is_redis_broker_reachable
from ..config.config import settings
from ..database import get_db
from ..models.agent_output import AgentExecutionStatus, AgentOutput
from ..models.pipeline_job import JobStatus, PipelineJob
from ..models.product import Product
from ..models.user import User
from ..orchestration.exceptions import OrchestrationNotFoundError, OrchestrationValidationError
from ..orchestration.registry import AGENT_ORDER, compute_rerun_scope, validate_agent_names
from ..services import job_service
from ..services.auth_service import ensure_resource_owner, get_current_user
from ..services.job_service import JobNotFoundError, JobPersistenceError, ProductNotFoundError

logger = logging.getLogger(__name__)
router = APIRouter(tags=["pipelines"])


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------


class SelectedLocationInput(BaseModel):
    label: Optional[str] = Field(default=None, max_length=255)
    country: str = Field(default="India", max_length=100)
    state: Optional[str] = Field(default=None, max_length=120)
    district: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    area: Optional[str] = Field(default=None, max_length=120)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    is_mandatory: bool = False
    selection_source: Literal["MANUAL", "MAP", "PREFERRED", "AI_DISCOVERED"] = "MANUAL"

    @model_validator(mode="after")
    def require_state_or_coordinates(self) -> "SelectedLocationInput":
        has_admin = bool((self.state or "").strip() or (self.city or "").strip() or (self.district or "").strip())
        has_explicit_country = (
            "country" in self.model_fields_set
            and bool((self.country or "").strip())
            and (self.country or "").strip().lower() != "india"
        )
        has_coords = self.latitude is not None and self.longitude is not None
        if not has_admin and not has_explicit_country and not has_coords:
            raise ValueError(
                "Each selected location must specify at least a state/city/district, non-India country, or valid coordinates."
            )
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together.")
        return self


class PipelineCreateRequest(BaseModel):
    product_id: UUID
    target_state: Optional[str] = Field(default=None, max_length=120)
    target_city: Optional[str] = Field(default=None, max_length=120)
    expansion_strategy: Optional[
        Literal["DISCOVER_BEST_MARKETS", "MANDATORY_TARGET_LOCATION"]
    ] = None
    selected_locations: Optional[List[SelectedLocationInput]] = None
    allow_ai_discovery: bool = Field(default=True)


class AgentOutputSummary(BaseModel):
    output_id: UUID
    agent_name: str
    status: Union[AgentExecutionStatus, str]
    confidence: Optional[str]
    created_at: Any  # datetime serialized as isoformat
    has_data: bool
    is_skipped: bool = False
    output_data: Optional[Dict[str, Any]] = None
    rationale: Optional[str] = None
    error_message: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PipelineStatusResponse(BaseModel):
    job_id: UUID
    product_id: UUID
    product_name: Optional[str] = None
    display_name: Optional[str] = None
    strategy_label: Optional[str] = None
    status: JobStatus
    current_stage: Optional[str] = None
    started_at: Optional[Any] = None
    finished_at: Optional[Any] = None
    error_message: Optional[str] = None
    expansion_strategy: Optional[str] = None
    selected_locations: Optional[List[Dict[str, Any]]] = None
    pipeline_metadata: Optional[Dict[str, Any]] = None
    created_at: Any
    updated_at: Any
    agent_summary: Optional[Dict[str, Any]] = None


class PipelineResultsResponse(BaseModel):
    job_id: UUID
    display_name: Optional[str] = None
    product_name: Optional[str] = None
    strategy_label: Optional[str] = None
    total_outputs: int
    agents: List[AgentOutputSummary]


class RerunRequest(BaseModel):
    agents: List[str] = Field(..., min_length=1, description="Agent names to rerun.")
    include_downstream: bool = Field(default=True)


class RetryRequest(BaseModel):
    force: bool = Field(default=False, description="Force retry even if job is not FAILED.")


class PipelineListResponse(BaseModel):
    total: int
    jobs: List[PipelineStatusResponse]


class PipelineCreateResponse(BaseModel):
    job_id: UUID
    product_id: UUID
    product_name: Optional[str] = None
    display_name: Optional[str] = None
    strategy_label: Optional[str] = None
    status: JobStatus
    message: str
    task_id: Optional[str] = None
    expansion_strategy: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _enqueue_pipeline(
    job_id: str,
    active_agents: Optional[List[str]] = None,
    execution_mode: str = "full",
    extra_state: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """Dispatch pipeline task to Celery/Redis broker; fall back ONLY if configured & allowed."""
    try:
        if not is_redis_broker_reachable(timeout_seconds=1.0):
            raise ConnectionError("Configured Redis broker is not reachable.")
        from ..workers.pipeline_tasks import execute_pipeline

        result = execute_pipeline.delay(
            job_id=job_id,
            active_agents=active_agents,
            execution_mode=execution_mode,
            extra_state=extra_state,
        )
        return result.id
    except Exception as exc:
        if not settings.ALLOW_SYNC_PIPELINE_FALLBACK or settings.ENVIRONMENT.strip().lower() == "production":
            logger.error("[job=%s] Celery/Redis dispatch failed and sync fallback is disabled: %s", job_id, exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Background pipeline worker broker is currently unavailable.",
            ) from exc
        logger.warning(
            "[job=%s] Celery/Redis broker unavailable (%s); running synchronous dev fallback.",
            job_id,
            type(exc).__name__,
        )
        try:
            from ..workers.pipeline_tasks import execute_pipeline

            execute_pipeline(
                job_id=job_id,
                active_agents=active_agents,
                execution_mode=execution_mode,
                extra_state=extra_state,
            )
        except Exception:
            logger.exception("[job=%s] Synchronous pipeline execution failed.", job_id)
        return None


def _get_job_or_404(db: Session, job_id: UUID) -> PipelineJob:
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pipeline job {job_id} not found.",
        )
    return job


def _build_agent_summary(db: Session, job_id: UUID) -> Dict[str, Any]:
    rows = (
        db.query(AgentOutput)
        .filter(AgentOutput.job_id == job_id)
        .order_by(AgentOutput.created_at)
        .all()
    )
    summary: Dict[str, Any] = {}
    for row in rows:
        is_skipped = bool((row.execution_metadata or {}).get("skipped"))
        summary[row.agent_name] = {
            "status": "SKIPPED" if is_skipped else row.status.value,
            "is_skipped": is_skipped,
            "confidence": row.confidence,
            "has_data": row.output_data is not None,
        }
    return summary


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/",
    response_model=PipelineListResponse,
    summary="List pipeline jobs belonging to the authenticated user",
)
def list_pipelines(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineListResponse:
    query = db.query(PipelineJob).filter(PipelineJob.owner_id == current_user.id)
    total = query.count()
    rows = query.order_by(PipelineJob.created_at.desc()).offset(offset).limit(limit).all()
    labels = job_service.resolve_jobs_display_metadata(db, rows)
    items = []
    for job in rows:
        disp, pname, slabel = labels.get(job.id, (None, None, None))
        items.append(
            PipelineStatusResponse(
                job_id=job.id,
                product_id=job.product_id,
                product_name=pname,
                display_name=disp,
                strategy_label=slabel,
                status=job.status,
                current_stage=job.current_stage,
                started_at=job.started_at,
                finished_at=job.finished_at,
                error_message=job.error_message,
                expansion_strategy=job.expansion_strategy,
                selected_locations=job.selected_locations,
                pipeline_metadata=job.pipeline_metadata,
                created_at=job.created_at,
                updated_at=job.updated_at,
                agent_summary=_build_agent_summary(db, job.id),
            )
        )
    return PipelineListResponse(total=total, jobs=items)


@router.post(
    "/",
    response_model=PipelineCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new multi-agent pipeline for a product",
)
def start_pipeline(
    payload: PipelineCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineCreateResponse:
    # Validate product exists & belongs to current user
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {payload.product_id} not found.",
        )
    ensure_resource_owner(product.owner_id, current_user, resource_label="Product")

    # Resolve strategy & locations cleanly while preserving backward compatibility
    serialized_locations: List[Dict[str, Any]] = [
        loc.model_dump() for loc in (payload.selected_locations or [])
    ]
    strategy = payload.expansion_strategy
    if strategy is None:
        if any(loc.get("is_mandatory") for loc in serialized_locations) or payload.target_state:
            strategy = "MANDATORY_TARGET_LOCATION"
        else:
            strategy = "DISCOVER_BEST_MARKETS"

    mandatory_locs = [loc for loc in serialized_locations if loc.get("is_mandatory")]
    effective_state = payload.target_state
    effective_city = payload.target_city

    if strategy == "DISCOVER_BEST_MARKETS":
        # Strategy A (Discover Best Markets) must never inherit stale/mandatory Strategy B targets.
        serialized_locations = [
            {**loc, "is_mandatory": False}
            for loc in serialized_locations
            if not loc.get("is_mandatory")
        ]
        effective_state = None
        effective_city = None
    else:
        if not effective_state and mandatory_locs:
            effective_state = (
                mandatory_locs[0].get("state")
                or mandatory_locs[0].get("city")
                or mandatory_locs[0].get("country")
            )
            effective_city = effective_city or mandatory_locs[0].get("city")
        elif not effective_state and serialized_locations and strategy == "MANDATORY_TARGET_LOCATION":
            effective_state = (
                serialized_locations[0].get("state")
                or serialized_locations[0].get("city")
                or serialized_locations[0].get("country")
            )
            effective_city = effective_city or serialized_locations[0].get("city")
            serialized_locations[0]["is_mandatory"] = True

    if strategy == "MANDATORY_TARGET_LOCATION" and not effective_state and not serialized_locations:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Mandatory target location strategy requires a target_state or selected location.",
        )

    # Create job record
    try:
        job = job_service.create_job(db=db, product_id=payload.product_id, owner_id=current_user.id)
    except ProductNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except JobPersistenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create pipeline job.",
        ) from exc

    # Persist strategy, locations, and readable run metadata so nodes/UI can read it
    meta = dict(job.pipeline_metadata or {})
    meta["expansion_strategy"] = strategy
    meta["allow_ai_discovery"] = bool(payload.allow_ai_discovery)
    meta["product_name"] = (product.name or "Product").strip()
    if effective_state:
        meta["target_state"] = effective_state
    if effective_city:
        meta["target_city"] = effective_city
    if serialized_locations:
        meta["selected_locations"] = serialized_locations
    job.expansion_strategy = strategy
    job.selected_locations = serialized_locations or None
    job.pipeline_metadata = meta
    db.commit()
    db.refresh(job)

    disp_name, pname, strat_label = job_service.resolve_job_display_name(db, job)
    meta = dict(job.pipeline_metadata or {})
    meta["display_name"] = disp_name
    job.pipeline_metadata = meta
    db.commit()

    # Enqueue background task
    task_id = _enqueue_pipeline(str(job.id))

    return PipelineCreateResponse(
        job_id=job.id,
        product_id=job.product_id,
        product_name=pname,
        display_name=disp_name,
        strategy_label=strat_label,
        status=job.status,
        message="Pipeline job created and queued for execution.",
        task_id=task_id,
        expansion_strategy=strategy,
    )


@router.get(
    "/{job_id}/status",
    response_model=PipelineStatusResponse,
    summary="Get pipeline job status and agent progress",
)
def get_pipeline_status(
    job_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineStatusResponse:
    job = _get_job_or_404(db, job_id)
    ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")
    agent_summary = _build_agent_summary(db, job_id)
    disp_name, pname, strat_label = job_service.resolve_job_display_name(db, job)

    return PipelineStatusResponse(
        job_id=job.id,
        product_id=job.product_id,
        product_name=pname,
        display_name=disp_name,
        strategy_label=strat_label,
        status=job.status,
        current_stage=job.current_stage,
        started_at=job.started_at,
        finished_at=job.finished_at,
        error_message=job.error_message,
        expansion_strategy=job.expansion_strategy,
        selected_locations=job.selected_locations,
        pipeline_metadata=job.pipeline_metadata,
        created_at=job.created_at,
        updated_at=job.updated_at,
        agent_summary=agent_summary,
    )


@router.get(
    "/{job_id}/results",
    response_model=PipelineResultsResponse,
    summary="Retrieve all agent outputs for a pipeline job",
)
def get_pipeline_results(
    job_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineResultsResponse:
    job = _get_job_or_404(db, job_id)  # 404 guard
    ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")

    rows = (
        db.query(AgentOutput)
        .filter(AgentOutput.job_id == job_id)
        .order_by(AgentOutput.created_at)
        .all()
    )

    agents = []
    for row in rows:
        is_skipped = bool((row.execution_metadata or {}).get("skipped"))
        agents.append(
            AgentOutputSummary(
                output_id=row.id,
                agent_name=row.agent_name,
                status="SKIPPED" if is_skipped else row.status,
                confidence=row.confidence,
                created_at=row.created_at,
                has_data=row.output_data is not None,
                is_skipped=is_skipped,
                output_data=row.output_data,
                rationale=row.rationale,
                error_message=row.error_message,
            )
        )

    disp_name, pname, strat_label = job_service.resolve_job_display_name(db, job)
    return PipelineResultsResponse(
        job_id=job_id,
        display_name=disp_name,
        product_name=pname,
        strategy_label=strat_label,
        total_outputs=len(agents),
        agents=agents,
    )


@router.post(
    "/{job_id}/rerun",
    response_model=PipelineCreateResponse,
    summary="Request a scoped rerun of specific agents (and their downstream dependents)",
)
def rerun_pipeline(
    job_id: UUID = Path(...),
    payload: RerunRequest = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineCreateResponse:
    job = _get_job_or_404(db, job_id)
    ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")

    if job.status == JobStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pipeline is currently running. Wait for it to finish before requesting a rerun.",
        )

    # Validate and compute rerun scope
    meta = job.pipeline_metadata or {}
    previously_completed: List[str] = meta.get("completed_agents", [])

    try:
        scope = compute_rerun_scope(
            payload.agents,
            include_downstream=payload.include_downstream,
            completed_agents=previously_completed,
        )
    except OrchestrationValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    # Reset job to PENDING so it transitions to RUNNING in the task
    job.status = JobStatus.PENDING
    job.current_stage = "pending"
    job.error_message = None
    job.finished_at = None
    db.commit()

    task_id = _enqueue_pipeline(
        str(job.id),
        active_agents=scope,
        execution_mode="rerun",
    )

    disp_name, pname, strat_label = job_service.resolve_job_display_name(db, job)
    return PipelineCreateResponse(
        job_id=job.id,
        product_id=job.product_id,
        product_name=pname,
        display_name=disp_name,
        strategy_label=strat_label,
        status=JobStatus.PENDING,
        message=f"Rerun queued for agents: {', '.join(scope)}",
        task_id=task_id,
    )


@router.post(
    "/{job_id}/retry",
    response_model=PipelineCreateResponse,
    summary="Retry a failed pipeline job from the beginning",
)
def retry_pipeline(
    job_id: UUID = Path(...),
    payload: RetryRequest = Body(default=RetryRequest()),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineCreateResponse:
    job = _get_job_or_404(db, job_id)
    ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")

    if not payload.force and job.status not in (JobStatus.FAILED, JobStatus.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job is in status '{job.status.value}'. Only FAILED or CANCELLED jobs can be retried. Use force=true to override.",
        )

    if job.status == JobStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pipeline is currently running.",
        )

    # Reset job
    job.status = JobStatus.PENDING
    job.current_stage = "pending"
    job.error_message = None
    job.finished_at = None
    meta = dict(job.pipeline_metadata or {})
    for key in ("completed_agents", "failed_agents", "skipped_agents", "agent_errors", "execution_metadata"):
        meta.pop(key, None)
    job.pipeline_metadata = meta
    db.commit()

    task_id = _enqueue_pipeline(str(job.id), execution_mode="retry")

    disp_name, pname, strat_label = job_service.resolve_job_display_name(db, job)
    return PipelineCreateResponse(
        job_id=job.id,
        product_id=job.product_id,
        product_name=pname,
        display_name=disp_name,
        strategy_label=strat_label,
        status=JobStatus.PENDING,
        message="Pipeline retry queued.",
        task_id=task_id,
    )


@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Cancel / abandon a pipeline job",
)
def cancel_pipeline(
    job_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    job = _get_job_or_404(db, job_id)
    ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")

    if job.status == JobStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot cancel a completed pipeline.",
        )

    job.status = JobStatus.CANCELLED
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
