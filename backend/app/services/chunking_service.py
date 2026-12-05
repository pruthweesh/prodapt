"""Deterministic overlapping text chunking service powered by LangChain text splitters."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass(frozen=True)
class TextChunk:
    """Represents a single deterministic chunk ready for persistence."""

    chunk_index: int
    content: str
    content_hash: str
    char_count: int
    token_count: int
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


def chunk_text(
    text: str,
    *,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    page_number: Optional[int] = None,
    base_metadata: Optional[Dict[str, Any]] = None,
) -> List[TextChunk]:
    """Split normalized text into deterministic, overlapping chunks via RecursiveCharacterTextSplitter."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and strictly less than chunk_size.")

    normalized = text.strip()
    if not normalized:
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "? ", "! ", " ", ""],
        keep_separator=True,
        strip_whitespace=True,
    )
    raw_pieces = splitter.split_text(normalized)

    chunks: List[TextChunk] = []
    for raw_piece in raw_pieces:
        piece = raw_piece.strip()
        if not piece:
            continue
        if chunks and piece == chunks[-1].content:
            continue
        meta = dict(base_metadata) if base_metadata else {}
        meta["char_count"] = len(piece)
        meta["splitter"] = "langchain_recursive_character"
        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                content=piece,
                content_hash=hashlib.sha256(piece.encode("utf-8")).hexdigest(),
                char_count=len(piece),
                token_count=len(piece.split()),
                page_number=page_number,
                section_title=meta.get("section_title"),
                metadata=meta,
            )
        )

    return chunks
