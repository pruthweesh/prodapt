"""Expansion Playbook generation, retrieval, and lifecycle service – Phase 11.

Synthesizes a 17-section market-entry Expansion Playbook strictly from persisted
Product, PipelineJob, and AgentOutput records without fabricating metrics,
market sizes, financial returns, or regulatory requirements.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from ..models.agent_output import AgentExecutionStatus, AgentOutput
from ..models.expansion_playbook import ExpansionPlaybook
from ..models.pipeline_job import JobStatus, PipelineJob
from ..models.product import Product
from ..schemas.playbook import (
    PlaybookCitationItem,
    PlaybookClaimType,
    PlaybookCompletionStatus,
    PlaybookItem,
    PlaybookListResponse,
    PlaybookResponse,
    PlaybookSection,
    PlaybookSummaryItem,
    PlaybookTable,
    SectionStatus,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Service exceptions
# ---------------------------------------------------------------------------


class PlaybookError(Exception):
    """Base exception for playbook service errors."""


class PlaybookNotFoundError(PlaybookError):
    """Raised when a product, pipeline job, or playbook record does not exist."""


class PlaybookOwnershipError(PlaybookError):
    """Raised when a product/pipeline ownership check fails."""


class PlaybookIncompletePipelineError(PlaybookError):
    """Raised when a pipeline has not completed or cannot produce a playbook."""


class PlaybookValidationError(PlaybookError):
    """Raised on invalid playbook generation/regeneration requests."""


# ---------------------------------------------------------------------------
# Internal extraction helpers (safe against missing or malformed payloads)
# ---------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_agent_order() -> tuple[str, ...]:
    from ..orchestration.registry import AGENT_ORDER

    return AGENT_ORDER


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _str(value: Any, default: str = "Unavailable") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _fmt_score(value: Any) -> str:
    if value is None:
        return "Unavailable"
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return _str(value)


def _extract_provenance_value(entry: Any) -> Tuple[str, str, Optional[str]]:
    """Return (label, display_value, provenance) from a ProvenancedValue dict."""
    d = _as_dict(entry)
    label = _str(d.get("label"), "Attribute")
    val = d.get("value")
    if isinstance(val, list):
        val_str = ", ".join(_str(x) for x in val if x is not None) or "Unavailable"
    elif isinstance(val, dict):
        val_str = ", ".join(f"{k}: {v}" for k, v in val.items()) or "Unavailable"
    else:
        val_str = _str(val)
    prov = d.get("provenance")
    return label, val_str, str(prov) if prov else None


def _determine_section_status(
    required_agents: List[str],
    available_agents: set[str],
    has_content: bool,
    human_review: bool = False,
) -> SectionStatus:
    if not has_content and not any(a in available_agents for a in required_agents):
        return SectionStatus.UNAVAILABLE
    if human_review:
        return SectionStatus.REVIEW_REQUIRED
    if all(a in available_agents for a in required_agents) and has_content:
        return SectionStatus.COMPLETE
    return SectionStatus.PARTIAL


def _collect_citations(
    outputs: Dict[str, Dict[str, Any]],
) -> List[PlaybookCitationItem]:
    """Aggregate and deduplicate internal KB and external web CitationRead entries across all 10 agents."""
    by_key: Dict[str, PlaybookCitationItem] = {}
    ext_by_url: Dict[str, str] = {}
    for agent_name in _get_agent_order():
        payload = outputs.get(agent_name)
        if not payload:
            continue
        raw_citations = _as_list(payload.get("citations"))
        for c in raw_citations:
            cd = _as_dict(c)
            key = _str(cd.get("citation_key"), "") or _str(cd.get("id"), "")
            if not key:
                continue
            if key not in by_key:
                by_key[key] = PlaybookCitationItem(
                    citation_key=key,
                    source_title=cd.get("source_title"),
                    source_url=cd.get("source_url"),
                    publisher=cd.get("publisher"),
                    publication_date=str(cd.get("publication_date")) if cd.get("publication_date") else None,
                    source_type=str(cd.get("source_type")) if cd.get("source_type") else None,
                    agent_sources=[agent_name],
                )
            elif agent_name not in by_key[key].agent_sources:
                by_key[key].agent_sources.append(agent_name)

        ext_notes = _as_dict(payload.get("external_research_notes"))
        for ext_src in _as_list(ext_notes.get("sources")):
            sd = _as_dict(ext_src)
            url = _str(sd.get("url"), "")
            if not url or url == "Unavailable":
                continue
            from ..tools.web_research import normalize_external_url

            norm_url = normalize_external_url(url)
            if norm_url in ext_by_url:
                existing_key = ext_by_url[norm_url]
                if agent_name not in by_key[existing_key].agent_sources:
                    by_key[existing_key].agent_sources.append(agent_name)
                continue
            ext_key = f"EXT-{len(ext_by_url) + 1}"
            ext_by_url[norm_url] = ext_key
            auth_cat = sd.get("authority_category") or sd.get("source_classification") or sd.get("source_type")
            by_key[ext_key] = PlaybookCitationItem(
                citation_key=ext_key,
                source_title=sd.get("title") or "External Web Source",
                source_url=url,
                publisher=sd.get("publisher"),
                publication_date=sd.get("published_date") or None,
                source_type=auth_cat or "EXTERNAL_WEB",
                authority_category=auth_cat,
                quality_label=sd.get("quality_label"),
                freshness_status=sd.get("freshness_status"),
                verification_state=sd.get("verification_state"),
                retrieved_at=sd.get("retrieved_at"),
                country=sd.get("country"),
                limitations=[str(x) for x in _as_list(sd.get("limitations")) if x],
                agent_sources=[agent_name],
            )
    return list(by_key.values())


def _collect_agent_provenance_summary(
    outputs: Dict[str, Dict[str, Any]],
    citations: List[PlaybookCitationItem],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Aggregate per-agent execution provenance and source quality counts for Playbook."""
    agent_prov: Dict[str, Any] = {}
    fallback_agents: List[str] = []
    llm_agents: List[str] = []
    for agent_name in _get_agent_order():
        payload = outputs.get(agent_name)
        if not payload:
            continue
        prov = _as_dict(payload.get("execution_provenance"))
        exec_meta = _as_dict(payload.get("execution"))
        if not prov and exec_meta:
            prov = _as_dict(exec_meta.get("execution_provenance"))
        mode = _str(prov.get("execution_mode") or exec_meta.get("execution_mode"), "UNKNOWN")
        prov_status = prov.get("provenance_status")
        fb_used = bool(prov.get("fallback_used", mode == "DETERMINISTIC_FALLBACK"))
        llm_ok = bool(prov.get("llm_succeeded", exec_meta.get("llm_used", False)))
        if fb_used:
            fallback_agents.append(agent_name)
        if llm_ok:
            llm_agents.append(agent_name)
        agent_prov[agent_name] = {
            "agent_name": prov.get("agent_name") or agent_name,
            "execution_mode": mode,
            "final_execution_mode": prov.get("final_execution_mode") or mode,
            "provenance_status": prov_status,
            "primary_provider": prov.get("primary_provider"),
            "actual_provider_used": prov.get("actual_provider_used") or prov.get("llm_provider"),
            "actual_model": prov.get("actual_model") or prov.get("llm_model"),
            "llm_provider": prov.get("llm_provider"),
            "llm_model": prov.get("llm_model"),
            "attempt_count": int(prov.get("attempt_count") or 0),
            "request_token_estimate": prov.get("request_token_estimate"),
            "response_token_usage": prov.get("response_token_usage"),
            "total_token_usage": prov.get("total_token_usage"),
            "response_status": prov.get("response_status"),
            "retry_reason": prov.get("retry_reason"),
            "fallback_used": fb_used,
            "fallback_reason": prov.get("fallback_reason") or exec_meta.get("llm_fallback_reason"),
            "validation_status": prov.get("validation_status"),
            "source_count": int(prov.get("source_count") or 0),
            "source_quality": prov.get("source_quality"),
            "analysis_confidence": prov.get("analysis_confidence") or payload.get("confidence"),
            "recommendation_reliability": prov.get("recommendation_reliability"),
        }

    src_summary = {
        "total_citations": len(citations),
        "high_quality": sum(1 for c in citations if c.quality_label == "HIGH"),
        "medium_quality": sum(1 for c in citations if c.quality_label == "MEDIUM"),
        "low_quality": sum(1 for c in citations if c.quality_label == "LOW"),
        "unverified": sum(1 for c in citations if c.quality_label == "UNVERIFIED"),
        "stale_count": sum(1 for c in citations if c.freshness_status == "POTENTIALLY_OUTDATED"),
        "missing_date_count": sum(1 for c in citations if c.freshness_status == "UNKNOWN_DATE"),
        "llm_generated_agents": len(llm_agents),
        "fallback_agents_count": len(fallback_agents),
        "fallback_agents": fallback_agents,
    }
    return agent_prov, src_summary


def _resolve_target_location(
    job: PipelineJob,
    outputs: Dict[str, Dict[str, Any]],
) -> Optional[str]:
    meta = _as_dict(job.pipeline_metadata)
    strategy = getattr(job, "expansion_strategy", None) or meta.get("expansion_strategy")
    if strategy != "DISCOVER_BEST_MARKETS":
        if meta.get("target_city") and meta.get("target_state"):
            return f"{meta['target_city']}, {meta['target_state']}"
        if meta.get("target_state"):
            return str(meta["target_state"])
    loc_out = outputs.get("location_recommender", {})
    recs = _as_list(loc_out.get("recommendations"))
    if recs and isinstance(recs[0], dict) and recs[0].get("location"):
        loc = str(recs[0]["location"])
        country = str(recs[0].get("country") or "").strip()
        if country and country.lower() not in loc.lower():
            return f"{loc}, {country}"
        return loc
    for key in ("cultural_analyst", "geo_intelligence", "business_growth_optimizer", "risk_simulator"):
        loc = outputs.get(key, {}).get("target_location")
        if loc:
            return str(loc)
    return None


# ---------------------------------------------------------------------------
# 17-Section Synthesis
# ---------------------------------------------------------------------------


