"""Unit tests for document storage security, text extraction, chunking, and embeddings."""

from __future__ import annotations

import io
import zipfile
from uuid import uuid4

import docx
import pytest

from app.models.embedding_record import EmbeddingStatus
from app.models.knowledge_document import DocumentType
from app.services.chunking_service import chunk_text
from app.services.document_storage_service import (
    PayloadTooLargeError,
    StorageValidationError,
    delete_stored_file,
    resolve_stored_file_path,
    validate_and_store_upload,
)
from app.services.embedding_service import (
    MockEmbeddingProvider,
    UnconfiguredEmbeddingProvider,
    get_embedding_provider,
)
from app.services.text_extraction_service import (
    ExtractionError,
    ScannedPDFUnsupportedError,
    extract_text_from_bytes,
    normalize_extracted_text,
)


def _make_pdf_bytes(text_body: str = "") -> bytes:
    """Build a minimal valid single-page PDF with optional text content."""
    stream_content = (
        f"BT /F1 12 Tf 72 720 Td ({text_body}) Tj ET".encode("latin-1")
        if text_body
        else b""
    )
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_content)} >>\nstream\n".encode("ascii")
            + stream_content
            + b"\nendstream\nendobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _make_docx_bytes(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    doc = docx.Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Upload security & storage tests
# ---------------------------------------------------------------------------

def test_storage_accepts_valid_pdf_docx_txt_and_uses_uuid_filename(tmp_path):
    kb_id = uuid4()
    pdf_bytes = _make_pdf_bytes("FSSAI Tamil Nadu food safety rules")
    docx_bytes = _make_docx_bytes(["Millet snacks market entry"])
    txt_bytes = b"Regional consumer preferences in Kerala."

    stored_pdf = validate_and_store_upload(
        knowledge_base_id=kb_id,
        filename="fssai_rules.pdf",
        content=pdf_bytes,
        content_type="application/pdf",
        storage_dir=tmp_path,
    )
    stored_docx = validate_and_store_upload(
        knowledge_base_id=kb_id,
        filename="market_entry.docx",
        content=docx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        storage_dir=tmp_path,
    )
    stored_txt = validate_and_store_upload(
        knowledge_base_id=kb_id,
        filename="kerala_notes.txt",
        content=txt_bytes,
        content_type="text/plain",
        storage_dir=tmp_path,
    )

    assert stored_pdf.document_type == DocumentType.PDF
    assert stored_docx.document_type == DocumentType.DOCX
    assert stored_txt.document_type == DocumentType.TXT
    assert stored_pdf.stored_filename != "fssai_rules.pdf"
    assert stored_pdf.stored_filename.endswith(".pdf")
    assert stored_pdf.storage_path.exists()
    assert stored_docx.storage_path.exists()
    assert stored_txt.storage_path.exists()
    assert len(stored_pdf.sha256_hash) == 64

    # No leftover .tmp files
    leftovers = list((tmp_path / str(kb_id)).glob("*.tmp"))
    assert leftovers == []

    # Cleanup works
    delete_stored_file(knowledge_base_id=kb_id, stored_filename=stored_pdf.stored_filename, storage_dir=tmp_path)
    assert not stored_pdf.storage_path.exists()


@pytest.mark.parametrize(
    "bad_name",
    [
        "",
        "   ",
        "../secret.txt",
        "..\\secret.txt",
        "subdir/file.txt",
        "subdir\\file.txt",
        "C:evil.txt",
        "evil\x00.txt",
    ],
)
def test_storage_rejects_malicious_filenames_and_path_traversal(tmp_path, bad_name):
    with pytest.raises(StorageValidationError):
        validate_and_store_upload(
            knowledge_base_id=uuid4(),
            filename=bad_name,
            content=b"valid text",
            storage_dir=tmp_path,
        )


def test_storage_rejects_invalid_extension_signature_mime_and_oversized(tmp_path):
    kb_id = uuid4()

    # Invalid extension
    with pytest.raises(StorageValidationError):
        validate_and_store_upload(
            knowledge_base_id=kb_id,
            filename="script.exe",
            content=b"MZexecutable",
            storage_dir=tmp_path,
        )

    # Spoofed PDF signature (plain text claiming .pdf)
    with pytest.raises(StorageValidationError):
        validate_and_store_upload(
            knowledge_base_id=kb_id,
            filename="fake.pdf",
            content=b"Not actually a PDF",
            content_type="application/pdf",
            storage_dir=tmp_path,
        )

    # Mismatched MIME type
    with pytest.raises(StorageValidationError):
        validate_and_store_upload(
            knowledge_base_id=kb_id,
            filename="real.pdf",
            content=_make_pdf_bytes("hello"),
            content_type="text/plain",
            storage_dir=tmp_path,
        )

    # Spoofed DOCX (zip without word/document.xml)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "not a docx")
    with pytest.raises(StorageValidationError):
        validate_and_store_upload(
            knowledge_base_id=kb_id,
            filename="fake.docx",
            content=buf.getvalue(),
            storage_dir=tmp_path,
        )

    # Binary disguised as TXT
    with pytest.raises(StorageValidationError):
        validate_and_store_upload(
            knowledge_base_id=kb_id,
            filename="binary.txt",
            content=b"MZ\x90\x00\x03\x00",
            storage_dir=tmp_path,
        )

    # Oversized upload
    with pytest.raises(PayloadTooLargeError):
        validate_and_store_upload(
            knowledge_base_id=kb_id,
            filename="large.txt",
            content=b"A" * 101,
            storage_dir=tmp_path,
            max_upload_size_bytes=100,
        )


