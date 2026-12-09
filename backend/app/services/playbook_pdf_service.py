"""PDF Export Service for Phase 11 Expansion Playbooks using ReportLab.

Produces branded A4 PDF documents with a cover page, section index,
wrapped multi-page tables, page numbering ("Page X of Y"), footers,
safe special-character escaping, path-traversal protection, and atomic
cleanup on failure.
"""

from __future__ import annotations

import logging
import os
import re
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple
from uuid import UUID
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from ..config import settings
from ..models.expansion_playbook import ExpansionPlaybook
from ..schemas.playbook import PlaybookResponse
from .playbook_service import (
    PlaybookError,
    PlaybookNotFoundError,
    PlaybookOwnershipError,
    get_playbook_by_id,
)

logger = logging.getLogger(__name__)

_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class PlaybookPdfError(PlaybookError):
    """Raised when PDF generation or retrieval fails."""


def get_playbook_storage_dir() -> Path:
    """Resolve and ensure the configured playbook PDF storage directory."""
    raw = Path(settings.PLAYBOOK_STORAGE_DIR)
    if not raw.is_absolute():
        backend_root = Path(__file__).resolve().parent.parent.parent
        raw = backend_root / raw
    resolved = raw.resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def build_safe_pdf_filename(playbook_id: UUID, version: int) -> str:
    """Construct a deterministic, traversal-safe PDF filename."""
    return f"prodapt_playbook_{playbook_id}_v{version}.pdf"


def resolve_safe_pdf_path(filename: str) -> Path:
    """Resolve a PDF filename strictly inside the playbook storage directory."""
    if not filename or not _SAFE_FILENAME_RE.match(filename) or ".." in filename:
        raise PlaybookPdfError("Invalid PDF filename.")
    base_dir = get_playbook_storage_dir()
    candidate = (base_dir / filename).resolve()
    if not candidate.is_relative_to(base_dir):
        raise PlaybookPdfError("Invalid PDF storage path.")
    return candidate


def _sanitize_text_for_pdf(text: Optional[str], limitations: set[str]) -> str:
    """Escape XML entities and safely handle characters outside Helvetica WinAnsi."""
    if not text:
        return ""
    cleaned_chars: List[str] = []
    has_non_latin = False
    for ch in str(text):
        code = ord(ch)
        if ch in ("\n", "\r", "\t") or (32 <= code <= 255):
            cleaned_chars.append(ch)
        elif ch in ("—", "–", "•", "₹", "€", "£", "¥", "×", "≤", "≥", "°", "±", "→", "←", "™", "®", "©", "✓", "’", "‘", "“", "”", "…"):
            replacements = {
                "—": "-",
                "–": "-",
                "•": "*",
                "₹": "INR ",
                "€": "EUR ",
                "£": "GBP ",
                "¥": "CNY/JPY ",
                "×": "x",
                "≤": "<=",
                "≥": ">=",
                "°": " deg ",
                "±": "+/-",
                "→": "->",
                "←": "<-",
                "™": "(TM)",
                "®": "(R)",
                "©": "(C)",
                "✓": "[OK]",
                "’": "'",
                "‘": "'",
                "“": '"',
                "”": '"',
                "…": "...",
            }
            cleaned_chars.append(replacements[ch])
        else:
            has_non_latin = True
            cleaned_chars.append("?")
    if has_non_latin:
        limitations.add(
            "Regional/non-Latin script characters were replaced with '?' because built-in PDF Helvetica font lacks Unicode glyph coverage; view the web UI for full regional script."
        )
    escaped = xml_escape("".join(cleaned_chars))
    return escaped.replace("\n", "<br/>")


class _NumberedCanvas(canvas.Canvas):
    """Two-pass canvas rendering footer with report title, date, and Page X of Y."""

    def __init__(self, *args, report_title: str = "", generated_label: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._report_title = report_title[:65]
        self._generated_label = generated_label

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(num_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, page_count: int) -> None:
        page_num = self._pageNumber
        self.saveState()
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(18 * mm, 16 * mm, A4[0] - 18 * mm, 16 * mm)

        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(18 * mm, 11 * mm, f"{self._report_title}  |  Generated: {self._generated_label}")
        self.drawRightString(A4[0] - 18 * mm, 11 * mm, f"Page {page_num} of {page_count}")
        self.restoreState()


def _build_styles():
    base = getSampleStyleSheet()
    return {
        "cover_kicker": ParagraphStyle(
            "CoverKicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=colors.HexColor("#087A5B"),
            spaceAfter=6,
        ),
        "cover_title": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=28,
            textColor=colors.HexColor("#0F172A"),
            alignment=0,
            spaceAfter=10,
        ),
        "cover_sub": ParagraphStyle(
            "CoverSub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#475569"),
            spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "SectionH1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#07372F"),
            spaceBefore=10,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "SectionH2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#334155"),
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "BodyText",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=4,
        ),
        "muted": ParagraphStyle(
            "MutedText",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#64748B"),
            spaceAfter=4,
        ),
        "warning": ParagraphStyle(
            "WarningText",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#991B1B"),
            spaceAfter=3,
        ),
        "cell": ParagraphStyle(
            "TableCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10.5,
            textColor=colors.HexColor("#1E293B"),
        ),
        "cell_hdr": ParagraphStyle(
            "TableCellHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10.5,
            textColor=colors.white,
        ),
    }


