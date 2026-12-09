"""Typed LangGraph workflow state with concurrency-safe reducers."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Dict, List, Optional, TypedDict


class PipelineLifecycleStatus(str, Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    RETRY_PENDING = "RETRY_PENDING"


def _merge_dicts(left: Optional[Dict[str, Any]], right: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    merged: Dict[str, Any] = dict(left or {})
    if right:
        merged.update(right)
    return merged


def _merge_unique_list(left: Optional[List[str]], right: Optional[List[str]]) -> List[str]:
    result: List[str] = list(left or [])
    seen = set(result)
    for item in right or []:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _last_value(left: Any, right: Any) -> Any:
    return right if right is not None else left


class PipelineState(TypedDict, total=False):
    """Typed LangGraph state supporting parallel fan-out/fan-in and scoped reruns."""

    job_id: str
    analysis_run_id: str
    product_id: str
    request_id: Optional[str]
    execution_mode: str  # full | rerun | retry
    pipeline_status: Annotated[str, _last_value]
    current_stage: Annotated[str, _last_value]

    product_input: Dict[str, Any]
    unified_context: Optional[Dict[str, Any]]
    product_context_version: Optional[str]
    source_document_ids: List[str]
    image_asset_ids: List[str]
    expansion_strategy: Optional[str]
    allow_ai_discovery: bool
    selected_locations: List[Dict[str, Any]]
    target_locations: List[str]
    selected_target_country: Optional[str]
    selected_target_region: Optional[str]
    selected_target_city: Optional[str]
    selected_state: Optional[str]
    selected_city: Optional[str]
    active_execution_agents: Optional[List[str]]
    requested_rerun_agents: List[str]

    completed_agents: Annotated[List[str], _merge_unique_list]
    running_agents: Annotated[List[str], _merge_unique_list]
    failed_agents: Annotated[List[str], _merge_unique_list]
    skipped_agents: Annotated[List[str], _merge_unique_list]

    agent_outputs: Annotated[Dict[str, Dict[str, Any]], _merge_dicts]
    agent_errors: Annotated[Dict[str, Dict[str, Any]], _merge_dicts]
    execution_metadata: Annotated[Dict[str, Any], _merge_dicts]

    retry_count: Annotated[int, _last_value]
    started_at: Annotated[Optional[str], _last_value]
    completed_at: Annotated[Optional[str], _last_value]
