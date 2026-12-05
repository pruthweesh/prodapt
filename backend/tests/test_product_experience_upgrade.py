"""Tests for the Major Product Experience Upgrade (multimodal/doc upload, extraction, confirmation, map lookup, Strategy A & B)."""

from __future__ import annotations

import io
import zipfile
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from PIL import Image

from app.agents.location_recommender import LocationRecommenderInput, run_location_recommender
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from app.models.knowledge_document import DocumentCategory
from app.models.pipeline_job import PipelineJob
from app.models.product import Product
from app.services import knowledge_ingestion_service
from app.workers.pipeline_tasks import execute_pipeline


def _make_png_bytes(color=(34, 139, 34)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_xlsx_bytes(rows: list[list[str]]) -> bytes:
    buf = io.BytesIO()
    shared: list[str] = []
    sheet_rows_xml = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, val in enumerate(row):
            s_idx = len(shared)
            shared.append(val)
            col_letter = chr(ord("A") + c_idx)
            cells.append(f'<c r="{col_letter}{r_idx}" t="s"><v>{s_idx}</v></c>')
        sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    ss_items = "".join(f"<si><t>{v}</t></si>" for v in shared)
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        )
        zf.writestr(
            "xl/sharedStrings.xml",
            f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{ss_items}</sst>',
        )
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(sheet_rows_xml)}</sheetData></worksheet>',
        )
    return buf.getvalue()