def _build_sections(
    product: Product,
    job: PipelineJob,
    outputs: Dict[str, Dict[str, Any]],
    citations: List[PlaybookCitationItem],
    *,
    unified_context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[PlaybookSection], List[str], List[str], Dict[str, Any]]:
    avail = set(outputs.keys())
    pp = outputs.get("product_profiler", {})
    lr = outputs.get("location_recommender", {})
    ca = outputs.get("cultural_analyst", {})
    gi = outputs.get("geo_intelligence", {})
    sa = outputs.get("success_analog_advisor", {})
    cm = outputs.get("creative_modifier", {})
    va = outputs.get("visual_adaptation", {})
    cv = outputs.get("compliance_validator", {})
    rs = outputs.get("risk_simulator", {})
    bg = outputs.get("business_growth_optimizer", {})

    def _cits_for(*agents: str) -> List[str]:
        aset = set(agents)
        return [c.citation_key for c in citations if aset & set(c.agent_sources)][:6]

    human_review_reasons: List[str] = []
    limitations: List[str] = []

    target_loc = _resolve_target_location(job, outputs)
    top_rec = _as_dict(_as_list(lr.get("recommendations"))[0]) if _as_list(lr.get("recommendations")) else {}

    # 1. Executive Summary
    exec_items: List[PlaybookItem] = [
        PlaybookItem(
            label="Product",
            value=f"{product.name} ({product.product_type.value}, {product.category or 'Uncategorized'})",
            claim_type=PlaybookClaimType.FACT,
        ),
        PlaybookItem(
            label="Primary Target Market",
            value=target_loc or "Unavailable (no target location resolved)",
            claim_type=PlaybookClaimType.RECOMMENDATION if top_rec else PlaybookClaimType.FACT,
            confidence=_str(top_rec.get("confidence"), "Unavailable") if top_rec else None,
        ),
        PlaybookItem(
            label="Launch Readiness",
            value=_str(bg.get("launch_readiness"), "Unavailable"),
            claim_type=PlaybookClaimType.RECOMMENDATION,
            confidence=_str(bg.get("confidence"), "Unavailable") if bg else None,
        ),
        PlaybookItem(
            label="Compliance Status",
            value=_str(cv.get("overall_compliance_status"), "Unavailable"),
            claim_type=PlaybookClaimType.FACT if cv else PlaybookClaimType.ASSUMPTION,
            human_review_required=bool(cv and cv.get("overall_compliance_status") != "COMPLIANT"),
        ),
        PlaybookItem(
            label="Overall Risk Level",
            value=_str(_as_dict(rs.get("overall_risk_assessment")).get("overall_risk_level"), "Unavailable"),
            claim_type=PlaybookClaimType.RECOMMENDATION,
        ),
    ]
    if bg.get("overall_business_assessment"):
        exec_items.append(
            PlaybookItem(
                label="Business Assessment",
                value=_str(bg.get("overall_business_assessment")),
                claim_type=PlaybookClaimType.RECOMMENDATION,
                confidence=_str(bg.get("confidence"), "Unavailable"),
            )
        )
    s1_missing = [f"Missing {a} output" for a in ("product_profiler", "location_recommender", "compliance_validator", "risk_simulator", "business_growth_optimizer") if a not in avail]
    s1 = PlaybookSection(
        section_number=1,
        section_key="executive_summary",
        title="Executive Summary",
        status=_determine_section_status(
            ["product_profiler", "location_recommender", "business_growth_optimizer"],
            avail,
            has_content=True,
        ),
        summary=f"Market expansion synthesis for {product.name}" + (f" targeting {target_loc}." if target_loc else "."),
        source_agents=[a for a in ("product_profiler", "location_recommender", "compliance_validator", "risk_simulator", "business_growth_optimizer") if a in avail],
        items=exec_items,
        missing_data_notes=s1_missing,
    )

    # 2. Product Overview (prioritizing authoritative unified_context + ProductAsset manifests)
    pp_profile = _as_dict(pp.get("product_profile"))
    prod_meta = _as_dict(product.product_metadata)
    uc_dict = _as_dict(unified_context)
    uc_comm = _as_dict(uc_dict.get("commercial_financials"))
    comm_fin = _as_dict(_as_dict(bg.get("layered_product_intelligence")).get("commercial_financials")) or uc_comm
    confirmed_fields = _as_dict(_as_dict(product.confirmed_profile).get("fields"))
    uc_field_sources = _as_dict(uc_dict.get("field_sources"))

    def _unwrap_money(val: Any) -> Any:
        if isinstance(val, dict):
            return val.get("original_amount") if val.get("original_amount") is not None else val.get("amount")
        return val

    def _field_prov(key: str) -> Optional[str]:
        fs = _as_dict(uc_field_sources.get(key))
        return fs.get("provenance_classification") or fs.get("authoritative_provenance") or fs.get("provenance_tier")

    def _field_claim_type(key: str) -> PlaybookClaimType:
        fs = _as_dict(uc_field_sources.get(key))
        pcls = str(fs.get("provenance_classification") or "")
        if fs.get("is_illustrative") or pcls == "ILLUSTRATIVE_SAMPLE_VALUE":
            return PlaybookClaimType.ILLUSTRATIVE_SCENARIO
        if pcls in ("CONFLICTED", "UNKNOWN", "AI_ASSUMPTION", "AI_ESTIMATE"):
            return PlaybookClaimType.ASSUMPTION
        return PlaybookClaimType.FACT

    eff_currency = (
        uc_comm.get("currency")
        or comm_fin.get("currency")
        or pp_profile.get("currency")
        or _as_dict(confirmed_fields.get("currency")).get("value")
        or prod_meta.get("extracted_currency")
        or product.currency
        or "INR"
    )
    eff_base_price = (
        product.base_price
        if product.base_price is not None
        else (
            _unwrap_money(uc_comm.get("retail_price") or uc_comm.get("selling_price_amount"))
            if _unwrap_money(uc_comm.get("retail_price") or uc_comm.get("selling_price_amount")) is not None
            else (
                _unwrap_money(comm_fin.get("selling_price") or comm_fin.get("retail_price"))
                if _unwrap_money(comm_fin.get("selling_price") or comm_fin.get("retail_price")) is not None
                else (
                    pp_profile.get("selling_price")
                    if pp_profile.get("selling_price") is not None
                    else _as_dict(confirmed_fields.get("base_price")).get("value")
                )
            )
        )
    )
    eff_wholesale = (
        _unwrap_money(uc_comm.get("wholesale_price") or uc_comm.get("wholesale_price_amount"))
        if _unwrap_money(uc_comm.get("wholesale_price") or uc_comm.get("wholesale_price_amount")) is not None
        else (
            _unwrap_money(comm_fin.get("wholesale_price"))
            if _unwrap_money(comm_fin.get("wholesale_price")) is not None
            else (prod_meta.get("wholesale_price") or _as_dict(confirmed_fields.get("wholesale_price")).get("value"))
        )
    )
    eff_mfg_cost = (
        _unwrap_money(uc_comm.get("manufacturing_cost") or uc_comm.get("manufacturing_cost_amount"))
        if _unwrap_money(uc_comm.get("manufacturing_cost") or uc_comm.get("manufacturing_cost_amount")) is not None
        else (
            _unwrap_money(comm_fin.get("manufacturing_cost"))
            if _unwrap_money(comm_fin.get("manufacturing_cost")) is not None
            else (
                prod_meta.get("production_cost")
                or prod_meta.get("manufacturing_cost")
                or _as_dict(confirmed_fields.get("production_cost")).get("value")
            )
        )
    )
    s2_items: List[PlaybookItem] = [
        PlaybookItem(label="Product Name", value=product.name, provenance=_field_prov("name"), claim_type=_field_claim_type("name"), citation_keys=_cits_for("product_profiler")),
        PlaybookItem(label="Product Type", value=product.product_type.value, claim_type=PlaybookClaimType.FACT),
        PlaybookItem(label="Category", value=_str(product.category or pp_profile.get("category")), provenance=_field_prov("category"), claim_type=_field_claim_type("category")),
        PlaybookItem(label="Description", value=_str(product.description or pp_profile.get("description")), provenance=_field_prov("description"), claim_type=_field_claim_type("description")),
        PlaybookItem(
            label="Base Selling Price",
            value=f"{eff_currency} {eff_base_price}" if eff_base_price is not None else "Unavailable",
            provenance=_field_prov("base_price"),
            claim_type=_field_claim_type("base_price"),
        ),
    ]
    if eff_wholesale is not None:
        s2_items.append(PlaybookItem(label="Wholesale Price", value=f"{eff_currency} {eff_wholesale}", provenance=_field_prov("wholesale_price"), claim_type=_field_claim_type("wholesale_price")))
    if eff_mfg_cost is not None:
        s2_items.append(PlaybookItem(label="Unit Manufacturing Cost", value=f"{eff_currency} {eff_mfg_cost}", provenance=_field_prov("production_cost"), claim_type=_field_claim_type("production_cost")))
    for fk, lbl_name in (
        ("origin_location", "Origin Location"),
        ("origin_country", "Origin Country"),
        ("dimensions", "Dimensions"),
        ("weight", "Unit Weight"),
        ("production_capacity", "Production Capacity"),
        ("minimum_order_quantity", "Minimum Order Quantity (MOQ)"),
    ):
        fv = (
            _as_dict(uc_field_sources.get(fk)).get("value")
            or prod_meta.get(fk)
            or _as_dict(confirmed_fields.get(fk)).get("value")
            or _as_dict(pp_profile.get("additional_info")).get(fk)
        )
        if fv:
            s2_items.append(PlaybookItem(label=lbl_name, value=_str(fv), provenance=_field_prov(fk), claim_type=_field_claim_type(fk)))

    # Consolidate normalized custom attributes without duplicating user_attribute/snake_case keys
    import re

    def _norm_attr(raw: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", str(raw or "").lower()).strip("_")

    _JUNK_ATTR_KEYS = {"a", "b", "c", "rev", "use", "used", "risk", "field", "doc", "no", "id", "na", "n_a"}
    meta_custom_raw = _as_dict(prod_meta.get("custom_attributes"))
    pp_custom_raw = _as_dict(pp_profile.get("custom_attributes"))
    normalized_custom: Dict[str, Tuple[Any, str]] = {}
    for k, v in meta_custom_raw.items():
        nk = _norm_attr(k)
        if nk and nk not in _JUNK_ATTR_KEYS and not nk.isdigit() and len(nk) >= 2 and v not in (None, "", []):
            normalized_custom[nk] = (v, "USER_SUPPLIED")
    for k, v in pp_custom_raw.items():
        nk = _norm_attr(k)
        if nk and nk not in _JUNK_ATTR_KEYS and not nk.isdigit() and len(nk) >= 2 and nk not in normalized_custom and v not in (None, "", []):
            normalized_custom[nk] = (v, "DOCUMENT_EXTRACTED")

    for attr_key, (attr_val, attr_prov) in list(normalized_custom.items())[:12]:
        s2_items.append(
            PlaybookItem(
                label=attr_key.replace("_", " ").title(),
                value=_str(attr_val),
                provenance=attr_prov,
                claim_type=PlaybookClaimType.FACT,
            )
        )

    ext_manifest = _as_list(uc_dict.get("extraction_manifest")) or _as_list(prod_meta.get("extraction_manifest"))
    if ext_manifest:
        doc_summary_bits = [
            (
                f"{m.get('original_filename') or m.get('filename', 'asset')} ({m.get('file_type', 'doc')}): "
                f"{m.get('processing_status') or m.get('status', 'UNKNOWN')} "
                f"[units={m.get('total_pages_or_sheets', '?')}, tables={m.get('extracted_table_count', 0)}, ocr={m.get('ocr_status', 'N/A')}]"
            )
            for m in ext_manifest[:6]
            if isinstance(m, dict)
        ]
        if doc_summary_bits:
            s2_items.append(PlaybookItem(label="Uploaded Document Extraction Manifest", value=" | ".join(doc_summary_bits), provenance="DOCUMENT_VERIFIED", claim_type=PlaybookClaimType.FACT))
    uc_img_intel = _as_dict(uc_dict.get("image_intelligence"))
    img_intel_list = _as_list(uc_img_intel.get("image_manifest")) or _as_list(prod_meta.get("image_intelligence"))
    s2_tables: List[PlaybookTable] = []
    s2_warnings: List[str] = []
    if img_intel_list or uc_img_intel.get("uploaded_images_count"):
        img_bits = [
            f"{m.get('original_filename') or m.get('filename', 'image')}: {m.get('dimensions') or str(m.get('width')) + 'x' + str(m.get('height'))}, "
            f"views={m.get('views_succeeded', 0)}/{m.get('detected_views', 1)}, status={m.get('vision_analysis_status') or m.get('vision_status')}, model={m.get('model', 'N/A')}"
            for m in img_intel_list[:6]
            if isinstance(m, dict)
        ]
        if img_bits:
            s2_items.append(PlaybookItem(label="Image Intelligence & Vision Status", value=" | ".join(img_bits), provenance="IMAGE_OBSERVED", claim_type=PlaybookClaimType.FACT))
        panel_rows = [
            [
                _str(vr.get("image_filename")),
                _str(vr.get("panel_index")),
                _str(vr.get("panel_label")),
                _str(vr.get("status")),
                _str(vr.get("summary") or vr.get("error") or "No observation recorded")[:140],
            ]
            for vr in _as_list(uc_img_intel.get("view_panel_summary"))[:24]
            if isinstance(vr, dict)
        ]
        if panel_rows:
            s2_tables.append(
                PlaybookTable(
                    title="Multi-View Image Panel Coverage",
                    columns=["Image", "Panel #", "Panel Label", "Status", "Direct Observation / Note"],
                    rows=panel_rows,
                )
            )
        vis_st = str(uc_img_intel.get("vision_status") or "").upper()
        if vis_st in ("VISION_UNAVAILABLE", "PROCESSING_FAILED", "PARTIAL"):
            s2_warnings.append(
                f"Image intelligence status is {vis_st} "
                f"(succeeded={uc_img_intel.get('views_succeeded', 0)}/{uc_img_intel.get('views_detected', 0)} views); "
                "visual verification is incomplete."
            )

    seen_attr_sigs: set[str] = {
        f"{nk}:{_norm_attr(str(val))}" for nk, (val, _) in normalized_custom.items()
    }
    for attr in _as_list(pp.get("product_attributes"))[:8]:
        lbl, val, prov = _extract_provenance_value(attr)
        if lbl == "user_attribute" and ":" in val:
            raw_k, raw_v = val.split(":", 1)
            sig = f"{_norm_attr(raw_k)}:{_norm_attr(raw_v)}"
            if sig in seen_attr_sigs:
                continue
            seen_attr_sigs.add(sig)
        elif _norm_attr(val) in {_norm_attr(f"{nk} {val_c}") for nk, (val_c, _) in normalized_custom.items()}:
            continue
        s2_items.append(PlaybookItem(label=lbl, value=val, provenance=prov, claim_type=PlaybookClaimType.FACT))
    if pp.get("ingredients_and_materials"):
        lbl, val, prov = _extract_provenance_value(pp.get("ingredients_and_materials"))
        s2_items.append(PlaybookItem(label=lbl, value=val, provenance=prov, claim_type=_field_claim_type("ingredients_or_materials")))
    for mis in _as_list(pp_profile.get("missing_information"))[:6]:
        limitations.append(f"Product profile missing: {mis}")
    s2 = PlaybookSection(
        section_number=2,
        section_key="product_overview",
        title="Product Overview",
        status=_determine_section_status(["product_profiler"], avail, has_content=bool(pp or product.name)),
        summary="Structured product identity, ingredients/materials, and expansion readiness profile.",
        source_agents=["product_profiler"] if "product_profiler" in avail else [],
        items=s2_items,
        tables=s2_tables,
        warnings=s2_warnings,
        missing_data_notes=[] if "product_profiler" in avail else ["Product Profiler output unavailable; showing intake record only."],
    )

    # 3. Target Market and Recommended Locations
    recs = _as_list(lr.get("recommendations"))
    s3_tables: List[PlaybookTable] = []
    s3_items: List[PlaybookItem] = []
    if recs:
        rows = []
        for r in recs:
            rd = _as_dict(r)
            suit_str = (
                _fmt_score(rd.get("overall_suitability_score"))
                if rd.get("overall_suitability_score") is not None
                else (
                    f"{rd.get('external_suitability_score')} (Prelim External)"
                    if rd.get("external_suitability_score") is not None
                    else "Unavailable"
                )
            )
            rows.append([
                _str(rd.get("rank")),
                _str(rd.get("location")),
                ", ".join(_as_list(rd.get("suggested_cities"))) or "Market-level",
                suit_str,
                _fmt_score(rd.get("evidence_coverage")),
                _str(rd.get("confidence")),
                _str(rd.get("why_selected")),
            ])
        s3_tables.append(
            PlaybookTable(
                title="Ranked Location Recommendations",
                columns=["Rank", "Location", "Suggested Cities", "Suitability", "Coverage", "Confidence", "Rationale"],
                rows=rows,
            )
        )
        top_dims = _as_list(top_rec.get("market_dimensions"))
        if top_dims:
            s3_tables.append(
                PlaybookTable(
                    title=f"7-Dimension Evaluation ({_str(top_rec.get('location'))})",
                    columns=["Dimension", "Status", "Evidence Count", "Summary", "Gaps / Validation"],
                    rows=[
                        [
                            _str(_as_dict(d).get("label")),
                            _str(_as_dict(d).get("status")),
                            str(_as_dict(d).get("evidence_count", 0)),
                            _str(_as_dict(d).get("summary")),
                            _str(_as_dict(d).get("gaps"), "None"),
                        ]
                        for d in top_dims
                    ],
                )
            )
    elif target_loc:
        s3_items.append(PlaybookItem(label="Target Location", value=target_loc, claim_type=PlaybookClaimType.FACT))
    s3 = PlaybookSection(
        section_number=3,
        section_key="target_market_locations",
        title="Target Market and Recommended Locations",
        status=_determine_section_status(["location_recommender"], avail, has_content=bool(recs or target_loc)),
        summary="Evidence-backed state and city ranking using weighted multi-criteria scoring.",
        source_agents=["location_recommender"] if "location_recommender" in avail else [],
        items=s3_items,
        tables=s3_tables,
        warnings=["Insufficient evidence reported by Location Recommender."] if lr.get("insufficient_evidence") else [],
        missing_data_notes=[] if recs else ["Ranked location recommendations are unavailable."],
    )

    # 4. Market Opportunity and Demand
    s4_items: List[PlaybookItem] = []
    for opp in _as_list(pp.get("expansion_opportunities"))[:6]:
        s4_items.append(PlaybookItem(label="Expansion Opportunity", value=_str(opp), claim_type=PlaybookClaimType.RECOMMENDATION))
    if top_rec:
        for finding in _as_list(top_rec.get("supporting_findings"))[:5]:
            s4_items.append(PlaybookItem(label="Market Finding", value=_str(finding), claim_type=PlaybookClaimType.FACT))
    for opp in _as_list(gi.get("opportunities"))[:5]:
        s4_items.append(PlaybookItem(label="Geographic Opportunity", value=_str(opp), claim_type=PlaybookClaimType.RECOMMENDATION))
    for go in _as_list(bg.get("growth_opportunities"))[:5]:
        gd = _as_dict(go)
        s4_items.append(
            PlaybookItem(
                label=f"Growth Opportunity ({_str(gd.get('priority'))})",
                value=_str(gd.get("description")),
                claim_type=PlaybookClaimType.RECOMMENDATION,
                confidence=_str(gd.get("confidence")),
                provenance=_str(gd.get("provenance")),
            )
        )
    s4_missing = [
        "Quantitative market size, population projections, and category demand volume are not fabricated; only KB-supported findings are included."
    ]
    s4 = PlaybookSection(
        section_number=4,
        section_key="market_opportunity_demand",
        title="Market Opportunity and Demand",
        status=_determine_section_status(["location_recommender", "geo_intelligence"], avail, has_content=bool(s4_items)),
        summary="Qualitative and KB-backed demand indicators without fabricated market sizing.",
        source_agents=[a for a in ("product_profiler", "location_recommender", "geo_intelligence", "business_growth_optimizer") if a in avail],
        items=s4_items,
        missing_data_notes=s4_missing,
    )

    # 5. Cultural and Consumer Insights
    s5_items: List[PlaybookItem] = []
    if ca:
        s5_items.append(
            PlaybookItem(
                label="Cultural Compatibility",
                value=f"{_str(ca.get('overall_cultural_compatibility'))} (score: {_fmt_score(ca.get('compatibility_score'))})",
                claim_type=PlaybookClaimType.RECOMMENDATION,
                confidence=_str(ca.get("confidence")),
            )
        )
        for field_key, label in (
            ("language_considerations", "Language"),
            ("dietary_considerations", "Dietary"),
            ("religious_and_cultural_sensitivities", "Religious & Cultural Sensitivity"),
            ("taste_and_preference_analysis", "Taste & Preference"),
            ("consumer_behavior", "Consumer Behavior"),
        ):
            for entry in _as_list(ca.get(field_key))[:4]:
                ed = _as_dict(entry)
                s5_items.append(
                    PlaybookItem(
                        label=label,
                        value=f"{_str(ed.get('finding'))}: {_str(ed.get('explanation'))}",
                        claim_type=PlaybookClaimType.FACT if ed.get("is_verified_observation") else PlaybookClaimType.RECOMMENDATION,
                        provenance=_str(ed.get("provenance")),
                    )
                )
    s5 = PlaybookSection(
        section_number=5,
        section_key="cultural_consumer_insights",
        title="Cultural and Consumer Insights",
        status=_determine_section_status(["cultural_analyst"], avail, has_content=bool(s5_items)),
        summary="Regional language, dietary, cultural sensitivity, and consumer preference assessment.",
        source_agents=["cultural_analyst"] if "cultural_analyst" in avail else [],
        items=s5_items,
        missing_data_notes=[] if ca else ["Cultural Analyst output unavailable."],
    )

    # 6. Competitor and Success-Analog Analysis
    s6_tables: List[PlaybookTable] = []
    s6_items: List[PlaybookItem] = []
    analogs = _as_list(sa.get("recommended_analogs"))
    if analogs:
        s6_tables.append(
            PlaybookTable(
                title="Documented Historical Analogs (KB-B)",
                columns=["Case Name", "Origin Market", "Outcome", "Similarity", "Confidence", "Key Lessons"],
                rows=[
                    [
                        _str(_as_dict(a).get("case_name")),
                        _str(_as_dict(a).get("original_market")),
                        _str(_as_dict(a).get("documented_outcome")),
                        _fmt_score(_as_dict(a).get("similarity_score")),
                        _str(_as_dict(a).get("confidence")),
                        "; ".join(_as_list(_as_dict(a).get("transferable_lessons"))[:2]) or "None listed",
                    ]
                    for a in analogs
                ],
            )
        )
    for f in _as_list(sa.get("documented_success_factors"))[:4]:
        s6_items.append(PlaybookItem(label="Documented Success Factor", value=_str(f), claim_type=PlaybookClaimType.FACT))
    for f in _as_list(sa.get("documented_failure_factors"))[:4]:
        s6_items.append(PlaybookItem(label="Documented Failure Factor", value=_str(f), claim_type=PlaybookClaimType.FACT))
    comp_prices = _as_list(bg.get("competitor_price_comparisons"))
    if comp_prices:
        s6_tables.append(
            PlaybookTable(
                title="Observed Competitor Pricing Comparables",
                columns=["Competitor", "Channel", "Observed Price", "Normalized Price", "Recent", "Verified"],
                rows=[
                    [
                        _str(_as_dict(c).get("competitor_name")),
                        _str(_as_dict(c).get("channel")),
                        f"{_str(_as_dict(c).get('currency'))} {_str(_as_dict(c).get('observed_price'))}",
                        _str(_as_dict(c).get("normalized_price_per_base_unit")),
                        str(_as_dict(c).get("is_recent", True)),
                        str(_as_dict(c).get("is_verified_comparable", False)),
                    ]
                    for c in comp_prices
                ],
            )
        )
    s6 = PlaybookSection(
        section_number=6,
        section_key="competitor_success_analogs",
        title="Competitor and Success-Analog Analysis",
        status=_determine_section_status(["success_analog_advisor"], avail, has_content=bool(s6_tables or s6_items)),
        summary=_str(sa.get("overall_assessment"), "Historical analog and observed competitor benchmarking."),
        source_agents=[a for a in ("success_analog_advisor", "business_growth_optimizer") if a in avail],
        items=s6_items,
        tables=s6_tables,
        missing_data_notes=[] if (analogs or comp_prices) else ["No KB-B success analogs or competitor comparables were available."],
    )

    # 7. Product Localization Strategy
    s7_items: List[PlaybookItem] = []
    for lesson in _as_list(sa.get("localization_lessons"))[:4]:
        s7_items.append(PlaybookItem(label="Analog Localization Lesson", value=_str(lesson), claim_type=PlaybookClaimType.FACT))
    for field_key, label in (
        ("localized_product_names", "Localized Product Name"),
        ("localized_descriptions", "Localized Description"),
        ("regional_language_adaptations", "Regional Language Adaptation"),
        ("positioning_recommendations", "Positioning Recommendation"),
    ):
        for sug in _as_list(cm.get(field_key))[:3]:
            sd = _as_dict(sug)
            s7_items.append(
                PlaybookItem(
                    label=f"{label} ({_str(sd.get('target_language'))})",
                    value=_str(sd.get("localized_content")),
                    claim_type=PlaybookClaimType.RECOMMENDATION,
                    confidence=_str(sd.get("confidence")),
                    provenance=_str(sd.get("provenance")),
                    human_review_required=bool(sd.get("human_review_needed", True)),
                    note=_str(sd.get("reason_for_adaptation"), None),
                )
            )
    for sug in _as_list(bg.get("keep_unchanged"))[:4]:
        s7_items.append(
            PlaybookItem(
                label="Keep Unchanged (No Modification Justified)" if bg.get("no_modification_justified") else "Keep Unchanged",
                value=_str(sug),
                claim_type=PlaybookClaimType.RECOMMENDATION,
                human_review_required=False,
            )
        )
    s7_tables: List[PlaybookTable] = []
    val_disc = _as_dict(bg.get("strategy_b_value_discovery"))
    if val_disc:
        vd_rows = []
        for pkey, plabel in (
            ("natural_resources", "Natural Resources"),
            ("traditional_craftsmanship", "Traditional Craftsmanship"),
            ("cultural_heritage", "Cultural Heritage"),
            ("commercial_opportunities", "Commercial Opportunities"),
            ("manufacturing_opportunities", "Manufacturing / Co-Production"),
            ("logistics", "Logistics & Trade Access"),
        ):
            pd = _as_dict(val_disc.get(pkey))
            if pd:
                vd_rows.append([
                    plabel,
                    _str(pd.get("status")),
                    _str(pd.get("assessment")),
                    _str(pd.get("verification_step")),
                ])
        if vd_rows:
            s7_tables.append(
                PlaybookTable(
                    title="Strategy B Target-Location Value Discovery",
                    columns=["Value Pillar", "Evidence Status", "Assessment", "Verification Step"],
                    rows=vd_rows,
                )
            )
    opp_portfolio = _as_list(bg.get("strategy_b_opportunity_portfolio"))
    if opp_portfolio:
        s7_tables.append(
            PlaybookTable(
                title="Strategy B Ranked Multi-Opportunity Portfolio (17-Criteria Evaluation)",
                columns=["Rank", "Opportunity Track", "Score", "Suitability", "Evidence Conf.", "Commercial Upside", "Strategy Summary"],
                rows=[
                    [
                        _str(_as_dict(o).get("rank")),
                        _str(_as_dict(o).get("title")),
                        f"{_str(_as_dict(o).get('composite_score'))}/100",
                        _str(_as_dict(o).get("suitability")),
                        _str(_as_dict(o).get("evidence_confidence")),
                        _str(_as_dict(o).get("commercial_opportunity_potential")),
                        _str(_as_dict(o).get("summary")),
                    ]
                    for o in opp_portfolio
                ],
            )
        )
    s7_warnings = [f"Unsupported claim flagged: {_str(_as_dict(u).get('claim_text'))}" for u in _as_list(cm.get("unsupported_claims_detected"))]
    s7_review = any(i.human_review_required for i in s7_items) or bool(_as_list(cm.get("human_review_requirements")))
    if s7_review:
        human_review_reasons.append("Creative localization suggestions require native-speaker / brand review.")
    s7 = PlaybookSection(
        section_number=7,
        section_key="product_localization_strategy",
        title="Product Localization Strategy",
        status=_determine_section_status(["creative_modifier"], avail, has_content=bool(s7_items or s7_tables), human_review=s7_review),
        summary="Localized naming, messaging, target-location value discovery, and ranked multi-opportunity localization portfolio.",
        source_agents=[a for a in ("cultural_analyst", "success_analog_advisor", "creative_modifier", "business_growth_optimizer") if a in avail],
        items=s7_items,
        tables=s7_tables,
        warnings=s7_warnings,
        human_review_required=s7_review,
        missing_data_notes=[] if cm else ["Creative Modifier output unavailable."],
    )

    # 8. Packaging and Visual Adaptation
    s8_items: List[PlaybookItem] = []
    if pp.get("packaging_characteristics"):
        lbl, val, prov = _extract_provenance_value(pp.get("packaging_characteristics"))
        s8_items.append(PlaybookItem(label=lbl, value=val, provenance=prov, claim_type=PlaybookClaimType.FACT))
    if uc_img_intel.get("uploaded_images_count"):
        direct_obs = _as_list(uc_img_intel.get("direct_visual_observations") or uc_img_intel.get("visually_observed_attributes"))
        if direct_obs:
            s8_items.append(
                PlaybookItem(
                    label="Direct Visual Observations (Uploaded Product Imagery)",
                    value="; ".join(str(x) for x in direct_obs[:6]),
                    provenance="IMAGE_OBSERVED",
                    claim_type=PlaybookClaimType.FACT,
                )
            )
        img_discs = _as_list(uc_img_intel.get("document_discrepancies"))
        if img_discs:
            s8_items.append(
                PlaybookItem(
                    label="Document-vs-Image Discrepancies Requiring Clarification",
                    value="; ".join(str(_as_dict(d).get("clarification") or d) for d in img_discs[:4]),
                    provenance="CONFLICTING",
                    claim_type=PlaybookClaimType.ASSUMPTION,
                    human_review_required=True,
                )
            )
    if va:
        s8_items.append(
            PlaybookItem(
                label="Visual Mode",
                value=f"{_str(va.get('visual_mode'))} (Image Generated: {bool(va.get('image_generated', False))})",
                claim_type=PlaybookClaimType.FACT,
            )
        )
        for field_key, label in (
            ("visual_recommendations", "Visual Recommendation"),
            ("color_suitability", "Color Suitability"),
            ("typography_and_language_placement", "Typography & Language"),
            ("packaging_hierarchy_and_readability", "Packaging Hierarchy"),
            ("imagery_and_symbols", "Imagery & Symbols"),
        ):
            for rec in _as_list(va.get(field_key))[:3]:
                vd = _as_dict(rec)
                s8_items.append(
                    PlaybookItem(
                        label=f"{label}: {_str(vd.get('aspect'))}",
                        value=_str(vd.get("proposed_visual_change")),
                        claim_type=PlaybookClaimType.RECOMMENDATION,
                        confidence=_str(vd.get("confidence")),
                        provenance=_str(vd.get("provenance")),
                        human_review_required=bool(vd.get("human_review_required", True)),
                        note=_str(vd.get("reason_for_change"), None),
                    )
                )
    for copy_item in _as_list(cm.get("packaging_front_copy"))[:2] + _as_list(cm.get("packaging_back_copy"))[:2]:
        cd = _as_dict(copy_item)
        s8_items.append(
            PlaybookItem(
                label="Packaging Copy Suggestion",
                value=_str(cd.get("localized_content")),
                claim_type=PlaybookClaimType.RECOMMENDATION,
                human_review_required=True,
            )
        )
    s8_review = bool(va and va.get("human_review_requirements")) or any(i.human_review_required for i in s8_items)
    s8 = PlaybookSection(
        section_number=8,
        section_key="packaging_visual_adaptation",
        title="Packaging and Visual Adaptation",
        status=_determine_section_status(["visual_adaptation"], avail, has_content=bool(s8_items), human_review=s8_review),
        summary="Packaging design, color, typography, and visual localization guidance (design recommendations only; no rendered images).",
        source_agents=[a for a in ("product_profiler", "creative_modifier", "visual_adaptation") if a in avail],
        items=s8_items,
        warnings=[_str(w) for w in _as_list(va.get("cultural_sensitivities_flagged"))],
        human_review_required=s8_review,
        missing_data_notes=[] if va else ["Visual Adaptation output unavailable."],
    )

    # 9. Regulatory and Compliance Requirements (preserve Phase 6 warnings & human review)
    s9_tables: List[PlaybookTable] = []
    s9_items: List[PlaybookItem] = []
    s9_warnings: List[str] = [_str(w) for w in _as_list(cv.get("warnings"))]
    if cv:
        s9_items.append(
            PlaybookItem(
                label="Overall Compliance Status",
                value=f"{_str(cv.get('overall_compliance_status'))} (Evaluated: {cv.get('requirements_evaluated', 0)})",
                claim_type=PlaybookClaimType.FACT,
                confidence=_str(cv.get("confidence")),
                human_review_required=cv.get("overall_compliance_status") != "COMPLIANT",
            )
        )
        all_reqs = (
            _as_list(cv.get("critical_issues"))
            + _as_list(cv.get("high_priority_issues"))
            + _as_list(cv.get("non_compliant_items"))
            + _as_list(cv.get("partially_compliant_items"))
            + _as_list(cv.get("human_review_items"))
            + _as_list(cv.get("missing_information_items"))
            + _as_list(cv.get("compliant_items"))
        )
        seen_reqs = set()
        req_rows = []
        for req in all_reqs:
            rd = _as_dict(req)
            rname = _str(rd.get("requirement_name"))
            if rname in seen_reqs:
                continue
            seen_reqs.add(rname)
            req_rows.append([
                rname,
                _str(rd.get("domain")),
                _str(rd.get("compliance_status")),
                _str(rd.get("severity")),
                _str(rd.get("recommended_corrective_action"), "None"),
                _str(rd.get("source_document"), "KB-A"),
            ])
        if req_rows:
            s9_tables.append(
                PlaybookTable(
                    title="Regulatory & Labeling Compliance Matrix",
                    columns=["Requirement", "Domain", "Status", "Severity", "Corrective Action", "Source"],
                    rows=req_rows,
                )
            )
        for act in _as_list(cv.get("corrective_actions")):
            s9_items.append(
                PlaybookItem(
                    label="Corrective Action",
                    value=_str(act),
                    claim_type=PlaybookClaimType.RECOMMENDATION,
                    human_review_required=True,
                )
            )
    s9_review = bool(
        cv
        and (
            _as_list(cv.get("human_review_items"))
            or _as_list(cv.get("critical_issues"))
            or _as_list(cv.get("non_compliant_items"))
            or cv.get("overall_compliance_status") in ("REQUIRES_HUMAN_REVIEW", "NON_COMPLIANT", "COMPLIANT_WITH_WARNINGS", "PARTIALLY_COMPLIANT", "INSUFFICIENT_EVIDENCE")
        )
    )
    if s9_review:
        human_review_reasons.append(
            f"Compliance Validator flagged status '{_str(cv.get('overall_compliance_status'))}' requiring legal/regulatory human review."
        )
    s9 = PlaybookSection(
        section_number=9,
        section_key="regulatory_compliance",
        title="Regulatory and Compliance Requirements",
        status=_determine_section_status(["compliance_validator"], avail, has_content=bool(cv), human_review=s9_review),
        summary="Regulatory obligations, labeling rules, claim screening, and mandatory human-review items.",
        source_agents=["compliance_validator"] if "compliance_validator" in avail else [],
        items=s9_items,
        tables=s9_tables,
        warnings=s9_warnings,
        human_review_required=s9_review,
        missing_data_notes=[] if cv else ["Compliance Validator output unavailable; legal review required before launch."],
    )

    # 10. Pricing and Financial Analysis (preserve Phase 7 confidence rules)
    s10_tables: List[PlaybookTable] = []
    s10_items: List[PlaybookItem] = []
    s10_missing: List[str] = []
    pricing_recs = _as_list(bg.get("pricing_recommendations"))
    if pricing_recs:
        s10_tables.append(
            PlaybookTable(
                title="Channel Pricing Recommendations",
                columns=["Channel", "Recommended Price", "Comparables", "Confidence", "Rationale"],
                rows=[
                    [
                        _str(_as_dict(p).get("channel")),
                        f"{_str(_as_dict(p).get('currency'))} {_str(_as_dict(p).get('recommended_price'))}"
                        if _as_dict(p).get("recommended_price") is not None
                        else "Unavailable (no comparables)",
                        str(_as_dict(p).get("comparable_count", 0)),
                        _str(_as_dict(p).get("confidence")),
                        _str(_as_dict(p).get("rationale")),
                    ]
                    for p in pricing_recs
                ],
            )
        )
    fin_is_illustrative = bool(uc_comm.get("is_illustrative") or comm_fin.get("is_illustrative"))
    fin_claim_type = PlaybookClaimType.ILLUSTRATIVE_SCENARIO if fin_is_illustrative else PlaybookClaimType.FACT
    fin_prov_label = "ILLUSTRATIVE_SAMPLE_VALUE" if fin_is_illustrative else "DOCUMENT_VERIFIED"
    fin_tag = " [ILLUSTRATIVE SAMPLE — NOT VERIFIED]" if fin_is_illustrative else ""

    prof = _as_dict(bg.get("profitability_metrics"))
    if prof:
        if prof.get("available"):
            s10_items.append(
                PlaybookItem(
                    label="Unit Profitability" + (" (Illustrative Ex-Factory)" if fin_is_illustrative else ""),
                    value=f"Selling: {prof.get('currency')} {prof.get('selling_price')}, COGS: {prof.get('total_unit_cogs')}, Gross Margin: {prof.get('gross_margin_pct')}%{fin_tag}",
                    claim_type=fin_claim_type,
                    provenance=fin_prov_label,
                )
            )
        else:
            missing_inputs = ", ".join(_as_list(prof.get("missing_inputs"))) or "cost inputs"
            s10_missing.append(f"Profitability metrics unavailable (missing: {missing_inputs}).")
    be = _as_dict(bg.get("break_even_analysis"))
    if be:
        if be.get("available"):
            s10_items.append(
                PlaybookItem(
                    label="Break-Even Quantity",
                    value=f"{be.get('break_even_quantity')} units (Fixed costs: {be.get('currency')} {be.get('fixed_costs')}){fin_tag}",
                    claim_type=fin_claim_type,
                    provenance=fin_prov_label,
                )
            )
        else:
            s10_missing.append(_str(be.get("reason_if_unavailable"), "Break-even analysis unavailable."))
    landed = _as_dict(bg.get("landed_cost_model"))
    if landed:
        src_c = _str(landed.get("source_currency"), "USD")
        if landed.get("domestic_wholesale_spread") is not None:
            s10_items.append(
                PlaybookItem(
                    label="Domestic Wholesale Spread (" + ("Illustrative Ex-Factory" if fin_is_illustrative else "Ex-Factory Arithmetic") + ")",
                    value=f"{src_c} {landed.get('domestic_wholesale_spread')} ({landed.get('domestic_wholesale_margin_pct')}% vs Wholesale {src_c} {landed.get('wholesale_reference_price')}){fin_tag}",
                    claim_type=fin_claim_type,
                    provenance=fin_prov_label,
                )
            )
        if landed.get("domestic_retail_spread") is not None:
            s10_items.append(
                PlaybookItem(
                    label="Domestic Retail Gross Spread (" + ("Illustrative" if fin_is_illustrative else "Ex-Factory List") + ")",
                    value=f"{src_c} {landed.get('domestic_retail_spread')} ({landed.get('domestic_retail_gross_margin_pct')}% vs Retail {src_c} {landed.get('retail_reference_price')}) — NOT export net profit margin{fin_tag}",
                    claim_type=fin_claim_type,
                    provenance=fin_prov_label,
                )
            )
        s10_items.append(
            PlaybookItem(
                label="Export Landed Net Margin Verification",
                value=f"Verified={bool(landed.get('export_net_margin_verified'))}. {_str(landed.get('interpretation_note'))}",
                claim_type=PlaybookClaimType.ASSUMPTION,
            )
        )
        lc_comps = _as_list(landed.get("components"))
        if lc_comps:
            s10_tables.append(
                PlaybookTable(
                    title="Transparent 17-Component Landed-Cost & Commercial Margin Model",
                    columns=["Component", "Category", "Status", "Supplied / Calc Amount", "Notes"],
                    rows=[
                        [
                            _str(_as_dict(c).get("component")),
                            _str(_as_dict(c).get("category")),
                            _str(_as_dict(c).get("status")),
                            f"{_str(_as_dict(c).get('currency'), '')} {_str(_as_dict(c).get('amount'))}".strip()
                            if _as_dict(c).get("amount") is not None
                            else "Unverified / Quote Needed",
                            _str(_as_dict(c).get("notes")),
                        ]
                        for c in lc_comps
                    ],
                )
            )
    scenarios = _as_list(bg.get("financial_scenarios"))
    if scenarios:
        s10_tables.append(
            PlaybookTable(
                title="Illustrative Financial Scenarios (Non-Forecast)",
                columns=["Scenario", "Assumed Price", "Assumed Unit Cost", "Gross Margin %", "Note"],
                is_illustrative=True,
                rows=[
                    [
                        _str(_as_dict(sc).get("scenario_name")),
                        _str(_as_dict(sc).get("assumed_selling_price")),
                        _str(_as_dict(sc).get("assumed_unit_cost")),
                        f"{_str(_as_dict(sc).get('gross_margin_pct'))}%",
                        _str(_as_dict(sc).get("note")),
                    ]
                    for sc in scenarios
                ],
            )
        )
    s10_review = bool(pricing_recs or scenarios or (landed and not landed.get("export_net_margin_verified")))
    s10 = PlaybookSection(
        section_number=10,
        section_key="pricing_financial_analysis",
        title="Pricing and Financial Analysis",
        status=_determine_section_status(["business_growth_optimizer"], avail, has_content=bool(bg), human_review=s10_review),
        summary="Channel pricing benchmarks, unit economics, and explicitly labeled illustrative financial scenarios.",
        source_agents=["business_growth_optimizer"] if "business_growth_optimizer" in avail else [],
        items=[PlaybookItem(**{**i.model_dump(), "citation_keys": i.citation_keys or _cits_for("business_growth_optimizer")}) for i in s10_items],
        tables=s10_tables,
        warnings=[_str(w) for w in _as_list(bg.get("warnings"))],
        missing_data_notes=s10_missing if bg else ["Business Growth Optimizer financial analysis unavailable."],
        human_review_required=s10_review,
    )

    # 11. Distribution and Marketing Strategy
    s11_tables: List[PlaybookTable] = []
    s11_items: List[PlaybookItem] = []
    dist = _as_list(bg.get("distribution_strategy"))
    if dist:
        s11_tables.append(
            PlaybookTable(
                title="Distribution Channel Strategy",
                columns=["Channel", "Suitability", "Confidence", "Rationale"],
                rows=[
                    [
                        _str(_as_dict(d).get("channel")).replace("_", " ").title(),
                        _str(_as_dict(d).get("suitability")).replace("_", " ").title(),
                        _str(_as_dict(d).get("confidence")),
                        _str(_as_dict(d).get("what_to_do") or _as_dict(d).get("reason")),
                    ]
                    for d in dist
                ],
            )
        )
    synth_recs = _as_list(bg.get("synthesized_recommendations"))
    if synth_recs:
        s11_tables.append(
            PlaybookTable(
                title="Validated Business Recommendations & Action Plan",
                columns=["Recommendation", "Disposition", "Why & Fit", "Implementation & Risks"],
                rows=[
                    [
                        _str(_as_dict(r).get("title") or _as_dict(r).get("what_to_do")),
                        _str(_as_dict(r).get("action_disposition")).replace("_", " ").title(),
                        _str(_as_dict(r).get("why_recommended") or _as_dict(r).get("reason")),
                        " | ".join(_as_list(_as_dict(r).get("implementation_guidance"))[:2]) or _str(_as_dict(r).get("expected_value")),
                    ]
                    for r in synth_recs[:8]
                ],
            )
        )
    for m in _as_list(bg.get("marketing_strategy"))[:4] + _as_list(bg.get("customer_acquisition_strategy"))[:3]:
        md = _as_dict(m)
        s11_items.append(
            PlaybookItem(
                label=f"Marketing Action ({_str(md.get('priority'))})",
                value=_str(md.get("description")),
                claim_type=PlaybookClaimType.RECOMMENDATION,
                confidence=_str(md.get("confidence")),
                human_review_required=bool(md.get("human_validation_needed", True)),
            )
        )
    for tag in _as_list(cm.get("marketing_taglines"))[:3]:
        td = _as_dict(tag)
        s11_items.append(
            PlaybookItem(
                label=f"Localized Tagline ({_str(td.get('target_language'))})",
                value=_str(td.get("localized_content")),
                claim_type=PlaybookClaimType.RECOMMENDATION,
                human_review_required=True,
            )
        )
    s11 = PlaybookSection(
        section_number=11,
        section_key="distribution_marketing_strategy",
        title="Distribution and Marketing Strategy",
        status=_determine_section_status(["business_growth_optimizer"], avail, has_content=bool(s11_tables or s11_items)),
        summary="Prioritized distribution channels, customer acquisition tactics, and localized marketing copy.",
        source_agents=[a for a in ("business_growth_optimizer", "creative_modifier") if a in avail],
        items=s11_items,
        tables=s11_tables,
        missing_data_notes=[] if (s11_tables or s11_items) else ["Distribution and marketing strategy unavailable."],
    )

    # 12. Geographic and Infrastructure Insights
    s12_items: List[PlaybookItem] = []
    s12_tables: List[PlaybookTable] = []
    if gi:
        s12_items.append(
            PlaybookItem(
                label="GIS & Coordinate Status",
                value=f"Suitability: {_str(gi.get('suitability_status'))}, Score: {_fmt_score(gi.get('overall_geo_score'))}, Coordinates Available: {bool(gi.get('coordinates_available', False))}, GIS Provider: {_str(gi.get('gis_provider_status'))}",
                claim_type=PlaybookClaimType.FACT,
                confidence=_str(gi.get("confidence")),
            )
        )
        for acc in _as_list(gi.get("distribution_and_accessibility"))[:4]:
            s12_items.append(PlaybookItem(label="Logistics & Accessibility", value=_str(acc), claim_type=PlaybookClaimType.FACT))
        for obs in _as_list(gi.get("competitive_geographic_observations"))[:3]:
            s12_items.append(PlaybookItem(label="Competitive Proximity", value=_str(obs), claim_type=PlaybookClaimType.FACT))
        geo_crit = _as_list(gi.get("criterion_scores"))
        if geo_crit:
            s12_tables.append(
                PlaybookTable(
                    title="Geographic Scoring Breakdown",
                    columns=["Criterion", "Available", "Data Origin", "Score", "Rationale"],
                    rows=[
                        [
                            _str(_as_dict(c).get("criterion")),
                            str(_as_dict(c).get("available")),
                            _str(_as_dict(c).get("data_origin")),
                            _fmt_score(_as_dict(c).get("raw_score")),
                            _str(_as_dict(c).get("rationale")),
                        ]
                        for c in geo_crit
                    ],
                )
            )
    s12 = PlaybookSection(
        section_number=12,
        section_key="geographic_infrastructure",
        title="Geographic and Infrastructure Insights",
        status=_determine_section_status(["geo_intelligence"], avail, has_content=bool(gi)),
        summary="Geographic suitability, logistics accessibility, and coordinate-backed observations.",
        source_agents=["geo_intelligence"] if "geo_intelligence" in avail else [],
        items=s12_items,
        tables=s12_tables,
        warnings=[_str(w) for w in _as_list(gi.get("missing_data_warnings"))],
        missing_data_notes=[] if gi else ["Geo-Intelligence output unavailable."],
    )

    # 13. Risk Assessment and Mitigation (preserve Phase 8 illustrative scenarios)
    s13_tables: List[PlaybookTable] = []
    s13_items: List[PlaybookItem] = []
    ora = _as_dict(rs.get("overall_risk_assessment"))
    if ora:
        s13_items.append(
            PlaybookItem(
                label="Overall Risk Assessment",
                value=f"Level: {_str(ora.get('overall_risk_level'))} | Total Risks: {ora.get('total_risks_identified', 0)} (Critical: {ora.get('critical_count', 0)}, High: {ora.get('high_count', 0)})",
                claim_type=PlaybookClaimType.RECOMMENDATION,
                note=_str(ora.get("ordinal_framework_note"), None),
            )
        )
        for blocker in _as_list(ora.get("launch_blockers")):
            s13_items.append(PlaybookItem(label="Launch Blocker", value=_str(blocker), claim_type=PlaybookClaimType.FACT, human_review_required=True))
    risk_list = _as_list(rs.get("risks"))
    if risk_list:
        s13_tables.append(
            PlaybookTable(
                title="Identified Risks and Mitigations",
                columns=["ID", "Category", "Severity", "Description", "Mitigation", "Residual"],
                rows=[
                    [
                        _str(_as_dict(rk).get("risk_id")),
                        _str(_as_dict(rk).get("category")),
                        _str(_as_dict(rk).get("overall_severity")),
                        _str(_as_dict(rk).get("description")),
                        _str(_as_dict(rk).get("recommended_mitigation")),
                        _str(_as_dict(rk).get("residual_risk")),
                    ]
                    for rk in risk_list
                ],
            )
        )
    risk_scenarios = _as_list(rs.get("scenarios"))
    if risk_scenarios:
        s13_tables.append(
            PlaybookTable(
                title="Illustrative Risk Scenarios (Qualitative, Not Statistical Forecasts)",
                columns=["Scenario", "Illustrative?", "Assumptions", "Contingency"],
                is_illustrative=True,
                rows=[
                    [
                        _str(_as_dict(sc).get("scenario_name")),
                        "Yes (non-statistical)" if _as_dict(sc).get("is_illustrative", True) else "No",
                        "; ".join(_as_list(_as_dict(sc).get("assumptions"))[:2]) or "None",
                        _str(_as_dict(sc).get("recommended_contingency")),
                    ]
                    for sc in risk_scenarios
                ],
            )
        )
    s13_review = bool(ora.get("launch_blockers")) or ora.get("overall_risk_level") in ("CRITICAL", "HIGH")
    if s13_review:
        human_review_reasons.append("Risk Simulator identified high/critical risks or launch blockers requiring sign-off.")
    s13 = PlaybookSection(
        section_number=13,
        section_key="risk_assessment_mitigation",
        title="Risk Assessment and Mitigation",
        status=_determine_section_status(["risk_simulator"], avail, has_content=bool(rs), human_review=s13_review),
        summary=_str(ora.get("summary"), "Deterministic ordinal risk matrix and illustrative contingency scenarios."),
        source_agents=["risk_simulator"] if "risk_simulator" in avail else [],
        items=s13_items,
        tables=s13_tables,
        warnings=[_str(w) for w in _as_list(rs.get("warnings"))],
        human_review_required=s13_review,
        missing_data_notes=[] if rs else ["Risk Simulator output unavailable."],
    )

    # 14. Implementation Roadmap
    s14_tables: List[PlaybookTable] = []
    roadmap_rows: List[List[str]] = []
    for idx, step in enumerate(_as_list(bg.get("launch_sequence")), start=1):
        roadmap_rows.append([f"Phase {idx}", _str(step), "Launch Sequence", "Business / Ops Lead"])
    for act in _as_list(bg.get("short_term_actions")):
        ad = _as_dict(act)
        roadmap_rows.append(["Short-Term", _str(ad.get("description")), _str(ad.get("priority")), "Product / GTM Lead"])
    for act in _as_list(bg.get("long_term_actions")):
        ad = _as_dict(act)
        roadmap_rows.append(["Long-Term", _str(ad.get("description")), _str(ad.get("priority")), "Growth Lead"])
    for act in _as_list(cv.get("corrective_actions")):
        roadmap_rows.append(["Pre-Launch Gate", _str(act), "CRITICAL", "Compliance / Legal"])
    if roadmap_rows:
        s14_tables.append(
            PlaybookTable(
                title="Phased Market-Entry Implementation Plan",
                columns=["Horizon", "Action Item", "Priority", "Owner"],
                rows=roadmap_rows,
            )
        )
    s14 = PlaybookSection(
        section_number=14,
        section_key="implementation_roadmap",
        title="Implementation Roadmap",
        status=_determine_section_status(["business_growth_optimizer"], avail, has_content=bool(roadmap_rows)),
        summary="Sequenced pre-launch compliance gates, short-term launch actions, and long-term expansion milestones.",
        source_agents=[a for a in ("business_growth_optimizer", "compliance_validator") if a in avail],
        tables=s14_tables,
        missing_data_notes=[] if roadmap_rows else ["Implementation roadmap actions unavailable."],
    )

    # 15. KPIs and Success Measurement
    s15_items: List[PlaybookItem] = []
    seen_kpis = set()
    for rk in risk_list:
        for ind in _as_list(_as_dict(rk).get("monitoring_indicators")):
            s_ind = _str(ind)
            if s_ind not in seen_kpis:
                seen_kpis.add(s_ind)
                s15_items.append(PlaybookItem(label="Risk Monitoring KPI", value=s_ind, claim_type=PlaybookClaimType.RECOMMENDATION))
    if prof.get("available") and prof.get("gross_margin_pct") is not None:
        s15_items.append(PlaybookItem(label="Target Gross Margin", value=f"{prof.get('gross_margin_pct')}%", claim_type=PlaybookClaimType.FACT))
    if be.get("available") and be.get("break_even_quantity") is not None:
        s15_items.append(PlaybookItem(label="Break-Even Volume Target", value=f"{be.get('break_even_quantity')} units", claim_type=PlaybookClaimType.FACT))
    s15 = PlaybookSection(
        section_number=15,
        section_key="kpis_success_measurement",
        title="KPIs and Success Measurement",
        status=_determine_section_status(["risk_simulator", "business_growth_optimizer"], avail, has_content=bool(s15_items)),
        summary="Operational, financial, and risk monitoring indicators derived from pipeline outputs.",
        source_agents=[a for a in ("risk_simulator", "business_growth_optimizer") if a in avail],
        items=s15_items,
        missing_data_notes=["Live post-launch sales and conversion baselines are unavailable until market launch."],
    )

    # 16. Evidence, Sources and Citations
    s16_tables: List[PlaybookTable] = []
    if citations:
        s16_tables.append(
            PlaybookTable(
                title="Aggregated Knowledge Base & Source Citations",
                columns=["Key", "Title", "URL", "Published", "Retrieved", "Authority", "Quality", "Freshness", "Publisher", "Agents"],
                rows=[
                    [
                        c.citation_key,
                        _str(c.source_title, "Untitled source"),
                        _str(c.source_url, "Internal KB / No URL"),
                        _str(c.publication_date, "Undated"),
                        _str(c.retrieved_at, "N/A")[:10],
                        _str(c.authority_category or c.source_type, "KB"),
                        _str(c.quality_label, "KB"),
                        _str(c.freshness_status, "Verified"),
                        _str(c.publisher, "Unspecified"),
                        ", ".join(c.agent_sources),
                    ]
                    for c in citations
                ],
            )
        )
    prov_rows = []
    for ag in _get_agent_order():
        ap = outputs.get(ag)
        if not ap:
            continue
        ep = _as_dict(ap.get("execution_provenance"))
        em = _as_dict(ap.get("execution"))
        prov_rows.append([
            ag,
            _str(ep.get("final_execution_mode") or ep.get("provenance_status") or ep.get("execution_mode") or em.get("execution_mode"), "UNKNOWN"),
            f"{_str(ep.get('actual_provider_used') or ep.get('llm_provider'), 'None')}{(' / ' + _str(ep.get('actual_model') or ep.get('llm_model'))) if (ep.get('actual_model') or ep.get('llm_model')) else ''}"
            f"{(' (attempts=' + str(ep.get('attempt_count')) + ')') if ep.get('attempt_count') else ''}",
            _str(ep.get("source_quality"), "N/A"),
            f"{_str(ep.get('recommendation_reliability') or ap.get('confidence'), 'N/A')} [{_str(ep.get('validation_status'), 'PASSED')}]",
        ])
    if prov_rows:
        s16_tables.append(
            PlaybookTable(
                title="Agent Execution Provenance & Reliability",
                columns=["Agent", "Execution Mode", "LLM Provider", "Source Quality", "Reliability"],
                rows=prov_rows,
            )
        )
    s16 = PlaybookSection(
        section_number=16,
        section_key="evidence_sources_citations",
        title="Evidence, Sources and Citations",
        status=SectionStatus.COMPLETE if citations else SectionStatus.PARTIAL,
        summary=f"{len(citations)} unique source citation(s) preserved across executed agents.",
        source_agents=[a for a in _get_agent_order() if a in avail],
        tables=s16_tables,
        missing_data_notes=[] if citations else ["No formal Knowledge Base citations were recorded for this pipeline run."],
    )

    # 17. Assumptions, Limitations and Human Review Requirements
    s17_items: List[PlaybookItem] = []
    for uc_cont in _as_list(uc_dict.get("contradictions"))[:6]:
        cd = _as_dict(uc_cont)
        c_msg = f"Unresolved context contradiction on '{_str(cd.get('label') or cd.get('field'))}'"
        s17_items.append(
            PlaybookItem(
                label=f"Context Contradiction ({_str(cd.get('label') or cd.get('field'))})",
                value=_str(cd.get("clarification") or c_msg),
                provenance="CONFLICTING",
                claim_type=PlaybookClaimType.ASSUMPTION,
                human_review_required=True,
            )
        )
        if c_msg not in human_review_reasons:
            human_review_reasons.append(c_msg)
    for agent_name in _get_agent_order():
        payload = outputs.get(agent_name, {})
        for asm in _as_list(payload.get("assumptions"))[:4]:
            ad = _as_dict(asm)
            s17_items.append(
                PlaybookItem(
                    label=f"Assumption ({agent_name}: {_str(ad.get('field'))})",
                    value=_str(ad.get("assumption")),
                    claim_type=PlaybookClaimType.ASSUMPTION,
                    confidence=_str(ad.get("confidence"), None),
                )
            )
        for miss in _as_list(payload.get("missing_information"))[:3] + _as_list(payload.get("missing_upstream_inputs"))[:3]:
            limitations.append(f"[{agent_name}] {_str(miss)}")
        for hr in _as_list(payload.get("human_review_requirements"))[:3] + _as_list(payload.get("human_validation_requirements"))[:3]:
            hr_str = f"[{agent_name}] {_str(hr)}"
            if hr_str not in human_review_reasons:
                human_review_reasons.append(hr_str)
    s17 = PlaybookSection(
        section_number=17,
        section_key="assumptions_limitations_review",
        title="Assumptions, Limitations and Human Review Requirements",
        status=SectionStatus.REVIEW_REQUIRED if human_review_reasons else (SectionStatus.COMPLETE if s17_items or limitations else SectionStatus.PARTIAL),
        summary="Consolidated list of explicit assumptions, data gaps, and mandatory human-in-the-loop validations.",
        source_agents=[a for a in _get_agent_order() if a in avail],
        items=s17_items,
        warnings=human_review_reasons[:10],
        missing_data_notes=limitations[:12],
        human_review_required=bool(human_review_reasons),
    )

    sections = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17]
    missing_sections = [s.title for s in sections if s.status == SectionStatus.UNAVAILABLE]

    exec_metrics = {
        "target_location": target_loc,
        "launch_readiness": bg.get("launch_readiness"),
        "compliance_status": cv.get("overall_compliance_status"),
        "overall_risk_level": ora.get("overall_risk_level"),
        "top_suitability_score": top_rec.get("overall_suitability_score"),
        "cultural_compatibility": ca.get("overall_cultural_compatibility"),
        "geo_suitability_status": gi.get("suitability_status"),
        "citations_count": len(citations),
        "available_agents_count": len(avail),
        "total_agents": len(_get_agent_order()),
    }

    return sections, missing_sections, human_review_reasons, exec_metrics


