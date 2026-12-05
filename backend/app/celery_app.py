"""Celery application configuration for Prodapt background pipeline execution."""

from __future__ import annotations

import logging
from celery import Celery

from .config.config import settings

logger = logging.getLogger(__name__)

broker_url = str(settings.CELERY_BROKER_URL or settings.REDIS_URL)
result_backend = str(settings.CELERY_RESULT_BACKEND or settings.REDIS_URL)

# Celery instance – explicitly include worker task modules so `celery -A app.celery_app.celery worker`
# always registers prodapt.execute_pipeline and prodapt.rerun_pipeline_agents on startup.
celery = Celery(
    "prodapt",
    broker=broker_url,
    backend=result_backend,
    include=["app.workers.pipeline_tasks"],
)

# Windows-compatible Celery configuration with bounded Redis socket timeouts
celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    worker_pool="solo",  # Windows compatibility
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_ignore_result=False,
    task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
    broker_connection_retry_on_startup=True,
    broker_transport_options={
        "socket_connect_timeout": 2,
        "socket_timeout": 5,
    },
    result_backend_transport_options={
        "socket_connect_timeout": 2,
        "socket_timeout": 5,
    },
)


def is_redis_broker_reachable(timeout_seconds: float = 1.5) -> bool:
    """Return True if the configured Redis broker responds to PING within timeout."""
    try:
        import redis

        client = redis.Redis.from_url(
            broker_url,
            socket_connect_timeout=timeout_seconds,
            socket_timeout=timeout_seconds,
        )
        try:
            return bool(client.ping())
        finally:
            client.close()
    except Exception:
        return False


def redact_url_credentials(url: str) -> str:
    """Mask embedded credentials in Redis/broker URLs before logging."""
    import re

    return re.sub(r":([^:@/]+)@", ":***@", url)


logger.info("Celery app configured with broker %s", redact_url_credentials(broker_url))
