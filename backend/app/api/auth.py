"""Authentication, user profile, password recovery, and persisted user settings endpoints."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ..config.config import settings
from ..database import get_db
from ..models.user import User
from ..schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    ContactInquiryRequest,
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordRequest,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRead,
    UserRegisterRequest,
    UserSettingsRead,
    UserSettingsUpdateRequest,
)
from ..services import auth_service
from ..services.auth_service import (
    AuthConflictError,
    AuthError,
    AuthInvalidCredentialsError,
    AuthTokenError,
    attach_auth_cookies,
    clear_auth_cookies,
    get_current_user,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["auth"])
public_router = APIRouter(tags=["public"])


@router.post("/register", response_model=AuthSessionResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    try:
        user, user_settings, access_token, refresh_token = auth_service.register_user(
            db,
            payload,
            user_agent=request.headers.get("User-Agent"),
        )
    except AuthConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    attach_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return AuthSessionResponse(
        user=UserRead.model_validate(user),
        settings=UserSettingsRead.model_validate(user_settings),
        message="Account created successfully.",
    )


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    try:
        user, user_settings, access_token, refresh_token = auth_service.authenticate_user(
            db,
            payload,
            user_agent=request.headers.get("User-Agent"),
        )
    except AuthInvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    attach_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return AuthSessionResponse(
        user=UserRead.model_validate(user),
        settings=UserSettingsRead.model_validate(user_settings),
        message="Signed in successfully.",
    )


@router.post("/refresh", response_model=AuthSessionResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    raw_refresh = request.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
    try:
        user, user_settings, access_token, refresh_token = auth_service.refresh_user_session(
            db,
            raw_refresh,
            user_agent=request.headers.get("User-Agent"),
        )
    except AuthTokenError as exc:
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    attach_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)
    return AuthSessionResponse(
        user=UserRead.model_validate(user),
        settings=UserSettingsRead.model_validate(user_settings),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    auth_service.revoke_session_for_request(db, request)
    clear_auth_cookies(response)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=AuthSessionResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_settings = auth_service.get_or_create_user_settings(db, current_user.id)
    return AuthSessionResponse(
        user=UserRead.model_validate(current_user),
        settings=UserSettingsRead.model_validate(user_settings),
    )


@router.patch("/me", response_model=AuthSessionResponse)
def update_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        updated = auth_service.update_user_profile(db, current_user, payload)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    user_settings = auth_service.get_or_create_user_settings(db, updated.id)
    return AuthSessionResponse(
        user=UserRead.model_validate(updated),
        settings=UserSettingsRead.model_validate(user_settings),
        message="Profile updated.",
    )


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sid = None
    raw_access = auth_service._extract_access_token_from_request(request)
    if raw_access:
        try:
            sid = UUID(str(auth_service.decode_access_token(raw_access)["sid"]))
        except Exception:
            sid = None
    try:
        auth_service.change_user_password(db, current_user, payload, current_session_id=sid)
    except AuthInvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MessageResponse(message="Password changed successfully.")


@router.get("/settings", response_model=UserSettingsRead)
def get_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return auth_service.get_or_create_user_settings(db, current_user.id)


@router.patch("/settings", response_model=UserSettingsRead)
def patch_settings(
    payload: UserSettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return auth_service.update_user_settings(db, current_user.id, payload)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    raw_token = auth_service.create_password_reset_token(db, payload.email)
    # Never expose raw reset tokens in API responses or logs.
    if raw_token is not None:
        if settings.SMTP_HOST:
            logger.info("Password reset request queued for SMTP delivery.")
        else:
            logger.info(
                "Password reset token persisted in database (SMTP_HOST not configured for external delivery)."
            )
    return MessageResponse(
        message="If an account exists for that email address, password reset instructions have been prepared."
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    try:
        auth_service.reset_password_with_token(
            db,
            token=payload.token,
            new_password=payload.new_password,
        )
    except AuthTokenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MessageResponse(message="Your password has been reset. You may now sign in.")


@public_router.post("/contact", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
def submit_contact_inquiry(payload: ContactInquiryRequest):
    logger.info("Received contact inquiry topic=%s", payload.topic[:60])
    return MessageResponse(
        message="Thank you — your message has been received and logged for follow-up."
    )
