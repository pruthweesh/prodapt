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

_PARSER_VERSION = "2.0.0"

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

    def __init__(self, message: str, *, manifest: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.manifest = manifest


class ScannedPDFUnsupportedError(ExtractionError):
    """Raised when a PDF contains no extractable text (scanned/image-only)."""


def _build_manifest(
    *,
    content: bytes,
    file_type: str,
    extracted_text: str = "",
    total_units: int = 1,
    processed_units: Optional[List[int]] = None,
    empty_units: Optional[List[int]] = None,
    failed_units: Optional[List[int]] = None,
    extracted_text_sections: int = 0,
    extracted_paragraph_count: int = 0,
    extracted_table_count: int = 0,
    extracted_cell_count: int = 0,
    embedded_images: Optional[List[Dict[str, Any]]] = None,
    headers_footers_count: int = 0,
    section_headings: Optional[List[str]] = None,
    charts_or_objects: Optional[List[Dict[str, Any]]] = None,
    slide_count: Optional[int] = None,
    ocr_status: str = "NOT_NEEDED",
    warnings: Optional[List[str]] = None,
    unsupported_content: Optional[List[str]] = None,
    processing_status: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a standardized structural extraction & provenance manifest."""
    proc = list(processed_units or [])
    empty = list(empty_units or [])
    failed = list(failed_units or [])
    imgs = list(embedded_images or [])
    unsup = list(dict.fromkeys(str(u) for u in (unsupported_content or []) if u))
    warn = list(dict.fromkeys(str(w) for w in (warnings or []) if w))
    objs = list(charts_or_objects or [])
    headings = [str(h).strip() for h in (section_headings or []) if str(h).strip()][:40]

    file_sha = hashlib.sha256(content).hexdigest() if content else ""
    txt_sha = hashlib.sha256(extracted_text.encode("utf-8")).hexdigest() if extracted_text else ""

    if processing_status is None:
        if proc and not empty and not failed and not unsup:
            processing_status = "COMPLETE"
        elif proc:
            processing_status = "PARTIAL"
        else:
            processing_status = "FAILED"

    return {
        "file_sha256": file_sha,
        "extracted_text_hash": txt_sha,
        "parser_version": _PARSER_VERSION,
        "file_type": file_type,
        "total_pages_or_sheets": total_units,
        "processed_pages_or_sheets": proc,
        "empty_pages_or_sheets": empty,
        "failed_pages_or_sheets": failed,
        "extracted_text_sections": extracted_text_sections,
        "extracted_paragraph_count": extracted_paragraph_count,
        "extracted_table_count": extracted_table_count,
        "extracted_cell_count": extracted_cell_count,
        "extracted_images_count": len(imgs),
        "embedded_images": imgs[:40],
        "headers_footers_count": headers_footers_count,
        "section_headings": headings,
        "charts_or_objects_count": len(objs),
        "charts_or_objects": objs[:30],
        "slide_count": slide_count,
        "ocr_status": ocr_status,
        "warnings": warn,
        "unsupported_content": unsup,
        "has_unsupported_content": bool(unsup),
        "has_unreadable_sections": bool(empty or failed or unsup),
        "processing_status": processing_status,
    }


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


def _normalize_pdf_layout_page(raw_layout_text: str) -> Tuple[str, int, int, List[str]]:
    """Reconstruct multi-column table rows and section headings from pypdf layout text."""
    lines = raw_layout_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    rebuilt: List[str] = []
    headings: List[str] = []
    table_count = 0
    cell_count = 0
    in_table = False
    prev_was_two_col = False

    for raw_line in lines:
        cleaned_line = _CONTROL_CHAR_RE.sub("", raw_line).rstrip()
        stripped = cleaned_line.strip()
        if not stripped:
            if rebuilt and rebuilt[-1] != "":
                rebuilt.append("")
            in_table = False
            prev_was_two_col = False
            continue

        leading_spaces = len(cleaned_line) - len(cleaned_line.lstrip(" "))
        # Split horizontal table gaps (>= 3 spaces)
        cells = [c.strip() for c in re.split(r" {3,}", stripped) if c.strip()]
        if len(cells) >= 2:
            if not in_table:
                table_count += 1
                in_table = True
            cell_count += len(cells)
            rebuilt.append(" | ".join(cells))
            prev_was_two_col = True
            continue

        # Continuation of a wrapped right-hand cell inside a 2+ column table
        if prev_was_two_col and leading_spaces >= 24 and rebuilt:
            # Join wrapped text onto the active right column
            rebuilt[-1] = f"{rebuilt[-1]} {stripped}"
            continue

        in_table = False
        prev_was_two_col = False
        single = _HORIZONTAL_SPACE_RE.sub(" ", stripped).strip()
        if re.match(r"^(?:\d{1,2}\.\s+[A-Z]|READ THIS FIRST\b|PRODAPT\b|Appendix:)", single):
            headings.append(single[:120])
        rebuilt.append(single)

    joined = "\n".join(rebuilt)
    joined = _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()
    return joined, table_count, cell_count, headings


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
    total_table_count = 0
    total_cell_count = 0
    all_headings: List[str] = []
    first_lines: List[str] = []

    for idx, page in enumerate(reader.pages, start=1):
        used_layout = False
        raw_layout = ""
        try:
            raw_layout = page.extract_text(extraction_mode="layout") or ""
        except Exception:
            raw_layout = ""
        try:
            if raw_layout and _MEANINGFUL_TEXT_RE.search(raw_layout):
                page_text = raw_layout
                used_layout = True
            else:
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

        if used_layout:
            normalized_page, p_tables, p_cells, p_headings = _normalize_pdf_layout_page(page_text)
            total_table_count += p_tables
            total_cell_count += p_cells
            all_headings.extend(p_headings)
        else:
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
            non_empty_lines = [ln.strip() for ln in normalized_page.splitlines() if ln.strip()]
            if non_empty_lines:
                first_lines.append(non_empty_lines[0])
            pages.append((idx, normalized_page))
            processed_pages.append(idx)
        else:
            empty_pages.append(idx)
            warnings.append(f"Page {idx} yielded no extractable text.")

    repeating_headers = sum(1 for ln in first_lines if first_lines.count(ln) >= 2) if len(first_lines) > 1 else 0
    combined = normalize_extracted_text("\n\n".join(text for _, text in pages))
    ocr_status = (
        "APPLIED"
        if "APPLIED" in ocr_statuses
        else (ocr_statuses[0] if ocr_statuses else ("NOT_NEEDED" if not empty_pages else "UNAVAILABLE_NO_OCR_ENGINE"))
    )
    unsup_items: List[str] = []
    if empty_pages and (has_images or ocr_status != "NOT_NEEDED"):
        unsup_items.append(f"Scanned or image-only pages without OCR text: {empty_pages[:20]}")
    elif empty_pages:
        unsup_items.append(f"Empty/unreadable PDF pages: {empty_pages[:20]}")

    para_count = sum(len([p for p in txt.split("\n\n") if p.strip()]) for _, txt in pages)
    manifest = _build_manifest(
        content=content,
        file_type="pdf",
        extracted_text=combined,
        total_units=num_pages,
        processed_units=processed_pages,
        empty_units=empty_pages,
        failed_units=failed_pages,
        extracted_text_sections=len(pages),
        extracted_paragraph_count=para_count,
        extracted_table_count=total_table_count,
        extracted_cell_count=total_cell_count,
        embedded_images=embedded_images,
        headers_footers_count=repeating_headers,
        section_headings=all_headings,
        ocr_status=ocr_status,
        warnings=warnings,
        unsupported_content=unsup_items,
    )
    if not combined or not _MEANINGFUL_TEXT_RE.search(combined):
        if has_images or num_pages > 0:
            raise ScannedPDFUnsupportedError(
                "PDF contains no extractable text; scanned or image-only PDFs require an OCR engine.",
                manifest=manifest,
            )
        raise ExtractionError("PDF document contains no meaningful extractable text.", manifest=manifest)

    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=num_pages,
        pages=pages,
        metadata={
            "extractor": "pypdf",
            "page_count": num_pages,
            "embedded_images": embedded_images[:40],
            "manifest": manifest,
        },
    )


def _extract_xml_text_elements(xml_bytes: bytes) -> List[str]:
    """Extract clean text segments from arbitrary OOXML sub-parts (footnotes, comments, charts)."""
    out: List[str] = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return out
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("p", "c", "cat", "val"):
            parts = [sub.text for sub in el.iter() if sub.tag.rsplit("}", 1)[-1] == "t" and sub.text]
            joined = " ".join("".join(parts).split()).strip()
            if joined:
                out.append(joined)
    if not out:
        raw_parts = [sub.text.strip() for sub in root.iter() if sub.tag.rsplit("}", 1)[-1] == "t" and sub.text and sub.text.strip()]
        if raw_parts:
            out.append(" ".join(raw_parts))
    return list(dict.fromkeys(out))


def _extract_docx(content: bytes) -> ExtractedDocument:
    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:
        raise ExtractionError("Malformed or unreadable DOCX document.") from exc

    blocks: List[str] = []
    warnings: List[str] = []
    section_headings: List[str] = []
    paragraph_count = 0
    headers_footers_count = 0

    # 1. Include all section headers & footers (default, first page, even page) + header/footer tables
    seen_hf: set[str] = set()
    for sec in getattr(document, "sections", []) or []:
        hf_pairs = (
            ("Header", getattr(sec, "header", None)),
            ("Footer", getattr(sec, "footer", None)),
            ("FirstPageHeader", getattr(sec, "first_page_header", None)),
            ("FirstPageFooter", getattr(sec, "first_page_footer", None)),
            ("EvenPageHeader", getattr(sec, "even_page_header", None)),
            ("EvenPageFooter", getattr(sec, "even_page_footer", None)),
        )
        for hf_kind, hf_obj in hf_pairs:
            if hf_obj is None:
                continue
            for p in getattr(hf_obj, "paragraphs", []) or []:
                t = " ".join((p.text or "").split()).strip()
                if t and t not in seen_hf:
                    seen_hf.add(t)
                    headers_footers_count += 1
                    blocks.append(f"[{hf_kind}] {t}")
            for tbl in getattr(hf_obj, "tables", []) or []:
                for row in tbl.rows:
                    cells = [" ".join((c.text or "").split()) for c in row.cells]
                    non_empty = [c for c in cells if c]
                    if non_empty:
                        row_txt = " | ".join(non_empty)
                        if row_txt not in seen_hf:
                            seen_hf.add(row_txt)
                            headers_footers_count += 1
                            blocks.append(f"[{hf_kind} Table] {row_txt}")

    # 2. Traverse body children in exact document reading order (paragraphs + tables + textboxes)
    tables_structured: List[Dict[str, Any]] = []
    table_count_seen = 0
    total_cell_count = 0
    seen_body_texts: set[str] = set()

    def _collect_table(tbl: docx.table.Table) -> None:
        nonlocal table_count_seen, total_cell_count
        table_count_seen += 1
        t_idx = table_count_seen
        rows_data: List[List[str]] = []
        blocks.append(f"[Table {t_idx}]")
        for row in tbl.rows:
            cells = [" ".join((cell.text or "").split()) for cell in row.cells]
            non_empty = [c for c in cells if c]
            if non_empty:
                total_cell_count += len(non_empty)
                rows_data.append(non_empty)
                blocks.append(" | ".join(non_empty))
            for cell in row.cells:
                for nested in getattr(cell, "tables", []) or []:
                    _collect_table(nested)
        if rows_data:
            tables_structured.append({"table_index": t_idx, "row_count": len(rows_data), "rows": rows_data[:120]})

    para_map = {p._p: p for p in document.paragraphs}
    tbl_map = {t._tbl: t for t in document.tables}
    body_el = getattr(getattr(document, "_body", None), "_body", None)
    if body_el is not None:
        for child in list(body_el):
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                p_obj = para_map.get(child)
                t_val = " ".join((p_obj.text if p_obj is not None else "".join(child.itertext())).split()).strip()
                if t_val:
                    paragraph_count += 1
                    seen_body_texts.add(t_val)
                    blocks.append(t_val)
                    style_name = str(getattr(getattr(p_obj, "style", None), "name", "") or "").lower()
                    if any(k in style_name for k in ("heading", "title", "subtitle")) or re.match(r"^\d+(?:\.\d+)*\.\s+\S", t_val):
                        section_headings.append(t_val[:140])
                # Also collect textboxes (<w:txbxContent>) embedded in drawing runs
                for tb in child.iter():
                    if tb.tag.rsplit("}", 1)[-1] == "txbxContent":
                        for tp in tb.iter():
                            if tp.tag.rsplit("}", 1)[-1] == "p":
                                tbx_txt = " ".join("".join(tp.itertext()).split()).strip()
                                if tbx_txt and tbx_txt not in seen_body_texts:
                                    seen_body_texts.add(tbx_txt)
                                    paragraph_count += 1
                                    blocks.append(f"[Textbox] {tbx_txt}")
            elif tag == "tbl":
                t_obj = tbl_map.get(child)
                if t_obj is not None:
                    _collect_table(t_obj)
    else:
        for paragraph in document.paragraphs:
            t_val = " ".join((paragraph.text or "").split()).strip()
            if t_val:
                paragraph_count += 1
                blocks.append(t_val)
        for table in document.tables:
            _collect_table(table)

    # 3. Inspect footnotes, endnotes, comments, charts, OLE objects, and embedded media inside DOCX zip
    embedded_images: List[Dict[str, Any]] = []
    charts_or_objects: List[Dict[str, Any]] = []
    unsupported_content: List[str] = []
    ocr_statuses: List[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = sorted(zf.namelist())
            for note_path, label in (
                ("word/footnotes.xml", "Footnote"),
                ("word/endnotes.xml", "Endnote"),
                ("word/comments.xml", "Comment"),
            ):
                if note_path in names:
                    for seg in _extract_xml_text_elements(zf.read(note_path)):
                        if seg and seg not in seen_body_texts:
                            blocks.append(f"[{label}] {seg}")
            for member in names:
                if member.startswith("word/charts/") and member.endswith(".xml"):
                    chart_labels = _extract_xml_text_elements(zf.read(member))
                    charts_or_objects.append(
                        {"type": "chart", "name": os.path.basename(member), "path": member, "labels": chart_labels[:25]}
                    )
                    if chart_labels:
                        blocks.append(f"[Chart {os.path.basename(member)}] " + " | ".join(chart_labels[:25]))
                elif member.startswith("word/embeddings/") and not member.endswith("/"):
                    charts_or_objects.append(
                        {"type": "embedded_ole_object", "name": os.path.basename(member), "path": member}
                    )
                    unsupported_content.append(f"Embedded binary OLE object: {os.path.basename(member)}")
                elif member.startswith("word/media/") and not member.endswith("/"):
                    raw_img = zf.read(member)
                    width = height = None
                    try:
                        with Image.open(io.BytesIO(raw_img)) as im:
                            width, height = im.size
                    except Exception:
                        pass
                    ocr_txt, ocr_st = _try_ocr_image_bytes(raw_img)
                    ocr_statuses.append(ocr_st)
                    if ocr_txt:
                        blocks.append(f"[Embedded Image Text: {os.path.basename(member)}] {ocr_txt}")
                    embedded_images.append(
                        {
                            "name": os.path.basename(member),
                            "path": member,
                            "width": width,
                            "height": height,
                            "size_bytes": len(raw_img),
                            "ocr_applied": bool(ocr_txt),
                        }
                    )
    except Exception:
        pass

    combined = normalize_extracted_text("\n\n".join(blocks))
    _ensure_meaningful_text(combined, source_label="DOCX document")

    section_count = max(1, len(section_headings))
    if embedded_images:
        ocr_applied_any = any(img.get("ocr_applied") for img in embedded_images)
        warnings.append(
            f"Detected {len(embedded_images)} embedded media image(s) inside DOCX container; visual content requires vision analysis if enabled."
        )
        if not ocr_applied_any:
            unsupported_content.append(f"Embedded DOCX media without OCR text ({len(embedded_images)} image(s))")

    ocr_status = (
        "APPLIED"
        if "APPLIED" in ocr_statuses
        else (ocr_statuses[0] if ocr_statuses else "NOT_NEEDED")
    )
    manifest = _build_manifest(
        content=content,
        file_type="docx",
        extracted_text=combined,
        total_units=1,
        processed_units=[1],
        empty_units=[],
        failed_units=[],
        extracted_text_sections=section_count,
        extracted_paragraph_count=paragraph_count,
        extracted_table_count=len(tables_structured),
        extracted_cell_count=total_cell_count,
        embedded_images=embedded_images,
        headers_footers_count=headers_footers_count,
        section_headings=section_headings,
        charts_or_objects=charts_or_objects,
        ocr_status=ocr_status,
        warnings=warnings,
        unsupported_content=unsupported_content,
    )
    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, combined)],
        metadata={
            "extractor": "python-docx",
            "paragraph_count": paragraph_count,
            "table_count": len(tables_structured),
            "tables": tables_structured,
            "section_headings": section_headings[:40],
            "charts_or_objects": charts_or_objects[:30],
            "embedded_images": embedded_images[:40],
            "manifest": manifest,
        },
    )


def extract_csv_document(content: bytes) -> ExtractedDocument:
    """Extract CSV rows while preserving column alignment, coordinates, and structural manifest."""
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
    cell_count = 0
    for row in reader:
        cleaned_cells = [c.strip() for c in row]
        non_empty = [c for c in cleaned_cells if c]
        if non_empty:
            cell_count += len(non_empty)
            rows_data.append(cleaned_cells)
            lines.append(" | ".join(non_empty))
    text = normalize_extracted_text("\n".join(lines))
    if not text:
        raise ExtractionError("CSV document contains no extractable cells.")
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    manifest = _build_manifest(
        content=content,
        file_type="csv",
        extracted_text=text,
        total_units=1,
        processed_units=[1],
        extracted_text_sections=1,
        extracted_table_count=1,
        extracted_cell_count=cell_count,
    )
    return ExtractedDocument(
        normalized_text=text,
        extracted_text_hash=text_hash,
        page_count=1,
        pages=[(1, text)],
        metadata={
            "extractor": "csv",
            "tables": [{"table_index": 1, "sheet_name": "CSV", "row_count": len(rows_data), "rows": rows_data[:2000]}],
            "manifest": manifest,
        },
    )


def _col_ref_to_index(ref: str) -> Optional[int]:
    letters = "".join(ch for ch in (ref or "").upper() if "A" <= ch <= "Z")
    if not letters:
        return None
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _resolve_xlsx_sheet_entries(zf: zipfile.ZipFile, names: set[str]) -> List[Tuple[str, str]]:
    """Return ordered `(sheet_name, zip_member_path)` pairs from workbook.xml + rels."""
    rel_map: Dict[str, str] = {}
    if "xl/_rels/workbook.xml.rels" in names:
        try:
            rel_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rel_root:
                rid = rel.attrib.get("Id")
                target = rel.attrib.get("Target") or ""
                if rid and target:
                    clean_t = target.lstrip("/")
                    if not clean_t.startswith("xl/"):
                        clean_t = f"xl/{clean_t}"
                    rel_map[rid] = clean_t
        except ET.ParseError:
            pass

    ordered: List[Tuple[str, str]] = []
    if "xl/workbook.xml" in names:
        try:
            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            for sh in wb_root.iter():
                if sh.tag.rsplit("}", 1)[-1] == "sheet":
                    name = sh.attrib.get("name") or f"Sheet {len(ordered) + 1}"
                    rid = next((v for k, v in sh.attrib.items() if k.endswith("}id") or k == "id"), None)
                    target = rel_map.get(rid or "")
                    if target and target in names:
                        ordered.append((name, target))
        except ET.ParseError:
            pass

    if ordered:
        seen_paths = {p for _, p in ordered}
        extra = [n for n in sorted(names) if n.startswith("xl/worksheets/sheet") and n.endswith(".xml") and n not in seen_paths]
        for p in extra:
            ordered.append((os.path.splitext(os.path.basename(p))[0], p))
        return ordered

    # Fallback: sort numerically by sheetN.xml rather than lexicographic sheet10 < sheet2
    def _num_key(path: str) -> int:
        m = re.search(r"sheet(\d+)\.xml$", path)
        return int(m.group(1)) if m else 99999

    fallback_paths = sorted(
        (n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")),
        key=_num_key,
    )
    return [(f"Sheet {idx}", p) for idx, p in enumerate(fallback_paths, start=1)]


def extract_xlsx_document(content: bytes) -> ExtractedDocument:
    """Extract every worksheet preserving sheet names, coordinates, formulas, merged cells, and media."""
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
                    if si.tag.rsplit("}", 1)[-1] == "si":
                        txt_parts = [el.text for el in si.iter() if el.tag.rsplit("}", 1)[-1] == "t" and el.text]
                        shared_strings.append("".join(txt_parts).strip())

            sheet_entries = _resolve_xlsx_sheet_entries(zf, names)
            pages: List[Tuple[int, str]] = []
            processed_sheets: List[int] = []
            empty_sheets: List[int] = []
            failed_sheets: List[int] = []
            tables: List[Dict[str, Any]] = []
            sheets_meta: List[Dict[str, Any]] = []
            all_lines: List[str] = []
            warnings: List[str] = []
            total_cells = 0

            for s_idx, (sheet_label, member_path) in enumerate(sheet_entries, start=1):
                try:
                    sroot = ET.fromstring(zf.read(member_path))
                except ET.ParseError:
                    failed_sheets.append(s_idx)
                    warnings.append(f"Sheet {s_idx} ({sheet_label}) contained malformed XML.")
                    continue

                merged_cells = [
                    mc.attrib.get("ref")
                    for mc in sroot.iter()
                    if mc.tag.rsplit("}", 1)[-1] == "mergeCell" and mc.attrib.get("ref")
                ]
                sheet_rows: List[List[str]] = []
                row_dicts: List[Dict[str, Any]] = []
                formulas_found: List[Dict[str, Any]] = []
                sheet_lines: List[str] = [f"[Sheet {s_idx}: {sheet_label}]"]
                if merged_cells:
                    sheet_lines.append(f"[Merged Ranges: {', '.join(merged_cells[:30])}]")

                for row_el in sroot.iter():
                    if row_el.tag.rsplit("}", 1)[-1] != "row":
                        continue
                    row_num = row_el.attrib.get("r")
                    indexed_cells: Dict[int, str] = {}
                    coord_map: Dict[str, str] = {}
                    display_vals: List[str] = []
                    for c_el in row_el:
                        if c_el.tag.rsplit("}", 1)[-1] != "c":
                            continue
                        ctype = c_el.attrib.get("t")
                        coord = c_el.attrib.get("r") or ""
                        col_idx = _col_ref_to_index(coord)
                        val: Optional[str] = None
                        formula_txt: Optional[str] = None
                        for child in c_el:
                            ctag = child.tag.rsplit("}", 1)[-1]
                            if ctag == "f" and child.text is not None:
                                formula_txt = child.text.strip()
                            elif ctag == "v" and child.text is not None:
                                raw_v = child.text.strip()
                                if ctype == "s" and raw_v.isdigit() and int(raw_v) < len(shared_strings):
                                    val = shared_strings[int(raw_v)]
                                elif ctype == "b":
                                    val = "TRUE" if raw_v in ("1", "true", "TRUE") else "FALSE"
                                else:
                                    val = raw_v
                            elif ctag == "is":
                                parts = [t.text for t in child.iter() if t.tag.rsplit("}", 1)[-1] == "t" and t.text]
                                val = "".join(parts).strip()
                        if formula_txt:
                            formulas_found.append({"coord": coord, "formula": f"={formula_txt}", "cached_value": val})
                        render_val = val if (val is not None and val != "") else (f"={formula_txt}" if formula_txt else None)
                        if render_val is not None and render_val != "":
                            total_cells += 1
                            display_vals.append(render_val)
                            if coord:
                                coord_map[coord] = render_val
                            if col_idx is not None:
                                indexed_cells[col_idx] = render_val

                    if display_vals:
                        max_c = max(indexed_cells.keys()) + 1 if indexed_cells else len(display_vals)
                        aligned_row = (
                            [indexed_cells.get(i, "") for i in range(max_c)]
                            if indexed_cells
                            else display_vals
                        )
                        sheet_rows.append(aligned_row)
                        row_dicts.append({"row": int(row_num) if row_num and row_num.isdigit() else len(sheet_rows), "cells": coord_map})
                        sheet_lines.append(" | ".join(display_vals))

                if sheet_rows:
                    processed_sheets.append(s_idx)
                    s_txt = normalize_extracted_text("\n".join(sheet_lines))
                    pages.append((s_idx, s_txt))
                    all_lines.extend(sheet_lines)
                    tables.append(
                        {
                            "table_index": s_idx,
                            "sheet_name": sheet_label,
                            "row_count": len(sheet_rows),
                            "rows": sheet_rows[:2000],
                            "merged_cells": merged_cells[:60],
                            "formulas": formulas_found[:200],
                            "truncated": len(sheet_rows) > 2000,
                        }
                    )
                    sheets_meta.append(
                        {
                            "sheet_index": s_idx,
                            "sheet_name": sheet_label,
                            "row_count": len(sheet_rows),
                            "merged_cells_count": len(merged_cells),
                            "formulas_count": len(formulas_found),
                            "sample_coords": row_dicts[:25],
                        }
                    )
                else:
                    empty_sheets.append(s_idx)
                    warnings.append(f"Sheet {s_idx} ({sheet_label}) had no readable cells.")

            charts_or_objects: List[Dict[str, Any]] = []
            embedded_images: List[Dict[str, Any]] = []
            for member in sorted(names):
                if member.startswith("xl/charts/") and member.endswith(".xml"):
                    chart_labels = _extract_xml_text_elements(zf.read(member))
                    charts_or_objects.append({"type": "chart", "name": os.path.basename(member), "path": member, "labels": chart_labels[:25]})
                    if chart_labels:
                        all_lines.append(f"[Chart {os.path.basename(member)}] " + " | ".join(chart_labels[:25]))
                elif member.startswith("xl/media/") and not member.endswith("/"):
                    raw_img = zf.read(member)
                    width = height = None
                    try:
                        with Image.open(io.BytesIO(raw_img)) as im:
                            width, height = im.size
                    except Exception:
                        pass
                    embedded_images.append(
                        {"name": os.path.basename(member), "path": member, "width": width, "height": height, "size_bytes": len(raw_img)}
                    )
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
    unsup: List[str] = []
    if embedded_images:
        unsup.append(f"Embedded workbook media ({len(embedded_images)} image(s)) not parsed via OCR")
    manifest = _build_manifest(
        content=content,
        file_type="xlsx",
        extracted_text=combined,
        total_units=len(sheet_entries),
        processed_units=processed_sheets,
        empty_units=empty_sheets,
        failed_units=failed_sheets,
        extracted_text_sections=len(pages),
        extracted_table_count=len(tables),
        extracted_cell_count=total_cells,
        embedded_images=embedded_images,
        section_headings=[s["sheet_name"] for s in sheets_meta],
        charts_or_objects=charts_or_objects,
        warnings=warnings,
        unsupported_content=unsup,
    )
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=max(1, len(sheet_entries)),
        pages=pages,
        metadata={
            "extractor": "xlsx-xml",
            "tables": tables,
            "sheets": sheets_meta,
            "charts_or_objects": charts_or_objects[:30],
            "embedded_images": embedded_images[:40],
            "manifest": manifest,
        },
    )


def extract_pptx_document(content: bytes) -> ExtractedDocument:
    """Extract every slide, table, speaker note, chart label, and embedded image from a PPTX deck."""
    if not content.startswith(b"PK\x03\x04"):
        raise ExtractionError("File signature does not match a valid PPTX presentation.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = set(zf.namelist())
            slide_candidates = [n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
            if not slide_candidates:
                raise ExtractionError("PPTX archive contains no slide XML files.")

            rel_map: Dict[str, str] = {}
            if "ppt/_rels/presentation.xml.rels" in names:
                try:
                    rel_root = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
                    for rel in rel_root:
                        rid = rel.attrib.get("Id")
                        target = rel.attrib.get("Target") or ""
                        if rid and target:
                            clean_t = target.lstrip("/")
                            if not clean_t.startswith("ppt/"):
                                clean_t = f"ppt/{clean_t}"
                            rel_map[rid] = clean_t
                except ET.ParseError:
                    pass

            ordered_slides: List[str] = []
            if "ppt/presentation.xml" in names:
                try:
                    pres_root = ET.fromstring(zf.read("ppt/presentation.xml"))
                    for sld_id in pres_root.iter():
                        if sld_id.tag.rsplit("}", 1)[-1] == "sldId":
                            rid = next((v for k, v in sld_id.attrib.items() if k.endswith("}id") or k == "id"), None)
                            target = rel_map.get(rid or "")
                            if target and target in names and target not in ordered_slides:
                                ordered_slides.append(target)
                except ET.ParseError:
                    pass
            if not ordered_slides:
                ordered_slides = sorted(
                    slide_candidates,
                    key=lambda p: int(re.search(r"slide(\d+)\.xml$", p).group(1)) if re.search(r"slide(\d+)\.xml$", p) else 99999,
                )

            pages: List[Tuple[int, str]] = []
            processed_slides: List[int] = []
            empty_slides: List[int] = []
            failed_slides: List[int] = []
            tables: List[Dict[str, Any]] = []
            slide_headings: List[str] = []
            charts_or_objects: List[Dict[str, Any]] = []
            warnings: List[str] = []
            total_cells = 0
            paragraph_count = 0

            for s_idx, s_path in enumerate(ordered_slides, start=1):
                try:
                    sroot = ET.fromstring(zf.read(s_path))
                except ET.ParseError:
                    failed_slides.append(s_idx)
                    warnings.append(f"Slide {s_idx} contained malformed XML.")
                    continue

                slide_lines: List[str] = [f"[Slide {s_idx}]"]
                # Extract tables (<a:tbl>) cleanly first
                for tbl_el in sroot.iter():
                    if tbl_el.tag.rsplit("}", 1)[-1] == "tbl":
                        t_rows: List[List[str]] = []
                        for tr in tbl_el:
                            if tr.tag.rsplit("}", 1)[-1] != "tr":
                                continue
                            cells: List[str] = []
                            for tc in tr:
                                if tc.tag.rsplit("}", 1)[-1] != "tc":
                                    continue
                                txt = " ".join(
                                    t.text.strip() for t in tc.iter() if t.tag.rsplit("}", 1)[-1] == "t" and t.text and t.text.strip()
                                )
                                if txt:
                                    cells.append(txt)
                            if cells:
                                total_cells += len(cells)
                                t_rows.append(cells)
                                slide_lines.append(" | ".join(cells))
                        if t_rows:
                            tables.append({"table_index": len(tables) + 1, "slide": s_idx, "row_count": len(t_rows), "rows": t_rows[:120]})

                # Extract paragraphs outside/inside text frames
                seen_slide_txt: set[str] = set()
                for p_el in sroot.iter():
                    if p_el.tag.rsplit("}", 1)[-1] == "p":
                        p_txt = " ".join(
                            t.text for t in p_el.iter() if t.tag.rsplit("}", 1)[-1] == "t" and t.text
                        )
                        p_clean = " ".join(p_txt.split()).strip()
                        if p_clean and p_clean not in seen_slide_txt:
                            seen_slide_txt.add(p_clean)
                            paragraph_count += 1
                            if len(seen_slide_txt) == 1:
                                slide_headings.append(f"Slide {s_idx}: {p_clean[:100]}")
                            slide_lines.append(p_clean)

                # Attach speaker notes if linked via slide rels
                s_base = os.path.basename(s_path)
                rels_path = f"ppt/slides/_rels/{s_base}.rels"
                if rels_path in names:
                    try:
                        s_rels = ET.fromstring(zf.read(rels_path))
                        for rel in s_rels:
                            tgt = (rel.attrib.get("Target") or "").replace("../", "ppt/").lstrip("/")
                            if not tgt.startswith("ppt/"):
                                tgt = f"ppt/{tgt}"
                            if "notesSlides/" in tgt and tgt in names:
                                for seg in _extract_xml_text_elements(zf.read(tgt)):
                                    if seg and not seg.isdigit() and seg not in seen_slide_txt:
                                        slide_lines.append(f"[Speaker Note] {seg}")
                    except ET.ParseError:
                        pass

                slide_txt = normalize_extracted_text("\n".join(slide_lines))
                if len(slide_lines) > 1 and _MEANINGFUL_TEXT_RE.search(slide_txt):
                    processed_slides.append(s_idx)
                    pages.append((s_idx, slide_txt))
                else:
                    empty_slides.append(s_idx)
                    warnings.append(f"Slide {s_idx} yielded no extractable text.")

            embedded_images: List[Dict[str, Any]] = []
            for member in sorted(names):
                if member.startswith("ppt/charts/") and member.endswith(".xml"):
                    chart_labels = _extract_xml_text_elements(zf.read(member))
                    charts_or_objects.append({"type": "chart", "name": os.path.basename(member), "path": member, "labels": chart_labels[:25]})
                    if chart_labels:
                        pages.append((len(pages) + 1, f"[Chart {os.path.basename(member)}] " + " | ".join(chart_labels[:25])))
                elif member.startswith("ppt/media/") and not member.endswith("/"):
                    raw_img = zf.read(member)
                    width = height = None
                    try:
                        with Image.open(io.BytesIO(raw_img)) as im:
                            width, height = im.size
                    except Exception:
                        pass
                    embedded_images.append(
                        {"name": os.path.basename(member), "path": member, "width": width, "height": height, "size_bytes": len(raw_img)}
                    )
    except ExtractionError:
        raise
    except zipfile.BadZipFile as exc:
        raise ExtractionError("Uploaded PPTX file is not a valid ZIP archive.") from exc
    except ET.ParseError as exc:
        raise ExtractionError("Malformed XML inside PPTX presentation.") from exc

    combined = normalize_extracted_text("\n\n".join(txt for _, txt in pages))
    if not combined or not _MEANINGFUL_TEXT_RE.search(combined):
        raise ExtractionError("PPTX presentation contains no readable text content.")

    unsup: List[str] = []
    if embedded_images:
        unsup.append(f"Embedded slide media ({len(embedded_images)} image(s)) not parsed via OCR")
        warnings.append(f"Detected {len(embedded_images)} embedded media image(s) in PPTX slides.")
    manifest = _build_manifest(
        content=content,
        file_type="pptx",
        extracted_text=combined,
        total_units=len(ordered_slides),
        processed_units=processed_slides,
        empty_units=empty_slides,
        failed_units=failed_slides,
        extracted_text_sections=len(pages),
        extracted_paragraph_count=paragraph_count,
        extracted_table_count=len(tables),
        extracted_cell_count=total_cells,
        embedded_images=embedded_images,
        section_headings=slide_headings,
        charts_or_objects=charts_or_objects,
        slide_count=len(ordered_slides),
        warnings=warnings,
        unsupported_content=unsup,
    )
    text_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()
    return ExtractedDocument(
        normalized_text=combined,
        extracted_text_hash=text_hash,
        page_count=max(1, len(ordered_slides)),
        pages=pages,
        metadata={
            "extractor": "pptx-xml",
            "slide_count": len(ordered_slides),
            "tables": tables,
            "charts_or_objects": charts_or_objects[:30],
            "embedded_images": embedded_images[:40],
            "manifest": manifest,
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
    paras = [p for p in combined.split("\n\n") if p.strip()]
    manifest = _build_manifest(
        content=content,
        file_type="txt",
        extracted_text=combined,
        total_units=1,
        processed_units=[1],
        extracted_text_sections=max(1, len(paras)),
        extracted_paragraph_count=len(paras),
    )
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
    if document_type in (DocumentType.TXT, DocumentType.MARKDOWN, DocumentType.JSON):
        return _extract_txt(content)
    if document_type == DocumentType.CSV:
        return extract_csv_document(content)
    raise ExtractionError(f"Unsupported document type for extraction: {document_type.value}")
