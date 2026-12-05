"""Regression suite covering all 12 real-world international expansion scenarios and Copilot categories."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest

from app.models import JobStatus, PipelineJob, Product, ProductType, User
from app.orchestration.graph import build_initial_state, build_pipeline_graph
from app.schemas.copilot import CopilotConversationCreateRequest, CopilotMessageCreateRequest
from app.services import copilot_service
from app.services.geography_service import infer_target_country
from app.services.product_context_service import build_unified_product_context
from app.services.product_domain_service import (
    classify_product_domain,
    is_text_domain_compatible,
)
from app.tools.web_research import ExternalResearchBundle, ExternalResearchResult

_FIXTURES_PATH = Path(__file__).parent / "fixtures" / "real_world_12_scenarios.json"
_SCENARIOS = json.loads(_FIXTURES_PATH.read_text(encoding="utf-8"))["scenarios"]

_TEN_AGENTS = [
    "product_profiler",
    "location_recommender",
    "cultural_analyst",
    "geo_intelligence",
    "success_analog_advisor",
    "creative_modifier",
    "visual_adaptation",
    "compliance_validator",
    "risk_simulator",
    "business_growth_optimizer",
]


def _fake_research_bundle(agent_role: str, **kwargs):
    country = kwargs.get("country") or kwargs.get("location") or "Global"
    prod = kwargs.get("product_name") or "Product"
    url = f"https://example.org/{agent_role}/{country.lower().replace(' ', '-')}"
    item = ExternalResearchResult(
        title=f"{prod} market & compliance guide for {country}",
        url=url,
        snippet=f"Commercial channels and import requirements observed for {prod} in {country}.",
        publisher="Trade Council Reference",
        published_date="2026-02-01",
        retrieved_at="2026-02-01T00:00:00Z",
        authority_category="INDUSTRY_RESEARCH",
        quality_label="MEDIUM",
        quality_score=0.72,
        relevance_note="Country-specific trade summary.",
        freshness_status="RECENT",
        freshness_note="Published in 2026.",
        verification_state="SEARCH_RESULT_ONLY",
        limitations=["Secondary trade summary; verify statutory text locally."],
    )
    return ExternalResearchBundle(
        status="OK",
        agent_role=agent_role,
        query=f"{prod} {country}",
        retrieved_at="2026-02-01T00:00:00Z",
        results=[item],
        independent_publisher_count=1,
        medium_quality_count=1,
    )


@pytest.mark.parametrize("scenario", _SCENARIOS, ids=[s["scenario_id"] for s in _SCENARIOS])
def test_real_world_scenario_domain_strategy_a_and_b_10_agents(db_session, scenario):
    owner = User(
        id=uuid4(),
        email=f"rw-{scenario['scenario_id'].lower()}-{uuid4().hex[:6]}@example.com",
        password_hash="not-used",
        full_name="Scenario QA",
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()

    ptype = ProductType.SOFT if scenario["product_type"] == "SOFT" else ProductType.HARD
    prod = Product(
        id=uuid4(),
        owner_id=owner.id,
        name=scenario["name"],
        product_type=ptype,
        category=scenario["category"],
        description=scenario["description"],
        ingredients_or_materials=scenario.get("ingredients_or_materials"),
        current_markets=scenario.get("current_markets"),
        profile_status="CONFIRMED",
        product_metadata={"origin_country": scenario["origin_country"]},
    )
    db_session.add(prod)
    db_session.commit()
    db_session.refresh(prod)

    domain_spec = classify_product_domain(
        product_name=prod.name,
        category=prod.category,
        product_type=prod.product_type,
        description=prod.description,
    )
    assert domain_spec.domain_key == scenario["domain_expected"]

    graph = build_pipeline_graph(db=db_session)

    with (
        patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")),
        patch("app.agents.base.research_for_agent_role", side_effect=_fake_research_bundle),
    ):
        # --- Strategy A ---
        cfg_a = scenario["strategy_a"]
        job_a = PipelineJob(
            id=uuid4(),
            product_id=prod.id,
            owner_id=owner.id,
            status=JobStatus.RUNNING,
            expansion_strategy=cfg_a["expansion_strategy"],
            pipeline_metadata={
                "expansion_strategy": cfg_a["expansion_strategy"],
                "expansion_objective": cfg_a["expansion_objective"],
            },
        )
        db_session.add(job_a)
        db_session.commit()
        uc_a = build_unified_product_context(db_session, product=prod, job=job_a, include_external_research=False)
        state_a = build_initial_state(
            job_id=str(job_a.id),
            product_id=str(prod.id),
            product_input={
                "name": prod.name,
                "category": prod.category,
                "product_type": prod.product_type.value,
                "description": prod.description,
                "ingredients_or_materials": prod.ingredients_or_materials,
                "existing_market": ", ".join(prod.current_markets or []),
                "expansion_objective": cfg_a["expansion_objective"],
                "additional_info": {"origin_country": scenario["origin_country"]},
            },
            unified_context=uc_a,
            expansion_strategy=cfg_a["expansion_strategy"],
            allow_ai_discovery=True,
        )
        out_a = graph.invoke(state_a)
        assert not out_a.get("agent_errors"), f"Strategy A errors: {out_a.get('agent_errors')}"
        assert set(_TEN_AGENTS).issubset(set(out_a.get("completed_agents") or []))

        loc_recs_a = (out_a["agent_outputs"]["location_recommender"]).get("recommendations") or []
        assert len(loc_recs_a) >= 2
        origin_norm = scenario["origin_country"].strip().lower()
        assert all(
            infer_target_country(r["location"]).lower() != origin_norm
            for r in loc_recs_a
        ), f"Origin country {origin_norm} leaked into Strategy A recs: {loc_recs_a}"

        # --- Strategy B ---
        cfg_b = scenario["strategy_b"]
        target_loc = cfg_b["target_location"]
        job_b = PipelineJob(
            id=uuid4(),
            product_id=prod.id,
            owner_id=owner.id,
            status=JobStatus.RUNNING,
            expansion_strategy=cfg_b["expansion_strategy"],
            selected_locations=[{"state": target_loc, "is_mandatory": True}],
            pipeline_metadata={
                "expansion_strategy": cfg_b["expansion_strategy"],
                "target_state": target_loc,
            },
        )
        db_session.add(job_b)
        db_session.commit()
        uc_b = build_unified_product_context(db_session, product=prod, job=job_b, include_external_research=False)
        state_b = build_initial_state(
            job_id=str(job_b.id),
            product_id=str(prod.id),
            product_input={
                "name": prod.name,
                "category": prod.category,
                "product_type": prod.product_type.value,
                "description": prod.description,
                "ingredients_or_materials": prod.ingredients_or_materials,
                "existing_market": ", ".join(prod.current_markets or []),
                "additional_info": {"origin_country": scenario["origin_country"]},
            },
            unified_context=uc_b,
            expansion_strategy=cfg_b["expansion_strategy"],
            allow_ai_discovery=False,
            selected_locations=[{"state": target_loc, "is_mandatory": True}],
            target_locations=[target_loc],
            selected_state=target_loc,
        )
        out_b = graph.invoke(state_b)
        assert not out_b.get("agent_errors"), f"Strategy B errors: {out_b.get('agent_errors')}"
        assert set(_TEN_AGENTS).issubset(set(out_b.get("completed_agents") or []))

        loc_b = out_b["agent_outputs"]["location_recommender"]
        assert loc_b.get("mandatory_target_preserved") is True
        assert loc_b["recommendations"][0]["location"] == target_loc
        assert loc_b["recommendations"][0]["selection_type"] == "MANDATORY"

        comp_b = out_b["agent_outputs"]["compliance_validator"]
        assert comp_b.get("target_country") == target_loc
        if target_loc != "India":
            comp_blob = json.dumps(comp_b).lower()
            assert "fssai" not in comp_blob, f"Indian FSSAI leaked into {target_loc} compliance output"

        bg_b = out_b["agent_outputs"]["business_growth_optimizer"]
        assert bg_b.get("target_country") == target_loc
        assert bg_b["profitability_metrics"]["available"] is False
        proposal = bg_b.get("strategy_b_adaptation_proposal") or {}
        assert proposal.get("target_country") == target_loc
        assert proposal.get("pilot_testing_plan")

        texts_to_check = [
            bg_b.get("overall_business_assessment") or "",
            *(bg_b.get("keep_unchanged") or []),
            *(r.get("what_to_do") or "" for r in (bg_b.get("synthesized_recommendations") or [])),
            *(d.get("what_to_do") or "" for d in (bg_b.get("distribution_strategy") or [])),
        ]
        for txt in texts_to_check:
            if txt:
                assert is_text_domain_compatible(txt, domain_spec), f"Cross-domain text violation in {scenario['scenario_id']}: {txt}"


def test_copilot_fallback_distinct_category_answers_including_saas(db_session):
    """Copilot answers different questions specifically (materials vs SaaS modules, costs, keep unchanged, first step)."""
    saas_sc = next(s for s in _SCENARIOS if s["scenario_id"] == "SCENARIO-07")
    owner = User(
        id=uuid4(),
        email=f"copilot-saas-{uuid4().hex[:6]}@example.com",
        password_hash="not-used",
        full_name="Copilot QA",
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()

    prod = Product(
        id=uuid4(),
        owner_id=owner.id,
        name=saas_sc["name"],
        product_type=ProductType.SOFT,
        category=saas_sc["category"],
        description=saas_sc["description"],
        ingredients_or_materials=saas_sc["ingredients_or_materials"],
        current_markets=saas_sc["current_markets"],
        profile_status="CONFIRMED",
        product_metadata={"origin_country": saas_sc["origin_country"]},
    )
    db_session.add(prod)
    db_session.commit()

    job = PipelineJob(
        id=uuid4(),
        product_id=prod.id,
        owner_id=owner.id,
        status=JobStatus.RUNNING,
        expansion_strategy="MANDATORY_TARGET_LOCATION",
        selected_locations=[{"state": "Indonesia", "is_mandatory": True}],
        pipeline_metadata={"expansion_strategy": "MANDATORY_TARGET_LOCATION", "target_state": "Indonesia"},
    )
    db_session.add(job)
    db_session.commit()

    graph = build_pipeline_graph(db=db_session)
    with (
        patch("app.agents.base.llm_service.generate_structured_output", side_effect=RuntimeError("offline")),
        patch("app.agents.base.research_for_agent_role", side_effect=_fake_research_bundle),
    ):
        uc = build_unified_product_context(db_session, product=prod, job=job, include_external_research=False)
        state = build_initial_state(
            job_id=str(job.id),
            product_id=str(prod.id),
            product_input={
                "name": prod.name,
                "category": prod.category,
                "product_type": prod.product_type.value,
                "description": prod.description,
                "ingredients_or_materials": prod.ingredients_or_materials,
                "existing_market": ", ".join(prod.current_markets or []),
                "additional_info": {"origin_country": saas_sc["origin_country"]},
            },
            unified_context=uc,
            expansion_strategy="MANDATORY_TARGET_LOCATION",
            allow_ai_discovery=False,
            selected_locations=[{"state": "Indonesia", "is_mandatory": True}],
            target_locations=["Indonesia"],
            selected_state="Indonesia",
        )
        graph.invoke(state)
        job.status = JobStatus.COMPLETED
        db_session.commit()

    conv = copilot_service.create_conversation(
        db_session,
        CopilotConversationCreateRequest(
            product_id=prod.id,
            job_id=UUID(str(job.id)),
            target_location="Indonesia",
        ),
        owner_id=owner.id,
    )

    with (
        patch("app.services.llm_service.generate_structured_output", side_effect=RuntimeError("offline")),
        patch("app.services.copilot_service.is_external_research_configured", return_value=False),
    ):
        a_mat = copilot_service.send_message(
            db_session, conv.id, CopilotMessageCreateRequest(content="Which local materials are suitable?"), owner_id=owner.id
        ).assistant_message.content
        a_cost = copilot_service.send_message(
            db_session, conv.id, CopilotMessageCreateRequest(content="What are the expected costs?"), owner_id=owner.id
        ).assistant_message.content
        a_keep = copilot_service.send_message(
            db_session, conv.id, CopilotMessageCreateRequest(content="What should I keep unchanged?"), owner_id=owner.id
        ).assistant_message.content
        a_first = copilot_service.send_message(
            db_session, conv.id, CopilotMessageCreateRequest(content="What should I do first?"), owner_id=owner.id
        ).assistant_message.content

    assert "Core software modules / components" in a_mat
    assert "Current supplied materials/ingredients" not in a_mat
    assert "landed unit cost" not in a_cost.lower()
    assert "Subscription pricing and localization cost figures" in a_cost
    assert "What to keep unchanged" in a_keep
    assert "Recommended immediate next steps" in a_first
    assert len({a_mat, a_cost, a_keep, a_first}) == 4