# ---------------------------------------------------------------------------
# Public Service API
# ---------------------------------------------------------------------------


def _serialize_playbook(
    record: ExpansionPlaybook,
    product_name: str,
    *,
    run_display_name: Optional[str] = None,
) -> PlaybookResponse:
    data = _as_dict(record.playbook_data)
    return PlaybookResponse(
        playbook_id=record.id,
        job_id=record.job_id,
        product_id=record.product_id,
        product_name=product_name,
        run_display_name=run_display_name or data.get("run_display_name"),
        target_location=record.target_location,
        title=record.title,
        completion_status=PlaybookCompletionStatus(record.completion_status),
        version=record.version,
        generated_at=record.generated_at,
        has_pdf=bool(record.pdf_filename),
        pdf_filename=record.pdf_filename,
        available_agents=data.get("available_agents", []),
        missing_agents=data.get("missing_agents", []),
        missing_sections=record.missing_sections or [],
        human_review_required=bool(data.get("human_review_required", False)),
        human_review_reasons=data.get("human_review_reasons", []),
        executive_metrics=data.get("executive_metrics", {}),
        agent_provenance=data.get("agent_provenance", {}),
        source_quality_summary=data.get("source_quality_summary", {}),
        quality_gate=data.get("quality_gate", {}),
        sections=[PlaybookSection(**s) for s in data.get("sections", [])],
        citations=[PlaybookCitationItem(**c) for c in data.get("citations", [])],
        limitations=data.get("limitations", []),
    )