def test_product_images_documents_extraction_conflict_confirmation_and_isolation(
    client: TestClient,
    db_session,
    tmp_path,
    monkeypatch,
):
    from app.config.config import settings

    monkeypatch.setattr(settings, "PRODUCT_STORAGE_DIR", str(tmp_path / "prod_assets"))

    # 1. Manual product creation with price = 180 INR (manual should keep precedence!)
    create_resp = client.post(
        "/api/products/",
        json={
            "name": f"Traditional Millet Drink Mix {uuid4().hex[:5]}",
            "brand_name": "GraminFoods",
            "product_type": "HARD",
            "category": "Beverages",
            "base_price": 180,
            "currency": "INR",
            "product_metadata": {
                "package_size": "250 g",
                "distribution_model": "D2C + Modern Trade",
            },
        },
    )
    assert create_resp.status_code == 201
    prod_id = create_resp.json()["id"]

    # 2. Multiple image uploads + bad file rejection
    bad_img = client.post(
        f"/api/products/{prod_id}/assets/images",
        files=[("files", ("fake.png", b"not-a-real-png", "image/png"))],
        data={"role": "front"},
    )
    assert bad_img.status_code == 400

    img_resp = client.post(
        f"/api/products/{prod_id}/assets/images",
        files=[
            ("files", ("front_pack.png", _make_png_bytes((20, 120, 60)), "image/png")),
            ("files", ("ingredient_label.png", _make_png_bytes((120, 80, 20)), "image/png")),
        ],
        data={"role": "ingredient_label"},
    )
    assert img_resp.status_code == 201
    uploaded_imgs = img_resp.json()["uploaded"]
    assert len(uploaded_imgs) == 2

    # Authenticated content fetch works
    content_resp = client.get(f"/api/products/{prod_id}/assets/{uploaded_imgs[0]['id']}/content")
    assert content_resp.status_code == 200
    assert content_resp.content.startswith(b"\x89PNG")

    # 3. Document uploads (TXT + XLSX) with conflicting price (210) vs manual (180)
    spec_txt = (
        b"Product Category: Beverages\n"
        b"Ingredients: Millet, jaggery, cardamom\n"
        b"Shelf Life: 6 months\n"
        b"Packaging: Stand-up pouch\n"
        b"Current Price: INR 210\n"
        b"Target Customers: Health-conscious consumers\n"
    )
    xlsx_bytes = _make_xlsx_bytes([
        ["Field", "Value"],
        ["Allergens", "None"],
        ["Certifications", "FSSAI"],
    ])
    doc_resp = client.post(
        f"/api/products/{prod_id}/assets/documents",
        files=[
            ("files", ("spec.txt", spec_txt, "text/plain")),
            ("files", ("sheet.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
        ],
        data={"category": "specification"},
    )
    assert doc_resp.status_code == 201
    assert len(doc_resp.json()["uploaded"]) == 2

    # Corrupt doc rejected cleanly
    bad_doc = client.post(
        f"/api/products/{prod_id}/assets/documents",
        files=[("files", ("corrupt.pdf", b"bad-pdf", "application/pdf"))],
        data={"category": "specification"},
    )
    assert bad_doc.status_code == 400

    # 4. Run extraction -> deterministic doc extraction + conflict detection + honest UNSUPPORTED_VISION offline
    ext_resp = client.post(f"/api/products/{prod_id}/extract")
    assert ext_resp.status_code == 200
    ext_data = ext_resp.json()
    fields = ext_data["fields"]

    # Manual price (180) wins over doc price (210) AND conflict is flagged
    assert float(fields["base_price"]["value"]) == 180.0
    assert any(c["field"] == "base_price" for c in ext_data["contradictions"])
    assert fields["shelf_life"]["value"] == "6 months"
    assert fields["shelf_life"]["source"] == "DOCUMENT"
    assert "Millet" in " ".join(fields["ingredients_or_materials"]["value"])
    assert any(a["extraction_status"] == "UNSUPPORTED_VISION" for a in ext_data["assets"] if a["asset_kind"] == "IMAGE")

    # 5. Confirm profile resolving base_price conflict & accepting extracted fields
    conf_resp = client.post(
        f"/api/products/{prod_id}/confirm",
        json={
            "field_overrides": {"base_price": 195, "nutritional_info": "340 kcal per 100g"},
            "accepted_fields": ["shelf_life", "ingredients_or_materials", "packaging_materials", "target_customers"],
            "rejected_fields": [],
            "resolved_conflicts": ["base_price"],
        },
    )
    assert conf_resp.status_code == 200
    conf_data = conf_resp.json()
    assert conf_data["profile_status"] == "CONFIRMED"
    assert float(conf_data["fields"]["base_price"]["value"]) == 195.0
    assert conf_data["contradictions"] == []

    # 6. Cross-user tenant isolation: second user gets 404 on everything for User A's product
    client_b = TestClient(client.app)
    reg_b = client_b.post(
        "/api/auth/register",
        json={
            "email": f"tenant-b-{uuid4().hex[:6]}@example.com",
            "full_name": "Tenant B",
            "password": "TenantBPass123!",
        },
    )
    assert reg_b.status_code == 201
    assert client_b.get(f"/api/products/{prod_id}/profile").status_code == 404
    assert client_b.post(f"/api/products/{prod_id}/extract").status_code == 404
    assert client_b.get(f"/api/products/{prod_id}/assets/{uploaded_imgs[0]['id']}/content").status_code == 404
    assert client_b.delete(f"/api/products/{prod_id}/assets/{uploaded_imgs[0]['id']}").status_code == 404


def test_location_search_and_honest_reverse_lookup(client: TestClient):
    sr = client.get("/api/locations/search?q=Karnataka")
    assert sr.status_code == 200
    assert any(r["state"] == "Karnataka" for r in sr.json()["results"])

    sr_cbe = client.get("/api/locations/search?q=Coimbatore")
    assert sr_cbe.status_code == 200
    cbe_items = [r for r in sr_cbe.json()["results"] if r.get("city") == "Coimbatore"]
    assert cbe_items
    assert abs(float(cbe_items[0]["latitude"]) - 11.0168) < 0.05

    # Coordinate lookup in Bengaluru region -> detects broad Karnataka bbox honestly without fabricating city when Nominatim off
    rev = client.post("/api/locations/reverse", json={"latitude": 12.9716, "longitude": 77.5946})
    assert rev.status_code == 200
    rev_data = rev.json()
    assert rev_data["state"] == "Karnataka"
    assert rev_data["country"] == "India"
    assert rev_data["city"] is None  # no fabricated city when external reverse geocoding disabled
    assert rev_data["warning"]

    # Invalid coordinates rejected with 422
    bad_rev = client.post("/api/locations/reverse", json={"latitude": 99.0, "longitude": 200.0})
    assert bad_rev.status_code == 422


def test_nominatim_reverse_geocoding_policy_compliance_and_fallback(client: TestClient, monkeypatch):
    from unittest.mock import MagicMock

    from app.services import location_lookup_service

    location_lookup_service.reset_reverse_geocode_cache()
    monkeypatch.setenv("ENABLE_NOMINATIM_REVERSE_GEOCODING", "1")
    monkeypatch.delenv("MAPBOX_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("VITE_MAPBOX_ACCESS_TOKEN", raising=False)

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "display_name": "Kochi, Ernakulam, Kerala, 682001, India",
        "address": {
            "city": "Kochi",
            "state_district": "Ernakulam",
            "state": "Kerala",
            "postcode": "682001",
            "country": "India",
        },
    }
    mock_http = MagicMock()
    mock_http.__enter__.return_value = mock_http
    mock_http.__exit__.return_value = False
    mock_http.get.return_value = mock_resp

    with patch("app.services.location_lookup_service.httpx.Client", return_value=mock_http):
        first = client.post("/api/locations/reverse", json={"latitude": 9.931234, "longitude": 76.267345})
        # Repeat identical coordinate -> MUST hit in-memory cache without a second Nominatim HTTP call
        second = client.post("/api/locations/reverse", json={"latitude": 9.931234, "longitude": 76.267345})

    assert first.status_code == 200
    assert second.status_code == 200
    d1 = first.json()
    assert d1["provider"] == "nominatim"
    assert d1["city"] == "Kochi"
    assert d1["district"] == "Ernakulam"
    assert d1["state"] == "Kerala"
    assert d1["postal_code"] == "682001"
    assert d1["latitude"] == 9.931234
    assert mock_http.get.call_count == 1
    sent_headers = mock_http.get.call_args.kwargs.get("headers", {})
    assert "ProdaptMarketExpansion" in sent_headers.get("User-Agent", "")

    # Simulate Nominatim 429 rate-limit on new coordinate -> graceful fallback preserving coordinates
    mock_rl = MagicMock()
    mock_rl.status_code = 429
    mock_http_rl = MagicMock()
    mock_http_rl.__enter__.return_value = mock_http_rl
    mock_http_rl.__exit__.return_value = False
    mock_http_rl.get.return_value = mock_rl

    with patch("app.services.location_lookup_service.httpx.Client", return_value=mock_http_rl):
        rl_resp = client.post("/api/locations/reverse", json={"latitude": 26.1445, "longitude": 91.7362})
    assert rl_resp.status_code == 200
    rl_data = rl_resp.json()
    assert rl_data["provider"] == "coordinate_retention"
    assert rl_data["state"] == "Assam"
    assert rl_data["latitude"] == 26.1445
    assert rl_data["warning"]


def test_strategy_a_discovery_vs_strategy_b_mandatory_preservation(db_session, tmp_path):
    kb_a = KnowledgeBase(
        name=f"kb-a-strat-{uuid4().hex[:6]}",
        display_name="Strategy KB-A",
        knowledge_type=KnowledgeBaseType.KB_A,
        is_active=True,
    )
    db_session.add(kb_a)
    db_session.commit()

    # Give Maharashtra high KB density while mandatory target is Kerala (with thinner evidence)
    for idx in range(2):
        knowledge_ingestion_service.ingest_uploaded_document(
            db=db_session,
            knowledge_base_id=kb_a.id,
            filename=f"mh_{idx}.txt",
            content=(
                b"Maharashtra beverage retail demand is strong in Mumbai and Pune with modern trade shelf growth."
            ),
            content_type="text/plain",
            title=f"Maharashtra Retail Study {idx}",
            category=DocumentCategory.CULTURE,
            state="Maharashtra",
            country="India",
            storage_dir=tmp_path / f"kb_{idx}",
            embedding_provider_name="none",
        )

    # Strategy B: Mandatory Kerala -> MUST NOT replace Kerala with Maharashtra!
    with patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")):
        strat_b = run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Spice Masala",
                product_category="Spices",
                target_states=["Kerala"],
                expansion_strategy="MANDATORY_TARGET_LOCATION",
                selected_locations=[{"state": "Kerala", "city": "Kochi", "is_mandatory": True}],
                allow_ai_discovery=True,
                flexible_geography=True,
            ),
        )
    assert strat_b.expansion_strategy == "MANDATORY_TARGET_LOCATION"
    assert strat_b.mandatory_target_preserved is True
    assert len(strat_b.recommendations) == 1
    assert strat_b.recommendations[0].location == "Kerala"
    assert strat_b.recommendations[0].is_mandatory is True
    assert strat_b.recommendations[0].selection_type == "MANDATORY"

    # Strategy A: Preferred Kerala + Tamil Nadu + AI discovery -> preserves ALL preferred locations alongside AI-discovered Maharashtra
    with patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")):
        strat_a = run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Spice Masala",
                product_category="Beverages",
                target_states=["Kerala", "Tamil Nadu"],
                expansion_strategy="DISCOVER_BEST_MARKETS",
                selected_locations=[
                    {"state": "Kerala", "is_mandatory": False, "selection_source": "PREFERRED"},
                    {"state": "Tamil Nadu", "is_mandatory": False, "selection_source": "PREFERRED"},
                ],
                allow_ai_discovery=True,
                flexible_geography=True,
            ),
        )
    assert strat_a.expansion_strategy == "DISCOVER_BEST_MARKETS"
    assert strat_a.mandatory_target_preserved is False
    locs = {r.location: r for r in strat_a.recommendations}
    assert "Maharashtra" in locs
    assert locs["Maharashtra"].selection_type == "AI_DISCOVERED"
    assert "Kerala" in locs
    assert "Tamil Nadu" in locs
    assert locs["Kerala"].selection_type == "PREFERRED"
    assert locs["Tamil Nadu"].selection_type == "PREFERRED"