def _styled_table(
    columns: List[str],
    rows: List[List[str]],
    styles: dict,
    limitations: set[str],
    usable_width: float,
) -> Table:
    col_count = max(len(columns), 1)
    col_width = usable_width / col_count
    header_row = [Paragraph(_sanitize_text_for_pdf(c, limitations), styles["cell_hdr"]) for c in columns]
    body_rows = [
        [Paragraph(_sanitize_text_for_pdf(cell, limitations), styles["cell"]) for cell in row[:col_count]]
        for row in rows
    ]
    tbl = Table([header_row] + body_rows, colWidths=[col_width] * col_count, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#064B3C")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def render_playbook_pdf_to_path(
    playbook: PlaybookResponse,
    target_path: Path,
) -> Tuple[int, List[str]]:
    """Render a PlaybookResponse to an A4 PDF at target_path using atomic temp write."""
    limitations: set[str] = set()
    styles = _build_styles()
    generated_label = playbook.generated_at.strftime("%Y-%m-%d %H:%M UTC")
    usable_width = A4[0] - 36 * mm

    story = []

    # Cover Page
    story.append(Spacer(1, 18 * mm))
    story.append(Paragraph("PRODAPT MARKET EXPANSION PLATFORM", styles["cover_kicker"]))
    story.append(Paragraph(_sanitize_text_for_pdf(playbook.title, limitations), styles["cover_title"]))
    story.append(
        Paragraph(
            _sanitize_text_for_pdf(
                f"Structured 17-section Expansion Playbook synthesized from multi-agent analysis for {playbook.product_name}.",
                limitations,
            ),
            styles["cover_sub"],
        )
    )
    story.append(Spacer(1, 6 * mm))

    sq_sum = playbook.source_quality_summary or {}
    meta_rows = [
        ["Analysis Run", playbook.run_display_name or playbook.title],
        ["Product Name", playbook.product_name],
        ["Target Location", playbook.target_location or "Not specified / Multi-state evaluation"],
        ["Completion Status", playbook.completion_status.value],
        ["Playbook Version", f"v{playbook.version}"],
        ["Generated At", generated_label],
        ["Agents Included", f"{len(playbook.available_agents)} of 10"],
        [
            "Evidence Quality",
            f"Citations={sq_sum.get('total_citations', len(playbook.citations))} "
            f"(High={sq_sum.get('high_quality', 0)}, Med={sq_sum.get('medium_quality', 0)}, "
            f"Low={sq_sum.get('low_quality', 0)}, Unverified={sq_sum.get('unverified', 0)})",
        ],
        [
            "Fallback Agents",
            ", ".join(sq_sum.get("fallback_agents") or []) or "None",
        ],
        ["Human Review Required", "Yes - see Section 17" if playbook.human_review_required else "No blocking flags"],
    ]
    story.append(_styled_table(["Report Metadata", "Value"], meta_rows, styles, limitations, usable_width))
    story.append(Spacer(1, 10 * mm))

    if playbook.completion_status.value != "COMPLETE":
        lim_preview = "; ".join(playbook.limitations[:3]) or f"Missing agent outputs: {', '.join(playbook.missing_agents) or 'see limitations'}"
        story.append(
            Paragraph(
                _sanitize_text_for_pdf(
                    f"QUALITY GATE NOTICE ({playbook.completion_status.value}): {lim_preview}",
                    limitations,
                ),
                styles["warning"],
            )
        )
    story.append(
        Paragraph(
            "Accuracy Notice: Documented Knowledge Base facts, AI-generated recommendations, explicit assumptions, and illustrative scenarios are distinguished throughout this report. Missing metrics are never fabricated.",
            styles["muted"],
        )
    )
    story.append(PageBreak())

    # Table of Contents / Section Index
    story.append(Paragraph("Table of Contents", styles["h1"]))
    toc_rows = [
        [str(sec.section_number), sec.title, sec.status.value, ", ".join(sec.source_agents) or "None"]
        for sec in playbook.sections
    ]
    story.append(
        _styled_table(["#", "Section Title", "Status", "Source Agents"], toc_rows, styles, limitations, usable_width)
    )
    story.append(PageBreak())

    # 17 Sections
    for sec in playbook.sections:
        header_block = [
            Paragraph(
                _sanitize_text_for_pdf(f"{sec.section_number}. {sec.title}  [{sec.status.value}]", limitations),
                styles["h1"],
            ),
            Paragraph(_sanitize_text_for_pdf(sec.summary, limitations), styles["body"]),
        ]
        story.append(KeepTogether(header_block))

        for warn in sec.warnings:
            story.append(Paragraph(_sanitize_text_for_pdf(f"WARNING: {warn}", limitations), styles["warning"]))

        for item in sec.items:
            badge = f"[{item.claim_type.value}]"
            conf = f" (Confidence: {item.confidence})" if item.confidence else ""
            hr = " [HUMAN REVIEW]" if item.human_review_required else ""
            cits = f" [Sources: {', '.join(item.citation_keys)}]" if getattr(item, "citation_keys", None) else ""
            line = f"<b>{_sanitize_text_for_pdf(item.label, limitations)}</b> {badge}{_sanitize_text_for_pdf(conf + hr + cits, limitations)}: {_sanitize_text_for_pdf(item.value, limitations)}"
            story.append(Paragraph(line, styles["body"]))

        for tbl in sec.tables:
            story.append(Spacer(1, 2 * mm))
            title_suffix = " [ILLUSTRATIVE - NOT A FORECAST]" if tbl.is_illustrative else ""
            story.append(
                Paragraph(
                    _sanitize_text_for_pdf(f"{tbl.title}{title_suffix}", limitations),
                    styles["h2"],
                )
            )
            if tbl.rows:
                story.append(_styled_table(tbl.columns, tbl.rows, styles, limitations, usable_width))
            story.append(Spacer(1, 3 * mm))

        if sec.section_number == 16 and getattr(playbook, "citations", None):
            cit_rows = [
                [
                    c.citation_key,
                    str(getattr(c, "source_title", None) or "Untitled"),
                    str(getattr(c, "source_url", None) or "No URL"),
                    str(getattr(c, "publication_date", None) or "Undated"),
                    str(getattr(c, "retrieved_at", None) or "N/A")[:10],
                    str(getattr(c, "quality_label", None) or "UNVERIFIED"),
                ]
                for c in playbook.citations[:35]
            ]
            if cit_rows:
                story.append(
                    Paragraph(
                        _sanitize_text_for_pdf("Verified Source Traceability Log (URLs & Dates)", limitations),
                        styles["h2"],
                    )
                )
                story.append(
                    _styled_table(
                        ["Key", "Source Title", "URL", "Published", "Retrieved", "Quality"],
                        cit_rows,
                        styles,
                        limitations,
                        usable_width,
                    )
                )
                story.append(Spacer(1, 3 * mm))

        for miss in sec.missing_data_notes:
            story.append(
                Paragraph(_sanitize_text_for_pdf(f"Unavailable / Gap: {miss}", limitations), styles["muted"])
            )
        story.append(Spacer(1, 4 * mm))

    tmp_fd, tmp_name = tempfile.mkstemp(prefix="pb_", suffix=".pdf", dir=str(target_path.parent))
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)

    try:
        doc = SimpleDocTemplate(
            str(tmp_path),
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=22 * mm,
            title=playbook.title,
            author="Prodapt AI Platform",
        )
        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: _NumberedCanvas(
                *args,
                report_title=playbook.title,
                generated_label=generated_label,
                **kwargs,
            ),
        )
        os.replace(tmp_path, target_path)
        size_bytes = target_path.stat().st_size
        return size_bytes, sorted(limitations)
    except Exception as exc:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                logger.warning("Failed to clean up temporary PDF file %s", tmp_path)
        raise PlaybookPdfError("Failed to generate PDF document.") from exc


