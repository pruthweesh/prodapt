"""Secure document upload validation and local filesystem storage service."""

from __future__ import annotations

import hashlib
import io
import os
import re
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from uuid import UUID

from ..config.config import settings
from ..models.knowledge_document import DocumentType

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_SAFE_STORED_FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.(pdf|docx|txt)$")

_EXTENSION_TO_DOC_TYPE = {
    ".pdf": DocumentType.PDF,
    ".docx": DocumentType.DOCX,
    ".txt": DocumentType.TXT,
}

_ALLOWED_MIME_TYPES = {
    DocumentType.PDF: {"application/pdf", "application/x-pdf", "application/octet-stream"},
    DocumentType.DOCX: {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    DocumentType.TXT: {"text/plain", "text/markdown", "application/octet-stream"},
}

_BINARY_SIGNATURES = (
    b"%PDF-",
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"MZ",
    b"\x7fELF",
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",
    b"GIF87a",
    b"GIF89a",
)


class StorageValidationError(ValueError):
    """Raised when an uploaded file fails security, format, or size validation."""


class PayloadTooLargeError(StorageValidationError):
    """Raised when an uploaded file exceeds the configured maximum upload size."""


@dataclass(frozen=True)
class StoredDocument:
    """Metadata returned after securely persisting an uploaded document."""

    original_filename: str
    stored_filename: str
    document_type: DocumentType
    sha256_hash: str
    size_bytes: int
    storage_path: Path


def get_storage_root(storage_dir: Optional[str | Path] = None) -> Path:
    """Resolve the configured knowledge storage root outside public/static dirs."""
    raw = Path(storage_dir if storage_dir is not None else settings.KNOWLEDGE_STORAGE_DIR)
    if not raw.is_absolute():
        raw = _BACKEND_DIR / raw
    return raw.resolve()


def sanitize_original_filename(filename: Optional[str]) -> str:
    """Validate and sanitize a client-supplied filename for metadata storage only."""
    if not filename or not filename.strip():
        raise StorageValidationError("Uploaded filename must not be empty.")
    if "\x00" in filename:
        raise StorageValidationError("Filename contains invalid null byte.")
    if "/" in filename or "\\" in filename or ".." in filename or ":" in filename:
        raise StorageValidationError("Filename contains disallowed path traversal characters.")
    cleaned = filename.strip()
    if len(cleaned) > 512:
        raise StorageValidationError("Filename exceeds maximum allowed length.")
    return cleaned


def _validate_mime_type(content_type: Optional[str], doc_type: DocumentType) -> None:
    if not content_type:
        return
    normalized = content_type.split(";", 1)[0].strip().lower()
    if not normalized:
        return
    if normalized not in _ALLOWED_MIME_TYPES[doc_type]:
        raise StorageValidationError(
            f"MIME type '{normalized}' is not valid for {doc_type.value} uploads."
        )


def validate_file_signature(content: bytes, doc_type: DocumentType) -> None:
    """Verify file magic bytes / structure independently of client filename or MIME."""
    if doc_type == DocumentType.PDF:
        if not content.startswith(b"%PDF-"):
            raise StorageValidationError("File signature does not match a valid PDF document.")
        return

    if doc_type == DocumentType.DOCX:
        if not content.startswith(b"PK\x03\x04"):
            raise StorageValidationError("File signature does not match a valid DOCX archive.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
        except zipfile.BadZipFile as exc:
            raise StorageValidationError("Uploaded DOCX is not a valid ZIP archive.") from exc
        if "[Content_Types].xml" not in names or "word/document.xml" not in names:
            raise StorageValidationError("Uploaded archive is missing required DOCX entries.")
        return

    if doc_type == DocumentType.TXT:
        if b"\x00" in content:
            raise StorageValidationError("TXT upload contains binary null bytes.")
        for sig in _BINARY_SIGNATURES:
            if content.startswith(sig):
                raise StorageValidationError("TXT upload matches a binary file signature.")
        for encoding in ("utf-8", "cp1252", "latin-1"):
            try:
                content.decode(encoding)
                return
            except UnicodeDecodeError:
                continue
        raise StorageValidationError("TXT upload could not be decoded as valid text.")


def validate_and_store_upload(
    *,
    knowledge_base_id: UUID,
    filename: Optional[str],
    content: bytes,
    content_type: Optional[str] = None,
    storage_dir: Optional[str | Path] = None,
    max_upload_size_bytes: Optional[int] = None,
) -> StoredDocument:
    """Validate an uploaded document and store it atomically under a random UUID name."""
    safe_name = sanitize_original_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in _EXTENSION_TO_DOC_TYPE:
        raise StorageValidationError(
            f"Unsupported file extension '{ext or '<none>'}'. Supported types: PDF, DOCX, TXT."
        )
    doc_type = _EXTENSION_TO_DOC_TYPE[ext]

    max_bytes = (
        max_upload_size_bytes
        if max_upload_size_bytes is not None
        else settings.MAX_UPLOAD_SIZE_BYTES
    )
    size_bytes = len(content)
    if size_bytes == 0:
        raise StorageValidationError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise PayloadTooLargeError(
            f"Uploaded file size ({size_bytes} bytes) exceeds maximum limit ({max_bytes} bytes)."
        )

    _validate_mime_type(content_type, doc_type)
    validate_file_signature(content, doc_type)

    sha256_hash = hashlib.sha256(content).hexdigest()
    stored_filename = f"{uuid.uuid4().hex}{ext}"

    root = get_storage_root(storage_dir)
    kb_dir = (root / str(knowledge_base_id)).resolve()
    if not kb_dir.is_relative_to(root):
        raise StorageValidationError("Invalid storage target directory.")
    kb_dir.mkdir(parents=True, exist_ok=True)

    target_path = (kb_dir / stored_filename).resolve()
    if not target_path.is_relative_to(kb_dir):
        raise StorageValidationError("Resolved storage path escaped target directory.")

    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(kb_dir),
            prefix=".upload_",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, target_path)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    return StoredDocument(
        original_filename=safe_name,
        stored_filename=stored_filename,
        document_type=doc_type,
        sha256_hash=sha256_hash,
        size_bytes=size_bytes,
        storage_path=target_path,
    )


def resolve_stored_file_path(
    *,
    knowledge_base_id: UUID,
    stored_filename: str,
    storage_dir: Optional[str | Path] = None,
) -> Path:
    """Safely resolve a stored document path inside the configured storage root."""
    if not _SAFE_STORED_FILENAME_RE.match(stored_filename):
        raise StorageValidationError("Invalid stored filename format.")
    root = get_storage_root(storage_dir)
    kb_dir = (root / str(knowledge_base_id)).resolve()
    target = (kb_dir / stored_filename).resolve()
    if not target.is_relative_to(root):
        raise StorageValidationError("Resolved path is outside knowledge storage root.")
    return target


def delete_stored_file(
    *,
    knowledge_base_id: UUID,
    stored_filename: Optional[str],
    storage_dir: Optional[str | Path] = None,
) -> None:
    """Safely delete a stored file if it exists inside the configured storage root."""
    if not stored_filename or not _SAFE_STORED_FILENAME_RE.match(stored_filename):
        return
    try:
        target = resolve_stored_file_path(
            knowledge_base_id=knowledge_base_id,
            stored_filename=stored_filename,
            storage_dir=storage_dir,
        )
        target.unlink(missing_ok=True)
    except OSError:
        pass