def _evaluate_report_quality_gate(
    *,
    job: PipelineJob,
    target_loc: Optional[str],
    available_agents: List[str],
    missing_agents: List[str],
    missing_sections: List[str],
    unified_context: Dict[str, Any],
    agent_prov_map: Dict[str, Any],
    source_quality_summary: Dict[str, Any],
    citations: List[PlaybookCitationItem],
    outputs: Dict[str, Dict[str, Any]],
    human_review_reasons: List[str],
) -> Dict[str, Any]:
    """Run 13-point Quality Gate so a report never claims COMPLETE when key dependencies fail."""
    from .geography_service import infer_target_country

    checks: List[Dict[str, Any]] = []
    blocking_reasons: List[str] = []
    limiting_reasons: List[str] = []
    review_flags: List[str] = []

    def _rec_check(key: str, passed: bool, detail: str, *, severity: str = "LIMITATION") -> None:
        checks.append({"check": key, "passed": passed, "severity": severity, "detail": detail})
        if not passed:
            if severity == "BLOCKER":
                blocking_reasons.append(detail)
            elif severity == "REVIEW":
                review_flags.append(detail)
            else:
                limiting_reasons.append(detail)

    # 1. Pipeline execution status
    _rec_check(
        "pipeline_completed",
        job.status == JobStatus.COMPLETED,
        f"Pipeline job status is {job.status.value}.",
        severity="PARTIAL" if job.status != JobStatus.COMPLETED else "INFO",
    )
    # 2. All 10 agents present
    _rec_check(
        "all_10_agents_present",
        len(missing_agents) == 0 and len(available_agents) >= 10,
        f"Missing agent outputs: {', '.join(missing_agents)}." if missing_agents else "All 10 business-analysis agents completed.",
        severity="PARTIAL" if missing_agents else "INFO",
    )
    # 3. Required sections present
    _rec_check(
        "all_sections_populated",
        len(missing_sections) == 0,
        f"Unavailable sections: {', '.join(missing_sections)}." if missing_sections else "All 17 sections populated.",
        severity="PARTIAL" if missing_sections else "INFO",
    )

    # 4. Strategy B target-country integrity & Strategy A non-contamination check
    job_meta = _as_dict(job.pipeline_metadata)
    strategy = getattr(job, "expansion_strategy", None) or job_meta.get("expansion_strategy") or "DISCOVER_BEST_MARKETS"
    uc_targets = _as_list(unified_context.get("target_locations"))
    target_ok = True
    target_detail = f"Strategy={strategy}, Target={target_loc or 'Discovery'}"
    if strategy == "MANDATORY_TARGET_LOCATION":
        expected_c = None
        for t in uc_targets:
            if isinstance(t, dict) and (t.get("country") or t.get("state")):
                expected_c = infer_target_country(t.get("country") or t.get("state"), explicit_country=t.get("country"), default="")
                break
        if expected_c and target_loc:
            actual_c = infer_target_country(target_loc, default="")
            if actual_c and actual_c.lower() != expected_c.lower():
                target_ok = False
                target_detail = f"Strategy B target mismatch: mandatory country '{expected_c}' contradicted resolved target '{target_loc}' ({actual_c})."
    _rec_check("strategy_target_consistency", target_ok, target_detail, severity="BLOCKER" if not target_ok else "INFO")

    # 5. Uploaded product image vision coverage
    img_intel = _as_dict(unified_context.get("image_intelligence"))
    img_cnt = int(img_intel.get("uploaded_images_count") or 0)
    views_det = int(img_intel.get("views_detected") or 0)
    views_ok = int(img_intel.get("views_succeeded") or 0)
    vis_status = str(img_intel.get("vision_status") or "NO_IMAGES").upper()
    if img_cnt > 0 and views_ok == 0:
        _rec_check(
            "image_vision_coverage",
            False,
            f"Uploaded image analysis unavailable ({vis_status}: {views_ok}/{views_det or img_cnt} views analyzed).",
            severity="PARTIAL",
        )
    elif img_cnt > 0 and views_ok < views_det:
        _rec_check(
            "image_vision_coverage",
            False,
            f"Partial image coverage ({views_ok}/{views_det} views analyzed; status={vis_status}).",
            severity="LIMITATION",
        )
    else:
        _rec_check("image_vision_coverage", True, f"Image status: {vis_status} ({views_ok}/{views_det} views).")

    # 6. Majority LLM vs Deterministic Fallback balance
    fb_cnt = int(source_quality_summary.get("fallback_agents_count") or 0)
    llm_cnt = int(source_quality_summary.get("llm_generated_agents") or 0)
    _rec_check(
        "live_ai_agent_ratio",
        fb_cnt < 5,
        f"Majority deterministic fallback active ({fb_cnt} fallback agents, {llm_cnt} live AI agents)." if fb_cnt >= 5 else f"LLM={llm_cnt}, Fallback={fb_cnt}.",
        severity="LIMITATION" if fb_cnt >= 5 else "INFO",
    )

    # 7. External/KB Source quality gate (never mark HIGH if High+Med == 0)
    cit_tot = len(citations)
    hq = int(source_quality_summary.get("high_quality") or 0)
    mq = int(source_quality_summary.get("medium_quality") or 0)
    lq = int(source_quality_summary.get("low_quality") or 0)
    uv = int(source_quality_summary.get("unverified") or 0)
    _rec_check(
        "evidence_source_quality",
        not (cit_tot > 0 and hq == 0 and mq == 0 and (lq + uv) > 0),
        f"All {cit_tot} citation(s) are Low-quality ({lq}) or Unverified ({uv}); zero High/Medium authoritative sources." if (cit_tot > 0 and hq == 0 and mq == 0) else f"Citations={cit_tot} (High={hq}, Med={mq}).",
        severity="REVIEW" if (cit_tot > 0 and hq == 0 and mq == 0) else "INFO",
    )

    # 8. Unresolved contradictions check
    contradictions = _as_list(unified_context.get("contradictions"))
    _rec_check(
        "no_unresolved_contradictions",
        len(contradictions) == 0,
        f"{len(contradictions)} unresolved product contradiction(s) require confirmation." if contradictions else "No unresolved context contradictions.",
        severity="REVIEW" if contradictions else "INFO",
    )

    # 9. Illustrative unverified financials disclosure check
    comm_fin = _as_dict(unified_context.get("commercial_financials"))
    fin_illus = bool(comm_fin.get("is_illustrative"))
    _rec_check(
        "commercial_financials_verified",
        not fin_illus,
        "Commercial costs and selling prices are labelled ILLUSTRATIVE SAMPLE VALUES (not audited records)." if fin_illus else "Commercial financials verified or not illustrative.",
        severity="LIMITATION" if fin_illus else "INFO",
    )

    # 10. Document extraction completeness check
    doc_manifests = _as_list(unified_context.get("extraction_manifest"))
    partial_docs = [m.get("original_filename") for m in doc_manifests if isinstance(m, dict) and m.get("processing_status") in ("PARTIAL", "FAILED")]
    _rec_check(
        "document_extraction_complete",
        len(partial_docs) == 0,
        f"Incomplete document extraction on: {', '.join(str(x) for x in partial_docs)}." if partial_docs else "Uploaded documents processed cleanly.",
        severity="LIMITATION" if partial_docs else "INFO",
    )

    # 11. Publication date fabrication guard
    fab_dates = sum(1 for c in citations if c.publication_date and c.retrieved_at and c.publication_date == c.retrieved_at)
    _rec_check(
        "publication_dates_not_fabricated",
        fab_dates == 0,
        f"{fab_dates} citation(s) matched retrieved_at instead of true publication date." if fab_dates else "Publication dates preserve true metadata or None.",
        severity="LIMITATION" if fab_dates else "INFO",
    )

    # 12. Compliance sign-off & claims screening
    _rec_check(
        "compliance_verified_signoff",
        "compliance_validator" in outputs,
        "Compliance Validator present." if "compliance_validator" in outputs else "Compliance Validator missing.",
        severity="PARTIAL" if "compliance_validator" not in outputs else "INFO",
    )

    # 13. Determine honest completion status
    has_partial_failure = any(c["severity"] == "PARTIAL" and not c["passed"] for c in checks)
    has_blocker = any(c["severity"] == "BLOCKER" and not c["passed"] for c in checks)
    has_review = any(c["severity"] == "REVIEW" and not c["passed"] for c in checks)
    has_limitation = any(c["severity"] == "LIMITATION" and not c["passed"] for c in checks)

    if has_blocker:
        final_status = "BLOCKED"
    elif job.status != JobStatus.COMPLETED or missing_agents or missing_sections or (img_cnt > 0 and views_ok == 0):
        final_status = "PARTIAL"
    elif has_limitation and has_review:
        final_status = "REVIEW_REQUIRED"
    elif has_limitation:
        final_status = "COMPLETE_WITH_LIMITATIONS"
    elif has_review:
        final_status = "REVIEW_REQUIRED"
    else:
        final_status = "COMPLETE"

    all_notes = list(dict.fromkeys(blocking_reasons + review_flags + limiting_reasons))
    return {
        "completion_status": final_status,
        "checks": checks,
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_checks": len(checks),
        "human_review_required": bool(human_review_reasons or has_review or has_blocker),
        "blocking_or_limiting_reasons": all_notes,
    }


