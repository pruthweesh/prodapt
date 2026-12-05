"""Authentication, session management, password recovery, and ownership service."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config.config import settings
from ..database import get_db
from ..models.password_reset_token import PasswordResetToken
from ..models.user import User
from ..models.user_session import UserSession
from ..models.user_settings import UserSettings
from ..schemas.auth import (
    ChangePasswordRequest,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserSettingsUpdateRequest,
)

logger = logging.getLogger(__name__)

# Ephemeral per-process fallback used ONLY in non-production when AUTH_SECRET_KEY is not configured.
_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(48)
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1


class AuthError(Exception):
    """Base domain error for authentication service operations."""


class AuthConflictError(AuthError):
    """Raised when registering a duplicate email."""


class AuthInvalidCredentialsError(AuthError):
    """Raised on wrong email/password or inactive account."""


class AuthTokenError(AuthError):
    """Raised when a session or reset token is missing, invalid, expired, or used."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_jwt_secret() -> str:
    if settings.AUTH_SECRET_KEY is not None:
        val = settings.AUTH_SECRET_KEY.get_secret_value().strip()
        if val:
            return val
    if settings.ENVIRONMENT.strip().lower() == "production":
        raise RuntimeError("AUTH_SECRET_KEY must be configured in production.")
    return _DEV_EPHEMERAL_SECRET


def hash_password(password: str) -> str:
    """Hash a password using salted OpenSSL scrypt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=64,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored scrypt hash in constant time."""
    try:
        scheme, n_str, r_str, p_str, salt_hex, digest_hex = stored_hash.split("$", 5)
        if scheme != "scrypt":
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n_str),
            r=int(r_str),
            p=int(p_str),
            dklen=64,
        )
        return hmac.compare_digest(derived.hex(), digest_hex)
    except Exception:
        return False


def _hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(*, user_id: UUID, session_id: UUID) -> str:
    now = _utcnow()
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm="HS256")


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, _get_jwt_secret(), algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise AuthTokenError("Invalid or expired authentication session.") from exc
    if payload.get("type") != "access" or not payload.get("sub"):
        raise AuthTokenError("Invalid authentication token payload.")
    return payload


def _cookie_secure_flag() -> bool:
    if settings.AUTH_COOKIE_SECURE is not None:
        return settings.AUTH_COOKIE_SECURE
    return settings.ENVIRONMENT.strip().lower() == "production"


def attach_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
) -> None:
    secure = _cookie_secure_flag()
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=settings.AUTH_REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth",
    )


def clear_auth_cookies(response: Response) -> None:
    secure = _cookie_secure_flag()
    response.delete_cookie(
        key=settings.AUTH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=secure,
        samesite="lax",
    )
    response.delete_cookie(
        key=settings.AUTH_REFRESH_COOKIE_NAME,
        path="/api/auth",
        httponly=True,
        secure=secure,
        samesite="lax",
    )


def get_or_create_user_settings(db: Session, user_id: UUID) -> UserSettings:
    row = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if row is None:
        row = UserSettings(user_id=user_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _issue_session_tokens(
    db: Session,
    *,
    user: User,
    user_agent: Optional[str] = None,
) -> Tuple[str, str, UserSession]:
    raw_refresh = secrets.token_urlsafe(48)
    session_row = UserSession(
        user_id=user.id,
        refresh_token_hash=_hash_opaque_token(raw_refresh),
        user_agent=(user_agent or "")[:255] or None,
        expires_at=_utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session_row)
    db.commit()
    db.refresh(session_row)
    access_token = create_access_token(user_id=user.id, session_id=session_row.id)
    return access_token, raw_refresh, session_row


def register_user(
    db: Session,
    payload: UserRegisterRequest,
    *,
    user_agent: Optional[str] = None,
) -> Tuple[User, UserSettings, str, str]:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise AuthConflictError("An account with this email already exists.")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        company_name=payload.company_name.strip() if payload.company_name else None,
        job_title=payload.job_title.strip() if payload.job_title else None,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_verified=False,
        last_login_at=_utcnow(),
    )
    try:
        db.add(user)
        db.flush()
        user_settings = UserSettings(user_id=user.id)
        db.add(user_settings)
        db.commit()
        db.refresh(user)
        db.refresh(user_settings)
    except IntegrityError as exc:
        db.rollback()
        raise AuthConflictError("An account with this email already exists.") from exc

    access_token, refresh_token, _ = _issue_session_tokens(db, user=user, user_agent=user_agent)
    return user, user_settings, access_token, refresh_token


def authenticate_user(
    db: Session,
    payload: UserLoginRequest,
    *,
    user_agent: Optional[str] = None,
) -> Tuple[User, UserSettings, str, str]:
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AuthInvalidCredentialsError("Invalid email or password.")
    if not user.is_active:
        raise AuthInvalidCredentialsError("This account is inactive.")

    user.last_login_at = _utcnow()
    db.commit()
    db.refresh(user)
    user_settings = get_or_create_user_settings(db, user.id)
    access_token, refresh_token, _ = _issue_session_tokens(db, user=user, user_agent=user_agent)
    return user, user_settings, access_token, refresh_token


