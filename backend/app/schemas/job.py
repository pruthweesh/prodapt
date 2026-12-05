"""Pydantic v2 schemas for PipelineJob API endpoints."""

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ..models.pipeline_job import JobStatus


class JobCreate(BaseModel):
    product_id: UUID


class JobRead(BaseModel):
    job_id: UUID
    product_id: UUID
    product_name: Optional[str] = None
    display_name: Optional[str] = None
    strategy_label: Optional[str] = None
    status: JobStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobStatusRead(BaseModel):
    job_id: UUID
    product_id: UUID
    product_name: Optional[str] = None
    display_name: Optional[str] = None
    strategy_label: Optional[str] = None
    status: JobStatus
    current_stage: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    pipeline_metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
