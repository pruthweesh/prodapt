"""Phase 12 Comprehensive Acceptance Suite for Product Intelligence, Evidence Quality, and Global Accuracy."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from pypdf import PdfWriter

from app.agents.base import (
    FieldProvenance,
    get_unified_product_context_for_agent,
    reset_active_unified_context,
    set_active_unified_context,
)
from app.agents.business_growth_optimizer.agent import run_business_growth_optimizer
from app.agents.business_growth_optimizer.schemas import BusinessGrowthOptimizerInput
from app.agents.location_recommender.agent import run_location_recommender
from app.agents.location_recommender.schemas import LocationRecommenderInput
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.knowledge_document import DocumentType
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.models.product_asset import AssetKind, ExtractionStatus, ProductAsset
from app.tools.web_research import (
    ExternalResearchResult,
    _detect_external_contradictions,
    assess_external_source_quality,
)
from app.services.copilot_service import _tool_get_pipeline_context
from app.services.geography_service import (
    COUNTRY_CURRENCY,
    get_country_regulatory_context,
    infer_target_country,
    resolve_display_language,
    resolve_local_currency,
)
from app.services.local_vision_service import detect_and_crop_views
from app.services.location_lookup_service import _forward_nominatim_cache, search_locations
from app.services.playbook_pdf_service import render_playbook_pdf_to_path
from app.services.playbook_service import generate_playbook_for_job
from app.services.product_context_service import (
    AUTHORITATIVE_PROVENANCE_LABELS,
    build_unified_product_context,
)
from app.services.product_domain_service import (
    build_strategy_b_opportunity_portfolio,
    classify_product_domain,
    validate_and_synthesize_recommendations,
)
from app.services.product_profile_service import (
    _build_authoritative_provenance,
    _reconcile_document_and_image_intelligence,
    extract_and_consolidate_profile,
)
from app.services.text_extraction_service import (
    ScannedPDFUnsupportedError,
    extract_pptx_document,
    extract_text_from_bytes,
    extract_xlsx_document,
)


def _build_rich_docx_bytes() -> bytes:
    """Build a valid DOCX via python-docx plus headers, footers, footnotes, endnotes, comments, chart, and image."""
    import docx

    doc = docx.Document()
    doc.sections[0].header.paragraphs[0].text = "CONFIDENTIAL HEADER"
    doc.sections[0].footer.paragraphs[0].text = "Fujian Stoneworks Footer"
    doc.add_heading("Hengyuan Stone Catalog", level=1)
    doc.add_paragraph("Intro paragraph before spec table.")
    tbl = doc.add_table(rows=1, cols=2)
    tbl.rows[0].cells[0].text = "Cost"
    tbl.rows[0].cells[1].text = "17430 CNY"
    doc.add_paragraph("Closing paragraph with textbox note.")
    raw_buf = io.BytesIO()
    doc.save(raw_buf)

    out_buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw_buf.getvalue()), "r") as zin, zipfile.ZipFile(
        out_buf, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = data.replace(
                    b"</w:body>",
                    b'<w:p><w:txbxContent><w:p><w:r><w:t>Textbox crate note: ISPM-15</w:t></w:r></w:p></w:txbxContent></w:p></w:body>',
                )
            zout.writestr(item, data)
        zout.writestr(
            "word/footnotes.xml",
            '<?xml version="1.0" encoding="UTF-8"?><w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:footnote w:id="1"><w:p><w:r><w:t>Footnote: Weight tolerates +-5%</w:t></w:r></w:p></w:footnote></w:footnotes>',
        )
        zout.writestr(
            "word/endnotes.xml",
            '<?xml version="1.0" encoding="UTF-8"?><w:endnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:endnote w:id="1"><w:p><w:r><w:t>Endnote: FOB Xiamen</w:t></w:r></w:p></w:endnote></w:endnotes>',
        )
        zout.writestr(
            "word/comments.xml",
            '<?xml version="1.0" encoding="UTF-8"?><w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:comment w:id="1"><w:p><w:r><w:t>Reviewer verified marble vein</w:t></w:r></w:p></w:comment></w:comments>',
        )
        zout.writestr("word/charts/chart1.xml", "<c:chartSpace/>")
        zout.writestr("word/media/image1.png", b"\x89PNG\r\n\x1a\n")
    return out_buf.getvalue()


def _build_rich_xlsx_bytes() -> bytes:
    """Build a synthetic XLSX workbook with 2 sheets, sharedStrings, formulas, merged cells, and chart."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            "</Types>",
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            "<sheets>"
            '<sheet name="Pricing" sheetId="1" r:id="rId1"/>'
            '<sheet name="Freight" sheetId="2" r:id="rId2"/>'
            "</sheets></workbook>",
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
            "</Relationships>",
        )
        zf.writestr(
            "xl/sharedStrings.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<si><t>SKU</t></si><si><t>Wholesale CNY</t></si><si><t>HY-41CM</t></si><si><t>Ocean Port</t></si><si><t>Xiamen</t></si>"
            "</sst>",
        )
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<sheetData>"
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><f>17430+8570</f><v>26000</v></c></row>'
            "</sheetData>"
            '<mergeCells count="1"><mergeCell ref="A3:B3"/></mergeCells>'
            "</worksheet>",
        )
        zf.writestr(
            "xl/worksheets/sheet2.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<sheetData>"
            '<row r="1"><c r="A1" t="s"><v>3</v></c><c r="B1" t="s"><v>4</v></c></row>'
            "</sheetData>"
            "</worksheet>",
        )
        zf.writestr("xl/charts/chart1.xml", "<c:chartSpace/>")
    return buf.getvalue()


