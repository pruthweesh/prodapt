"""Pydantic v2 request and response schemas for Phase 12 AI Copilot."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ..models.copilot_message import CopilotRole


class CopilotCitationItem(BaseModel):
    """Traceable source reference attached to an assistant message."""

    citation_id: Optional[UUID] = None
    chunk_id: Optional[UUID] = None
    citation_key: Optional[str] = None
    knowledge_type: Optional[str] = None
    source_title: str
    source_url: Optional[str] = None
    publisher: Optional[str] = None
    authority_category: Optional[str] = None
    quality_label: Optional[str] = None
    freshness_status: Optional[str] = None
    verification_state: Optional[str] = None
    retrieved_at: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    excerpt: Optional[str] = None


class CopilotSuggestedAction(BaseModel):
    """Non-destructive or confirmation-gated UI action suggested by the Copilot."""

    action_type: str
    label: str
    requires_confirmation: bool = False
    target_route: Optional[str] = None
    details: Optional[str] = None


class CopilotConversationCreateRequest(BaseModel):
    """Request to create a new Copilot conversation anchored to a product, job, or general chat."""

    product_id: Optional[UUID] = None
    job_id: Optional[UUID] = None
    allow_general: bool = Field(
        default=False,
        description="Allow creating a standalone conversational session without product_id or job_id.",
    )
    title: Optional[str] = Field(default=None, max_length=200)
    active_screen: Optional[str] = Field(default=None, max_length=100)
    target_location: Optional[str] = Field(default=None, max_length=120)


class CopilotConversationUpdateRequest(BaseModel):
    """Request to rename, archive/unarchive, or update screen focus on a conversation."""

    title: Optional[str] = Field(default=None, max_length=200)
    is_archived: Optional[bool] = None
    active_screen: Optional[str] = Field(default=None, max_length=100)
    target_location: Optional[str] = Field(default=None, max_length=120)


class CopilotMessageCreateRequest(BaseModel):
    """User message submission payload."""

    content: str = Field(..., description="User question or instruction for the Copilot.")
    client_request_id: Optional[str] = Field(
        default=None,
        max_length=128,
        description="Optional client-generated idempotency key to prevent duplicate turns on retry.",
    )
    active_screen: Optional[str] = Field(default=None, max_length=100)
    target_location: Optional[str] = Field(default=None, max_length=120)


class CopilotMessageResponse(BaseModel):
    """Serialized Copilot message with grounded metadata and citations."""

    id: UUID
    conversation_id: Optional[UUID] = None
    product_id: Optional[UUID] = None
    job_id: Optional[UUID] = None
    role: CopilotRole
    content: str
    answer_status: Optional[str] = None
    insufficient_evidence: bool = False
    evidence_summary: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    unavailable_info: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    citations: List[CopilotCitationItem] = Field(default_factory=list)
    suggested_actions: List[CopilotSuggestedAction] = Field(default_factory=list)
    tools_used: List[str] = Field(default_factory=list)
    intent: Optional[str] = None
    latency_ms: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CopilotTurnResponse(BaseModel):
    """Result of submitting a user message: persisted user + assistant turn."""

    conversation_id: UUID
    user_message: CopilotMessageResponse
    assistant_message: CopilotMessageResponse
    deduplicated: bool = False


class CopilotConversationResponse(BaseModel):
    """Summary metadata for a Copilot conversation."""

    id: UUID
    product_id: Optional[UUID] = None
    job_id: Optional[UUID] = None
    title: str
    is_archived: bool = False
    active_screen: Optional[str] = None
    target_location: Optional[str] = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CopilotConversationDetailResponse(CopilotConversationResponse):
    """Full conversation including ordered message history."""

    messages: List[CopilotMessageResponse] = Field(default_factory=list)


class CopilotConversationListResponse(BaseModel):
    """Paginated/filtered list of Copilot conversations."""

    conversations: List[CopilotConversationResponse]
    total: int


class CopilotMessageCitationsResponse(BaseModel):
    """Citations attached to a specific Copilot message."""

    message_id: UUID
    conversation_id: Optional[UUID] = None
    citations: List[CopilotCitationItem]
    total: int