def generate_playbook_for_job(
    db: Session,
    job_id: UUID,
    *,
    allow_partial: bool = False,
    regenerate: bool = False,
    product_id: Optional[UUID] = None,
) -> PlaybookResponse:
    """Generate (or retrieve/regenerate) an Expansion Playbook for a pipeline job."""
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
    if job is None:
        raise PlaybookNotFoundError(f"Pipeline job {job_id} not found.")

    if product_id is not None and job.product_id != product_id:
        raise PlaybookOwnershipError(
            f"Pipeline job {job_id} does not belong to product {product_id}."
        )

    product = db.query(Product).filter(Product.id == job.product_id).first()
    if product is None:
        raise PlaybookNotFoundError(f"Product {job.product_id} not found.")

    # Enforce pipeline completion rules
    if job.status in (JobStatus.PENDING, JobStatus.RUNNING, JobStatus.CANCELLED):
        raise PlaybookIncompletePipelineError(
            f"Pipeline job {job_id} is in status '{job.status.value}' and cannot generate a playbook yet."
        )

    rows = (
        db.query(AgentOutput)
        .filter(AgentOutput.job_id == job_id)
        .order_by(AgentOutput.created_at)
        .all()
    )
    outputs: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        if row.status == AgentExecutionStatus.COMPLETED and isinstance(row.output_data, dict):
            outputs[row.agent_name] = row.output_data

    if job.status == JobStatus.FAILED:
        if not allow_partial:
            raise PlaybookIncompletePipelineError(
                f"Pipeline job {job_id} FAILED. Retry the pipeline or pass allow_partial=true to generate a partial playbook."
            )
        if not outputs:
            raise PlaybookIncompletePipelineError(
                f"Pipeline job {job_id} FAILED with no completed agent outputs; cannot generate playbook."
            )

    if not outputs:
        raise PlaybookIncompletePipelineError(
            f"Pipeline job {job_id} has no completed agent outputs."
        )

    from .job_service import resolve_job_display_name

    run_display_name, _, _ = resolve_job_display_name(db, job)

    # Check existing playbook to prevent uncontrolled duplicates
    existing = db.query(ExpansionPlaybook).filter(ExpansionPlaybook.job_id == job_id).first()
    if existing is not None and not regenerate:
        return _serialize_playbook(existing, product.name, run_display_name=run_display_name)

    agent_order = _get_agent_order()
    available_agents = [a for a in agent_order if a in outputs]
    missing_agents = [a for a in agent_order if a not in outputs]

    from .product_context_service import build_unified_product_context

    unified_context = build_unified_product_context(db, product=product, job=job, include_external_research=False)
    citations = _collect_citations(outputs)
    agent_prov_map, source_quality_summary = _collect_agent_provenance_summary(outputs, citations)
    sections, missing_sections, human_review_reasons, exec_metrics = _build_sections(
        product, job, outputs, citations, unified_context=unified_context
    )
    target_loc = _resolve_target_location(job, outputs)

    quality_gate = _evaluate_report_quality_gate(
        job=job,
        target_loc=target_loc,
        available_agents=available_agents,
        missing_agents=missing_agents,
        missing_sections=missing_sections,
        unified_context=unified_context,
        agent_prov_map=agent_prov_map,
        source_quality_summary=source_quality_summary,
        citations=citations,
        outputs=outputs,
        human_review_reasons=human_review_reasons,
    )
    completion_status = PlaybookCompletionStatus(quality_gate["completion_status"])
    title = f"{product.name} — Expansion Playbook" + (f" ({target_loc})" if target_loc else "")

    limitations: List[str] = list(quality_gate.get("blocking_or_limiting_reasons") or [])
    if missing_agents:
        limitations.append(f"Partial pipeline data: missing agent outputs for {', '.join(missing_agents)}.")
    if not citations:
        limitations.append("No Knowledge Base citations were attached to this run.")
    if source_quality_summary.get("fallback_agents"):
        limitations.append(
            f"Deterministic fallback active on: {', '.join(source_quality_summary['fallback_agents'])}."
        )
    if source_quality_summary.get("unverified") or source_quality_summary.get("low_quality"):
        limitations.append(
            "Some attached external citations are commercial, social, or low-quality snippets requiring independent verification."
        )
    limitations = list(dict.fromkeys(limitations))

    payload = {
        "run_display_name": run_display_name,
        "available_agents": available_agents,
        "missing_agents": missing_agents,
        "human_review_required": bool(human_review_reasons or quality_gate.get("human_review_required")),
        "human_review_reasons": human_review_reasons,
        "executive_metrics": exec_metrics,
        "agent_provenance": agent_prov_map,
        "source_quality_summary": source_quality_summary,
        "quality_gate": quality_gate,
        "sections": [s.model_dump(mode="json") for s in sections],
        "citations": [c.model_dump(mode="json") for c in citations],
        "limitations": limitations,
    }

    now = _utcnow()
    if existing is None:
        record = ExpansionPlaybook(
            job_id=job.id,
            product_id=product.id,
            owner_id=job.owner_id or product.owner_id,
            title=title,
            target_location=target_loc,
            completion_status=completion_status.value,
            version=1,
            playbook_data=payload,
            missing_sections=missing_sections,
            pdf_filename=None,
            generated_at=now,
        )
        db.add(record)
    else:
        existing.title = title
        existing.target_location = target_loc
        existing.completion_status = completion_status.value
        existing.version = existing.version + 1
        existing.playbook_data = payload
        existing.missing_sections = missing_sections
        existing.pdf_filename = None  # invalidate stale PDF on regeneration
        existing.generated_at = now
        record = existing

    try:
        db.commit()
        db.refresh(record)
    except Exception as exc:
        try:
            db.rollback()
        except Exception:
            pass
        raise PlaybookValidationError("Failed to save generated expansion playbook.") from exc
    return _serialize_playbook(record, product.name, run_display_name=run_display_name)