def test_pipeline_api_strategy_b_requires_target_and_executes_with_confirmed_profile(
    client: TestClient,
    db_session,
    tmp_path,
    monkeypatch,
):
    from app.config.config import settings

    monkeypatch.setattr(settings, "PRODUCT_STORAGE_DIR", str(tmp_path / "pipe_assets"))
    prod = client.post(
        "/api/products/",
        json={"name": f"Cardamom Chai {uuid4().hex[:5]}", "product_type": "HARD", "category": "Beverages"},
    ).json()
    pid = prod["id"]

    # Mandatory strategy without any location -> 422
    bad_pipe = client.post(
        "/api/pipelines/",
        json={"product_id": pid, "expansion_strategy": "MANDATORY_TARGET_LOCATION"},
    )
    assert bad_pipe.status_code == 422

    # Upload an image + confirm profile + launch Strategy B pipeline with coordinates (sync fallback when Redis off)
    client.post(
        f"/api/products/{pid}/assets/images",
        files=[("files", ("pack.png", _make_png_bytes(), "image/png"))],
        data={"role": "packaging"},
    )
    client.post(
        f"/api/products/{pid}/confirm",
        json={"field_overrides": {"shelf_life": "9 months"}, "accepted_fields": [], "rejected_fields": [], "resolved_conflicts": []},
    )

    with (
        patch("app.api.pipelines.is_redis_broker_reachable", return_value=False),
        patch("app.workers.pipeline_tasks._get_session", side_effect=lambda: db_session),
        patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")),
    ):
        ok_pipe = client.post(
            "/api/pipelines/",
            json={
                "product_id": pid,
                "expansion_strategy": "MANDATORY_TARGET_LOCATION",
                "selected_locations": [
                    {
                        "country": "India",
                        "state": "Kerala",
                        "city": "Kochi",
                        "latitude": 9.9312,
                        "longitude": 76.2673,
                        "is_mandatory": True,
                        "selection_source": "MAP",
                    }
                ],
            },
        )
    assert ok_pipe.status_code == 201
    job_id = ok_pipe.json()["job_id"]
    assert ok_pipe.json()["expansion_strategy"] == "MANDATORY_TARGET_LOCATION"

    job_row = db_session.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
    assert job_row is not None
    assert job_row.expansion_strategy == "MANDATORY_TARGET_LOCATION"
    assert job_row.selected_locations and job_row.selected_locations[0]["state"] == "Kerala"