def test_resolve_stored_file_path_blocks_traversal(tmp_path):
    with pytest.raises(StorageValidationError):
        resolve_stored_file_path(
            knowledge_base_id=uuid4(),
            stored_filename="../../etc/passwd",
            storage_dir=tmp_path,
        )


# ---------------------------------------------------------------------------
# Text extraction & normalization tests
# ---------------------------------------------------------------------------

def test_extract_pdf_docx_txt_and_normalization():
    pdf = extract_text_from_bytes(_make_pdf_bytes("Tamil Nadu Food Labelling Act"), DocumentType.PDF)
    assert "Tamil Nadu Food Labelling Act" in pdf.normalized_text
    assert pdf.page_count == 1
    assert len(pdf.extracted_text_hash) == 64

    docx_bytes = _make_docx_bytes(
        ["Regional Dietary Insights"],
        table_rows=[["Region", "Preference"], ["Kerala", "Coconut oil"]],
    )
    extracted_docx = extract_text_from_bytes(docx_bytes, DocumentType.DOCX)
    assert "Regional Dietary Insights" in extracted_docx.normalized_text
    assert "Kerala | Coconut oil" in extracted_docx.normalized_text

    txt_bytes = "Line one\x00\x07   with   spaces.\r\n\r\n\r\nParagraph two.".encode("utf-8")
    extracted_txt = extract_text_from_bytes(txt_bytes, DocumentType.TXT)
    assert extracted_txt.normalized_text == "Line one with spaces.\n\nParagraph two."


def test_extract_rejects_malformed_empty_and_scanned_pdfs():
    with pytest.raises(ScannedPDFUnsupportedError):
        extract_text_from_bytes(_make_pdf_bytes(""), DocumentType.PDF)

    with pytest.raises(ExtractionError):
        extract_text_from_bytes(b"%PDF-1.4\ncorrupt-body", DocumentType.PDF)

    with pytest.raises(ExtractionError):
        extract_text_from_bytes(b"PK\x03\x04not-a-valid-docx", DocumentType.DOCX)

    with pytest.raises(ExtractionError):
        extract_text_from_bytes(_make_docx_bytes(["   "]), DocumentType.DOCX)

    with pytest.raises(ExtractionError):
        extract_text_from_bytes(b"   \n\t  ", DocumentType.TXT)

    assert normalize_extracted_text("  A\t\tB \n\n\n\n C  ") == "A B\n\nC"


# ---------------------------------------------------------------------------
# Chunking engine tests
# ---------------------------------------------------------------------------

def test_chunking_edge_cases_overlap_and_determinism():
    assert chunk_text("") == []
    assert chunk_text("   \n\t  ") == []

    short = chunk_text("Short text.", chunk_size=100, chunk_overlap=20)
    assert len(short) == 1
    assert short[0].chunk_index == 0
    assert short[0].content == "Short text."

    exact = "A" * 50
    exact_chunks = chunk_text(exact, chunk_size=50, chunk_overlap=10)
    assert len(exact_chunks) == 1
    assert exact_chunks[0].char_count == 50

    exceed_one = "A" * 51
    exceed_chunks = chunk_text(exceed_one, chunk_size=50, chunk_overlap=10)
    assert len(exceed_chunks) == 2
    assert [c.chunk_index for c in exceed_chunks] == [0, 1]

    long_text = " ".join(f"word{i}" for i in range(120))
    c1 = chunk_text(long_text, chunk_size=120, chunk_overlap=30)
    c2 = chunk_text(long_text, chunk_size=120, chunk_overlap=30)
    assert c1 == c2  # deterministic
    assert len(c1) > 2
    assert [c.chunk_index for c in c1] == list(range(len(c1)))
    assert all(c.content and not c.content.isspace() for c in c1)
    # Overlap check: end of chunk 0 shares characters with start of chunk 1
    assert c1[0].content[-10:] in c1[1].content


# ---------------------------------------------------------------------------
# Embedding abstraction tests
# ---------------------------------------------------------------------------

def test_embedding_abstraction_mock_vs_unconfigured():
    unconfigured = get_embedding_provider("none", dimension=16)
    assert isinstance(unconfigured, UnconfiguredEmbeddingProvider)
    res_unconf = unconfigured.embed_texts(["FSSAI regulation"])
    assert len(res_unconf) == 1
    assert res_unconf[0].status == EmbeddingStatus.PENDING
    assert res_unconf[0].vector is None
    assert res_unconf[0].metadata["is_mock"] is False
    assert res_unconf[0].metadata["state"] == "embedding_pending"

    mock_provider = get_embedding_provider("mock", dimension=16)
    assert isinstance(mock_provider, MockEmbeddingProvider)
    res_mock_1 = mock_provider.embed_texts(["FSSAI regulation"])
    res_mock_2 = mock_provider.embed_texts(["FSSAI regulation"])
    assert res_mock_1[0].status == EmbeddingStatus.COMPLETED
    assert res_mock_1[0].vector is not None
    assert len(res_mock_1[0].vector) == 16
    assert res_mock_1[0].vector == res_mock_2[0].vector
    assert res_mock_1[0].metadata["is_mock"] is True
    assert res_mock_1[0].provider == "mock"