def get_playbook_by_id(
    db: Session,
    playbook_id: UUID,
    *,
    product_id: Optional[UUID] = None,
) -> PlaybookResponse:
    record = db.query(ExpansionPlaybook).filter(ExpansionPlaybook.id == playbook_id).first()
    if record is None:
        raise PlaybookNotFoundError(f"Expansion playbook {playbook_id} not found.")
    if product_id is not None and record.product_id != product_id:
        raise PlaybookOwnershipError(
            f"Playbook {playbook_id} does not belong to product {product_id}."
        )
    product = db.query(Product).filter(Product.id == record.product_id).first()
    product_name = product.name if product else "Unknown Product"
    job = db.query(PipelineJob).filter(PipelineJob.id == record.job_id).first()
    from .job_service import resolve_job_display_name

    rname = resolve_job_display_name(db, job)[0] if job is not None else None
    return _serialize_playbook(record, product_name, run_display_name=rname)


def get_playbook_by_job_id(
    db: Session,
    job_id: UUID,
    *,
    product_id: Optional[UUID] = None,
) -> PlaybookResponse:
    record = db.query(ExpansionPlaybook).filter(ExpansionPlaybook.job_id == job_id).first()
    if record is None:
        raise PlaybookNotFoundError(f"No expansion playbook found for pipeline job {job_id}.")
    if product_id is not None and record.product_id != product_id:
        raise PlaybookOwnershipError(
            f"Playbook for job {job_id} does not belong to product {product_id}."
        )
    product = db.query(Product).filter(Product.id == record.product_id).first()
    product_name = product.name if product else "Unknown Product"
    job = db.query(PipelineJob).filter(PipelineJob.id == record.job_id).first()
    from .job_service import resolve_job_display_name

    rname = resolve_job_display_name(db, job)[0] if job is not None else None
    return _serialize_playbook(record, product_name, run_display_name=rname)


