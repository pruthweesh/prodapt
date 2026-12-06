"""Format-specific document text extraction and normalization service."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import docx
from PIL import Image
from pypdf import PdfReader

from ..models.knowledge_document import DocumentType

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_MEANINGFUL_TEXT_RE = re.compile(r"[A-Za-z0-9\u00C0-\u024F\u0900-\u0D7F\u4E00-\u9FFF]")


def _try_ocr_image_bytes(img_bytes: bytes) -> Tuple[Optional[str], str]:
    """Run optional local OCR via pytesseract when both package and binary exist; never fake OCR."""
    try:
        import pytesseract  # type: ignore
    except ImportError:
        return None, "UNAVAILABLE_NO_OCR_ENGINE"
    try:
        with Image.open(io.BytesIO(img_bytes)) as img:
            text = pytesseract.image_to_string(img)
        cleaned = normalize_extracted_text(text or "")
        return (cleaned if cleaned else None), ("APPLIED" if cleaned else "OCR_NO_TEXT_DETECTED")
    except Exception:
        return None, "OCR_ENGINE_ERROR"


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
    processed_pages: List[int] = []
    empty_pages: List[int] = []
    failed_pages: List[int] = []
    embedded_images: List[Dict[str, Any]] = []
    warnings: List[str] = []
    ocr_statuses: List[str] = []
    has_images = False

    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            failed_pages.append(idx)
            warnings.append(f"Page {idx} text extraction raised an error.")
            continue

        page_image_bytes: List[bytes] = []
        try:
            imgs = list(getattr(page, "images", []) or [])
            if imgs:
                has_images = True
            for im_idx, im in enumerate(imgs, start=1):
                raw_data = getattr(im, "data", b"") or b""
                width = height = None
                if raw_data:
                    page_image_bytes.append(raw_data)
                    try:
                        with Image.open(io.BytesIO(raw_data)) as pil_im:
                            width, height = pil_im.size
                    except Exception:
                        pass
                embedded_images.append(
                    {
                        "page": idx,
                        "index": im_idx,
                        "name": getattr(im, "name", None) or f"page_{idx}_img_{im_idx}",
                        "width": width,
                        "height": height,
                        "size_bytes": len(raw_data),
                    }
                )
        except Exception:
            pass

        normalized_page = normalize_extracted_text(page_text)
        if not normalized_page and page_image_bytes:
            ocr_parts: List[str] = []
            for img_bytes in page_image_bytes:
                ocr_txt, ocr_st = _try_ocr_image_bytes(img_bytes)
                ocr_statuses.append(ocr_st)
                if ocr_txt:
                    ocr_parts.append(ocr_txt)
            if ocr_parts:
                normalized_page = normalize_extracted_text("\n".join(ocr_parts))
                warnings.append(f"Page {idx} required OCR text extraction.")

        if normalized_page:
            pages.append((idx, normalized_page))
            processed_pages.append(idx)
        else:
            empty_pages.append(idx)
            warnings.append(f"Page {idx} yielded no extractable text.")

    combined = normalize_extracted_text("\n\n".join(text for _, text in pages))
    if not combined or not _MEANINGFUL_TEXT_RE.search(combined):
        if has_images or num_pages > 0:
            raise ScannedPDFUnsupportedError(
                "PDF contains no extractable text; scanned or image-only PDFs require an OCR engine."
            )
        raise ExtractionError("PDF document contains no meaningful extractable text.")

    ocr_status = (
        "APPLIED"
        if "APPLIED" in ocr_statuses
        else (ocr_statuses[0] if ocr_statuses else ("NOT_NEEDED" if not empty_pages else "UNAVAILABLE_NO_OCR_ENGINE"))
    )
    processing_status = (
        "COMPLETE"
        if not empty_pages and not failed_pages
        else ("PARTIAL" if processed_pages else "FAILED")
    )
    manifest = {
        "file_type": "pdf",
        "total_pages_or_sheets": num_pages,
        "processed_pages_or_sheets": processed_pages,
        "empty_pages_or_sheets": empty_pages,
        "failed_pages_or_sheets": failed_pages,
        "extracted_text_sections": len(pages),
        "extracted_table_count": 0,
        "extracted_images_count": len(embedded_images),
        "embedded_images": embedded_images[:30],
        "ocr_status": ocr_status,
        "warnings": warnings,
        "unsupported_content": ["Scanned/image pages without OCR text"] if empty_pages and has_images else [],
        "processing_status": processing_status,
    }
    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=num_pages,
        pages=pages,
        metadata={
            "extractor": "pypdf",
            "page_count": num_pages,
            "embedded_images": embedded_images[:30],
            "manifest": manifest,
        },
    )


def _extract_docx(content: bytes) -> ExtractedDocument:
    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:
        raise ExtractionError("Malformed or unreadable DOCX document.") from exc

    blocks: List[str] = []
    warnings: List[str] = []

    # Include document headers & footers cleanly
    seen_hf: set[str] = set()
    for sec in getattr(document, "sections", []) or []:
        for hf_kind, hf_obj in (("Header", getattr(sec, "header", None)), ("Footer", getattr(sec, "footer", None))):
            if hf_obj is None:
                continue
            for p in getattr(hf_obj, "paragraphs", []) or []:
                t = (p.text or "").strip()
                if t and t not in seen_hf:
                    seen_hf.add(t)
                    blocks.append(f"[{hf_kind}] {t}")

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            blocks.append(text)

    tables_structured: List[Dict[str, Any]] = []
    for table_idx, table in enumerate(document.tables, start=1):
        rows_data: List[List[str]] = []
        blocks.append(f"[Table {table_idx}]")
        for row in table.rows:
            cells = [" ".join((cell.text or "").split()) for cell in row.cells]
            non_empty = [c for c in cells if c]
            if non_empty:
                rows_data.append(non_empty)
                blocks.append(" | ".join(non_empty))
        if rows_data:
            tables_structured.append({"table_index": table_idx, "row_count": len(rows_data), "rows": rows_data[:60]})

    # Inspect embedded media inside DOCX zip cleanly without claiming visual parsing
    embedded_images: List[Dict[str, Any]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            for member in sorted(zf.namelist()):
                if member.startswith("word/media/") and not member.endswith("/"):
                    raw_img = zf.read(member)
                    width = height = None
                    try:
                        with Image.open(io.BytesIO(raw_img)) as im:
                            width, height = im.size
                    except Exception:
                        pass
                    embedded_images.append(
                        {
                            "name": os.path.basename(member),
                            "path": member,
                            "width": width,
                            "height": height,
                            "size_bytes": len(raw_img),
                        }
                    )
    except Exception:
        pass

    combined = normalize_extracted_text("\n\n".join(blocks))
    _ensure_meaningful_text(combined, source_label="DOCX document")

    # Infer logical sections from top-level headings or paragraphs
    section_count = max(1, sum(1 for p in document.paragraphs if p.text.strip() and re.match(r"^\d+\.\s+[A-Z]", p.text.strip())))
    if embedded_images:
        warnings.append(
            f"Detected {len(embedded_images)} embedded media image(s) inside DOCX container; visual content requires vision analysis if enabled."
        )

    manifest = {
        "file_type": "docx",
        "total_pages_or_sheets": 1,
        "processed_pages_or_sheets": [1],
        "empty_pages_or_sheets": [],
        "failed_pages_or_sheets": [],
        "extracted_text_sections": section_count,
        "extracted_table_count": len(tables_structured),
        "extracted_images_count": len(embedded_images),
        "embedded_images": embedded_images[:30],
        "ocr_status": "NOT_NEEDED",
        "warnings": warnings,
        "unsupported_content": [],
        "processing_status": "COMPLETE",
    }
    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, combined)],
        metadata={
            "extractor": "python-docx",
            "paragraph_count": len(document.paragraphs),
            "table_count": len(tables_structured),
            "tables": tables_structured,
            "embedded_images": embedded_images[:30],
            "manifest": manifest,
        },
    )


def extract_csv_document(content: bytes) -> ExtractedDocument:
    """Extract CSV rows while preserving structural manifest."""
    decoded = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        raise ExtractionError("Could not decode CSV file.")
    reader = csv.reader(io.StringIO(decoded))
    lines: List[str] = []
    rows_data: List[List[str]] = []
    for row in reader:
        cleaned_cells = [c.strip() for c in row if c and c.strip()]
        if cleaned_cells:
            rows_data.append(cleaned_cells)
            lines.append(" | ".join(cleaned_cells))
    text = normalize_extracted_text("\n".join(lines))
    if not text:
        raise ExtractionError("CSV document contains no extractable cells.")
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    manifest = {
        "file_type": "csv",
        "total_pages_or_sheets": 1,
        "processed_pages_or_sheets": [1],
        "empty_pages_or_sheets": [],
        "failed_pages_or_sheets": [],
        "extracted_text_sections": 1,
        "extracted_table_count": 1,
        "extracted_images_count": 0,
        "ocr_status": "NOT_NEEDED",
        "warnings": [],
        "unsupported_content": [],
        "processing_status": "COMPLETE",
    }
    return ExtractedDocument(
        normalized_text=text,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, text)],
        metadata={
            "extractor": "csv",
            "tables": [{"table_index": 1, "row_count": len(rows_data), "rows": rows_data[:100]}],
            "manifest": manifest,
        },
    )


def extract_xlsx_document(content: bytes) -> ExtractedDocument:
    """Extract every worksheet from an XLSX workbook with sheet-level manifest tracking."""
    if not content.startswith(b"PK\x03\x04"):
        raise ExtractionError("File signature does not match a valid XLSX workbook.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or not any(n.startswith("xl/worksheets/") for n in names):
                raise ExtractionError("XLSX archive is missing required worksheet XML files.")

            shared_strings: List[str] = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in root.iter():
                    if si.tag.endswith("}si") or si.tag == "si":
                        txt_parts = [el.text for el in si.iter() if (el.tag.endswith("}t") or el.tag == "t") and el.text]
                        shared_strings.append("".join(txt_parts).strip())

            sheet_names = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            pages: List[Tuple[int, str]] = []
            processed_sheets: List[int] = []
            empty_sheets: List[int] = []
            tables: List[Dict[str, Any]] = []
            all_lines: List[str] = []
            for s_idx, sname in enumerate(sheet_names, start=1):
                sroot = ET.fromstring(zf.read(sname))
                sheet_rows: List[List[str]] = []
                sheet_lines: List[str] = [f"[Sheet {s_idx}]"]
                for row_el in sroot.iter():
                    if row_el.tag.endswith("}row") or row_el.tag == "row":
                        row_vals: List[str] = []
                        for c_el in row_el:
                            if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                                continue
                            ctype = c_el.attrib.get("t")
                            val = None
                            for child in c_el:
                                if (child.tag.endswith("}v") or child.tag == "v") and child.text is not None:
                                    raw_v = child.text.strip()
                                    if ctype == "s" and raw_v.isdigit() and int(raw_v) < len(shared_strings):
                                        val = shared_strings[int(raw_v)]
                                    else:
                                        val = raw_v
                                elif child.tag.endswith("}is") or child.tag == "is":
                                    parts = [t.text for t in child.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text]
                                    val = "".join(parts).strip()
                            if val:
                                row_vals.append(val)
                        if row_vals:
                            sheet_rows.append(row_vals)
                            sheet_lines.append(" | ".join(row_vals))
                if sheet_rows:
                    processed_sheets.append(s_idx)
                    s_txt = normalize_extracted_text("\n".join(sheet_lines))
                    pages.append((s_idx, s_txt))
                    all_lines.extend(sheet_lines)
                    tables.append({"table_index": s_idx, "row_count": len(sheet_rows), "rows": sheet_rows[:100]})
                else:
                    empty_sheets.append(s_idx)

            embedded_images = []
            for member in sorted(names):
                if member.startswith("xl/media/") and not member.endswith("/"):
                    embedded_images.append({"name": os.path.basename(member), "path": member})
    except ExtractionError:
        raise
    except zipfile.BadZipFile as exc:
        raise ExtractionError("Uploaded XLSX file is not a valid ZIP archive.") from exc
    except ET.ParseError as exc:
        raise ExtractionError("Malformed XML inside XLSX workbook.") from exc

    combined = normalize_extracted_text("\n".join(all_lines))
    if not combined:
        raise ExtractionError("XLSX workbook contains no readable text cells.")
    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    manifest = {
        "file_type": "xlsx",
        "total_pages_or_sheets": len(sheet_names),
        "processed_pages_or_sheets": processed_sheets,
        "empty_pages_or_sheets": empty_sheets,
        "failed_pages_or_sheets": [],
        "extracted_text_sections": len(pages),
        "extracted_table_count": len(tables),
        "extracted_images_count": len(embedded_images),
        "embedded_images": embedded_images[:20],
        "ocr_status": "NOT_NEEDED",
        "warnings": [f"Sheet {s} had no readable cells." for s in empty_sheets],
        "unsupported_content": [],
        "processing_status": "COMPLETE" if not empty_sheets else "PARTIAL",
    }
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=max(1, len(sheet_names)),
        pages=pages,
        metadata={"extractor": "xlsx-xml", "tables": tables, "manifest": manifest},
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
    manifest = {
        "file_type": "txt",
        "total_pages_or_sheets": 1,
        "processed_pages_or_sheets": [1],
        "empty_pages_or_sheets": [],
        "failed_pages_or_sheets": [],
        "extracted_text_sections": max(1, combined.count("\n\n") + 1),
        "extracted_table_count": 0,
        "extracted_images_count": 0,
        "ocr_status": "NOT_NEEDED",
        "warnings": [],
        "unsupported_content": [],
        "processing_status": "COMPLETE",
    }
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, combined)],
        metadata={"extractor": "text", "encoding": used_encoding, "manifest": manifest},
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
