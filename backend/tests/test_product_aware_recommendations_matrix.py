"""Comprehensive multi-category test matrix and acceptance checks for the
Product-Aware Intelligence, Structured Recommendations & Run Naming Upgrade.
"""

from __future__ import annotations

from decimal import Decimal
import uuid

from app.agents.business_growth_optimizer import (
    BusinessGrowthOptimizerInput,
    run_business_growth_optimizer,
)
from app.agents.creative_modifier import CreativeModifierInput, run_creative_modifier
from app.agents.product_profiler.categories import validate_and_resolve_category
from app.agents.visual_adaptation import VisualAdaptationInput, run_visual_adaptation
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.models.user import User
from app.services.job_service import resolve_job_display_name, resolve_jobs_display_metadata
from app.services.playbook_pdf_service import render_playbook_pdf_to_path
from app.services.playbook_service import generate_playbook_for_job
from app.services.product_domain_service import (
    DISPOSITION_KEEP,
    NO_MODIFICATION_STATEMENT,
    SUITABILITY_NOT_RECOMMENDED,
    SUITABILITY_RECOMMENDED,
    build_layered_product_intelligence,
    classify_product_domain,
    validate_and_synthesize_recommendations,
)
from app.tools.web_research import build_agent_research_query


def _seed_user(db) -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"matrix-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="hashed-test-password",
        full_name="Matrix Verifier",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _seed_product(
    db,
    owner: User,
    *,
    name: str,
    category: str,
    product_type: ProductType = ProductType.HARD,
    description: str = "",
    ingredients: list[str] | None = None,
    price: Decimal = Decimal("499.00"),
) -> Product:
    prod = Product(
        id=uuid.uuid4(),
        owner_id=owner.id,
        name=name,
        product_type=product_type,
        category=category,
        description=description or f"{name} in {category}",
        ingredients_or_materials=ingredients or ["Verified core component"],
        base_price=price,
        currency="INR",
        profile_status="CONFIRMED",
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return prod


def test_human_readable_run_names_and_duplicate_disambiguation(db_session):
    owner = _seed_user(db_session)
    prod = _seed_product(
        db_session,
        owner,
        name="Malabar Pepper Masala",
        category="Packaged Food",
        price=Decimal("120.00"),
    )
    j1 = PipelineJob(
        id=uuid.uuid4(),
        product_id=prod.id,
        owner_id=owner.id,
        status=JobStatus.COMPLETED,
        expansion_strategy="DISCOVER_BEST_MARKETS",
    )
    j2 = PipelineJob(
        id=uuid.uuid4(),
        product_id=prod.id,
        owner_id=owner.id,
        status=JobStatus.COMPLETED,
        expansion_strategy="DISCOVER_BEST_MARKETS",
    )
    j3 = PipelineJob(
        id=uuid.uuid4(),
        product_id=prod.id,
        owner_id=owner.id,
        status=JobStatus.COMPLETED,
        expansion_strategy="MANDATORY_TARGET_LOCATION",
    )
    db_session.add_all([j1, j2, j3])
    db_session.commit()

    meta = resolve_jobs_display_metadata(db_session, [j1, j2, j3])
    name1, pname1, slabel1 = meta[j1.id]
    name2, _, _ = meta[j2.id]
    name3, _, slabel3 = meta[j3.id]

    assert pname1 == "Malabar Pepper Masala"
    assert slabel1 == "Discover Best Markets"
    assert slabel3 == "Mandatory Target"
    assert "Malabar Pepper Masala — Discover Best Markets" in name1
    assert "Malabar Pepper Masala — Mandatory Target" in name3
    assert name1 != name2  # Duplicate product+strategy gets clean #2 disambiguation
    assert str(j1.id) not in name1
    single_name, _, _ = resolve_job_display_name(db_session, j3)
    assert single_name == name3


def test_category_resolution_avoids_composite_name_traps():
    # Composite names must never misfire due to naive keyword ordering
    _, coffee_table = validate_and_resolve_category(
        "Furniture",
        ProductType.HARD,
        product_name="Wooden Coffee Table",
    )
    assert coffee_table.key == "home_and_lifestyle"

    _, face_cream = validate_and_resolve_category(
        "Personal Care",
        ProductType.HARD,
        product_name="Herbal Face Cream",
    )
    assert face_cream.key == "beauty_and_personal_care"

    _, purifier = validate_and_resolve_category(
        "Home Appliances",
        ProductType.HARD,
        product_name="Smart RO Water Purifier",
    )
    assert purifier.key == "electronics"


def test_eight_plus_diverse_product_categories_matrix(db_session):
    """Verify domain classification, query building, zero 'CANDIDATE', and zero cross-domain drift across 8+ products."""
    owner = _seed_user(db_session)

    matrix = [
        ("Malabar Pepper Masala", "Packaged Food", ProductType.HARD, "food_and_beverages", Decimal("140"), ["general_retail", "online_d2c"], []),
        ("Organic Millet Cookies", "Healthy Snacks", ProductType.HARD, "food_and_beverages", Decimal("180"), ["general_retail", "online_d2c"], []),
        ("Premium Wooden Sofa", "Furniture", ProductType.HARD, "furniture", Decimal("38000"), ["experience_center_retail", "omnichannel_d2c"], ["general_retail"]),
        ("Ergonomic Office Chair", "Office Furniture", ProductType.HARD, "furniture", Decimal("9500"), ["experience_center_retail", "omnichannel_d2c"], ["general_retail"]),
        ("Cotton Casual Shirt", "Apparel", ProductType.HARD, "clothing_and_fashion", Decimal("1299"), ["fashion_marketplaces_d2c"], ["general_retail"]),
        ("Smart RO Water Purifier", "Water Purifier Electronics", ProductType.HARD, "electronics", Decimal("14500"), ["authorized_appliance_dealers", "ecommerce_with_installation"], ["general_retail"]),
        ("Herbal Face Cream", "Skincare Cosmetics", ProductType.HARD, "beauty_and_personal_care", Decimal("450"), ["online_d2c_beauty", "pharmacy_and_beauty_retail"], []),
        ("Business Management SaaS", "B2B Software", ProductType.SOFT, "software_and_digital", Decimal("999"), ["product_led_d2c_web", "b2b_inside_sales_and_partners"], ["general_retail"]),
    ]

    for name, category, ptype, expected_domain, price, expected_rec_channels, expected_rejected in matrix:
        prod = _seed_product(
            db_session,
            owner,
            name=name,
            category=category,
            product_type=ptype,
            price=price,
        )
        domain = classify_product_domain(
            product_name=name,
            category=category,
            product_type=ptype,
        )
        assert domain.domain_key == expected_domain, f"Mismatch for {name}: got {domain.domain_key}"

        q = build_agent_research_query(
            "business_growth_optimizer",
            product_name=name,
            category=category,
            location="Bengaluru, Karnataka",
        )
        assert name in q or category in q

        creative_out = run_creative_modifier(
            db_session,
            CreativeModifierInput(
                product_id=prod.id,
                product_name=name,
                product_category=category,
                product_type=ptype.value,
                state="Karnataka",
                city="Bengaluru",
            ),
        )
        visual_out = run_visual_adaptation(
            db_session,
            VisualAdaptationInput(
                product_id=prod.id,
                product_name=name,
                product_category=category,
                product_type=ptype.value,
                state="Karnataka",
                city="Bengaluru",
            ),
        )
        growth_out = run_business_growth_optimizer(
            db_session,
            BusinessGrowthOptimizerInput(
                product_id=prod.id,
                product_name=name,
                product_category=category,
                product_type=ptype.value,
                current_selling_price=price,
                state="Karnataka",
                city="Bengaluru",
                creative_output=creative_out,
                visual_output=visual_out,
            ),
        )

        # 1. Never emit raw "CANDIDATE" in distribution suitability
        assert growth_out.distribution_strategy
        for ch in growth_out.distribution_strategy:
            assert ch.suitability in ("RECOMMENDED", "CONDITIONAL", "NOT_RECOMMENDED")
            assert ch.suitability != "CANDIDATE"
            assert ch.title and ch.what_to_do and ch.why_recommended
            assert ch.implementation_guidance

        by_ch = {d.channel: d.suitability for d in growth_out.distribution_strategy}
        for exp_ch in expected_rec_channels:
            assert by_ch.get(exp_ch) == SUITABILITY_RECOMMENDED, f"{name}: expected {exp_ch} RECOMMENDED, got {by_ch}"
        for rej_ch in expected_rejected:
            assert by_ch.get(rej_ch) == SUITABILITY_NOT_RECOMMENDED, f"{name}: expected {rej_ch} NOT_RECOMMENDED, got {by_ch}"

        # 2. Cross-domain cleanliness checks
        creative_blob = " ".join(creative_out.recommended_creative_changes).lower()
        visual_blob = " ".join(r.proposed_visual_change for r in visual_out.visual_recommendations).lower()
        if expected_domain == "software_and_digital":
            assert "front-of-pack" not in creative_blob
            assert "retail shelf talker" not in visual_blob
        if expected_domain in ("furniture", "electronics", "software_and_digital"):
            combined = f"{growth_out.overall_business_assessment} {creative_blob} {visual_blob}".lower()
            assert "fssai" not in combined
            assert "veg/non-veg" not in combined

        # 3. No forced modification: keep_unchanged & no_modification_justified surfaced cleanly
        assert growth_out.keep_unchanged
        assert growth_out.no_modification_justified is True
        assert NO_MODIFICATION_STATEMENT in growth_out.keep_unchanged
        assert any(
            rec.action_disposition == DISPOSITION_KEEP and rec.what_to_do == NO_MODIFICATION_STATEMENT
            for rec in growth_out.synthesized_recommendations
        )


def test_cross_domain_filter_and_conflict_resolution_validator():
    furniture_domain = classify_product_domain(
        product_name="Premium Wooden Sofa",
        category="Furniture",
        product_type=ProductType.HARD,
    )
    candidates = [
        {
            "title": "Adjust spice levels and add FSSAI veg logo",
            "what_to_do": "Print green FSSAI vegetarian dot on pouch.",
            "why_recommended": "Food rule.",
            "recommendation_category": "product_modification",
            "action_disposition": "CHANGE_RECOMMENDED",
        },
        {
            "title": "Publish apartment doorway clearance guide",
            "what_to_do": "Include exact L x W x H dimensions and staircase clearance guidance.",
            "why_recommended": "Reduces bulky return rejections.",
            "recommendation_category": "market_entry_action",
            "action_disposition": "OPTIONAL_NEEDS_VALIDATION",
        },
        {
            "title": "Publish apartment doorway clearance guide",
            "what_to_do": "Include exact L x W x H dimensions and staircase clearance guidance.",
            "why_recommended": "Duplicate entry should be deduped.",
            "recommendation_category": "market_entry_action",
            "action_disposition": "OPTIONAL_NEEDS_VALIDATION",
        },
    ]
    res = validate_and_synthesize_recommendations(
        domain=furniture_domain,
        product_name="Premium Wooden Sofa",
        product_category="Furniture",
        display_location="Kochi, Kerala",
        confirmed_facts={"name": "Premium Wooden Sofa", "ingredients_or_materials": ["Teak wood"]},
        candidate_recommendations=candidates,
        compliance_issues=["Creative copy flagged: unsupported environmental claim"],
        cultural_barriers=["Compact urban apartment access constraints"],
        risk_blockers=["Moisture-related timber swelling during monsoon transit"],
    )
    assert len(res["filtered_cross_domain"]) == 1
    assert "FSSAI" in res["filtered_cross_domain"][0]
    titles = [r["title"] for r in res["validated_recommendations"]]
    assert titles.count("Publish apartment doorway clearance guide") == 1
    assert len(res["cross_agent_conflicts"]) >= 2


def test_four_layer_intelligence_and_playbook_pdf_propagation(db_session, tmp_path):
    owner = _seed_user(db_session)
    prod = _seed_product(
        db_session,
        owner,
        name="Smart RO Water Purifier",
        category="Electronics & Appliances",
        product_type=ProductType.HARD,
        price=Decimal("13999.00"),
    )
    layered = build_layered_product_intelligence(
        {
            "profile_status": "CONFIRMED",
            "confirmed_facts": {"name": "Smart RO Water Purifier", "base_price": 13999},
            "approved_extracted_facts": {"warranty": "2 years"},
            "unconfirmed_extracted_facts": {"filter_stages": "7 stages"},
            "external_research": {"status": "SUCCESS", "results": [{"title": "BIS IS 16240", "url": "https://bis.gov.in"}]},
            "missing_information": ["manufacturing_cost"],
            "contradictions": [{"field": "tds_max", "label": "TDS Rating"}],
        }
    )
    assert layered["confirmed_product_info"]["facts"]["name"] == "Smart RO Water Purifier"
    assert layered["extracted_product_info"]["unconfirmed_facts"]["filter_stages"] == "7 stages"
    assert layered["external_market_info"]["sources"][0]["title"] == "BIS IS 16240"
    assert layered["unknown_information"]["missing_fields"] == ["manufacturing_cost"]

    job = PipelineJob(
        id=uuid.uuid4(),
        product_id=prod.id,
        owner_id=owner.id,
        status=JobStatus.COMPLETED,
        expansion_strategy="MANDATORY_TARGET_LOCATION",
    )
    db_session.add(job)
    db_session.commit()

    run_business_growth_optimizer(
        db_session,
        BusinessGrowthOptimizerInput(
            product_id=prod.id,
            job_id=job.id,
            product_name=prod.name,
            product_category=prod.category,
            product_type="HARD",
            current_selling_price=Decimal("13999.00"),
            state="Tamil Nadu",
            city="Chennai",
            flexible_geography=True,
            persist_output=True,
        ),
    )

    pb = generate_playbook_for_job(db_session, job.id, allow_partial=True)
    assert pb.run_display_name is not None
    assert "Smart RO Water Purifier" in pb.run_display_name

    # Verify PDF exports cleanly with Analysis Run name and synthesized table
    pdf_path = tmp_path / "ro_playbook.pdf"
    size_bytes, _ = render_playbook_pdf_to_path(pb, pdf_path)
    assert size_bytes > 1000
    assert pdf_path.exists()
