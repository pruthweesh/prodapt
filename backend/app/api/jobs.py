"""Jobs API router with authentication and strict ownership enforcement."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import PipelineJob, Product
from ..models.user import User
from ..schemas.job import JobCreate, JobRead, JobStatusRead
from ..services import job_service
from ..services.auth_service import ensure_resource_owner, get_current_user
from ..services.job_service import JobNotFoundError, JobPersistenceError, ProductNotFoundError

router = APIRouter(tags=["jobs"])


@router.get("/", response_model=list[JobStatusRead])
def list_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(PipelineJob)
        .filter(PipelineJob.owner_id == current_user.id)
        .order_by(PipelineJob.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    labels = job_service.resolve_jobs_display_metadata(db, rows)
    result = []
    for job in rows:
        disp, pname, slabel = labels.get(job.id, (None, None, None))
        result.append(
            JobStatusRead(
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
                pipeline_metadata=job.pipeline_metadata,
                created_at=job.created_at,
                updated_at=job.updated_at,
            )
        )
    return result


@router.post("/", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {payload.product_id} not found",
        )
    ensure_resource_owner(product.owner_id, current_user, resource_label="Product")

    try:
        job = job_service.create_job(db=db, product_id=payload.product_id, owner_id=current_user.id)
    except ProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except JobPersistenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create pipeline job.",
        ) from exc

    disp, pname, slabel = job_service.resolve_job_display_name(db, job)
    return JobRead(
        job_id=job.id,
        product_id=job.product_id,
        product_name=pname,
        display_name=disp,
        strategy_label=slabel,
        status=job.status,
        created_at=job.created_at,
    )


@router.get("/{job_id}/status", response_model=JobStatusRead)
def get_job_status(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        job = job_service.get_job(db=db, job_id=job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")

    return JobStatusRead(
        job_id=job.id,
        product_id=job.product_id,
        status=job.status,
        current_stage=job.current_stage,
        started_at=job.started_at,
        finished_at=job.finished_at,
        error_message=job.error_message,
        pipeline_metadata=job.pipeline_metadata,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
