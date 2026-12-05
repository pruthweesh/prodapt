"""Pluggable embedding provider abstraction for knowledge ingestion."""

from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..config.config import settings
from ..models.embedding_record import EmbeddingStatus


@dataclass(frozen=True)
class EmbeddingResult:
    """Output produced by an embedding provider for a single chunk."""

    provider: str
    model: str
    dimension: int
    version: str
    status: EmbeddingStatus
    vector: Optional[List[float]]
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseEmbeddingProvider(ABC):
    """Abstract embedding provider interface for future production integrations."""

    provider_name: str
    model_name: str
    dimension: int
    version: str = "v1"

    @abstractmethod
    def embed_texts(self, texts: List[str]) -> List[EmbeddingResult]:
        """Generate embedding results (or pending state) for a batch of texts."""


class UnconfiguredEmbeddingProvider(BaseEmbeddingProvider):
    """Represents ingestion when no real embedding provider is configured."""

    def __init__(self, dimension: int = 64) -> None:
        self.provider_name = "unconfigured"
        self.model_name = "none"
        self.dimension = dimension
        self.version = "v1"

    def embed_texts(self, texts: List[str]) -> List[EmbeddingResult]:
        return [
            EmbeddingResult(
                provider=self.provider_name,
                model=self.model_name,
                dimension=self.dimension,
                version=self.version,
                status=EmbeddingStatus.PENDING,
                vector=None,
                metadata={
                    "is_mock": False,
                    "configured": False,
                    "state": "embedding_pending",
                },
            )
            for _ in texts
        ]


class MockEmbeddingProvider(BaseEmbeddingProvider):
    """Deterministic local mock embedding provider for automated tests only."""

    def __init__(self, model_name: str = "mock-deterministic-v1", dimension: int = 64) -> None:
        self.provider_name = "mock"
        self.model_name = model_name
        self.dimension = dimension
        self.version = "v1"

    def _deterministic_vector(self, text: str) -> List[float]:
        raw_values: List[float] = []
        counter = 0
        while len(raw_values) < self.dimension:
            digest = hashlib.sha256(f"{counter}:{text}".encode("utf-8")).digest()
            for i in range(0, len(digest), 4):
                if len(raw_values) >= self.dimension:
                    break
                chunk_int = int.from_bytes(digest[i : i + 4], byteorder="big", signed=False)
                raw_values.append((chunk_int / 0xFFFFFFFF) * 2.0 - 1.0)
            counter += 1
        norm = math.sqrt(sum(v * v for v in raw_values)) or 1.0
        return [round(v / norm, 6) for v in raw_values]

    def embed_texts(self, texts: List[str]) -> List[EmbeddingResult]:
        return [
            EmbeddingResult(
                provider=self.provider_name,
                model=self.model_name,
                dimension=self.dimension,
                version=self.version,
                status=EmbeddingStatus.COMPLETED,
                vector=self._deterministic_vector(text),
                metadata={
                    "is_mock": True,
                    "configured": True,
                    "provider_type": "mock",
                    "deterministic": True,
                },
            )
            for text in texts
        ]


def get_embedding_provider(
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    dimension: Optional[int] = None,
) -> BaseEmbeddingProvider:
    """Resolve the configured embedding provider without calling external APIs."""
    selected = (provider_name if provider_name is not None else settings.EMBEDDING_PROVIDER).strip().lower()
    dim = dimension if dimension is not None else settings.EMBEDDING_DIMENSION
    model = model_name if model_name is not None else settings.EMBEDDING_MODEL

    if selected in ("", "none", "disabled", "unconfigured"):
        return UnconfiguredEmbeddingProvider(dimension=dim)
    if selected == "mock":
        resolved_model = "mock-deterministic-v1" if model == "unconfigured" else model
        return MockEmbeddingProvider(model_name=resolved_model, dimension=dim)

    raise ValueError(
        f"Unsupported EMBEDDING_PROVIDER '{selected}' in Checkpoint 2. "
        "Supported values: 'none', 'mock'."
    )
