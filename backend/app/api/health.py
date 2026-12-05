"""Liveness and readiness health check endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..celery_app import celery as celery_app, is_redis_broker_reachable
from ..database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """Lightweight liveness probe."""
    return {"status": "ok"}


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """Readiness probe verifying database connectivity without exposing connection details."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.warning("Readiness check failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not ready.",
        ) from exc
    return {"status": "ready", "database": "ok"}


@router.get("/health/services")
def service_health(db: Session = Depends(get_db)):
    """Inspect database, Redis broker, and registered Celery task availability without exposing credentials."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    redis_ok = is_redis_broker_reachable(timeout_seconds=1.0)
    try:
        celery_app.loader.import_default_modules()
        registered_tasks = sorted(k for k in celery_app.tasks if k.startswith("prodapt."))
    except Exception:
        registered_tasks = []

    return {
        "database": "ok" if db_ok else "unavailable",
        "redis": "ok" if redis_ok else "unavailable",
        "celery_registered_tasks": registered_tasks,
    }
