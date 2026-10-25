"""
backend/tests/test_schemas.py
Tests that schema validation works correctly for agent input/output models.
No network calls, no real keys required.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.common import Assumption, Confidence, Product, RegionType, TargetMarket
from app.schemas.cultural_analyst import CulturalAnalystInput, CulturalAnalystOutput, Festival
from app.schemas.geo_intelligence import (
    GeoCategory,
    GeoIntelligenceOutput,
    GeoRecommendation,
)
from app.schemas.creative_modifier import AdaptationVariant, CreativeModifierOutput
from app.schemas.compliance_validator import (
    ComplianceFlag,
    ComplianceStatus,
    ComplianceValidatorOutput,
    Severity,
)
from app.schemas.sales_forecaster import SalesForecasterOutput, VariantForecast
from app.schemas.risk_simulator import RiskCategory, RiskFlag, RiskLevel, RiskSimulatorOutput
from app.schemas.business_growth_optimizer import (
    BusinessGrowthOptimizerOutput,
    DistributionPlan,
    LaunchTiming,
    PricingGuidance,
)


# ---------------------------------------------------------------------------
# Fixtures: minimal valid instances
# ---------------------------------------------------------------------------

@pytest.fixture()
def valid_product() -> Product:
    return Product(name="CoolBrew", category="FMCG", description="A ready-to-drink coffee.")


@pytest.fixture()
def valid_target_market() -> TargetMarket:
    return TargetMarket(name="Tamil Nadu", country="India", region_type=RegionType.state)


@pytest.fixture()
def base_output_fields() -> dict:
    return {
        "confidence": Confidence.medium,
        "rationale": "Test rationale.",
        "assumptions": [],
        "data_sources_used": ["curated_dataset"],
    }


# ---------------------------------------------------------------------------
# 1. Common models
# ---------------------------------------------------------------------------

class TestCommonModels:
    def test_confidence_enum_values(self):
        assert Confidence.high == "high"
        assert Confidence.medium == "medium"
        assert Confidence.low == "low"

    def test_assumption_valid(self):
        a = Assumption(field="positioning", assumption="premium", confidence=Confidence.medium)
        assert a.field == "positioning"

    def test_assumption_invalid_confidence(self):
        with pytest.raises(ValidationError):
            Assumption(field="x", assumption="y", confidence="unknown")  # type: ignore

    def test_product_requires_name(self):
        with pytest.raises(ValidationError):
            Product(category="FMCG", description="desc")  # type: ignore

    def test_target_market_invalid_region_type(self):
        with pytest.raises(ValidationError):
            TargetMarket(name="X", country="India", region_type="village")  # type: ignore


# ---------------------------------------------------------------------------
# 2. Cultural Analyst
# ---------------------------------------------------------------------------

class TestCulturalAnalyst:
    def test_input_valid(self, valid_product, valid_target_market):
        inp = CulturalAnalystInput(product=valid_product, target_market=valid_target_market)
        assert inp.product.name == "CoolBrew"

    def test_output_valid(self, base_output_fields):
        out = CulturalAnalystOutput(
            **base_output_fields,
            demographics_summary="Urban, 18-35 demographic.",
            cultural_notes=["Coffee is aspirational."],
            relevant_festivals=[
                Festival(name="Pongal", timing="January", relevance_to_product="Gifting season")
            ],
            preferences_and_taboos=["Prefer sweet beverages."],
        )
        assert out.confidence == Confidence.medium
        assert len(out.relevant_festivals) == 1

    def test_output_missing_demographics(self, base_output_fields):
        with pytest.raises(ValidationError):
            CulturalAnalystOutput(**base_output_fields)  # missing demographics_summary

    def test_output_defaults_empty_lists(self, base_output_fields):
        out = CulturalAnalystOutput(
            **base_output_fields,
            demographics_summary="summary",
        )
        assert out.cultural_notes == []
        assert out.relevant_festivals == []
        assert out.preferences_and_taboos == []


# ---------------------------------------------------------------------------
# 3. Geo-Intelligence
# ---------------------------------------------------------------------------

class TestGeoIntelligence:
    def test_geo_recommendation_score_bounds(self, base_output_fields):
        with pytest.raises(ValidationError):
            GeoRecommendation(
                lat=13.0, lng=80.0, name="Mall", category=GeoCategory.footfall,
                rationale="High traffic", score=150,  # out of bounds
            )

    def test_geo_recommendation_valid(self):
        r = GeoRecommendation(
            lat=13.0827, lng=80.2707, name="Spencer Plaza",
            category=GeoCategory.footfall, rationale="High footfall", score=85,
        )
        assert r.score == 85

    def test_output_empty_recommendations(self, base_output_fields):
        out = GeoIntelligenceOutput(**base_output_fields, geo_recommendations=[])
        assert out.geo_recommendations == []


# ---------------------------------------------------------------------------
# 4. Creative Modifier
# ---------------------------------------------------------------------------

class TestCreativeModifier:
    def test_variant_valid(self):
        v = AdaptationVariant(
            variant_id="v1",
            color_direction="Warm reds and gold",
            imagery_notes="Festival imagery",
        )
        assert v.variant_id == "v1"
        assert v.feature_changes == []

    def test_output_requires_variants(self, base_output_fields):
        with pytest.raises(ValidationError):
            CreativeModifierOutput(**base_output_fields)  # missing 'variants'

    def test_output_valid_with_variants(self, base_output_fields):
        v = AdaptationVariant(
            variant_id="v1", color_direction="gold", imagery_notes="lotus"
        )
        out = CreativeModifierOutput(**base_output_fields, variants=[v])
        assert len(out.variants) == 1


# ---------------------------------------------------------------------------
# 5. Compliance Validator
# ---------------------------------------------------------------------------

class TestComplianceValidator:
    def test_flag_requires_all_fields(self):
        with pytest.raises(ValidationError):
            ComplianceFlag(item="red color", concern="blood association")
            # missing source and severity

    def test_flag_valid(self):
        f = ComplianceFlag(
            item="red color",
            concern="Associated with mourning in this region.",
            source="Cultural sensitivity guidelines v2",
            severity=Severity.medium,
        )
        assert f.severity == Severity.medium

    def test_output_valid_pass(self, base_output_fields):
        out = ComplianceValidatorOutput(
            **base_output_fields,
            compliance_status=ComplianceStatus.passed,
            flags=[],
        )
        assert out.compliance_status == "pass"

    def test_output_invalid_status(self, base_output_fields):
        with pytest.raises(ValidationError):
            ComplianceValidatorOutput(
                **base_output_fields,
                compliance_status="noncompliant",  # not in enum
                flags=[],
            )


# ---------------------------------------------------------------------------
# 6. Sales Forecaster
# ---------------------------------------------------------------------------

class TestSalesForecaster:
    def test_probability_bounds(self):
        with pytest.raises(ValidationError):
            VariantForecast(
                variant_id="v1",
                success_probability=1.5,  # > 1.0
                forecast_score=80,
                reasoning="high chance",
            )

    def test_forecast_score_bounds(self):
        with pytest.raises(ValidationError):
            VariantForecast(
                variant_id="v1",
                success_probability=0.7,
                forecast_score=110,  # > 100
                reasoning="test",
            )

    def test_valid_forecast(self, base_output_fields):
        vf = VariantForecast(
            variant_id="v1",
            success_probability=0.72,
            forecast_score=72,
            reasoning="Strong cultural fit and low competition.",
        )
        out = SalesForecasterOutput(**base_output_fields, variant_forecasts=[vf])
        assert out.variant_forecasts[0].forecast_score == 72


# ---------------------------------------------------------------------------
# 7. Risk Simulator
# ---------------------------------------------------------------------------

class TestRiskSimulator:
    def test_risk_level_enum(self):
        with pytest.raises(ValidationError):
            RiskFlag(
                category=RiskCategory.regulatory,
                description="desc",
                severity="critical",  # not in enum
            )

    def test_output_valid(self, base_output_fields):
        rf = RiskFlag(
            category=RiskCategory.cultural,
            description="Packaging colour taboo.",
            severity=RiskLevel.medium,
        )
        out = RiskSimulatorOutput(
            **base_output_fields,
            risk_flags=[rf],
            risk_level=RiskLevel.medium,
        )
        assert out.risk_level == "medium"


# ---------------------------------------------------------------------------
# 8. Business Growth Optimizer
# ---------------------------------------------------------------------------

class TestBusinessGrowthOptimizer:
    def test_output_valid(self, base_output_fields):
        out = BusinessGrowthOptimizerOutput(
            **base_output_fields,
            pricing_guidance=PricingGuidance(
                recommended_price_range="INR 50–80",
                positioning="mass-market",
            ),
            marketing_channels=["modern trade", "quick commerce"],
            launch_timing=LaunchTiming(
                recommended_window="Q4 2026",
                festival_reference="Diwali",
            ),
            distribution_plan=DistributionPlan(
                channels=["kirana stores", "modern trade"],
                priority_locations=["Spencer Plaza area"],
            ),
            business_recommendations=["Launch 200ml SKU first."],
        )
        assert out.pricing_guidance.positioning == "mass-market"
        assert "modern trade" in out.marketing_channels

    def test_output_missing_required_field(self, base_output_fields):
        with pytest.raises(ValidationError):
            BusinessGrowthOptimizerOutput(
                **base_output_fields,
                # missing pricing_guidance, launch_timing, distribution_plan, etc.
                marketing_channels=[],
                business_recommendations=[],
            )
