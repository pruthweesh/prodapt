"""Service layer for PipelineJob creation, status retrieval, and human-readable run naming."""

from __future__ import annotations

import logging
from datetime import timezone
from typing import Dict, Iterable, Optional, Tuple
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..models import JobStatus, PipelineJob, Product

logger = logging.getLogger(__name__)

STRATEGY_DISPLAY_LABELS: Dict[str, str] = {
    "DISCOVER_BEST_MARKETS": "Discover Best Markets",
    "MANDATORY_TARGET_LOCATION": "Mandatory Target",
}


def format_strategy_label(strategy: Optional[str]) -> str:
    """Convert an internal expansion strategy key into a readable business label."""
    if not strategy:
        return "Market Expansion"
    norm = str(strategy).strip().upper()
    if norm in STRATEGY_DISPLAY_LABELS:
        return STRATEGY_DISPLAY_LABELS[norm]
    return str(strategy).replace("_", " ").strip().title()


def _format_run_timestamp(dt: object) -> str:
    if dt is None:
        return ""
    try:
        tz_dt = dt.astimezone(timezone.utc) if getattr(dt, "tzinfo", None) else dt
        return tz_dt.strftime("%b %d, %H:%M")
    except Exception:
        return ""


def resolve_jobs_display_metadata(
    db: Session,
    jobs: Iterable[PipelineJob],
) -> Dict[UUID, Tuple[str, str, str]]:
    """Resolve (display_name, product_name, strategy_label) for multiple jobs without N+1 queries."""
    job_list = list(jobs)
    if not job_list:
        return {}

    product_ids = {j.product_id for j in job_list if j.product_id is not None}
    products_by_id: Dict[UUID, str] = {}
    if product_ids:
        for pid, pname in db.query(Product.id, Product.name).filter(Product.id.in_(product_ids)).all():
            products_by_id[pid] = (pname or "Product").strip()

    # Load all sibling jobs for those products so duplicate (product, strategy) runs get dates/sequence
    all_siblings = (
        db.query(
            PipelineJob.id,
            PipelineJob.product_id,
            PipelineJob.expansion_strategy,
            PipelineJob.pipeline_metadata,
            PipelineJob.created_at,
        )
        .filter(PipelineJob.product_id.in_(product_ids))
        .order_by(PipelineJob.created_at.asc(), PipelineJob.id.asc())
        .all()
        if product_ids
        else []
    )

    grouped: Dict[Tuple[UUID, str], list] = {}
    for row in all_siblings:
        rmeta = row.pipeline_metadata if isinstance(row.pipeline_metadata, dict) else {}
        strat = (row.expansion_strategy or rmeta.get("expansion_strategy") or "DEFAULT").upper()
        grouped.setdefault((row.product_id, strat), []).append(row)

    out: Dict[UUID, Tuple[str, str, str]] = {}
    for job in job_list:
        meta = job.pipeline_metadata if isinstance(job.pipeline_metadata, dict) else {}
        prod_name = (
            products_by_id.get(job.product_id)
            or str(meta.get("product_name") or "").strip()
            or "Product"
        )
        eff_strat = job.expansion_strategy or meta.get("expansion_strategy")
        strat_label = format_strategy_label(eff_strat)
        base_name = f"{prod_name} — {strat_label}"

        key = (job.product_id, (eff_strat or "DEFAULT").upper())
        siblings = grouped.get(key, [])
        if len(siblings) > 1:
            stamp = _format_run_timestamp(job.created_at)
            # Disambiguate identical minute timestamps cleanly with short sequence number
            same_min = [
                s
                for s in siblings
                if _format_run_timestamp(s.created_at) == stamp
            ]
            if len(same_min) > 1:
                seq = next((i + 1 for i, s in enumerate(siblings) if s.id == job.id), 1)
                display_name = f"{base_name} — {stamp} (#{seq})" if stamp else f"{base_name} — Run #{seq}"
            elif stamp:
                display_name = f"{base_name} — {stamp}"
            else:
                seq = next((i + 1 for i, s in enumerate(siblings) if s.id == job.id), 1)
                display_name = f"{base_name} — Run #{seq}"
        else:
            display_name = base_name

        out[job.id] = (display_name, prod_name, strat_label)
    return out


def resolve_job_display_name(
    db: Session,
    job: PipelineJob,
) -> Tuple[str, str, str]:
    """Return (display_name, product_name, strategy_label) for a single PipelineJob."""
    res = resolve_jobs_display_metadata(db, [job]).get(job.id)
    if res is not None:
        return res
    meta = job.pipeline_metadata if isinstance(job.pipeline_metadata, dict) else {}
    prod_name = str(meta.get("product_name") or "Product").strip()
    strat_label = format_strategy_label(job.expansion_strategy or meta.get("expansion_strategy"))
    return f"{prod_name} — {strat_label}", prod_name, strat_label


class JobServiceError(RuntimeError):
    """Base domain exception for job service operations."""


class ProductNotFoundError(JobServiceError):
    """Raised when a referenced product does not exist."""


class JobNotFoundError(JobServiceError):
    """Raised when a requested pipeline job does not exist."""


class JobPersistenceError(JobServiceError):
    """Raised when persisting a pipeline job fails."""


def create_job(db: Session, product_id: UUID, *, owner_id: UUID | None = None) -> PipelineJob:
    """Validate product existence and persist a new PENDING PipelineJob using the caller's session."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise ProductNotFoundError(f"Product {product_id} not found")

    job = PipelineJob(
        product_id=product_id,
        owner_id=owner_id if owner_id is not None else product.owner_id,
        status=JobStatus.PENDING,
        pipeline_metadata={"product_name": (product.name or "Product").strip()},
    )
    try:
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error while creating PipelineJob for product %s", product_id)
        raise JobPersistenceError("Failed to persist pipeline job.") from exc


def get_job(db: Session, job_id: UUID) -> PipelineJob:
    """Retrieve a PipelineJob by ID or raise JobNotFoundError."""
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found")
    return job