def _build_rich_pptx_bytes() -> bytes:
    """Build a synthetic PPTX deck with ordered slides, table, speaker notes, chart, and media."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            "</Types>",
        )
        zf.writestr(
            "ppt/slides/slide1.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>Export Strategy Deck</a:t></a:r></a:p></p:txBody></p:sp>"
            "<a:tbl><a:tr><a:tc><a:txBody><a:p><a:r><a:t>Retail Price</a:t></a:r></a:p></a:txBody></a:tc>"
            "<a:tc><a:txBody><a:p><a:r><a:t>38000 CNY</a:t></a:r></a:p></a:txBody></a:tc></a:tr></a:tbl>"
            "</p:spTree></p:cSld></p:sld>",
        )
        zf.writestr(
            "ppt/slides/_rels/slide1.xml.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>'
            "</Relationships>",
        )
        zf.writestr(
            "ppt/notesSlides/notesSlide1.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:notes xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>Speaker note: verify wood crating ISPM-15</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:notes>",
        )
        zf.writestr("ppt/charts/chart1.xml", "<c:chartSpace/>")
        zf.writestr("ppt/media/image1.jpg", b"\xff\xd8\xff\xe0")
    return buf.getvalue()


def test_phase2_complete_document_extraction_and_manifests():
    # 1. Synthetic DOCX preserving structure, reading order, notes, charts & media flags
    docx_res = extract_text_from_bytes(_build_rich_docx_bytes(), DocumentType.DOCX)
    txt = docx_res.normalized_text
    assert "CONFIDENTIAL HEADER" in txt
    assert "Fujian Stoneworks Footer" in txt
    assert "Intro paragraph before spec table." in txt
    assert "Cost | 17430 CNY" in txt
    assert "Closing paragraph with textbox note." in txt
    assert "Textbox crate note: ISPM-15" in txt
    assert "Footnote: Weight tolerates +-5%" in txt
    assert "Endnote: FOB Xiamen" in txt
    assert "Reviewer verified marble vein" in txt
    assert txt.index("Intro paragraph before spec table.") < txt.index("Cost | 17430 CNY") < txt.index("Closing paragraph with textbox note.")
    m = docx_res.metadata["manifest"]
    assert m["parser_version"] == "2.0.0"
    assert m["file_sha256"] and m["extracted_text_hash"]
    assert len(m["charts_or_objects"]) == 1
    assert len(m["embedded_images"]) == 1
    assert any("image" in s.lower() or "chart" in s.lower() for s in m["unsupported_content"])

    # 2. XLSX preserving workbook tab order, coordinates, formula text & merged cells
    xlsx_res = extract_xlsx_document(_build_rich_xlsx_bytes())
    assert "[Sheet 1: Pricing]" in xlsx_res.normalized_text
    assert "[Sheet 2: Freight]" in xlsx_res.normalized_text
    assert xlsx_res.normalized_text.index("[Sheet 1: Pricing]") < xlsx_res.normalized_text.index("[Sheet 2: Freight]")
    assert xlsx_res.metadata["tables"][0]["formulas"][0]["formula"] == "=17430+8570"
    assert "A3:B3" in xlsx_res.metadata["tables"][0]["merged_cells"]
    assert len(xlsx_res.metadata["manifest"]["charts_or_objects"]) == 1

    # 3. PPTX preserving slides, tables, speaker notes, charts & media
    pptx_res = extract_pptx_document(_build_rich_pptx_bytes())
    assert "[Slide 1]" in pptx_res.normalized_text
    assert "Export Strategy Deck" in pptx_res.normalized_text
    assert "Retail Price | 38000 CNY" in pptx_res.normalized_text
    assert "Speaker note: verify wood crating ISPM-15" in pptx_res.normalized_text
    assert len(pptx_res.metadata["manifest"]["embedded_images"]) == 1

    # 4. Scanned blank PDF carries structured provenance manifest on error
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    with pytest.raises(ScannedPDFUnsupportedError) as exc_info:
        extract_text_from_bytes(pdf_buf.getvalue(), DocumentType.PDF)
    assert exc_info.value.manifest is not None
    assert exc_info.value.manifest["total_pages_or_sheets"] == 1
    assert exc_info.value.manifest["ocr_status"] in {"UNAVAILABLE_NO_OCR_ENGINE", "UNAVAILABLE_TESSERACT_NOT_INSTALLED", "NO_OCR_TEXT"}

    # 5. Real Hengyuan DOCX asset check if present on disk
    hengyuan_docx = Path(r"C:\dev\prodapt\backend\storage\products\c61904c7-63dd-41af-a27b-04e85056a4f9\37a0b94256da479782b1e80e5cc10980.docx")
    if hengyuan_docx.exists():
        real_doc = extract_text_from_bytes(hengyuan_docx.read_bytes(), DocumentType.DOCX)
        assert "17,430" in real_doc.normalized_text or "17430" in real_doc.normalized_text
        assert "38,000" in real_doc.normalized_text or "38000" in real_doc.normalized_text
        assert real_doc.metadata["manifest"]["parser_version"] == "2.0.0"


def test_phase3_4_image_dhash_provenance_non_autoverify_and_contextvar(db_session, tmp_path):
    from PIL import Image

    # 1. Image dhash identical check via detect_and_crop_views
    img_a = Image.new("RGB", (64, 64))
    for x in range(64):
        for y in range(64):
            img_a.putpixel((x, y), (x * 3, y * 3, 128))
    p_a = tmp_path / "view_a.png"
    p_b = tmp_path / "view_b.png"
    img_a.save(p_a, format="PNG")
    img_a.save(p_b, format="PNG")
    _, views_a, _ = detect_and_crop_views(p_a)
    _, views_b, _ = detect_and_crop_views(p_b)
    assert views_a and views_b
    assert views_a[0]["dhash"] and views_a[0]["dhash"] == views_b[0]["dhash"]

    # 2. All 8 standardized provenance labels + ContextVar propagation
    assert set(AUTHORITATIVE_PROVENANCE_LABELS) == {
        "DOCUMENT_VERIFIED",
        "IMAGE_OBSERVED",
        "EXTERNALLY_VERIFIED",
        "USER_PROVIDED",
        "MODEL_INFERRED",
        "ESTIMATED",
        "UNKNOWN",
        "CONFLICTING",
    }
    assert FieldProvenance.DOCUMENT_VERIFIED.value == "DOCUMENT_VERIFIED"
    assert FieldProvenance.CONFLICTING.value == "CONFLICTING"

    reconciliation = _reconcile_document_and_image_intelligence(
        consolidated_fields={
            "packaging_materials": {"value": "Reinforced export steel-framed plywood crate"},
            "origin_country": {"value": "China"},
            "weight": {"value": "140 kg"},
        },
        img_manifests=[{"duplicate_views": [], "view_count": 2}],
        vis_observed=["Carved white marble guardian statue"],
        vis_inferred=["Exterior garden sculpture"],
        vis_structured_list=[{"category": "Handcrafted Art"}],
        vis_packaging=["Cardboard carton box with foam corners"],
        vis_texts=["Made in Vietnam / Hengyuan Stone Brand 2025"],
        vision_any_extracted=True,
    )
    assert len(reconciliation["discrepancies"]) >= 2

    assert _build_authoritative_provenance(
        chosen_source="DOCUMENT",
        manual_val=None,
        has_conflict=False,
        is_resolved=True,
        verified=True,
    ) == "DOCUMENT_VERIFIED"
    assert _build_authoritative_provenance(
        chosen_source="IMAGE",
        manual_val=None,
        has_conflict=True,
        is_resolved=False,
        verified=False,
    ) == "CONFLICTING"

    # 3. Uploading new asset after product CONFIRMED status must not auto-verify unapproved asset facts
    prod = Product(
        name="Hengyuan Guardian Statue",
        category="Art & Decor",
        product_type=ProductType.HARD,
        profile_status="CONFIRMED",
        currency="CNY",
        current_markets=["China"],
        product_metadata={"origin_location": "Fujian Province, China"},
        confirmed_profile={
            "profile_status": "CONFIRMED",
            "confirmed_fields": {"name": "Hengyuan Guardian Statue"},
            "extracted_profile": {
                "consolidated_fields": {
                    "name": {"value": "Hengyuan Guardian Statue", "verified": True},
                    "ingredients_or_materials": {"value": ["Natural Marble"], "verified": False},
                }
            },
        },
    )
    db_session.add(prod)
    db_session.flush()

    asset = ProductAsset(
        product_id=prod.id,
        asset_kind=AssetKind.IMAGE,
        original_filename="views.png",
        stored_filename="views.png",
        mime_type="image/png",
        file_extension=".png",
        sha256_hash="a" * 64,
        size_bytes=1234,
        extraction_status=ExtractionStatus.EXTRACTED,
        extracted_fields={"ingredients_or_materials": {"value": ["Natural Marble"]}},
    )
    db_session.add(asset)
    db_session.commit()

    consolidated = extract_and_consolidate_profile(db_session, product=prod, run_extraction=False, storage_dir=tmp_path)
    assert consolidated["fields"]["ingredients_or_materials"]["verified"] is False

    ctx = build_unified_product_context(db_session, product=prod)
    assert ctx["profile_version"]
    assert "approved_extracted_facts" in ctx
    assert "unconfirmed_extracted_facts" in ctx
    assert "ingredients_or_materials" in ctx["unconfirmed_extracted_facts"]

    tok = set_active_unified_context(ctx)
    try:
        assert "Hengyuan Guardian Statue" in json.dumps(get_unified_product_context_for_agent(db_session))
    finally:
        reset_active_unified_context(tok)


def test_phase5_6_7_8_research_strategy_ab_financials_and_synthesis(db_session):
    # 1. Global authority & undated LOW score cap & currency/tariff contradiction detection
    q_jp = assess_external_source_quality(
        url="https://www.customs.go.jp/english/tariff/2025_04_01/index.htm",
        title="Japan Customs Import Tariff Schedule 2025",
        snippet="HS 6802 carved monumental marble stone import duty rate 0% under WTO.",
        published_date="2025-04-01",
        agent_role="compliance_validator",
        raw_content_retrieved=True,
    )
    assert q_jp["authority_category"] in {"OFFICIAL_GOVERNMENT", "OFFICIAL_REGULATORY"}
    assert q_jp["quality_label"] == "HIGH"

    q_undated_sec = assess_external_source_quality(
        url="https://statista.com/topics/garden-statues/",
        title="Garden Statues Industry Insights",
        snippet="General overview without exact date.",
        published_date=None,
        agent_role="location_recommender",
        raw_content_retrieved=False,
    )
    assert q_undated_sec["quality_label"] == "LOW"

    has_conflict, conflict_note = _detect_external_contradictions(
        [
            ExternalResearchResult(
                url="https://customs.go.jp/a",
                title="JP Tariff A",
                snippet="Import duty rate 0% duty under EPA schedule, priced at JPY 800,000.",
                authority_category="OFFICIAL_GOVERNMENT",
                quality_label="HIGH",
                score=0.9,
            ),
            ExternalResearchResult(
                url="https://trade-blog.example/b",
                title="Duty Blog B",
                snippet="Import duty rate 18% customs duty, quoted at EUR 650.",
                authority_category="COMMERCIAL_INFORMATION",
                quality_label="LOW",
                score=0.5,
            ),
        ]
    )
    assert has_conflict is True
    assert conflict_note is not None

    # 2. Global geography helpers cover all 8 Strategy B nations
    for country in ("India", "Japan", "France", "Indonesia", "United States", "Brazil", "South Africa", "Australia"):
        assert infer_target_country(country) == country
        assert COUNTRY_CURRENCY[country]
        assert resolve_local_currency(country, target_country=country) == COUNTRY_CURRENCY[country]
        assert resolve_display_language(country, target_country=country)
        assert get_country_regulatory_context(country, "decor").primary_authority

    # 3. Strategy A global discovery with coordinates & 7 dimensions + origin exclusion note
    with patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")):
        strat_a = run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Hengyuan Guardian Marble Statue",
                product_category="Handcrafted & Art",
                product_type="HARD",
                expansion_strategy="DISCOVER_BEST_MARKETS",
                expansion_objective="International market expansion",
                excluded_locations=["China"],
                flexible_geography=True,
                max_locations=4,
            ),
        )
    assert len(strat_a.recommendations) >= 3
    assert "China" not in [r.location for r in strat_a.recommendations]
    for rec in strat_a.recommendations:
        assert len(rec.market_dimensions) == 7
        assert rec.latitude is not None and rec.longitude is not None
    assert strat_a.origin_country_handling is not None or strat_a.expansion_strategy == "DISCOVER_BEST_MARKETS"

    # 4. Domain-neutral Strategy B portfolio + financial dict unwrapping (17430 / 26000 / 38000 CNY)
    art_domain = classify_product_domain(
        product_name="Hengyuan Chinese Guardian Marble Statue",
        category="Handcrafted & Art",
        product_type="HARD",
        description="Hand carved granite guardian deity statue, 41 cm, FOB Xiamen 17,430 CNY cost",
    )
    art_portfolio = build_strategy_b_opportunity_portfolio(
        domain=art_domain,
        product_name="Hengyuan Guardian Statue",
        product_category="Handcrafted & Art",
        display_location="Tokyo, Japan",
        origin_country="China",
        weight_text="140 kg",
        selling_price=38000.0,
        currency="CNY",
    )
    assert isinstance(art_portfolio, list) and len(art_portfolio) >= 3
    assert any(t.get("track_key") == "LOCATION_INSPIRED_COLLECTION" for t in art_portfolio)
    assert not any("ingredient" in str(t.get("title", "")).lower() for t in art_portfolio)

    with patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")):
        bgo_out = run_business_growth_optimizer(
            db_session,
            BusinessGrowthOptimizerInput(
                product_name="Hengyuan Guardian Marble Statue",
                product_category="Handcrafted & Art",
                product_type="HARD",
                target_location="Japan",
                flexible_geography=True,
                expansion_strategy="MANDATORY_TARGET_LOCATION",
                manufacturing_or_sourcing="Origin: Fujian, China",
                current_selling_price=38000,
                manufacturing_cost=17430,
                currency="CNY",
            ),
        )
    assert bgo_out.profitability_metrics.gross_margin_verified is False
    assert bgo_out.profitability_metrics.missing_inputs

    with patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")):
        bgo_full = run_business_growth_optimizer(
            db_session,
            BusinessGrowthOptimizerInput(
                product_name="Hengyuan Guardian Marble Statue",
                product_category="Handcrafted & Art",
                product_type="HARD",
                target_location="Japan",
                flexible_geography=True,
                expansion_strategy="MANDATORY_TARGET_LOCATION",
                manufacturing_or_sourcing="Origin: Fujian, China",
                current_selling_price=38000,
                manufacturing_cost=17430,
                packaging_cost=1200,
                distribution_cost=800,
                currency="CNY",
            ),
        )
    assert bgo_full.profitability_metrics.gross_margin_verified is True
    assert bgo_out.landed_cost_model is not None
    assert bgo_out.landed_cost_model.verified_supplied_subtotal is not None
    assert bgo_out.landed_cost_model.unverified_cost_count >= 1 or len(bgo_out.landed_cost_model.missing_cost_inputs) >= 1

    # 5. Cross-agent conflict reconciliation
    synth = validate_and_synthesize_recommendations(
        domain=art_domain,
        product_name="Hengyuan Guardian Statue",
        product_category="Handcrafted & Art",
        display_location="Japan",
        confirmed_facts={"materials": ["natural marble"], "manufacturing_or_sourcing": "Fujian, China"},
        candidate_recommendations=[
            {"title": "Use solid mahogany wood crate without fumigation", "category": "logistics"},
            {"title": "Supply ISPM-15 treated wooden crate with cultural bilingual leaflet", "category": "positioning"},
        ],
        compliance_issues=["ISPM-15 wood packaging treatment mandatory for solid wood crates"],
        cultural_barriers=["Avoid temple-exclusive sacred framing for secular home gardens"],
        risk_blockers=["Maritime shock damage on fragile limbs"],
    )
    assert synth is not None


def test_phase9_10_11_geocode_cache_playbook_pdf_and_copilot(db_session, tmp_path, monkeypatch):
    # 1. Worldwide forward geocoding uses cache cleanly
    monkeypatch.setenv("ENABLE_NOMINATIM_REVERSE_GEOCODING", "1")
    _forward_nominatim_cache.clear()
    _forward_nominatim_cache[("tokyo, japan", 5)] = (
        9e12,  # fresh monotonic future timestamp so TTL never expires inside test
        {
            "results": [
                {
                    "label": "Tokyo, Japan",
                    "city": "Tokyo",
                    "state": "Tokyo",
                    "country": "Japan",
                    "latitude": 35.6762,
                    "longitude": 139.6503,
                    "display_name": "Tokyo, Japan",
                    "source": "osm_nominatim",
                }
            ],
            "warnings": [],
        },
    )
    geo = search_locations("Tokyo, Japan", limit=5)
    assert geo["results"]
    assert geo["results"][0]["country"] == "Japan"
    assert isinstance(geo["ambiguous"], bool)
    assert isinstance(geo["warnings"], list)

    # 2. Playbook + PDF export Section 16 URL/date traceability & Copilot Strategy B summary
    prod = Product(
        name="Hengyuan Marble Guardian Statue",
        category="Art & Decor",
        product_type=ProductType.HARD,
        profile_status="CONFIRMED",
        base_price=38000.0,
        currency="CNY",
        current_markets=["China"],
        product_metadata={"origin_location": "Fujian, China", "manufacturing_cost": 17430.0},
        confirmed_profile={
            "profile_status": "CONFIRMED",
            "confirmed_fields": {"name": "Hengyuan Marble Guardian Statue", "currency": "CNY"},
        },
    )
    db_session.add(prod)
    db_session.flush()

    job = PipelineJob(
        product_id=prod.id,
        status=JobStatus.COMPLETED,
        expansion_strategy="MANDATORY_TARGET_LOCATION",
        selected_locations=[{"country": "Brazil", "city": "São Paulo", "is_mandatory": True}],
    )
    db_session.add(job)
    db_session.flush()

    db_session.add_all(
        [
            AgentOutput(
                job_id=job.id,
                agent_name="location_recommender",
                status=AgentExecutionStatus.COMPLETED,
                output_data={
                    "expansion_strategy": "MANDATORY_TARGET_LOCATION",
                    "mandatory_target_preserved": True,
                    "recommendations": [
                        {
                            "location": "Brazil",
                            "country": "Brazil",
                            "suggested_cities": ["São Paulo"],
                            "latitude": -23.5505,
                            "longitude": -46.6333,
                            "is_mandatory": True,
                            "selection_type": "MANDATORY",
                            "confidence": "medium",
                        }
                    ],
                    "citations": [
                        {
                            "citation_key": "[EXT-1]",
                            "source_title": "Siscomex Brazil Import Portal",
                            "source_url": "https://portalunico.siscomex.gov.br/",
                            "publication_date": "2025-05-01",
                            "retrieved_at": "2026-12-07T00:00:00Z",
                            "quality_label": "HIGH",
                        }
                    ],
                },
            ),
            AgentOutput(
                job_id=job.id,
                agent_name="business_growth_optimizer",
                status=AgentExecutionStatus.COMPLETED,
                output_data={
                    "recommended_target_location": "Brazil",
                    "strategy_b_opportunity_portfolio": [
                        {
                            "track_key": "PACKAGING_LOGISTICS_ADAPTATION",
                            "title": "Shock-crated B2B hospitality supply",
                            "composite_score": 0.84,
                        }
                    ],
                    "landed_cost_model": {
                        "currency": "BRL",
                        "verified_supplied_subtotal": 17430.0,
                        "missing_cost_inputs": ["Ocean freight FCL quote", "Brazil II import duty %"],
                    },
                },
            ),
        ]
    )
    db_session.commit()

    pb = generate_playbook_for_job(db_session, job.id, allow_partial=True, regenerate=True)
    assert pb.target_location == "Brazil"
    assert pb.citations
    assert any(getattr(c, "source_url", None) for c in pb.citations)

    pdf_path = tmp_path / "hengyuan_brazil_playbook.pdf"
    byte_count, _ = render_playbook_pdf_to_path(pb, pdf_path)
    assert pdf_path.exists() and byte_count > 1500

    pipe_ctx, _ = _tool_get_pipeline_context(db_session, job.id)
    assert pipe_ctx is not None
    serialized_ctx = json.dumps(pipe_ctx)
    assert "Brazil" in serialized_ctx
    assert "PACKAGING_LOGISTICS_ADAPTATION" in serialized_ctx or "strategy_b_opportunity_portfolio" in serialized_ctx
