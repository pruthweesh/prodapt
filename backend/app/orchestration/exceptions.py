"""Orchestration exceptions and retryability classification."""

from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from ..agents.base import (
    AgentNotFoundError,
    AgentPersistenceError,
    AgentRetrievalError,
    AgentValidationError,
)


class OrchestrationError(RuntimeError):
    """Base exception for multi-agent pipeline orchestration."""


class OrchestrationValidationError(ValueError):
    """Non-retryable validation or configuration error."""


class OrchestrationNotFoundError(LookupError):
    """Non-retryable missing job or product error."""


class OrchestrationConflictError(RuntimeError):
    """Non-retryable state transition or concurrent execution conflict."""


class TransientOrchestrationError(OrchestrationError):
    """Explicitly retryable transient error (timeout, broker, rate limit)."""


_TRANSIENT_KEYWORDS = (
    "timeout",
    "timed out",
    "rate limit",
    "429",
    "503",
    "temporarily unavailable",
    "connection reset",
    "connection refused",
    "deadlock",
)


def classify_error_retryability(exc: Exception) -> bool:
    """Distinguish transient retryable failures from deterministic non-retryable errors."""
    if isinstance(
        exc,
        (
            AgentValidationError,
            AgentNotFoundError,
            OrchestrationValidationError,
            OrchestrationNotFoundError,
            OrchestrationConflictError,
            ValidationError,
            ValueError,
            LookupError,
        ),
    ):
        return False

    if isinstance(exc, (TransientOrchestrationError, TimeoutError, ConnectionError, OperationalError)):
        return True

    if isinstance(exc, (AgentRetrievalError, AgentPersistenceError, RuntimeError)):
        msg = str(exc).lower()
        return any(kw in msg for kw in _TRANSIENT_KEYWORDS)

    return False
