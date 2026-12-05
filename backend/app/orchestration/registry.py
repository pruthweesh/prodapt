"""Canonical 10-agent dependency registry and scoped rerun invalidation engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Set

from .exceptions import OrchestrationValidationError


@dataclass(frozen=True)
class AgentSpec:
    name: str
    dependencies: tuple[str, ...]
    mandatory: bool = False


AGENT_SPECS: Dict[str, AgentSpec] = {
    "product_profiler": AgentSpec("product_profiler", dependencies=(), mandatory=True),
    "location_recommender": AgentSpec(
        "location_recommender", dependencies=("product_profiler",), mandatory=True
    ),
    "cultural_analyst": AgentSpec(
        "cultural_analyst", dependencies=("product_profiler", "location_recommender"), mandatory=False
    ),
    "geo_intelligence": AgentSpec(
        "geo_intelligence", dependencies=("product_profiler", "location_recommender"), mandatory=False
    ),
    "success_analog_advisor": AgentSpec(
        "success_analog_advisor",
        dependencies=("product_profiler", "location_recommender", "cultural_analyst"),
        mandatory=False,
    ),
    "creative_modifier": AgentSpec(
        "creative_modifier",
        dependencies=("product_profiler", "cultural_analyst", "success_analog_advisor"),
        mandatory=False,
    ),
    "visual_adaptation": AgentSpec(
        "visual_adaptation",
        dependencies=("product_profiler", "location_recommender", "cultural_analyst", "creative_modifier"),
        mandatory=False,
    ),
    "compliance_validator": AgentSpec(
        "compliance_validator",
        dependencies=("product_profiler", "creative_modifier", "visual_adaptation"),
        mandatory=False,
    ),
    "risk_simulator": AgentSpec(
        "risk_simulator",
        dependencies=(
            "product_profiler",
            "cultural_analyst",
            "geo_intelligence",
            "success_analog_advisor",
            "creative_modifier",
            "visual_adaptation",
        ),
        mandatory=False,
    ),
    "business_growth_optimizer": AgentSpec(
        "business_growth_optimizer",
        dependencies=(
            "product_profiler",
            "location_recommender",
            "cultural_analyst",
            "geo_intelligence",
            "success_analog_advisor",
            "creative_modifier",
            "visual_adaptation",
            "compliance_validator",
            "risk_simulator",
        ),
        mandatory=False,
    ),
}

AGENT_ORDER: tuple[str, ...] = tuple(AGENT_SPECS.keys())


def validate_agent_names(agents: List[str]) -> List[str]:
    if not agents:
        raise OrchestrationValidationError("At least one agent name must be provided.")
    cleaned: List[str] = []
    seen: Set[str] = set()
    for raw in agents:
        name = (raw or "").strip().lower()
        if name not in AGENT_SPECS:
            raise OrchestrationValidationError(
                f"Unknown agent '{raw}'. Valid agents: {', '.join(AGENT_ORDER)}."
            )
        if name not in seen:
            seen.add(name)
            cleaned.append(name)
    return cleaned


def get_downstream_dependents(agent_name: str) -> List[str]:
    """Return transitive downstream dependents in topological order."""
    if agent_name not in AGENT_SPECS:
        raise OrchestrationValidationError(f"Unknown agent '{agent_name}'.")
    affected: Set[str] = {agent_name}
    changed = True
    while changed:
        changed = False
        for candidate in AGENT_ORDER:
            if candidate in affected:
                continue
            if any(dep in affected for dep in AGENT_SPECS[candidate].dependencies):
                affected.add(candidate)
                changed = True
    return [a for a in AGENT_ORDER if a in affected and a != agent_name]


def compute_rerun_scope(
    requested_agents: List[str],
    *,
    include_downstream: bool = True,
    completed_agents: List[str] | None = None,
) -> List[str]:
    """Compute minimal ordered set of agents to rerun and verify mandatory prerequisites."""
    validated = validate_agent_names(requested_agents)
    scope_set: Set[str] = set(validated)
    if include_downstream:
        for ag in validated:
            scope_set.update(get_downstream_dependents(ag))

    completed_set = set(completed_agents or [])
    for ag in validated:
        for dep in AGENT_SPECS[ag].dependencies:
            if AGENT_SPECS[dep].mandatory and dep not in completed_set and dep not in scope_set:
                raise OrchestrationValidationError(
                    f"Cannot rerun '{ag}' because mandatory dependency '{dep}' has not completed."
                )

    return [a for a in AGENT_ORDER if a in scope_set]
