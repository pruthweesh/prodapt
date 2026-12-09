"""Pydantic v2 schemas for Phase 11 Expansion Playbook & PDF Export."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PlaybookCompletionStatus(str, Enum):
    COMPLETE = "COMPLETE"
    COMPLETE_WITH_LIMITATIONS = "COMPLETE_WITH_LIMITATIONS"
    PARTIAL = "PARTIAL"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    BLOCKED = "BLOCKED"


class SectionStatus(str, Enum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    UNAVAILABLE = "UNAVAILABLE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class PlaybookClaimType(str, Enum):
    FACT = "FACT"
    RECOMMENDATION = "RECOMMENDATION"
    ASSUMPTION = "ASSUMPTION"
    ILLUSTRATIVE_SCENARIO = "ILLUSTRATIVE_SCENARIO"


class PlaybookCitationItem(BaseModel):
    citation_key: str
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    publisher: Optional[str] = None
    publication_date: Optional[str] = None
    source_type: Optional[str] = None
    authority_category: Optional[str] = None
    quality_label: Optional[str] = None
    freshness_status: Optional[str] = None
    verification_state: Optional[str] = None
    retrieved_at: Optional[str] = None
    country: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)
    agent_sources: List[str] = Field(default_factory=list)


class PlaybookItem(BaseModel):
    label: str
    value: str
    claim_type: PlaybookClaimType = PlaybookClaimType.FACT
    confidence: Optional[str] = None
    provenance: Optional[str] = None
    human_review_required: bool = False
    citation_keys: List[str] = Field(default_factory=list)
    note: Optional[str] = None


class PlaybookTable(BaseModel):
    title: str
    columns: List[str]
    rows: List[List[str]]
    is_illustrative: bool = False


class PlaybookSection(BaseModel):
    section_number: int = Field(..., ge=1, le=17)
    section_key: str
    title: str
    status: SectionStatus
    summary: str
    source_agents: List[str] = Field(default_factory=list)
    items: List[PlaybookItem] = Field(default_factory=list)
    tables: List[PlaybookTable] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    missing_data_notes: List[str] = Field(default_factory=list)
    human_review_required: bool = False


class PlaybookGenerateRequest(BaseModel):
    allow_partial: bool = Field(
        default=False,
        description="Allow generating a PARTIAL playbook from a FAILED pipeline that has partial agent outputs.",
    )
    regenerate: bool = Field(
        default=False,
        description="Regenerate an existing playbook from current persisted agent outputs.",
    )
    product_id: Optional[UUID] = Field(
        default=None,
        description="Optional ownership check ensuring the job belongs to this product.",
    )


class PlaybookResponse(BaseModel):
    playbook_id: UUID
    job_id: UUID
    product_id: UUID
    product_name: str
    run_display_name: Optional[str] = None
    target_location: Optional[str] = None
    title: str
    completion_status: PlaybookCompletionStatus
    version: int
    generated_at: datetime
    has_pdf: bool = False
    pdf_filename: Optional[str] = None
    available_agents: List[str] = Field(default_factory=list)
    missing_agents: List[str] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)
    human_review_required: bool = False
    human_review_reasons: List[str] = Field(default_factory=list)
    executive_metrics: Dict[str, Any] = Field(default_factory=dict)
    agent_provenance: Dict[str, Any] = Field(default_factory=dict)
    source_quality_summary: Dict[str, Any] = Field(default_factory=dict)
    quality_gate: Dict[str, Any] = Field(default_factory=dict)
    sections: List[PlaybookSection] = Field(default_factory=list)
    citations: List[PlaybookCitationItem] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class PlaybookSummaryItem(BaseModel):
    playbook_id: UUID
    job_id: UUID
    product_id: UUID
    product_name: str
    run_display_name: Optional[str] = None
    target_location: Optional[str] = None
    title: str
    completion_status: PlaybookCompletionStatus
    version: int
    has_pdf: bool = False
    pdf_filename: Optional[str] = None
    missing_sections_count: int = 0
    human_review_required: bool = False
    generated_at: datetime


class PlaybookListResponse(BaseModel):
    total: int
    playbooks: List[PlaybookSummaryItem] = Field(default_factory=list)


class PlaybookPdfExportResponse(BaseModel):
    playbook_id: UUID
    job_id: UUID
    product_id: UUID
    filename: str
    content_type: str = "application/pdf"
    size_bytes: int
    download_url: str
    font_limitations: List[str] = Field(default_factory=list)
