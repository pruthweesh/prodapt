"""Business-analysis agent API endpoints (authenticated + ownership verified)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..agents.base import (
    AgentNotFoundError,
    AgentPersistenceError,
    AgentRetrievalError,
    AgentValidationError,
)
from ..agents.business_growth_optimizer import (
    BusinessGrowthOptimizerInput,
    BusinessGrowthOptimizerOutput,
    run_business_growth_optimizer,
)
from ..agents.compliance_validator import (
    ComplianceValidatorInput,
    ComplianceValidatorOutput,
    run_compliance_validator,
)
from ..agents.creative_modifier import (
    CreativeModifierInput,
    CreativeModifierOutput,
    run_creative_modifier,
)
from ..agents.cultural_analyst import (
    CulturalAnalystInput,
    CulturalAnalystOutput,
    run_cultural_analyst,
)
from ..agents.geo_intelligence import (
    GeoIntelligenceInput,
    GeoIntelligenceOutput,
    run_geo_intelligence,
)
from ..agents.location_recommender import (
    LocationRecommenderInput,
    LocationRecommenderOutput,
    run_location_recommender,
)
from ..agents.product_profiler import (
    ProductProfilerInput,
    ProductProfilerOutput,
    run_product_profiler,
)
from ..agents.risk_simulator import (
    RiskSimulatorInput,
    RiskSimulatorOutput,
    run_risk_simulator,
)
from ..agents.success_analog_advisor import (
    SuccessAnalogAdvisorInput,
    SuccessAnalogAdvisorOutput,
    run_success_analog_advisor,
)
from ..agents.visual_adaptation import (
    VisualAdaptationInput,
    VisualAdaptationOutput,
    run_visual_adaptation,
)
from ..database import get_db
from ..models import PipelineJob, Product
from ..models.user import User
from ..services.auth_service import ensure_resource_owner, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["agents"])


def _verify_payload_ownership(db: Session, payload: object, current_user: User) -> None:
    prod_id = getattr(payload, "product_id", None)
    if prod_id is not None:
        prod = db.query(Product).filter(Product.id == prod_id).first()
        if prod is not None:
            ensure_resource_owner(prod.owner_id, current_user, resource_label="Product")
    job_id = getattr(payload, "job_id", None)
    if job_id is not None:
        job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
        if job is not None:
            ensure_resource_owner(job.owner_id, current_user, resource_label="Pipeline job")


def _execute_agent(db: Session, current_user: User, payload, runner, label: str):
    _verify_payload_ownership(db, payload, current_user)
    try:
        return runner(db=db, payload=payload)
    except AgentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AgentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except (AgentRetrievalError, AgentPersistenceError) as exc:
        logger.warning("%s service failure: %s", label, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"{label} execution failed safely.",
        ) from exc


@router.get("/provider-status")
def get_llm_provider_status(current_user: User = Depends(get_current_user)):
    """Return non-secret free-tier quota, cooldown, and cache availability status."""
    from ..llm import get_provider_availability

    return get_provider_availability()


@router.post("/product-profiler/analyze", response_model=ProductProfilerOutput)
def analyze_product_profile(
    payload: ProductProfilerInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_product_profiler, "Product Profiler")


@router.post("/location-recommender/recommend", response_model=LocationRecommenderOutput)
def recommend_locations(
    payload: LocationRecommenderInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_location_recommender, "Location Recommender")


@router.post("/cultural-analyst/analyze", response_model=CulturalAnalystOutput)
def analyze_cultural_fit(
    payload: CulturalAnalystInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_cultural_analyst, "Cultural Analyst")


@router.post("/success-analog-advisor/analyze", response_model=SuccessAnalogAdvisorOutput)
def analyze_success_analogs(
    payload: SuccessAnalogAdvisorInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_success_analog_advisor, "Success-Analog Advisor")


@router.post("/creative-modifier/analyze", response_model=CreativeModifierOutput)
def analyze_creative_modifications(
    payload: CreativeModifierInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_creative_modifier, "Creative Modifier")


@router.post("/compliance-validator/validate", response_model=ComplianceValidatorOutput)
def validate_compliance(
    payload: ComplianceValidatorInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_compliance_validator, "Compliance Validator")


@router.post("/business-growth-optimizer/analyze", response_model=BusinessGrowthOptimizerOutput)
def analyze_business_growth(
    payload: BusinessGrowthOptimizerInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_business_growth_optimizer, "Business Growth Optimizer")


@router.post("/visual-adaptation/analyze", response_model=VisualAdaptationOutput)
def analyze_visual_adaptation(
    payload: VisualAdaptationInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_visual_adaptation, "Visual Adaptation")


@router.post("/geo-intelligence/analyze", response_model=GeoIntelligenceOutput)
def analyze_geo_intelligence(
    payload: GeoIntelligenceInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_geo_intelligence, "Geo-Intelligence")


@router.post("/risk-simulator/analyze", response_model=RiskSimulatorOutput)
def analyze_risk_simulation(
    payload: RiskSimulatorInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _execute_agent(db, current_user, payload, run_risk_simulator, "Risk Simulator")
