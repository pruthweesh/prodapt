"""Node adapter functions for every Prodapt business-analysis agent.

Each function accepts a PipelineState dict and a node-owned SQLAlchemy Session,
extracts the data each agent needs, calls the existing agent runner, persists
the output via AgentOutput, and returns a state-patch that the LangGraph
reducer merges.

Parallel fan-out is handled by the graph topology in graph.py – every node
invocation receives an independent Session owned exclusively by that node call.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from uuid import UUID

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker

from ..config.config import settings

from ..agents.base import (
    AgentNotFoundError,
    AgentPersistenceError,
    AgentValidationError,
    persist_agent_output,
)
from ..models.agent_output import AgentExecutionStatus
from ..models.pipeline_job import PipelineJob
from .exceptions import (
    OrchestrationNotFoundError,
    OrchestrationValidationError,
    TransientOrchestrationError,
    classify_error_retryability,
)
from .state import PipelineState

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_rollback(db: Session) -> None:
    """Roll back a session without letting a secondary session error mask callers."""
    try:
        db.rollback()
    except Exception as exc:
        logger.debug("Ignored secondary rollback error on node session: %s", type(exc).__name__)


def _get_job(db: Session, job_id: str) -> PipelineJob:
    job = db.query(PipelineJob).filter(PipelineJob.id == UUID(job_id)).first()
    if job is None:
        raise OrchestrationNotFoundError(f"PipelineJob {job_id} not found.")
    return job


def _update_job_stage(db: Session, job_id: str, stage: str) -> None:
    try:
        job = _get_job(db, job_id)
        job.current_stage = stage
        db.commit()
    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        _safe_rollback(db)
        logger.warning("Failed to update job stage '%s': %s", stage, exc)


def _build_success_patch(
    agent_name: str,
    output_dict: Dict[str, Any],
    *,
    duration_ms: Optional[int] = None,
) -> Dict[str, Any]:
    meta: Dict[str, Any] = {f"{agent_name}_completed_at": _utcnow()}
    if duration_ms is not None:
        meta[f"{agent_name}_duration_ms"] = duration_ms
    return {
        "completed_agents": [agent_name],
        "agent_outputs": {agent_name: output_dict},
        "execution_metadata": meta,
    }


def _build_failure_patch(agent_name: str, error_msg: str) -> Dict[str, Any]:
    return {
        "failed_agents": [agent_name],
        "agent_errors": {agent_name: {"error": error_msg, "failed_at": _utcnow()}},
        "execution_metadata": {f"{agent_name}_failed_at": _utcnow()},
    }


def _load_schema(data: Any, schema_cls: Any) -> Any:
    if not data:
        return None
    try:
        return schema_cls.model_validate(data)
    except Exception as exc:
        logger.warning("Ignoring malformed upstream output for %s: %s", schema_cls.__name__, type(exc).__name__)
        return None


def _persist_skip(db: Session, job_id: str, agent_name: str, reason: str) -> None:
    try:
        persist_agent_output(
            db=db,
            job_id=UUID(job_id),
            agent_name=agent_name,
            status=AgentExecutionStatus.FAILED,
            output_data=None,
            confidence=None,
            rationale=reason,
            error_message=reason,
            execution_metadata={"skipped": True, "skip_reason": reason},
        )
    except Exception as exc:
        logger.warning("Could not persist skip status for %s: %s", agent_name, type(exc).__name__)


def _check_mandatory_upstream(
    db: Session,
    state: PipelineState,
    agent_name: str,
) -> Optional[Dict[str, Any]]:
    """Skip dependent nodes cleanly when mandatory upstream failed with no fallback state."""
    failed = set(state.get("failed_agents") or [])
    if not failed:
        return None

    has_explicit_state = bool(state.get("selected_state") or (state.get("target_locations") or []))
    outputs = state.get("agent_outputs") or {}

    if agent_name != "product_profiler" and "product_profiler" in failed and not state.get("product_input"):
        reason = "Skipped because mandatory upstream agent 'product_profiler' failed."
        _persist_skip(db, state["job_id"], agent_name, reason)
        return {"skipped_agents": [agent_name], "execution_metadata": {f"{agent_name}_skipped_reason": reason}}

    if (
        agent_name not in ("product_profiler", "location_recommender")
        and "location_recommender" in failed
        and not has_explicit_state
        and not outputs.get("location_recommender")
    ):
        reason = "Skipped because mandatory upstream agent 'location_recommender' failed and no fallback state was supplied."
        _persist_skip(db, state["job_id"], agent_name, reason)
        return {"skipped_agents": [agent_name], "execution_metadata": {f"{agent_name}_skipped_reason": reason}}

    return None


def _finalize_node_run(
    db: Session,
    state: PipelineState,
    agent_name: str,
    runner: Any,
    payload: Any,
) -> Dict[str, Any]:
    from ..agents.base import reset_active_unified_context, set_active_unified_context

    t0 = time.perf_counter()
    tok = set_active_unified_context(state.get("unified_context"))
    try:
        output = runner(db=db, payload=payload)
    finally:
        reset_active_unified_context(tok)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    if elapsed_ms > settings.PIPELINE_AGENT_TIMEOUT_SECONDS * 1000:
        logger.warning("[job=%s] %s exceeded target timeout (%dms)", state["job_id"], agent_name, elapsed_ms)

    conf_val = None
    if hasattr(output, "confidence"):
        c = getattr(output, "confidence")
        conf_val = str(c.value) if hasattr(c, "value") else (str(c) if c is not None else None)

    _persist_success(
        db,
        state["job_id"],
        agent_name,
        output,
        confidence=conf_val,
    )
    return _build_success_patch(agent_name, output.model_dump(mode="json"), duration_ms=elapsed_ms)


def _resolve_location_fields(
    state: PipelineState,
) -> Tuple[Any, Optional[str], Optional[str]]:
    """Extract location_recommender output and resolved state/city with hard Strategy A/B isolation."""
    from ..agents.location_recommender.schemas import LocationRecommenderOutput
    from ..services.geography_service import infer_target_country

    outputs = state.get("agent_outputs") or {}
    lr_output = _load_schema(outputs.get("location_recommender"), LocationRecommenderOutput)
    strategy = state.get("expansion_strategy")

    if strategy == "DISCOVER_BEST_MARKETS" and lr_output is not None and lr_output.recommendations:
        top_rec = lr_output.recommendations[0]
        resolved_state = top_rec.location
        resolved_city = (top_rec.suggested_cities[0] if top_rec.suggested_cities else None)
        return lr_output, resolved_state, resolved_city

    resolved_state = state.get("selected_state") or state.get("selected_target_region")
    if not resolved_state:
        target_locs = state.get("target_locations") or []
        if target_locs:
            resolved_state = target_locs[0]
    if not resolved_state and state.get("selected_target_country"):
        resolved_state = state.get("selected_target_country")
    if not resolved_state and lr_output is not None and lr_output.recommendations:
        resolved_state = lr_output.recommendations[0].location

    resolved_city = state.get("selected_city") or state.get("selected_target_city")
    mandatory_country = state.get("selected_target_country")
    if strategy == "MANDATORY_TARGET_LOCATION" and mandatory_country and resolved_state:
        resolved_country = infer_target_country(resolved_state, state=resolved_state, default="")
        if resolved_country and resolved_country.lower() != mandatory_country.strip().lower():
            raise AgentValidationError(
                f"Target country mismatch in Strategy B: mandatory target is '{mandatory_country}', "
                f"but resolved downstream target '{resolved_state}' maps to '{resolved_country}'."
            )
    return lr_output, resolved_state, resolved_city


def _persist_success(
    db: Session,
    job_id: str,
    agent_name: str,
    output: Any,
    confidence: Optional[str] = None,
    rationale: Optional[str] = None,
) -> None:
    try:
        output_dict = output.model_dump(mode="json") if hasattr(output, "model_dump") else {}
        persist_agent_output(
            db=db,
            job_id=UUID(job_id),
            agent_name=agent_name,
            status=AgentExecutionStatus.COMPLETED,
            output_data=output_dict,
            confidence=confidence,
            rationale=rationale,
        )
    except (AgentNotFoundError, AgentPersistenceError) as exc:
        logger.warning("Could not persist agent output for %s: %s", agent_name, exc)


def _persist_failure(
    db: Session, job_id: str, agent_name: str, error_msg: str
) -> None:
    _safe_rollback(db)
    try:
        persist_agent_output(
            db=db,
            job_id=UUID(job_id),
            agent_name=agent_name,
            status=AgentExecutionStatus.FAILED,
            output_data=None,
            confidence=None,
            rationale=None,
            error_message=error_msg,
        )
        return
    except Exception as exc:
        _safe_rollback(db)
        logger.warning(
            "Primary failure persistence failed for %s (%s); retrying on fresh session.",
            agent_name,
            type(exc).__name__,
        )

    bind = db.get_bind() if hasattr(db, "get_bind") else None
    if isinstance(bind, (Engine, Connection)):
        engine = bind.engine if isinstance(bind, Connection) else bind
        fallback_db = sessionmaker(bind=engine, autocommit=False, autoflush=False)()
        try:
            persist_agent_output(
                db=fallback_db,
                job_id=UUID(job_id),
                agent_name=agent_name,
                status=AgentExecutionStatus.FAILED,
                output_data=None,
                confidence=None,
                rationale=None,
                error_message=error_msg,
            )
        except Exception as fallback_exc:
            logger.warning(
                "Could not persist failure record for %s: %s",
                agent_name,
                fallback_exc,
            )
        finally:
            try:
                fallback_db.close()
            except Exception:
                pass


def _handle_node_exception(
    db: Session,
    state: PipelineState,
    agent_name: str,
    exc: Exception,
) -> Dict[str, Any]:
    """Persist structured agent failure and re-raise only retryable orchestration errors."""
    err = str(exc) or type(exc).__name__
    if isinstance(exc, (AgentValidationError, OrchestrationValidationError)):
        _persist_failure(db, state["job_id"], agent_name, err)
        return _build_failure_patch(agent_name, err)

    logger.exception("[job=%s] %s failed", state["job_id"], agent_name)
    _persist_failure(db, state["job_id"], agent_name, err)
    if classify_error_retryability(exc):
        raise TransientOrchestrationError(err) from exc
    return _build_failure_patch(agent_name, err)


# ---------------------------------------------------------------------------
# Individual node functions
# ---------------------------------------------------------------------------


def node_product_profiler(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Product Profiler Agent."""
    agent_name = "product_profiler"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.product_profiler import ProductProfilerInput, run_product_profiler

        prod_input = state.get("product_input", {})
        allowed_keys = set(ProductProfilerInput.model_fields.keys()) - {"job_id", "persist_output"}
        filtered_input = {k: v for k, v in prod_input.items() if k in allowed_keys}
        if not filtered_input.get("product_id") and state.get("product_id"):
            filtered_input["product_id"] = UUID(state["product_id"])

        agent_input = ProductProfilerInput(
            job_id=UUID(state["job_id"]),
            persist_output=False,
            unified_context=state.get("unified_context"),
            **filtered_input,
        )
        return _finalize_node_run(db, state, agent_name, run_product_profiler, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_location_recommender(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Location Recommender Agent."""
    agent_name = "location_recommender"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.location_recommender import LocationRecommenderInput, run_location_recommender
        from ..agents.product_profiler.schemas import ProductProfilerOutput

        profiler_data = (state.get("agent_outputs") or {}).get("product_profiler")
        profiler_output = _load_schema(profiler_data, ProductProfilerOutput)
        prod_input = state.get("product_input", {})
        target_locs = state.get("target_locations") or []
        selected_locs = state.get("selected_locations") or []
        strategy = state.get("expansion_strategy")
        allow_discovery = bool(state.get("allow_ai_discovery", True))

        agent_input = LocationRecommenderInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            expansion_objective=prod_input.get("expansion_objective") or state.get("expansion_objective"),
            target_states=target_locs or None,
            flexible_geography=True,
            expansion_strategy=strategy,
            selected_locations=selected_locs,
            allow_ai_discovery=allow_discovery,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_location_recommender, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_cultural_analyst(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Cultural Analyst Agent."""
    agent_name = "cultural_analyst"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.cultural_analyst import CulturalAnalystInput, run_cultural_analyst
        from ..agents.product_profiler.schemas import ProductProfilerOutput

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        lr_output, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        agent_input = CulturalAnalystInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            location_recommendation=lr_output,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_cultural_analyst, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_geo_intelligence(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Geo-Intelligence Agent."""
    agent_name = "geo_intelligence"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.geo_intelligence import GeoIntelligenceInput, run_geo_intelligence
        from ..agents.product_profiler.schemas import ProductProfilerOutput

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        _, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        sel_lat = sel_lon = None
        for loc in state.get("selected_locations") or []:
            if not isinstance(loc, dict):
                continue
            lat, lon = loc.get("latitude"), loc.get("longitude")
            if lat is not None and lon is not None:
                st = (loc.get("state") or "").strip().lower()
                ct = (loc.get("city") or "").strip().lower()
                if not resolved_state or st == resolved_state.strip().lower() or ct == (resolved_city or "").strip().lower():
                    sel_lat, sel_lon = float(lat), float(lon)
                    break

        agent_input = GeoIntelligenceInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            state=resolved_state,
            city=resolved_city,
            latitude=sel_lat,
            longitude=sel_lon,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_geo_intelligence, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_success_analog_advisor(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Success-Analog Advisor Agent."""
    agent_name = "success_analog_advisor"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.cultural_analyst.schemas import CulturalAnalystOutput
        from ..agents.product_profiler.schemas import ProductProfilerOutput
        from ..agents.success_analog_advisor import SuccessAnalogAdvisorInput, run_success_analog_advisor

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        cultural_output = _load_schema(outputs.get("cultural_analyst"), CulturalAnalystOutput)
        lr_output, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        agent_input = SuccessAnalogAdvisorInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            cultural_analysis=cultural_output,
            location_recommendation=lr_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_success_analog_advisor, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_creative_modifier(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Creative Modifier Agent."""
    agent_name = "creative_modifier"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.creative_modifier import CreativeModifierInput, run_creative_modifier
        from ..agents.cultural_analyst.schemas import CulturalAnalystOutput
        from ..agents.product_profiler.schemas import ProductProfilerOutput
        from ..agents.success_analog_advisor.schemas import SuccessAnalogAdvisorOutput

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        cultural_output = _load_schema(outputs.get("cultural_analyst"), CulturalAnalystOutput)
        analog_output = _load_schema(outputs.get("success_analog_advisor"), SuccessAnalogAdvisorOutput)
        _, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        agent_input = CreativeModifierInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            cultural_analysis=cultural_output,
            analog_analysis=analog_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_creative_modifier, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_visual_adaptation(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Visual Adaptation Agent."""
    agent_name = "visual_adaptation"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.creative_modifier.schemas import CreativeModifierOutput
        from ..agents.cultural_analyst.schemas import CulturalAnalystOutput
        from ..agents.product_profiler.schemas import ProductProfilerOutput
        from ..agents.visual_adaptation import VisualAdaptationInput, run_visual_adaptation

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        cultural_output = _load_schema(outputs.get("cultural_analyst"), CulturalAnalystOutput)
        creative_output = _load_schema(outputs.get("creative_modifier"), CreativeModifierOutput)
        lr_output, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        product_uuid = UUID(state["product_id"]) if state.get("product_id") else None
        img_notes_list = []
        has_images = False
        vision_ran = False
        if product_uuid is not None:
            from ..models.product_asset import AssetKind, ProductAsset

            img_assets = (
                db.query(ProductAsset)
                .filter(ProductAsset.product_id == product_uuid, ProductAsset.asset_kind == AssetKind.IMAGE)
                .all()
            )
            has_images = len(img_assets) > 0
            for a in img_assets:
                if a.vision_used and a.extracted_text:
                    vision_ran = True
                    img_notes_list.append(f"[{a.role_or_category}] {a.extracted_text[:250]}")
                else:
                    img_notes_list.append(
                        f"[{a.role_or_category}] {a.original_filename} (image stored; vision analysis did not run)"
                    )

        uc = state.get("unified_context") if isinstance(state.get("unified_context"), dict) else {}
        img_intel = dict(uc.get("image_intelligence") or {})
        agent_input = VisualAdaptationInput(
            product_id=product_uuid,
            product_profile=profiler_output,
            cultural_analysis=cultural_output,
            creative_output=creative_output,
            location_recommendations=lr_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            packaging_details=prod_input.get("packaging_details"),
            product_images_provided=has_images,
            existing_imagery_notes="; ".join(img_notes_list)[:1000] if img_notes_list else None,
            additional_context={
                "vision_analysis_used": vision_ran,
                "image_count": len(img_notes_list),
                "image_intelligence": img_intel,
            },
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_visual_adaptation, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_compliance_validator(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Compliance Validator Agent."""
    agent_name = "compliance_validator"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.compliance_validator import ComplianceValidatorInput, run_compliance_validator
        from ..agents.creative_modifier.schemas import CreativeModifierOutput
        from ..agents.product_profiler.schemas import ProductProfilerOutput

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        creative_output = _load_schema(outputs.get("creative_modifier"), CreativeModifierOutput)
        _, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        from ..services.geography_service import infer_target_country

        selected_locs = state.get("selected_locations") or []
        explicit_country = (
            selected_locs[0].get("country")
            if selected_locs and isinstance(selected_locs[0], dict)
            else None
        )
        if not explicit_country:
            lr_data = outputs.get("location_recommender") or {}
            recs = lr_data.get("recommendations") if isinstance(lr_data, dict) else None
            if recs and isinstance(recs[0], dict):
                explicit_country = recs[0].get("country")
        resolved_country = infer_target_country(
            resolved_state,
            state=resolved_state,
            explicit_country=explicit_country,
            default=explicit_country or "Global",
        )
        agent_input = ComplianceValidatorInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            creative_output=creative_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            target_country=resolved_country,
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_compliance_validator, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_risk_simulator(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Risk Simulator Agent."""
    agent_name = "risk_simulator"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.creative_modifier.schemas import CreativeModifierOutput
        from ..agents.cultural_analyst.schemas import CulturalAnalystOutput
        from ..agents.geo_intelligence.schemas import GeoIntelligenceOutput
        from ..agents.product_profiler.schemas import ProductProfilerOutput
        from ..agents.risk_simulator import RiskSimulatorInput, run_risk_simulator
        from ..agents.success_analog_advisor.schemas import SuccessAnalogAdvisorOutput
        from ..agents.visual_adaptation.schemas import VisualAdaptationOutput

        outputs = state.get("agent_outputs") or {}
        profiler_output = _load_schema(outputs.get("product_profiler"), ProductProfilerOutput)
        cultural_output = _load_schema(outputs.get("cultural_analyst"), CulturalAnalystOutput)
        geo_output = _load_schema(outputs.get("geo_intelligence"), GeoIntelligenceOutput)
        analog_output = _load_schema(outputs.get("success_analog_advisor"), SuccessAnalogAdvisorOutput)
        creative_output = _load_schema(outputs.get("creative_modifier"), CreativeModifierOutput)
        visual_output = _load_schema(outputs.get("visual_adaptation"), VisualAdaptationOutput)
        lr_output, resolved_state, resolved_city = _resolve_location_fields(state)
        prod_input = state.get("product_input", {})

        agent_input = RiskSimulatorInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=profiler_output,
            location_recommendations=lr_output,
            cultural_analysis=cultural_output,
            geo_output=geo_output,
            success_analog_analysis=analog_output,
            creative_output=creative_output,
            visual_output=visual_output,
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_risk_simulator, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


def node_business_growth_optimizer(state: PipelineState, db: Session) -> Dict[str, Any]:
    """Node adapter for Business Growth Optimizer Agent."""
    agent_name = "business_growth_optimizer"
    logger.info("[job=%s] Running %s", state["job_id"], agent_name)

    try:
        skip_patch = _check_mandatory_upstream(db, state, agent_name)
        if skip_patch is not None:
            return skip_patch
        _update_job_stage(db, state["job_id"], agent_name)
        from ..agents.business_growth_optimizer import BusinessGrowthOptimizerInput, run_business_growth_optimizer
        from ..agents.compliance_validator.schemas import ComplianceValidatorOutput
        from ..agents.creative_modifier.schemas import CreativeModifierOutput
        from ..agents.cultural_analyst.schemas import CulturalAnalystOutput
        from ..agents.geo_intelligence.schemas import GeoIntelligenceOutput
        from ..agents.product_profiler.schemas import ProductProfilerOutput
        from ..agents.risk_simulator.schemas import RiskSimulatorOutput
        from ..agents.success_analog_advisor.schemas import SuccessAnalogAdvisorOutput
        from ..agents.visual_adaptation.schemas import VisualAdaptationOutput

        outputs = state.get("agent_outputs") or {}
        prod_input = state.get("product_input", {})
        add_info = dict(prod_input.get("additional_info") or {})
        lr_output, resolved_state, resolved_city = _resolve_location_fields(state)

        def _dec_or_none(val: Any):
            if val in (None, "", []):
                return None
            try:
                from decimal import Decimal

                return Decimal(str(val).replace(",", ""))
            except Exception:
                return None

        uc_comm = ((state.get("unified_context") or {}).get("commercial_financials") or {}) if isinstance(state.get("unified_context"), dict) else {}

        sell_price = _dec_or_none(prod_input.get("current_selling_price"))
        if sell_price is None:
            sell_price = _dec_or_none(uc_comm.get("selling_price_amount") or uc_comm.get("retail_price_amount"))
        if sell_price is not None and sell_price <= 0:
            sell_price = None
        mfg_cost = _dec_or_none(add_info.get("production_cost"))
        if mfg_cost is None:
            mfg_cost = _dec_or_none(uc_comm.get("manufacturing_cost_amount"))
        eff_currency = str(
            prod_input.get("currency")
            or uc_comm.get("currency")
            or ((state.get("unified_context") or {}).get("field_sources") or {}).get("currency", {}).get("value")
            or "INR"
        ).strip().upper()[:10]
        if len(eff_currency) < 3 or not eff_currency.isalpha():
            eff_currency = str(uc_comm.get("currency") or "INR")

        agent_input = BusinessGrowthOptimizerInput(
            product_id=UUID(state["product_id"]) if state.get("product_id") else None,
            product_profile=_load_schema(outputs.get("product_profiler"), ProductProfilerOutput),
            location_recommendations=lr_output,
            cultural_analysis=_load_schema(outputs.get("cultural_analyst"), CulturalAnalystOutput),
            geo_output=_load_schema(outputs.get("geo_intelligence"), GeoIntelligenceOutput),
            success_analog_analysis=_load_schema(outputs.get("success_analog_advisor"), SuccessAnalogAdvisorOutput),
            creative_output=_load_schema(outputs.get("creative_modifier"), CreativeModifierOutput),
            visual_output=_load_schema(outputs.get("visual_adaptation"), VisualAdaptationOutput),
            compliance_output=_load_schema(outputs.get("compliance_validator"), ComplianceValidatorOutput),
            risk_output=_load_schema(outputs.get("risk_simulator"), RiskSimulatorOutput),
            product_name=prod_input.get("name"),
            product_category=prod_input.get("category"),
            product_type=prod_input.get("product_type"),
            current_selling_price=sell_price,
            currency=eff_currency,
            manufacturing_cost=mfg_cost,
            packaging_details=prod_input.get("packaging_details"),
            production_capacity=str(add_info.get("production_capacity") or "")[:255] or None,
            current_market=prod_input.get("existing_market"),
            additional_context={
                **add_info,
                "expansion_strategy": state.get("expansion_strategy"),
                "unified_context": state.get("unified_context"),
            },
            state=resolved_state,
            city=resolved_city,
            flexible_geography=True,
            job_id=UUID(state["job_id"]),
            persist_output=False,
        )
        return _finalize_node_run(db, state, agent_name, run_business_growth_optimizer, agent_input)

    except OrchestrationNotFoundError:
        raise
    except Exception as exc:
        return _handle_node_exception(db, state, agent_name, exc)


# ---------------------------------------------------------------------------
# Public registry of node functions
# ---------------------------------------------------------------------------

NODE_FN_REGISTRY: Dict[str, Any] = {
    "product_profiler": node_product_profiler,
    "location_recommender": node_location_recommender,
    "cultural_analyst": node_cultural_analyst,
    "geo_intelligence": node_geo_intelligence,
    "success_analog_advisor": node_success_analog_advisor,
    "creative_modifier": node_creative_modifier,
    "visual_adaptation": node_visual_adaptation,
    "compliance_validator": node_compliance_validator,
    "risk_simulator": node_risk_simulator,
    "business_growth_optimizer": node_business_growth_optimizer,
}
