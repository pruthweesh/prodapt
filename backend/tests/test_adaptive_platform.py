"""Tests for Adaptive Conversational Copilot, Streaming, Extensible Categories, and Flexible Geography."""

from __future__ import annotations

import json
import uuid
from unittest.mock import patch

import pytest

from app.agents.base import AgentValidationError
from app.agents.compliance_validator import ComplianceValidatorInput, run_compliance_validator
from app.agents.creative_modifier import CreativeModifierInput, run_creative_modifier
from app.agents.cultural_analyst import CulturalAnalystInput, run_cultural_analyst
from app.agents.location_recommender import LocationRecommenderInput, run_location_recommender
from app.agents.product_profiler import ProductProfilerInput, run_product_profiler
from app.agents.product_profiler.categories import (
    resolve_category_profile,
    validate_and_resolve_category,
)
from app.agents.risk_simulator import RiskSimulatorInput, run_risk_simulator
from app.agents.visual_adaptation import VisualAdaptationInput, run_visual_adaptation
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.orchestration.graph import build_pipeline_graph
from app.services import copilot_service, playbook_service
from app.tools.web_research import is_external_research_configured, search_external_market_context


def _parse_sse_events(raw_text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_lines = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if data_lines:
            events.append((event_name, json.loads("\n".join(data_lines))))
    return events


def test_category_registry_resolves_non_food_and_blocks_unsafe_domains():
    sweater_cat, profile = validate_and_resolve_category("dress", ProductType.HARD, product_name="sweater")
    assert sweater_cat == "dress"
    assert profile.key == "clothing_and_fashion"

    elec_profile = resolve_category_profile("Consumer Electronics", product_type=ProductType.HARD)
    assert elec_profile.key == "electronics"

    ceramics_cat, ceramics_profile = validate_and_resolve_category("Artisanal Ceramics", ProductType.HARD)
    assert ceramics_cat == "Artisanal Ceramics"
    assert ceramics_profile.key == "home_and_lifestyle"

    custom_cat, custom_profile = validate_and_resolve_category("Quantum Widgetry", ProductType.HARD)
    assert custom_cat == "Quantum Widgetry"
    assert custom_profile.key == "other_products"

    with pytest.raises(AgentValidationError):
        validate_and_resolve_category("Weapons", ProductType.HARD)


def test_sweater_dress_runs_across_agents_without_fssai_or_veg_rules(db_session):
    profile_out = run_product_profiler(
        db_session,
        ProductProfilerInput(
            name="Himalayan Merino Sweater",
            product_type="HARD",
            category="dress",
            subcategory="Winter Knitwear",
            description="Handcrafted merino wool sweater designed for crisp evening weather.",
            ingredients_or_materials=["Merino Wool", "Organic Cotton Trim"],
            selling_price="2499",
            currency="INR",
        ),
    )
    assert profile_out.product_profile.name == "Himalayan Merino Sweater"
    assert not any("dietary" in w.lower() or "fssai" in w.lower() for w in profile_out.warnings)

    loc_out = run_location_recommender(
        db_session,
        LocationRecommenderInput(
            product_profile=profile_out,
            target_states=["Maharashtra", "Delhi"],
            flexible_geography=True,
        ),
    )
    assert len(loc_out.recommendations) >= 2
    assert any(r.location == "Maharashtra" for r in loc_out.recommendations)
    # No fabricated numeric scores when KB lacks regulatory/location documents
    assert all(r.overall_suitability_score is None for r in loc_out.recommendations)

    cult_out = run_cultural_analyst(
        db_session,
        CulturalAnalystInput(
            product_profile=profile_out,
            state="Maharashtra",
            flexible_geography=True,
        ),
    )
    assert cult_out.target_location == "Maharashtra"
    assert not any("dietary_characteristics" in m for m in cult_out.missing_information)

    cre_out = run_creative_modifier(
        db_session,
        CreativeModifierInput(
            product_profile=profile_out,
            cultural_analysis=cult_out,
            state="Maharashtra",
            flexible_geography=True,
        ),
    )
    assert cre_out.target_language == "Marathi"
    assert not any("Factual ingredients:" in item.localized_content for item in cre_out.packaging_back_copy)

    vis_out = run_visual_adaptation(
        db_session,
        VisualAdaptationInput(
            product_profile=profile_out,
            cultural_analysis=cult_out,
            creative_output=cre_out,
            state="Maharashtra",
            flexible_geography=True,
        ),
    )
    vis_text = " ".join(r.proposed_visual_change for r in vis_out.packaging_hierarchy_and_readability).lower()
    assert "veg/non-veg" not in vis_text
    assert "fssai" not in vis_text

    comp_out = run_compliance_validator(
        db_session,
        ComplianceValidatorInput(
            product_profile=profile_out,
            creative_output=cre_out,
            state="Maharashtra",
            flexible_geography=True,
        ),
    )
    na_names = {item.requirement_name for item in comp_out.not_applicable_items}
    assert {"Ingredient Declaration", "Allergen Declaration", "Nutritional Information Panel"} <= na_names
    pkg_items = [i for i in comp_out.human_review_items + comp_out.missing_information_items if i.domain == "packaging"]
    assert pkg_items
    assert "fssai" not in (pkg_items[0].explanation or "").lower()

    risk_out = run_risk_simulator(
        db_session,
        RiskSimulatorInput(
            product_profile=profile_out,
            compliance_output=comp_out,
            cultural_analysis=cult_out,
            state="Maharashtra",
            flexible_geography=True,
        ),
    )
    assert "fssai" not in risk_out.scenarios[0].recommended_contingency.lower()


def test_copilot_intent_classification_and_general_sse_streaming(client):
    assert copilot_service.classify_copilot_intent("Hi there!") == "general_chat"
    assert copilot_service.classify_copilot_intent("Compare Kerala vs Karnataka") == "location_comparison"
    assert copilot_service.classify_copilot_intent("Generate a playbook report") == "generate_playbook"
    assert copilot_service.classify_copilot_intent("What should I change in packaging?") == "expansion_strategy"
    assert copilot_service.classify_copilot_intent("I want to launch a premium sweater brand in India.") == "general_product"

    # General conversation without needing any registered product
    create_resp = client.post(
        "/api/copilot/conversations",
        json={"allow_general": True, "active_screen": "copilot"},
    )
    assert create_resp.status_code == 201
    conv_id = create_resp.json()["id"]

    with patch(
        "app.services.llm_service.stream_text_output",
        return_value=iter(["Maharashtra and Delhi ", "are strong urban apparel markets."]),
    ):
        req_id = f"stream-{uuid.uuid4().hex[:8]}"
        stream_resp = client.post(
            f"/api/copilot/conversations/{conv_id}/messages/stream",
            json={
                "content": "I want to launch a premium sweater brand in India.",
                "client_request_id": req_id,
                "active_screen": "copilot",
            },
        )

    assert stream_resp.status_code == 200
    assert stream_resp.headers["content-type"].startswith("text/event-stream")
    events = _parse_sse_events(stream_resp.text)
    names = [e[0] for e in events]
    assert "start" in names
    assert "delta" in names
    assert "done" in names

    done_payload = [e[1] for e in events if e[0] == "done"][0]
    assert "Maharashtra and Delhi are strong urban apparel markets." in done_payload["assistant_message"]["content"]
    assert done_payload["assistant_message"]["intent"] == "general_product"
    assert done_payload["assistant_message"]["latency_ms"]["total_ms"] >= 0

    # Idempotency replay on streaming endpoint returns persisted turn immediately
    replay_resp = client.post(
        f"/api/copilot/conversations/{conv_id}/messages/stream",
        json={
            "content": "I want to launch a premium sweater brand in India.",
            "client_request_id": req_id,
            "active_screen": "copilot",
        },
    )
    assert replay_resp.status_code == 200
    replay_done = [e[1] for e in _parse_sse_events(replay_resp.text) if e[0] == "done"][0]
    assert replay_done["deduplicated"] is True


def test_copilot_stream_fallback_never_exposes_internal_debug_headings(client):
    create_resp = client.post(
        "/api/copilot/conversations",
        json={"allow_general": True, "active_screen": "copilot"},
    )
    conv_id = create_resp.json()["id"]

    with patch(
        "app.services.llm_service.stream_text_output",
        side_effect=RuntimeError("Simulated provider outage with sk-secret123456"),
    ):
        stream_resp = client.post(
            f"/api/copilot/conversations/{conv_id}/messages/stream",
            json={
                "content": "Compare Kerala and Karnataka for launching a sweater.",
                "client_request_id": f"fb-{uuid.uuid4().hex[:8]}",
            },
        )

    assert stream_resp.status_code == 200
    done_payload = [e[1] for e in _parse_sse_events(stream_resp.text) if e[0] == "done"][0]
    text = done_payload["assistant_message"]["content"]
    assert "Verified Evidence:" not in text
    assert "Unavailable Information:" not in text
    assert "sk-secret" not in text
    assert len(text.strip()) > 20


def test_web_research_gracefully_disabled_when_unconfigured():
    assert is_external_research_configured() is False
    assert search_external_market_context("sweater market India") == []


def test_full_pipeline_graph_executes_non_food_sweater_and_tolerates_partial_playbook(db_session):
    prod = Product(
        name="pot",
        product_type=ProductType.HARD,
        category="Consumer Goods",
        subcategory="Terracotta Pots",
        description="Handcrafted breathable clay pot for Indian kitchens.",
        ingredients_or_materials=["Natural Clay"],
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    job = PipelineJob(product_id=prod.id, status=JobStatus.RUNNING, current_stage="product_profiler")
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    initial_state = {
        "job_id": str(job.id),
        "product_id": str(prod.id),
        "product_input": {
            "product_id": str(prod.id),
            "name": prod.name,
            "product_type": "HARD",
            "category": prod.category,
            "description": prod.description,
            "ingredients_or_materials": prod.ingredients_or_materials,
        },
        "target_locations": ["Maharashtra"],
        "completed_agents": [],
        "failed_agents": [],
        "skipped_agents": [],
        "agent_outputs": {},
        "agent_errors": {},
        "execution_metadata": {},
    }
    graph = build_pipeline_graph(db=db_session)
    final_state = graph.invoke(initial_state)

    assert len(final_state["failed_agents"]) == 0
    assert len(final_state["completed_agents"]) == 10

    # Verify partial failure still produces an explicitly labeled PARTIAL playbook
    failed_job = PipelineJob(product_id=prod.id, status=JobStatus.FAILED, current_stage="failed")
    db_session.add(failed_job)
    db_session.commit()
    db_session.refresh(failed_job)

    partial_agent = AgentOutput(
        job_id=failed_job.id,
        agent_name="product_profiler",
        status=AgentExecutionStatus.COMPLETED,
        output_data=final_state["agent_outputs"]["product_profiler"],
        confidence="MEDIUM",
    )
    db_session.add(partial_agent)
    db_session.commit()

    pb = playbook_service.generate_playbook_for_job(db_session, failed_job.id, allow_partial=True)
    assert pb.completion_status.value == "PARTIAL"
    assert len(pb.missing_agents) == 9
