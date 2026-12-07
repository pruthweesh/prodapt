"""Comprehensive unit & integration test suite for local Ollama vision AI, multi-view cropping, fallback, and reconciliation (mocked daemon)."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw
import pytest

from app.models import Product, ProductType, User
from app.services import local_vision_service
from app.services.local_vision_service import (
    LocalVisionObservationSchema,
    VISION_STATUS_CACHED_AI,
    VISION_STATUS_EXTERNAL_AI,
    VISION_STATUS_FAILED,
    VISION_STATUS_LOCAL_AI,
    VISION_STATUS_PARTIAL,
    VISION_STATUS_UNAVAILABLE,
    analyze_image_with_local_ollama,
    check_ollama_health,
    clear_local_vision_cache,
    detect_and_crop_views,
)
from app.services.product_profile_service import (
    extract_and_consolidate_profile,
    save_product_document,
    save_product_image,
)


@pytest.fixture(autouse=True)
def _clean_vision_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCAL_VISION_ENABLED", "1")
    monkeypatch.setenv("LOCAL_VISION_CACHE_DIR", str(tmp_path / "vis_cache"))
    monkeypatch.setenv("LOCAL_VISION_CACHE_ENABLED", "1")
    clear_local_vision_cache()
    yield
    clear_local_vision_cache()


def _make_single_image(path: Path, *, fmt: str = "PNG", size: tuple[int, int] = (300, 300)) -> bytes:
    img = Image.new("RGB", size, (240, 240, 240))
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, size[0] - 50, size[1] - 50], fill=(120, 140, 130), outline=(40, 40, 40), width=4)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    data = buf.getvalue()
    path.write_bytes(data)
    return data


def _make_multiview_grid(path: Path, cols: int = 3, rows: int = 2) -> bytes:
    cell_w, cell_h, gap = 220, 220, 30
    w = cols * cell_w + (cols + 1) * gap
    h = rows * cell_h + (rows + 1) * gap
    img = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    idx = 0
    for r in range(rows):
        for c in range(cols):
            idx += 1
            x0 = gap + c * (cell_w + gap)
            y0 = gap + r * (cell_h + gap)
            # Textured high-contrast shape per panel so gutter std-dev segmentation sees distinct cells
            draw.rectangle([x0 + 20, y0 + 20, x0 + cell_w - 20, y0 + cell_h - 20], fill=(60 + idx * 20, 110, 140), outline=(20, 20, 20), width=5)
            draw.ellipse([x0 + 55, y0 + 55, x0 + cell_w - 55, y0 + cell_h - 55], fill=(220, 200, 170))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()
    path.write_bytes(data)
    return data


def _sample_obs(identity: str = "Carved grey-white marble statue", material: str = "grey-white natural stone-like finish") -> LocalVisionObservationSchema:
    return LocalVisionObservationSchema(
        object_identity_and_category=identity,
        shape_and_structure="Standing vertical figurative column on dark rectangular base",
        visible_proportions="Height roughly 2.4x width",
        material_appearance=material,
        surface_texture="Matte carved stone look on robe with smoother polished skin regions",
        colours_and_finishes=["Light grey-white", "Dark hardwood brown base", "Antique brass accent"],
        decorative_elements=["Carved armour plates", "Staff with metallic-looking cap"],
        manufacturing_characteristics_visible=["Hand-carved chisel transitions"],
        design_patterns=["Symmetrical layered scale motif"],
        cultural_or_artistic_features=["Traditional East Asian guardian figurine aesthetic (visual style only)"],
        visible_damage_or_defects=[],
        possible_product_variants=["Compact tabletop edition"],
        packaging_visible="Wooden shipping crate panel visible",
        readable_text=None,
        model_interpretations=["Appears to be decorative architectural art sculpture"],
        speculative_inferences=["Likely heavy stone material based on thickness (unverified without weighing)"],
        unknown_unverifiable_from_image=["True mineral purity, exact kg weight, and unit manufacturing cost"],
    )


def test_1_and_2_and_3_ollama_health_states(client):
    # 1. Ollama unavailable
    with patch("app.services.local_vision_service.httpx.Client") as mock_cli:
        mock_cli.return_value.__enter__.return_value.get.side_effect = httpx.ConnectError("connection refused")
        h_down = check_ollama_health("qwen3-vl:2b")
        assert h_down["ollama_running"] is False
        assert h_down["ready"] is False

    # 2. Ollama running, selected model not installed
    class _FakeResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    def _fake_get_missing(url, **kwargs):
        if url.endswith("/api/version"):
            return _FakeResp(200, {"version": "0.6.5"})
        if url.endswith("/api/tags"):
            return _FakeResp(200, {"models": [{"name": "llama3.2:3b"}]})
        return _FakeResp(200, {"models": []})

    with patch("app.services.local_vision_service.httpx.Client") as mock_cli:
        mock_cli.return_value.__enter__.return_value.get.side_effect = _fake_get_missing
        h_missing = check_ollama_health("qwen3-vl:2b")
        assert h_missing["ollama_running"] is True
        assert h_missing["model_installed"] is False
        assert h_missing["ready"] is False

    # 3. Ollama running + qwen3-vl:2b installed + API endpoint check
    def _fake_get_ok(url, **kwargs):
        if url.endswith("/api/version"):
            return _FakeResp(200, {"version": "0.6.5"})
        if url.endswith("/api/tags"):
            return _FakeResp(200, {"models": [{"name": "qwen3-vl:2b"}]})
        return _FakeResp(200, {"models": [{"name": "qwen3-vl:2b", "size": 2000000000, "size_vram": 0}]})

    with patch("app.services.local_vision_service.httpx.Client") as mock_cli:
        mock_cli.return_value.__enter__.return_value.get.side_effect = _fake_get_ok
        resp = client.get("/api/products/vision/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["ready"] is True
        assert body["model_installed"] is True
        assert body["provider_priority"][0] == "ollama"


def test_4_and_12_single_image_analysis_and_cache_reuse(tmp_path):
    img_path = tmp_path / "single.png"
    _make_single_image(img_path)

    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": True, "selected_model": "qwen3-vl:2b"}),
        patch("app.services.local_vision_service._call_ollama_vision_single", return_value=_sample_obs()) as mock_infer,
    ):
        r1 = analyze_image_with_local_ollama(img_path, image_id="id-1", original_filename="single.png")
        assert r1["status"] == VISION_STATUS_LOCAL_AI
        assert r1["views_detected"] == 1
        assert r1["views_succeeded"] == 1
        assert r1["cached"] is False
        assert mock_infer.call_count == 1
        merged = r1["consolidated_observation"]
        assert merged["direct_visual_observations"]
        assert merged["model_interpretations"]
        assert merged["inferences"]
        assert any("cannot be verified" in u.lower() for u in merged["unknown_information"])

        # Cache reuse must avoid duplicate Ollama calls
        r2 = analyze_image_with_local_ollama(img_path, image_id="id-1", original_filename="single.png")
        assert r2["status"] == VISION_STATUS_CACHED_AI
        assert r2["cached"] is True
        assert mock_infer.call_count == 1


def test_5_and_6_multiple_images_and_non_18_multiview_grid_cropping(db_session, tmp_path):
    grid_path = tmp_path / "grid_3x2.png"
    grid_bytes = _make_multiview_grid(grid_path, cols=3, rows=2)
    meta, crops, err = detect_and_crop_views(grid_path, filename="grid_3x2.png")
    assert err is None
    assert meta["is_probable_multiview_composite"] is True
    assert len(crops) == 6  # Adapts dynamically to 6 views, not hardcoded 18

    # Also confirm real 18-view Hengyuan image segments dynamically if present
    hy_png = Path(r"C:\dev\prodapt\backend\storage\products\c61904c7-63dd-41af-a27b-04e85056a4f9\55e9b4d887b6414b9f75c462ca926a6e.png")
    if hy_png.exists():
        hy_meta, hy_crops, hy_err = detect_and_crop_views(hy_png, filename=hy_png.name)
        assert hy_err is None
        assert len(hy_crops) >= 6

    user = User(id=uuid4(), email="mv-test@example.com", full_name="MV Tester", password_hash="x", is_active=True)
    db_session.add(user)
    db_session.commit()
    prod = Product(
        id=uuid4(),
        owner_id=user.id,
        name="Marble Guardian Statue",
        product_type=ProductType.HARD,
        category="Handcrafted & Art",
        product_metadata={},
    )
    db_session.add(prod)
    db_session.commit()

    single_bytes = _make_single_image(tmp_path / "front.png")
    save_product_image(db_session, product=prod, owner_id=user.id, filename="front.png", content_type="image/png", content=single_bytes, storage_dir=tmp_path)
    save_product_image(db_session, product=prod, owner_id=user.id, filename="grid_3x2.png", content_type="image/png", content=grid_bytes, storage_dir=tmp_path)

    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": True, "selected_model": "qwen3-vl:2b"}),
        patch("app.services.local_vision_service._call_ollama_vision_single", return_value=_sample_obs()),
    ):
        res = extract_and_consolidate_profile(db_session, product=prod, run_extraction=True, storage_dir=tmp_path)

    ii = res["image_intelligence"]
    assert ii["uploaded_images_count"] == 2
    assert ii["views_detected"] == 7  # 1 + 6
    assert ii["views_succeeded"] == 7
    assert ii["views_failed"] == 0
    assert ii["processing_provider"] == "ollama"
    assert ii["processing_status"] == VISION_STATUS_LOCAL_AI


def test_7_and_8_corrupt_image_and_unsupported_format(tmp_path):
    corrupt = tmp_path / "broken.png"
    corrupt.write_bytes(b"not-a-valid-png-header")
    r_bad = analyze_image_with_local_ollama(corrupt, image_id="bad-1", original_filename="broken.png")
    assert r_bad["status"] == VISION_STATUS_FAILED
    assert "corrupt" in (r_bad["error"] or "").lower() or "decode" in (r_bad["error"] or "").lower()

    gif_path = tmp_path / "anim.gif"
    Image.new("RGB", (60, 60), (200, 100, 100)).save(gif_path, format="GIF")
    r_gif = analyze_image_with_local_ollama(gif_path, image_id="gif-1", original_filename="anim.gif")
    assert r_gif["status"] == VISION_STATUS_FAILED
    assert "unsupported" in (r_gif["error"] or "").lower()


def test_9_and_10_and_11_memory_timeout_and_selective_retry(tmp_path):
    grid = tmp_path / "grid_2x2.png"
    _make_multiview_grid(grid, cols=2, rows=2)

    # 9. Memory error
    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": True, "selected_model": "qwen3-vl:2b"}),
        patch("app.services.local_vision_service._call_ollama_vision_single", side_effect=MemoryError("Out of memory allocating tensor")),
    ):
        r_mem = analyze_image_with_local_ollama(grid, image_id="mem-1", original_filename="grid_2x2.png", max_retries=0)
        assert r_mem["status"] == VISION_STATUS_FAILED
        assert "memory" in (r_mem["error"] or "").lower()

    # 10. Timeout + 11. Selective retry of failed view only
    call_counter = {"n": 0}

    def _flaky_view(**kwargs):
        call_counter["n"] += 1
        # Fail ONLY on call #2 (panel 2), succeed on 1, 3, 4 and retry of panel 2
        if call_counter["n"] == 2:
            raise httpx.ReadTimeout("timed out")
        return _sample_obs()

    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": True, "selected_model": "qwen3-vl:2b"}),
        patch("app.services.local_vision_service._call_ollama_vision_single", side_effect=_flaky_view),
    ):
        r_retry = analyze_image_with_local_ollama(grid, image_id="ret-1", original_filename="grid_2x2.png", max_retries=1)
        assert r_retry["views_detected"] == 4
        assert r_retry["views_succeeded"] == 4
        assert r_retry["views_failed"] == 0
        # 4 initial + 1 targeted retry = 5 total calls (succeeded views not duplicated)
        assert call_counter["n"] == 5

    # Persistent timeout -> PARTIAL_ANALYSIS when 1 panel stays timed out
    call_counter["n"] = 0

    def _persistent_fail_panel2(**kwargs):
        call_counter["n"] += 1
        if call_counter["n"] in (2, 5):
            raise httpx.ReadTimeout("timed out")
        return _sample_obs()

    clear_local_vision_cache()
    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": True, "selected_model": "qwen3-vl:2b"}),
        patch("app.services.local_vision_service._call_ollama_vision_single", side_effect=_persistent_fail_panel2),
    ):
        r_part = analyze_image_with_local_ollama(grid, image_id="part-1", original_filename="grid_2x2.png", max_retries=1)
        assert r_part["status"] == VISION_STATUS_PARTIAL
        assert r_part["views_succeeded"] == 3
        assert r_part["views_failed"] == 1


def test_13_document_image_discrepancy_preserves_document_facts(db_session, tmp_path):
    user = User(id=uuid4(), email="disc@example.com", full_name="Disc Tester", password_hash="x", is_active=True)
    db_session.add(user)
    db_session.commit()
    prod = Product(
        id=uuid4(),
        owner_id=user.id,
        name="Ragi Millet Biscuit",
        product_type=ProductType.SOFT,
        category="Food & Beverages",
        product_metadata={},
    )
    db_session.add(prod)
    db_session.commit()

    doc_bytes = (
        b"Product Name: Ragi Millet Biscuit\n"
        b"Ingredients: Ragi Flour, Cane Sugar, Butter\n"
        b"Selling Price: INR 120\n"
        b"Weight: 200 g\n"
    )
    img_bytes = _make_single_image(tmp_path / "wrong_photo.png")
    save_product_document(db_session, product=prod, owner_id=user.id, filename="spec.txt", content_type="text/plain", content=doc_bytes, storage_dir=tmp_path)
    save_product_image(db_session, product=prod, owner_id=user.id, filename="wrong_photo.png", content_type="image/png", content=img_bytes, storage_dir=tmp_path)

    mismatch_obs = _sample_obs(identity="Carved bronze dragon figurine", material="Cast metallic bronze")
    with (
        patch("app.services.product_profile_service._llm_extract_document_fields", return_value=None),
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": True, "selected_model": "qwen3-vl:2b"}),
        patch("app.services.local_vision_service._call_ollama_vision_single", return_value=mismatch_obs),
    ):
        res = extract_and_consolidate_profile(db_session, product=prod, run_extraction=True, storage_dir=tmp_path)

    # Document facts MUST NEVER be overwritten by image guess
    assert res["fields"]["name"]["value"] == "Ragi Millet Biscuit"
    assert str(res["fields"]["base_price"]["value"]) in ("120", "120.0")
    ii = res["image_intelligence"]
    assert len(ii["document_discrepancies"]) >= 1
    assert ii["document_vs_image_cross_check"]["consistent"] is False


def test_14_and_15_external_fallback_and_complete_unavailability(db_session, tmp_path):
    user = User(id=uuid4(), email="fb@example.com", full_name="FB Tester", password_hash="x", is_active=True)
    db_session.add(user)
    db_session.commit()
    prod = Product(
        id=uuid4(),
        owner_id=user.id,
        name="Marble Statue",
        product_type=ProductType.HARD,
        category="Handcrafted & Art",
        product_metadata={},
    )
    db_session.add(prod)
    db_session.commit()
    img_bytes = _make_single_image(tmp_path / "statue.png")
    save_product_image(db_session, product=prod, owner_id=user.id, filename="statue.png", content_type="image/png", content=img_bytes, storage_dir=tmp_path)

    # 14. Ollama unavailable -> fallback to Gemini external vision succeeds
    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": False, "status_reason": "daemon offline"}),
        patch(
            "app.services.product_profile_service._llm_extract_image_fields",
            return_value=(
                {
                    "_visual_analysis": {
                        "visually_observed_attributes": ["Light stone sculpture silhouette"],
                        "detected_view_count": 1,
                    }
                },
                None,
                None,
            ),
        ),
    ):
        res_ext = extract_and_consolidate_profile(db_session, product=prod, run_extraction=True, storage_dir=tmp_path)
    assert res_ext["image_intelligence"]["processing_status"] == VISION_STATUS_EXTERNAL_AI

    # 15. Both Ollama and external providers unavailable -> honest VISION_UNAVAILABLE
    with (
        patch("app.services.local_vision_service.check_ollama_health", return_value={"ready": False, "status_reason": "daemon offline"}),
        patch("app.services.product_profile_service._llm_extract_image_fields", return_value=(None, None, "External quota exhausted")),
    ):
        res_unavail = extract_and_consolidate_profile(db_session, product=prod, run_extraction=True, storage_dir=tmp_path)
    assert res_unavail["image_intelligence"]["processing_status"] == VISION_STATUS_UNAVAILABLE
    assert res_unavail["image_intelligence"]["views_succeeded"] == 0
