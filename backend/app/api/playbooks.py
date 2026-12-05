"""Expansion Playbook and PDF Export API endpoints – Phase 11."""

from __future__ import annotations

import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.pipeline_job import PipelineJob
from ..models.user import User
from ..schemas.playbook import (
    PlaybookGenerateRequest,
    PlaybookListResponse,
    PlaybookPdfExportResponse,
    PlaybookResponse,
)
from ..services import playbook_pdf_service, playbook_service
from ..services.auth_service import ensure_resource_owner, get_current_user
from ..services.playbook_pdf_service import PlaybookPdfError
from ..services.playbook_service import (
    PlaybookIncompletePipelineError,
    PlaybookNotFoundError,
    PlaybookOwnershipError,
    PlaybookValidationError,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["playbooks"])


def _handle_playbook_error(exc: Exception) -> HTTPException:
    if isinstance(exc, PlaybookNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, PlaybookOwnershipError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, PlaybookIncompletePipelineError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, PlaybookValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, PlaybookPdfError):
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate or retrieve the playbook PDF.",
        )
    logger.exception("Unexpected playbook API error")
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An unexpected error occurred while processing the playbook request.",
    )


@router.get(
    "/",
    response_model=PlaybookListResponse,
    summary="List Expansion Playbooks for a product or pipeline job",
)
def list_playbooks(
    product_id: Optional[UUID] = Query(default=None),
    job_id: Optional[UUID] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybookListResponse:
    return playbook_service.list_playbooks(
        db,
        owner_id=current_user.id,
        product_id=product_id,
        job_id=job_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/pipelines/{job_id}/generate",
    response_model=PlaybookResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate an Expansion Playbook from a completed pipeline job",
)
def generate_playbook(
    job_id: UUID = Path(...),
    payload: PlaybookGenerateRequest = Body(default=PlaybookGenerateRequest()),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybookResponse:
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
    if job is not None:
        ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")
    try:
        return playbook_service.generate_playbook_for_job(
            db,
            job_id,
            allow_partial=payload.allow_partial,
            regenerate=payload.regenerate,
            product_id=payload.product_id,
        )
    except Exception as exc:
        raise _handle_playbook_error(exc) from exc


@router.get(
    "/pipelines/{job_id}",
    response_model=PlaybookResponse,
    summary="Retrieve the Expansion Playbook for a pipeline job",
)
def get_playbook_for_pipeline(
    job_id: UUID = Path(...),
    product_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybookResponse:
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
    if job is not None:
        ensure_resource_owner(job.owner_id, current_user, resource_label="Expansion playbook")
    try:
        return playbook_service.get_playbook_by_job_id(db, job_id, product_id=product_id)
    except Exception as exc:
        raise _handle_playbook_error(exc) from exc


@router.get(
    "/{playbook_id}",
    response_model=PlaybookResponse,
    summary="Retrieve an Expansion Playbook by ID",
)
def get_playbook(
    playbook_id: UUID = Path(...),
    product_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybookResponse:
    try:
        pb = playbook_service.get_playbook_by_id(db, playbook_id, product_id=product_id)
    except Exception as exc:
        raise _handle_playbook_error(exc) from exc
    job = db.query(PipelineJob).filter(PipelineJob.id == pb.job_id).first()
    ensure_resource_owner(job.owner_id if job else None, current_user, resource_label="Expansion playbook")
    return pb


@router.post(
    "/{playbook_id}/regenerate",
    response_model=PlaybookResponse,
    summary="Regenerate an existing Expansion Playbook from latest persisted outputs",
)
def regenerate_playbook(
    playbook_id: UUID = Path(...),
    payload: PlaybookGenerateRequest = Body(default=PlaybookGenerateRequest(regenerate=True)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybookResponse:
    try:
        existing = playbook_service.get_playbook_by_id(
            db, playbook_id, product_id=payload.product_id
        )
        job = db.query(PipelineJob).filter(PipelineJob.id == existing.job_id).first()
        ensure_resource_owner(job.owner_id if job else None, current_user, resource_label="Expansion playbook")
        return playbook_service.generate_playbook_for_job(
            db,
            existing.job_id,
            allow_partial=payload.allow_partial,
            regenerate=True,
            product_id=payload.product_id,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _handle_playbook_error(exc) from exc


@router.post(
    "/{playbook_id}/export/pdf",
    response_model=PlaybookPdfExportResponse,
    summary="Export an Expansion Playbook to an A4 PDF document",
)
def export_playbook_pdf(
    playbook_id: UUID = Path(...),
    product_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybookPdfExportResponse:
    try:
        playbook = playbook_service.get_playbook_by_id(db, playbook_id, product_id=product_id)
        job = db.query(PipelineJob).filter(PipelineJob.id == playbook.job_id).first()
        ensure_resource_owner(job.owner_id if job else None, current_user, resource_label="Expansion playbook")
        filename, _, size_bytes, font_limitations = playbook_pdf_service.export_playbook_pdf(
            db, playbook_id, product_id=product_id
        )
        return PlaybookPdfExportResponse(
            playbook_id=playbook.playbook_id,
            job_id=playbook.job_id,
            product_id=playbook.product_id,
            filename=filename,
            size_bytes=size_bytes,
            download_url=f"/api/playbooks/{playbook.playbook_id}/pdf",
            font_limitations=font_limitations,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _handle_playbook_error(exc) from exc


@router.get(
    "/{playbook_id}/pdf",
    summary="Download the generated PDF for an Expansion Playbook",
)
def download_playbook_pdf(
    playbook_id: UUID = Path(...),
    product_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    try:
        playbook = playbook_service.get_playbook_by_id(db, playbook_id, product_id=product_id)
        job = db.query(PipelineJob).filter(PipelineJob.id == playbook.job_id).first()
        ensure_resource_owner(job.owner_id if job else None, current_user, resource_label="Expansion playbook")
        filename, file_path = playbook_pdf_service.get_playbook_pdf_file(
            db, playbook_id, product_id=product_id
        )
        return FileResponse(
            path=str(file_path),
            media_type="application/pdf",
            filename=filename,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _handle_playbook_error(exc) from exc