def export_playbook_pdf(
    db: Session,
    playbook_id: UUID,
    *,
    product_id: Optional[UUID] = None,
) -> Tuple[str, Path, int, List[str]]:
    """Generate and persist PDF filename on the ExpansionPlaybook record."""
    playbook = get_playbook_by_id(db, playbook_id, product_id=product_id)
    filename = build_safe_pdf_filename(playbook.playbook_id, playbook.version)
    target_path = resolve_safe_pdf_path(filename)

    size_bytes, font_limitations = render_playbook_pdf_to_path(playbook, target_path)

    record = db.query(ExpansionPlaybook).filter(ExpansionPlaybook.id == playbook_id).first()
    if record is None:
        raise PlaybookNotFoundError(f"Expansion playbook {playbook_id} not found.")
    record.pdf_filename = filename
    db.commit()

    return filename, target_path, size_bytes, font_limitations


def get_playbook_pdf_file(
    db: Session,
    playbook_id: UUID,
    *,
    product_id: Optional[UUID] = None,
) -> Tuple[str, Path]:
    """Return safe (filename, path) for an exported playbook PDF, generating if missing."""
    record = db.query(ExpansionPlaybook).filter(ExpansionPlaybook.id == playbook_id).first()
    if record is None:
        raise PlaybookNotFoundError(f"Expansion playbook {playbook_id} not found.")
    if product_id is not None and record.product_id != product_id:
        raise PlaybookOwnershipError(
            f"Playbook {playbook_id} does not belong to product {product_id}."
        )

    if record.pdf_filename:
        candidate = resolve_safe_pdf_path(record.pdf_filename)
        if candidate.exists() and candidate.is_file():
            return record.pdf_filename, candidate

    filename, path, _, _ = export_playbook_pdf(db, playbook_id, product_id=product_id)
    return filename, path
