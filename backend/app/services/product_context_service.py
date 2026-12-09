"""Centralized Unified Product Intelligence Context Builder.

Assembles all available verified, extracted, custom, asset, contradiction,
missing-information, KB-isolated, and external research signals for every agent,
Copilot, and Expansion Playbook without duplicating merge logic.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from ..models.pipeline_job import PipelineJob
from ..models.product import Product
from ..models.product_asset import AssetKind, ExtractionStatus, ProductAsset
from ..tools.web_research import ExternalResearchBundle, research_for_agent_role
from . import product_profile_service

logger = logging.getLogger(__name__)


PROVENANCE_DOCUMENT_VERIFIED = "DOCUMENT_VERIFIED"
PROVENANCE_IMAGE_OBSERVED = "IMAGE_OBSERVED"
PROVENANCE_EXTERNALLY_VERIFIED = "EXTERNALLY_VERIFIED"
PROVENANCE_USER_PROVIDED = "USER_PROVIDED"
PROVENANCE_MODEL_INFERRED = "MODEL_INFERRED"
PROVENANCE_ESTIMATED = "ESTIMATED"
PROVENANCE_UNKNOWN = "UNKNOWN"
PROVENANCE_CONFLICTING = "CONFLICTING"

AUTHORITATIVE_PROVENANCE_LABELS = (
    PROVENANCE_DOCUMENT_VERIFIED,
    PROVENANCE_IMAGE_OBSERVED,
    PROVENANCE_EXTERNALLY_VERIFIED,
    PROVENANCE_USER_PROVIDED,
    PROVENANCE_MODEL_INFERRED,
    PROVENANCE_ESTIMATED,
    PROVENANCE_UNKNOWN,
    PROVENANCE_CONFLICTING,
)


def build_unified_product_context(
    db: Session,
    *,
    product: Product,
    job: Optional[PipelineJob] = None,
    target_locations: Optional[List[Dict[str, Any]]] = None,
    include_external_research: bool = False,
) -> Dict[str, Any]:
    """Construct an up-to-date, non-stale, source-labeled context object for a Product.

    Respects strict tenant isolation and distinguishes:
    - confirmed manual facts
    - user-approved extracted facts
    - unconfirmed extracted facts
    - dynamic custom attributes
    - unresolved contradictions
    - missing information and impacted analyses
    - failed/unprocessed assets
    """
    profile_snapshot = product_profile_service.extract_and_consolidate_profile(
        db,
        product=product,
        run_extraction=False,
    )

    fields_map: Dict[str, Dict[str, Any]] = dict(profile_snapshot.get("fields") or {})
    confirmed_facts: Dict[str, Any] = {}
    approved_extracted_facts: Dict[str, Any] = {}
    unconfirmed_extracted_facts: Dict[str, Any] = {}
    field_sources: Dict[str, Dict[str, Any]] = {}

    for key, entry in fields_map.items():
        if not isinstance(entry, dict):
            continue
        val = entry.get("value")
        src = entry.get("source")
        tier = entry.get("provenance_tier") or src
        auth_prov = entry.get("authoritative_provenance") or (
            PROVENANCE_CONFLICTING if (src == "CONFLICTING" or tier == "CONFLICTING")
            else PROVENANCE_USER_PROVIDED if (src == "MANUAL" or tier == "USER_CONFIRMED")
            else PROVENANCE_IMAGE_OBSERVED if (src == "IMAGE" or tier == "EXTRACTED_IMAGE")
            else PROVENANCE_DOCUMENT_VERIFIED if (src == "DOCUMENT" or tier in ("EXTRACTED_DOCUMENT", "USER_APPROVED_EXTRACTED"))
            else PROVENANCE_UNKNOWN
        )
        if val in (None, "", []):
            continue
        field_sources[key] = {
            "label": entry.get("label") or key,
            "value": val,
            "source": src,
            "provenance_tier": tier,
            "authoritative_provenance": auth_prov,
            "provenance_classification": entry.get("provenance_classification") or (
                "ILLUSTRATIVE_SAMPLE_VALUE" if entry.get("is_illustrative")
                else "USER_CONFIRMED_FACT" if (src == "MANUAL" or tier in ("USER_CONFIRMED", "USER_APPROVED_EXTRACTED") or entry.get("verified"))
                else "CONFLICTED" if (src == "CONFLICTING" or tier == "CONFLICTING")
                else "IMAGE_OBSERVED" if (src == "IMAGE" or tier == "EXTRACTED_IMAGE")
                else "SOURCE_DOCUMENT_ASSERTION" if (src == "DOCUMENT" or tier == "EXTRACTED_DOCUMENT")
                else "UNKNOWN"
            ),
            "is_illustrative": bool(entry.get("is_illustrative")),
            "filename": entry.get("filename"),
            "page_number": entry.get("page_number"),
            "confidence": entry.get("confidence"),
            "extraction_method": entry.get("extraction_method"),
            "extracted_at": entry.get("extracted_at"),
            "verified": bool(entry.get("verified")),
        }
        if src == "MANUAL" or tier == "USER_CONFIRMED":
            confirmed_facts[key] = val
        elif tier == "USER_APPROVED_EXTRACTED":
            approved_extracted_facts[key] = val
        elif src in ("DOCUMENT", "IMAGE", "CONFLICTING"):
            unconfirmed_extracted_facts[key] = val

    raw_custom = profile_snapshot.get("custom_attributes") or {}
    if isinstance(raw_custom, dict):
        custom_attrs = [
            {**val, "name": val.get("label") or val.get("key") or key, "key": key}
            for key, val in raw_custom.items()
            if isinstance(val, dict)
        ]
    else:
        custom_attrs = [
            {**a, "name": a.get("label") or a.get("name") or a.get("key") or ""}
            for a in raw_custom
            if isinstance(a, dict)
        ]
    confirmed_custom_attrs = [a for a in custom_attrs if a.get("verified")]
    unconfirmed_custom_attrs = [a for a in custom_attrs if not a.get("verified")]

    assets = (
        db.query(ProductAsset)
        .filter(ProductAsset.product_id == product.id)
        .order_by(ProductAsset.created_at.asc())
        .all()
    )
    asset_reports: List[Dict[str, Any]] = []
    image_notes: List[str] = []
    document_excerpts: List[Dict[str, Any]] = []
    for a in assets:
        kind = a.asset_kind.value if isinstance(a.asset_kind, AssetKind) else str(a.asset_kind)
        status = (
            a.extraction_status.value
            if isinstance(a.extraction_status, ExtractionStatus)
            else str(a.extraction_status)
        )
        asset_reports.append(
            {
                "id": str(a.id),
                "filename": a.original_filename,
                "kind": kind,
                "role_or_category": a.role_or_category,
                "extraction_status": status,
                "extraction_error": a.extraction_error,
                "vision_used": bool(a.vision_used),
                "extracted_fields_count": len(a.extracted_fields or {}),
                "uploaded_at": a.created_at.isoformat() if a.created_at else None,
            }
        )
        if kind == "IMAGE":
            if a.vision_used and a.extracted_text:
                image_notes.append(f"[{a.role_or_category}] {a.original_filename}: {a.extracted_text[:280]}")
            else:
                image_notes.append(
                    f"[{a.role_or_category}] {a.original_filename} (image stored; status={status})"
                )
        elif kind == "DOCUMENT" and a.extracted_text and status == "EXTRACTED":
            document_excerpts.append(
                {
                    "filename": a.original_filename,
                    "role_or_category": a.role_or_category,
                    "excerpt": a.extracted_text[:500],
                }
            )

    missing_info = list(profile_snapshot.get("missing_information") or [])
    contradictions = list(profile_snapshot.get("contradictions") or [])

    resolved_targets: List[Dict[str, Any]] = []
    job_meta = dict(getattr(job, "pipeline_metadata", None) or {}) if job is not None else {}
    job_selected = getattr(job, "selected_locations", None) if job is not None else None
    job_strategy = getattr(job, "expansion_strategy", None) or job_meta.get("expansion_strategy") if job is not None else None
    job_state = getattr(job, "target_state", None) or job_meta.get("target_state") if job is not None else None
    job_city = getattr(job, "target_city", None) or job_meta.get("target_city") if job is not None else None
    if not job_selected and isinstance(job_meta.get("selected_locations"), list):
        job_selected = job_meta.get("selected_locations")

    if target_locations:
        resolved_targets = list(target_locations)
    elif isinstance(job_selected, list) and job_selected:
        resolved_targets = list(job_selected)
    elif job is not None and (job_state or job_city):
        from .geography_service import infer_target_country

        inferred_c = infer_target_country(str(job_state or job_city), state=job_state, default="Global")
        resolved_targets = [
            {
                "country": inferred_c,
                "state": job_state,
                "city": job_city,
                "is_mandatory": job_strategy == "MANDATORY_TARGET_LOCATION",
            }
        ]

    # Readiness impact explanation based honestly on actually missing fields
    impacted_analyses: List[str] = []
    if not (confirmed_facts.get("base_price") or approved_extracted_facts.get("base_price")):
        impacted_analyses.append("Pricing & Margin Analysis (selling price not confirmed)")
    if not (confirmed_facts.get("production_cost") or approved_extracted_facts.get("production_cost")):
        impacted_analyses.append("Break-Even & Unit Profitability (production cost not supplied)")
    if not (confirmed_facts.get("category") or unconfirmed_extracted_facts.get("category")):
        impacted_analyses.append("Regulatory Classification & Category Benchmarking (category unspecified)")
    if not resolved_targets:
        impacted_analyses.append("Localized Market & Cultural Validation (target location pending)")

    external_research: Dict[str, Any] = {"status": "NOT_REQUESTED", "results": [], "warnings": []}
    if include_external_research:
        from .geography_service import infer_target_country

        primary_loc = resolved_targets[0].get("state") if resolved_targets else None
        primary_country = (
            resolved_targets[0].get("country") if resolved_targets and resolved_targets[0].get("country")
            else infer_target_country(primary_loc, default="Global")
        )
        product_name_val = (
            confirmed_facts.get("name")
            or approved_extracted_facts.get("name")
            or unconfirmed_extracted_facts.get("name")
            or product.name
        )
        category_val = (
            confirmed_facts.get("category")
            or approved_extracted_facts.get("category")
            or unconfirmed_extracted_facts.get("category")
            or product.category
        )
        bundle: ExternalResearchBundle = research_for_agent_role(
            "product_profiler",
            product_name=product_name_val,
            category=category_val,
            location=primary_loc,
            country=primary_country,
            key_terms=[
                *(str(x) for x in (product.ingredients_or_materials or [])[:3]),
                *(str(a.get("name") or a.get("key") or "") for a in custom_attrs[:3]),
            ],
            max_results=3,
        )
        external_research = {
            "status": bundle.status,
            "query": bundle.query,
            "retrieved_at": bundle.retrieved_at,
            "cached": bundle.cached,
            "warnings": bundle.warnings,
            "results": [
                {
                    "title": r.title,
                    "url": r.url,
                    "publisher": r.publisher,
                    "published_date": r.published_date,
                    "retrieved_at": r.retrieved_at,
                    "source_type": r.source_type,
                    "authority_category": getattr(r, "authority_category", r.source_type),
                    "quality_label": getattr(r, "quality_label", None),
                    "quality_score": getattr(r, "quality_score", r.score),
                    "freshness_status": getattr(r, "freshness_status", None),
                    "verification_state": getattr(r, "verification_state", r.verification_status),
                    "verification_status": r.verification_status,
                    "country": getattr(r, "country", None) or primary_country,
                    "limitations": list(getattr(r, "limitations", []) or []),
                    "snippet": r.snippet,
                    "score": r.score,
                }
                for r in bundle.results
            ],
        }

    asset_sig = ",".join(f"{a.id}:{a.sha256_hash[:8]}:{a.extraction_status.value}" for a in assets)
    version_parts = [
        product.updated_at.isoformat() if product.updated_at else "no-ts",
        product.profile_confirmed_at.isoformat() if product.profile_confirmed_at else "draft",
        str(len(assets)),
        asset_sig,
    ]
    from .product_domain_service import build_layered_product_intelligence

    unified_payload: Dict[str, Any] = {
        "product_id": str(product.id),
        "owner_id": str(product.owner_id) if product.owner_id else None,
        "profile_status": product.profile_status or "DRAFT",
        "profile_version": "|".join(version_parts),
        "confirmed_facts": confirmed_facts,
        "approved_extracted_facts": approved_extracted_facts,
        "unconfirmed_extracted_facts": unconfirmed_extracted_facts,
        "custom_attributes": custom_attrs,
        "confirmed_custom_attributes": confirmed_custom_attrs,
        "unconfirmed_custom_attributes": unconfirmed_custom_attrs,
        "field_sources": field_sources,
        "contradictions": contradictions,
        "missing_information": missing_info,
        "impacted_analyses": impacted_analyses,
        "assets": asset_reports,
        "image_notes": image_notes,
        "document_excerpts": document_excerpts,
        "commercial_financials": profile_snapshot.get("commercial_financials") or {},
        "extraction_manifest": profile_snapshot.get("extraction_manifest") or [],
        "extraction_summary": profile_snapshot.get("extraction_summary") or {},
        "image_intelligence": profile_snapshot.get("image_intelligence") or {},
        "document_derived_facts": profile_snapshot.get("document_derived_facts") or {},
        "existing_markets": (
            confirmed_facts.get("current_markets")
            or approved_extracted_facts.get("current_markets")
            or product.current_markets
            or []
        ),
        "target_locations": resolved_targets,
        "expansion_strategy": job_strategy,
        "external_research": external_research,
        "revision_history": list((product.confirmed_profile or {}).get("revision_history") or [])[-10:],
    }
    unified_payload["layered_intelligence"] = build_layered_product_intelligence(unified_payload)
    return unified_payload