def list_playbooks(
    db: Session,
    *,
    owner_id: Optional[UUID] = None,
    product_id: Optional[UUID] = None,
    job_id: Optional[UUID] = None,
    limit: int = 50,
    offset: int = 0,
) -> PlaybookListResponse:
    query = db.query(ExpansionPlaybook)
    if owner_id is not None:
        query = query.filter(ExpansionPlaybook.owner_id == owner_id)
    if product_id is not None:
        query = query.filter(ExpansionPlaybook.product_id == product_id)
    if job_id is not None:
        query = query.filter(ExpansionPlaybook.job_id == job_id)
    total = query.count()
    rows = (
        query.order_by(ExpansionPlaybook.generated_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    product_names: Dict[UUID, str] = {}
    if rows:
        pids = {r.product_id for r in rows}
        for p in db.query(Product).filter(Product.id.in_(pids)).all():
            product_names[p.id] = p.name

    from .job_service import resolve_jobs_display_metadata

    job_ids = {r.job_id for r in rows}
    run_names: Dict[UUID, str] = {}
    if job_ids:
        jobs_list = db.query(PipelineJob).filter(PipelineJob.id.in_(job_ids)).all()
        resolved_meta = resolve_jobs_display_metadata(db, jobs_list)
        run_names = {jid: tup[0] for jid, tup in resolved_meta.items()}

    summaries = [
        PlaybookSummaryItem(
            playbook_id=r.id,
            job_id=r.job_id,
            product_id=r.product_id,
            product_name=product_names.get(r.product_id, "Unknown Product"),
            run_display_name=run_names.get(r.job_id) or _as_dict(r.playbook_data).get("run_display_name"),
            target_location=r.target_location,
            title=r.title,
            completion_status=PlaybookCompletionStatus(r.completion_status),
            version=r.version,
            has_pdf=bool(r.pdf_filename),
            pdf_filename=r.pdf_filename,
            missing_sections_count=len(r.missing_sections or []),
            human_review_required=bool(_as_dict(r.playbook_data).get("human_review_required", False)),
            generated_at=r.generated_at,
        )
        for r in rows
    ]
    return PlaybookListResponse(total=total, playbooks=summaries)
