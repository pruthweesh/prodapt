"""Comprehensive regression suite covering the Chinese marble guardian statue scenario improvements."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import status

from app.agents.business_growth_optimizer import (
    BusinessGrowthOptimizerInput,
    run_business_growth_optimizer,
)
from app.agents.location_recommender import (
    LocationRecommenderInput,
    run_location_recommender,
)
from app.agents.base import (
    AgentExecutionMode,
    build_agent_execution_provenance,
    invoke_agent_llm,
)
from app.llm import _is_daily_quota_error
from app.models import AgentExecutionStatus, AgentOutput, JobStatus, PipelineJob, Product, ProductType, User
from app.services.geography_service import extract_origin_country
from app.services.llm_service import LLMServiceError
from app.services.location_lookup_service import search_locations
from app.services.playbook_pdf_service import export_playbook_pdf
from app.services.playbook_service import generate_playbook_for_job
from app.services.product_profile_service import (
    extract_and_consolidate_profile,
    save_product_document,
    save_product_image,
)
from app.tools.web_research import ExternalResearchBundle, ExternalResearchResult, research_for_agent_role
from pydantic import BaseModel


_HENGYUAN_DOCX = Path(
    r"C:\dev\prodapt\backend\storage\products\c61904c7-63dd-41af-a27b-04e85056a4f9\37a0b94256da479782b1e80e5cc10980.docx"
)
_HENGYUAN_PNG = Path(
    r"C:\dev\prodapt\backend\storage\products\c61904c7-63dd-41af-a27b-04e85056a4f9\55e9b4d887b6414b9f75c462ca926a6e.png"
)


def _fake_bundle(agent_role: str, **kwargs):
    country = kwargs.get("country") or kwargs.get("location") or "Singapore"
    item = ExternalResearchResult(
        title=f"Architectural Stone Decor Trade Guide - {country}",
        url=f"https://example.org/trade/{agent_role}/{country.lower().replace(' ', '-')}",
        snippet=f"Curated gallery and hospitality demand signals for carved stone sculptures in {country}.",
        publisher="Trade Research Reference",
        published_date="2026-03-01",
        retrieved_at="2026-03-01T00:00:00Z",
        authority_category="INDUSTRY_RESEARCH",
        quality_label="MEDIUM",
        quality_score=0.72,
        freshness_status="CURRENT",
        verification_state="SEARCH_RESULT_ONLY",
    )
    return ExternalResearchBundle(
        status="OK",
        query=f"stone sculpture {country}",
        agent_role=agent_role,
        retrieved_at="2026-03-01T00:00:00Z",
        results=[item],
        independent_publisher_count=1,
        medium_quality_count=1,
    )


def test_hengyuan_docx_and_multiview_png_extraction_no_currency_or_toc_junk(db_session, tmp_path):
    if not _HENGYUAN_DOCX.exists() or not _HENGYUAN_PNG.exists():
        return
    with (
        patch("app.services.product_profile_service._llm_extract_document_fields", return_value=None),
        patch("app.services.product_profile_service._llm_extract_image_fields", return_value=(None, None, "offline")),
    ):
        user = User(id=uuid4(), email="hy-extract@example.com", full_name="HY Extract", password_hash="x", is_active=True)
        db_session.add(user)
        db_session.commit()
        product = Product(
            id=uuid4(),
            owner_id=user.id,
            name="Traditional Chinese Guardian Deity Marble Statue",
            product_type=ProductType.HARD,
            category="Handcrafted & Art",
            currency="INR",
            base_price=None,
            product_metadata={},
        )
        db_session.add(product)
        db_session.commit()

        save_product_document(
            db_session,
            product=product,
            owner_id=user.id,
            filename="Hengyuan.docx",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            content=_HENGYUAN_DOCX.read_bytes(),
            storage_dir=tmp_path,
        )
        save_product_image(
            db_session,
            product=product,
            owner_id=user.id,
            filename="18view.png",
            content_type="image/png",
            content=_HENGYUAN_PNG.read_bytes(),
            storage_dir=tmp_path,
        )
        res = extract_and_consolidate_profile(
            db_session,
            product=product,
            run_extraction=True,
            storage_dir=tmp_path,
        )

    fields = res.get("fields") or {}
    assert float(fields["base_price"]["value"]) == 38000.0
    assert float(fields["wholesale_price"]["value"]) == 26000.0
    assert float(fields["production_cost"]["value"]) == 17430.0
    assert fields["currency"]["value"] == "CNY"
    assert fields["origin_country"]["value"] == "China"
    assert "1,200" in str(fields.get("dimensions", {}).get("value") or "")
    assert "380" in str(fields.get("weight", {}).get("value") or "")

    custom = res.get("custom_attributes") or {}
    for junk_key in ("A", "a", "Rev", "rev", "Use", "use", "Risk", "risk", "Field", "field"):
        assert junk_key not in custom

    manifests = res.get("extraction_manifest") or []
    assert len(manifests) == 1
    assert manifests[0]["extracted_table_count"] >= 20
    assert manifests[0]["processing_status"] == "COMPLETE"

    img_intel = res.get("image_intelligence") or {}
    img_manifests = img_intel.get("image_manifest") or []
    assert len(img_manifests) == 1
    assert img_manifests[0]["width"] == 1312
    assert img_manifests[0]["height"] == 1199
    assert img_intel["total_detected_views"] == 18
    assert img_intel["vision_status"] == "VISION_UNAVAILABLE"


def test_quota_classification_and_cached_provenance():
    class _DummyOut(BaseModel):
        note: str

    assert _is_daily_quota_error("RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier exceeded")
    with patch("app.agents.base.llm_service.generate_structured_output", side_effect=LLMServiceError("GenerateRequestsPerDayPerProjectPerModel-FreeTier daily quota exhausted")):
        out, reason = invoke_agent_llm(prompt="hello", schema=_DummyOut, system_prompt="sys")
        assert out is None
        assert reason is not None
        assert "daily" in reason.lower() or "quota" in reason.lower()

    prov_quota = build_agent_execution_provenance(
        execution_mode=AgentExecutionMode.DETERMINISTIC_FALLBACK,
        llm_used=False,
        llm_fallback_reason=reason,
    )
    assert prov_quota.provenance_status == "PROVIDER_QUOTA_EXHAUSTED"

    prov_cached = build_agent_execution_provenance(
        execution_mode=AgentExecutionMode.AI_GROUNDED,
        llm_used=True,
        llm_trace={"provider": "gemini", "model": "gemini-2.5-flash", "cached": True},
    )
    assert prov_cached.provenance_status == "CACHED_AI_GENERATED"


def test_strategy_a_international_discovery_excludes_china_and_fixes_bihar_cities(db_session):
    assert extract_origin_country(additional_info={"origin_location": "Fujian Province, China"}) == "China"

    with (
        patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")),
        patch("app.agents.base.research_for_agent_role", side_effect=_fake_bundle),
    ):
        out = run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Traditional Chinese Guardian Deity Marble Statue",
                product_category="Handcrafted & Art",
                product_type="HARD",
                flexible_geography=True,
                expansion_strategy="DISCOVER_BEST_MARKETS",
                # Simulate stale Strategy B Maharashtra target leaking in selected_locations
                selected_locations=[{"country": "India", "state": "Maharashtra", "city": "Nandgaon", "is_mandatory": True}],
                additional_info={"origin_location": "Fujian Province, China", "currency": "CNY"}
                if hasattr(LocationRecommenderInput, "additional_info")
                else {},
                max_locations=4,
            ),
        )
        # When origin is China via product description or currency, no domestic India fallback should happen
        out_china = run_location_recommender(
            db_session,
            LocationRecommenderInput(
                product_name="Traditional Chinese Guardian Deity Marble Statue",
                product_category="Handcrafted & Art",
                product_type="HARD",
                expansion_objective="International market expansion",
                flexible_geography=True,
                expansion_strategy="DISCOVER_BEST_MARKETS",
                selected_locations=[{"country": "India", "state": "Maharashtra", "city": "Nandgaon", "is_mandatory": True}],
                excluded_locations=["China"],
                max_locations=4,
            ),
        )

    assert len(out_china.recommendations) >= 3
    locs = [r.location for r in out_china.recommendations]
    assert "China" not in locs
    assert "Maharashtra" not in locs
    for rec in out_china.recommendations:
        assert len(rec.market_dimensions) == 7

    # Also verify Bihar gets Bihar cities cleanly, never Mumbai/Bengaluru/Delhi NCR
    from app.agents.location_recommender.agent import _lookup_cities_for_location
    from app.services.geography_service import COUNTRY_DEFAULT_CITIES

    bihar_cities = _lookup_cities_for_location("Bihar", "India", COUNTRY_DEFAULT_CITIES)
    assert bihar_cities == ["Patna", "Gaya", "Muzaffarpur"]
    assert "Mumbai" not in bihar_cities


def test_strategy_a_pipeline_api_strips_mandatory_target_location(client, db_session):
    owner = db_session.query(User).first()
    if owner is None:
        owner = User(id=uuid4(), email="pipe-clean@example.com", full_name="Pipe Clean", password_hash="x", is_active=True)
        db_session.add(owner)
        db_session.commit()
    prod = Product(
        id=uuid4(),
        owner_id=owner.id,
        name="Marble Guardian Statue",
        product_type=ProductType.HARD,
        category="Handcrafted & Art",
        currency="CNY",
        base_price=Decimal("38000.00"),
    )
    db_session.add(prod)
    db_session.commit()

    with patch("app.api.pipelines._enqueue_pipeline", return_value="task-123"):
        resp = client.post(
            "/api/pipelines/",
            json={
                "product_id": str(prod.id),
                "expansion_strategy": "DISCOVER_BEST_MARKETS",
                "target_state": "Maharashtra",
                "target_city": "Nandgaon",
                "selected_locations": [
                    {"country": "India", "state": "Maharashtra", "city": "Nandgaon", "is_mandatory": True}
                ],
                "allow_ai_discovery": True,
            },
        )
    assert resp.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED, status.HTTP_202_ACCEPTED)
    data = resp.json()
    meta = data.get("pipeline_metadata") or {}
    assert meta.get("target_state") is None
    assert meta.get("target_city") is None


def test_strategy_b_multi_opportunity_portfolio_and_landed_cost_model(db_session):
    user = User(id=uuid4(), email="sb-port@example.com", full_name="SB Port", password_hash="x", is_active=True)
    db_session.add(user)
    db_session.commit()
    prod = Product(
        id=uuid4(),
        owner_id=user.id,
        name="Traditional Chinese Guardian Deity Marble Statue",
        product_type=ProductType.HARD,
        category="Handcrafted & Art",
        description="Hand-carved white marble guardian sculpture originating in Fujian Province, China.",
        ingredients_or_materials=["Natural White Marble"],
        base_price=Decimal("38000.00"),
        currency="CNY",
        product_metadata={
            "origin_country": "China",
            "origin_location": "Fujian Province, China",
            "wholesale_price": 26000.0,
            "production_cost": 17430.0,
            "weight": "380 kg",
            "dimensions": "1,200 x 520 x 400 mm",
        },
    )
    db_session.add(prod)
    db_session.commit()

    with (
        patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")),
        patch("app.agents.base.research_for_agent_role", side_effect=_fake_bundle),
    ):
        out = run_business_growth_optimizer(
            db_session,
            BusinessGrowthOptimizerInput(
                product_id=prod.id,
                target_location="India",
                state="Maharashtra",
                flexible_geography=True,
            ),
        )

    assert out.strategy_b_value_discovery is not None
    assert len(out.strategy_b_opportunity_portfolio) == 4
    top = out.strategy_b_opportunity_portfolio[0]
    assert top.track_key == "LOCATION_INSPIRED_COLLECTION"
    assert len(top.criterion_breakdown) == 17

    lc = out.landed_cost_model
    assert lc is not None
    assert lc.source_currency == "CNY"
    assert lc.unit_manufacturing_cost == Decimal("17430.00")
    assert lc.wholesale_reference_price == Decimal("26000.00")
    assert lc.retail_reference_price == Decimal("38000.00")
    assert lc.domestic_wholesale_spread == Decimal("8570.00")
    assert lc.domestic_retail_spread == Decimal("20570.00")
    assert lc.wholesale_to_retail_spread == Decimal("12000.00")
    assert lc.export_net_margin_verified is False
    assert len(lc.components) == 17


def test_web_research_filters_rocketreach_and_fmcg_noise():
    class _FakeTavily:
        def __init__(self, api_key):
            self.api_key = api_key

        def search(self, **kwargs):
            return {
                "results": [
                    {
                        "url": "https://rocketreach.co/hengyuan-profile",
                        "title": "### Find Email & Phone of CEO",
                        "content": "### ### Get contact email phone directors",
                        "score": 0.9,
                    },
                    {
                        "url": "https://example.org/up-soap-distributors",
                        "title": "Uttar Pradesh FMCG Distributor Network",
                        "content": "FMCG distributor soaps detergent toothpaste kirana Uttar Pradesh",
                        "score": 0.85,
                    },
                    {
                        "url": "https://trade.gov/stone-sculptures-singapore",
                        "title": "Singapore Architectural Stone Import Guide",
                        "content": "Marble sculpture import tariffs and customs clearance in Singapore.",
                        "score": 0.8,
                    },
                ]
            }

    with (
        patch("app.tools.web_research.get_external_research_config_status", return_value=(True, "OK")),
        patch("tavily.TavilyClient", _FakeTavily),
    ):
        bundle = research_for_agent_role(
            "location_recommender",
            product_name="Marble Guardian Statue",
            category="Handcrafted & Art",
            country="Singapore",
        )
    urls = [r.url for r in bundle.results]
    assert "https://trade.gov/stone-sculptures-singapore" in urls
    assert all("rocketreach.co" not in u for u in urls)
    assert all("up-soap-distributors" not in u for u in urls)


def test_worldwide_location_search_and_playbook_pdf_rendering(db_session, tmp_path):
    jp = search_locations("Japan")
    assert any(r["country"] == "Japan" for r in jp["results"])
    sg = search_locations("Singapore")
    assert any(r["country"] == "Singapore" for r in sg["results"])

    user = User(id=uuid4(), email="pb-statue@example.com", full_name="PB Statue", password_hash="x", is_active=True)
    db_session.add(user)
    db_session.commit()
    prod = Product(
        id=uuid4(),
        owner_id=user.id,
        name="Marble Guardian Statue",
        product_type=ProductType.HARD,
        category="Handcrafted & Art",
        base_price=Decimal("38000.00"),
        currency="CNY",
        product_metadata={"custom_attributes": {"A": "bad", "Rev": "1", "Stone Grade": "Grade A White Marble"}},
    )
    db_session.add(prod)
    db_session.commit()

    job = PipelineJob(
        id=uuid4(),
        product_id=prod.id,
        owner_id=user.id,
        status=JobStatus.COMPLETED,
        expansion_strategy="DISCOVER_BEST_MARKETS",
        # Stale target_state that Playbook MUST ignore on DISCOVER_BEST_MARKETS
        pipeline_metadata={"expansion_strategy": "DISCOVER_BEST_MARKETS", "target_state": "Maharashtra"},
    )
    db_session.add(job)
    db_session.commit()

    db_session.add(
        AgentOutput(
            job_id=job.id,
            agent_name="location_recommender",
            status=AgentExecutionStatus.COMPLETED,
            confidence="LOW",
            output_data={
                "recommendations": [
                    {
                        "rank": 1,
                        "location": "Singapore",
                        "country": "Singapore",
                        "suggested_cities": ["Singapore"],
                        "overall_suitability_score": None,
                        "evidence_coverage": 0.0,
                        "confidence": "LOW",
                        "why_selected": "Strong architectural stone collector hub.",
                        "market_dimensions": [
                            {"dimension": "market_demand", "label": "Market demand", "status": "PARTIAL", "evidence_count": 1, "summary": "Hospitality decor demand", "gaps": None}
                        ],
                    }
                ]
            },
        )
    )
    db_session.commit()

    pb = generate_playbook_for_job(db_session, job.id, allow_partial=True)
    assert pb.target_location == "Singapore"
    sec2 = next(s for s in pb.sections if s.section_number == 2)
    labels = {item.label for item in sec2.items}
    assert "A" not in labels
    assert "Rev" not in labels
    assert "Stone Grade" in labels
    with patch("app.services.playbook_pdf_service.get_playbook_storage_dir", return_value=tmp_path):
        filename, pdf_path, size_bytes, _ = export_playbook_pdf(db_session, pb.playbook_id)
        assert filename.endswith(".pdf")
        assert pdf_path.exists()
        assert size_bytes > 2000
