"""AI Copilot REST API endpoints – Phase 12 + Adaptive Streaming Upgrade."""

from __future__ import annotations

import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response, status
from fastapi.exceptions import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.user import User
from ..schemas.copilot import (
    CopilotConversationCreateRequest,
    CopilotConversationDetailResponse,
    CopilotConversationListResponse,
    CopilotConversationResponse,
    CopilotConversationUpdateRequest,
    CopilotMessageCitationsResponse,
    CopilotMessageCreateRequest,
    CopilotTurnResponse,
)
from ..services import copilot_service
from ..services.auth_service import get_current_user
from ..services.copilot_service import (
    CopilotContextError,
    CopilotNotFoundError,
    CopilotValidationError,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["copilot"])


def _handle_copilot_error(exc: Exception) -> HTTPException:
    if isinstance(exc, CopilotNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, CopilotValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, CopilotContextError):
        msg = str(exc)
        if "archived" in msg.lower():
            return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
        if "does not belong" in msg.lower():
            return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=msg)
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=msg)
    logger.exception("Unexpected Copilot API error")
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An unexpected error occurred while processing the Copilot request.",
    )


@router.post(
    "/conversations",
    response_model=CopilotConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new AI Copilot conversation",
)
def create_conversation(
    payload: CopilotConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CopilotConversationResponse:
    try:
        return copilot_service.create_conversation(db, payload, owner_id=current_user.id)
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc


@router.get(
    "/conversations",
    response_model=CopilotConversationListResponse,
    summary="List Copilot conversations filtered by product or pipeline job",
)
def list_conversations(
    product_id: Optional[UUID] = Query(default=None),
    job_id: Optional[UUID] = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CopilotConversationListResponse:
    return copilot_service.list_conversations(
        db,
        owner_id=current_user.id,
        product_id=product_id,
        job_id=job_id,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=CopilotConversationDetailResponse,
    summary="Retrieve a Copilot conversation and its ordered message history",
)
def get_conversation(
    conversation_id: UUID = Path(...),
    product_id: Optional[UUID] = Query(default=None),
    job_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CopilotConversationDetailResponse:
    try:
        return copilot_service.get_conversation(
            db,
            conversation_id,
            owner_id=current_user.id,
            product_id=product_id,
            job_id=job_id,
        )
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc


@router.patch(
    "/conversations/{conversation_id}",
    response_model=CopilotConversationResponse,
    summary="Rename, archive, or update context focus on a Copilot conversation",
)
def update_conversation(
    payload: CopilotConversationUpdateRequest,
    conversation_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CopilotConversationResponse:
    try:
        return copilot_service.update_conversation(
            db, conversation_id, payload, owner_id=current_user.id
        )
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a Copilot conversation and its messages",
)
def delete_conversation(
    conversation_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    try:
        copilot_service.delete_conversation(db, conversation_id, owner_id=current_user.id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=CopilotTurnResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Send a user message and receive a Copilot response",
)
def send_message(
    payload: CopilotMessageCreateRequest,
    conversation_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CopilotTurnResponse:
    try:
        return copilot_service.send_message(
            db, conversation_id, payload, owner_id=current_user.id
        )
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc


@router.post(
    "/conversations/{conversation_id}/messages/stream",
    summary="Send a user message and stream the Copilot response over Server-Sent Events (SSE)",
)
def stream_message(
    payload: CopilotMessageCreateRequest,
    conversation_id: UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    try:
        event_stream = copilot_service.prepare_and_stream_message(
            db, conversation_id, payload, owner_id=current_user.id
        )
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc

    return StreamingResponse(
        event_stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/messages/{message_id}/citations",
    response_model=CopilotMessageCitationsResponse,
    summary="Retrieve citations attached to a specific Copilot message",
)
def get_message_citations(
    message_id: UUID = Path(...),
    product_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CopilotMessageCitationsResponse:
    try:
        return copilot_service.get_message_citations(
            db, message_id, product_id=product_id, owner_id=current_user.id
        )
    except Exception as exc:
        raise _handle_copilot_error(exc) from exc