def refresh_user_session(
    db: Session,
    raw_refresh_token: Optional[str],
    *,
    user_agent: Optional[str] = None,
) -> Tuple[User, UserSettings, str, str]:
    if not raw_refresh_token:
        raise AuthTokenError("Missing refresh token.")

    token_hash = _hash_opaque_token(raw_refresh_token)
    session_row = (
        db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
    )
    if session_row is None or session_row.revoked_at is not None:
        raise AuthTokenError("Refresh session is invalid or revoked.")
    if _ensure_utc(session_row.expires_at) <= _utcnow():
        raise AuthTokenError("Refresh session has expired.")

    user = db.query(User).filter(User.id == session_row.user_id).first()
    if user is None or not user.is_active:
        raise AuthTokenError("Account is unavailable.")

    # Rotate refresh token on use
    new_refresh = secrets.token_urlsafe(48)
    session_row.refresh_token_hash = _hash_opaque_token(new_refresh)
    session_row.expires_at = _utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    if user_agent:
        session_row.user_agent = user_agent[:255]
    db.commit()

    access_token = create_access_token(user_id=user.id, session_id=session_row.id)
    user_settings = get_or_create_user_settings(db, user.id)
    return user, user_settings, access_token, new_refresh


def revoke_session_for_request(db: Session, request: Request) -> None:
    raw_refresh = request.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
    if raw_refresh:
        token_hash = _hash_opaque_token(raw_refresh)
        row = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
        if row is not None and row.revoked_at is None:
            row.revoked_at = _utcnow()
            db.commit()

    raw_access = _extract_access_token_from_request(request)
    if raw_access:
        try:
            payload = decode_access_token(raw_access)
            sid = UUID(str(payload.get("sid")))
            row = db.query(UserSession).filter(UserSession.id == sid).first()
            if row is not None and row.revoked_at is None:
                row.revoked_at = _utcnow()
                db.commit()
        except Exception:
            pass


def update_user_profile(
    db: Session,
    user: User,
    payload: UserProfileUpdateRequest,
) -> User:
    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        if len(cleaned) < 2:
            raise AuthError("Full name must be at least 2 characters.")
        user.full_name = cleaned
    if payload.company_name is not None:
        user.company_name = payload.company_name.strip() or None
    if payload.job_title is not None:
        user.job_title = payload.job_title.strip() or None
    if payload.bio is not None:
        user.bio = payload.bio.strip() or None
    db.commit()
    db.refresh(user)
    return user


def update_user_settings(
    db: Session,
    user_id: UUID,
    payload: UserSettingsUpdateRequest,
) -> UserSettings:
    row = get_or_create_user_settings(db, user_id)
    for field in (
        "theme",
        "email_notifications",
        "pipeline_alerts",
        "default_target_state",
        "default_currency",
        "compact_mode",
        "data_retention_opt_in",
    ):
        val = getattr(payload, field)
        if val is not None:
            if isinstance(val, str):
                val = val.strip() or None
            setattr(row, field, val)
    db.commit()
    db.refresh(row)
    return row


def change_user_password(
    db: Session,
    user: User,
    payload: ChangePasswordRequest,
    *,
    current_session_id: Optional[UUID] = None,
) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        raise AuthInvalidCredentialsError("Current password is incorrect.")

    user.password_hash = hash_password(payload.new_password)
    # Revoke all other sessions on password change
    now = _utcnow()
    q = db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
    if current_session_id is not None:
        q = q.filter(UserSession.id != current_session_id)
    for sess in q.all():
        sess.revoked_at = now
    db.commit()


def create_password_reset_token(db: Session, email: str) -> Optional[str]:
    """Generate a single-use password reset token if the active account exists."""
    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active:
        return None

    raw_token = secrets.token_urlsafe(36)
    row = PasswordResetToken(
        user_id=user.id,
        token_hash=_hash_opaque_token(raw_token),
        expires_at=_utcnow() + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
    )
    db.add(row)
    db.commit()
    return raw_token


def reset_password_with_token(
    db: Session,
    *,
    token: str,
    new_password: str,
) -> None:
    token_hash = _hash_opaque_token(token.strip())
    row = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == token_hash)
        .first()
    )
    if row is None or row.used_at is not None or _ensure_utc(row.expires_at) <= _utcnow():
        raise AuthTokenError("Password reset link is invalid or has expired.")

    user = db.query(User).filter(User.id == row.user_id).first()
    if user is None or not user.is_active:
        raise AuthTokenError("Account is unavailable.")

    now = _utcnow()
    user.password_hash = hash_password(new_password)
    row.used_at = now
    # Invalidate all existing login sessions on reset
    for sess in (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .all()
    ):
        sess.revoked_at = now
    db.commit()


def _extract_access_token_from_request(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok
    cookie_tok = request.cookies.get(settings.AUTH_COOKIE_NAME)
    return cookie_tok.strip() if cookie_tok else None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency enforcing valid session authentication."""
    raw_token = _extract_access_token_from_request(request)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(raw_token)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except (AuthTokenError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication session.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    session_row = db.query(UserSession).filter(UserSession.id == session_id).first()
    if (
        session_row is None
        or session_row.user_id != user_id
        or session_row.revoked_at is not None
        or _ensure_utc(session_row.expires_at) <= _utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer active. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def ensure_resource_owner(
    owner_id: Optional[UUID],
    current_user: User,
    *,
    resource_label: str = "Resource",
    allow_shared_null: bool = False,
) -> None:
    """Enforce strict ownership without leaking existence of other users' private records."""
    if owner_id is None and allow_shared_null:
        return
    if owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource_label} not found.",
        )
