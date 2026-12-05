"""Format-specific document text extraction and normalization service."""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

import docx
from pypdf import PdfReader

from ..models.knowledge_document import DocumentType

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_MEANINGFUL_TEXT_RE = re.compile(r"[A-Za-z0-9\u00C0-\u024F\u0900-\u0D7F]")


class ExtractionError(RuntimeError):
    """Raised when document text extraction fails or produces unusable output."""


class ScannedPDFUnsupportedError(ExtractionError):
    """Raised when a PDF contains no extractable text (scanned/image-only)."""


@dataclass(frozen=True)
class ExtractedDocument:
    """Normalized extracted text and structural metadata for a document."""

    normalized_text: str
    extracted_text_hash: str
    page_count: int
    pages: List[Tuple[int, str]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


def normalize_extracted_text(raw_text: str) -> str:
    """Remove control characters, normalize whitespace, and preserve paragraph boundaries."""
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHAR_RE.sub("", cleaned)
    lines = [_HORIZONTAL_SPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    joined = _MULTI_NEWLINE_RE.sub("\n\n", joined)
    return joined.strip()


def _ensure_meaningful_text(normalized: str, *, source_label: str) -> None:
    if not normalized or not _MEANINGFUL_TEXT_RE.search(normalized):
        raise ExtractionError(f"{source_label} contains no meaningful extractable text.")


def _extract_pdf(content: bytes) -> ExtractedDocument:
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise ExtractionError("Encrypted PDFs are not supported.")
        num_pages = len(reader.pages)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("Malformed or unreadable PDF document.") from exc

    if num_pages == 0:
        raise ExtractionError("PDF document contains zero pages.")

    pages: List[Tuple[int, str]] = []
    has_images = False
    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:
            raise ExtractionError(f"Failed to extract text from PDF page {idx}.") from exc
        if not has_images:
            try:
                has_images = len(page.images) > 0
            except Exception:
                pass
        normalized_page = normalize_extracted_text(page_text)
        if normalized_page:
            pages.append((idx, normalized_page))

    combined = normalize_extracted_text("\n\n".join(text for _, text in pages))
    if not combined or not _MEANINGFUL_TEXT_RE.search(combined):
        if has_images or num_pages > 0:
            raise ScannedPDFUnsupportedError(
                "PDF contains no extractable text; scanned or image-only PDFs are unsupported in this checkpoint."
            )
        raise ExtractionError("PDF document contains no meaningful extractable text.")

    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=num_pages,
        pages=pages,
        metadata={"extractor": "pypdf", "page_count": num_pages},
    )


def _extract_docx(content: bytes) -> ExtractedDocument:
    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:
        raise ExtractionError("Malformed or unreadable DOCX document.") from exc

    blocks: List[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            blocks.append(text)

    table_count = 0
    for table in document.tables:
        table_count += 1
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))

    combined = normalize_extracted_text("\n\n".join(blocks))
    _ensure_meaningful_text(combined, source_label="DOCX document")

    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, combined)],
        metadata={
            "extractor": "python-docx",
            "paragraph_count": len(document.paragraphs),
            "table_count": table_count,
        },
    )


def _extract_txt(content: bytes) -> ExtractedDocument:
    decoded: str | None = None
    used_encoding = "utf-8"
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = content.decode(encoding)
            used_encoding = encoding
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        raise ExtractionError("TXT document could not be decoded with supported encodings.")

    combined = normalize_extracted_text(decoded)
    _ensure_meaningful_text(combined, source_label="TXT document")

    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, combined)],
        metadata={"extractor": "text", "encoding": used_encoding},
    )


def extract_text_from_bytes(content: bytes, document_type: DocumentType) -> ExtractedDocument:
    """Extract and normalize readable text from supported document bytes."""
    if document_type == DocumentType.PDF:
        return _extract_pdf(content)
    if document_type == DocumentType.DOCX:
        return _extract_docx(content)
    if document_type == DocumentType.TXT:
        return _extract_txt(content)
    raise ExtractionError(f"Unsupported document type for extraction: {document_type.value}")
