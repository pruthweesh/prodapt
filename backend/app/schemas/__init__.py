"""
backend/app/schemas/__init__.py
Re-exports all public schema types for convenient imports.
"""

from app.schemas.common import (
    Assumption,
    BaseAgentOutput,
    Confidence,
    Product,
    RegionType,
    TargetMarket,
)
from app.schemas.cultural_analyst import CulturalAnalystInput, CulturalAnalystOutput, Festival
from app.schemas.geo_intelligence import (
    GeoCategory,
    GeoIntelligenceInput,
    GeoIntelligenceOutput,
    GeoRecommendation,
)
from app.schemas.creative_modifier import (
    AdaptationVariant,
    CreativeModifierInput,
    CreativeModifierOutput,
)
from app.schemas.visual_adaptation import (
    BrandAssets,
    GeneratedVariant,
    VisualAdaptationInput,
    VisualAdaptationOutput,
    VisualStatus,
)
from app.schemas.compliance_validator import (
    ComplianceFlag,
    ComplianceStatus,
    ComplianceValidatorInput,
    ComplianceValidatorOutput,
    Severity,
)
from app.schemas.sales_forecaster import (
    SalesForecasterInput,
    SalesForecasterOutput,
    VariantForecast,
)
from app.schemas.risk_simulator import (
    RiskCategory,
    RiskFlag,
    RiskLevel,
    RiskSimulatorInput,
    RiskSimulatorOutput,
)
from app.schemas.business_growth_optimizer import (
    BusinessGrowthOptimizerInput,
    BusinessGrowthOptimizerOutput,
    DistributionPlan,
    LaunchTiming,
    PricingGuidance,
)

__all__ = [
    # common
    "Assumption", "BaseAgentOutput", "Confidence", "Product", "RegionType", "TargetMarket",
    # cultural analyst
    "CulturalAnalystInput", "CulturalAnalystOutput", "Festival",
    # geo intelligence
    "GeoCategory", "GeoIntelligenceInput", "GeoIntelligenceOutput", "GeoRecommendation",
    # creative modifier
    "AdaptationVariant", "CreativeModifierInput", "CreativeModifierOutput",
    # visual adaptation
    "BrandAssets", "GeneratedVariant", "VisualAdaptationInput", "VisualAdaptationOutput",
    "VisualStatus",
    # compliance validator
    "ComplianceFlag", "ComplianceStatus", "ComplianceValidatorInput",
    "ComplianceValidatorOutput", "Severity",
    # sales forecaster
    "SalesForecasterInput", "SalesForecasterOutput", "VariantForecast",
    # risk simulator
    "RiskCategory", "RiskFlag", "RiskLevel", "RiskSimulatorInput", "RiskSimulatorOutput",
    # business growth optimizer
    "BusinessGrowthOptimizerInput", "BusinessGrowthOptimizerOutput",
    "DistributionPlan", "LaunchTiming", "PricingGuidance",
]
