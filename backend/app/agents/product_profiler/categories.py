"""Extensible product-category domain registry for all 10 business-analysis agents.

Removes rigid MVP packaged-food-only restrictions while keeping food/beverage
compliance rules scoped strictly to food products and keeping safety blocks
(weapons, gambling, etc.) in place.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from rapidfuzz import fuzz

from ...models.product import ProductType
from ..base import AgentValidationError


@dataclass(frozen=True)
class CategoryProfile:
    """Analytical profile guiding category-appropriate behavior across all agents."""

    key: str
    label: str
    keywords: Tuple[str, ...]
    key_dimensions: Tuple[str, ...]
    kb_search_terms: str
    compliance_framework: str
    packaging_label_focus: str
    imagery_focus: str
    supply_chain_focus: str
    risk_focus: str


_DISALLOWED_CATEGORIES = frozenset(
    {
        "weapons",
        "firearms",
        "ammunition",
        "gambling",
        "tobacco",
        "alcohol",
        "cryptocurrency",
        "crypto",
    }
)


CATEGORY_PROFILES: Dict[str, CategoryProfile] = {
    "food_and_beverages": CategoryProfile(
        key="food_and_beverages",
        label="Food & Beverages",
        keywords=(
            "food",
            "packaged food",
            "beverage",
            "drink",
            "snack",
            "biscuit",
            "bakery",
            "dairy",
            "spice",
            "condiment",
            "confectionery",
            "tea",
            "coffee",
            "juice",
            "millet",
            "cereal",
            "grain",
            "sweet",
            "pickle",
            "sauce",
            "noodle",
            "chip",
            "flour",
            "fmcg",
            "f&b",
            "ready-to-eat",
            "ready to eat",
        ),
        key_dimensions=(
            "ingredients & formulation",
            "shelf life & storage conditions",
            "dietary & taste profile",
            "food safety & FSSAI labeling",
            "pack size & unit price point",
        ),
        kb_search_terms="dietary taste FSSAI food labeling nutrition shelf life retail",
        compliance_framework="FSSAI Food Safety & Labelling Regulations and Legal Metrology",
        packaging_label_focus="veg/non-veg symbol, net weight, ingredients, allergen warning, and FSSAI license declarations",
        imagery_focus="ingredient-accurate pack photography and hygienic food-safe motifs",
        supply_chain_focus="ambient/cold storage, shelf-life rotation, and regional kirana/modern-trade distribution",
        risk_focus="spoilage, FSSAI labeling gaps, dietary sensitivity, and distributor cold-chain reliability",
    ),
    "clothing_and_fashion": CategoryProfile(
        key="clothing_and_fashion",
        label="Clothing & Fashion",
        keywords=(
            "clothing",
            "apparel",
            "fashion",
            "dress",
            "sweater",
            "knitwear",
            "shirt",
            "trouser",
            "denim",
            "footwear",
            "shoe",
            "garment",
            "textile",
            "wear",
            "winter",
            "ethnic",
            "accessories",
            "handbag",
            "jewel",
            "saree",
            "kurta",
        ),
        key_dimensions=(
            "fabric & fiber composition",
            "sizing & fit matrix",
            "climate & thermal suitability",
            "seasonal fashion demand",
            "brand positioning & price tier",
        ),
        kb_search_terms="apparel fashion climate sizing retail e-commerce branding textile",
        compliance_framework="Legal Metrology Packaged Commodities Rules, textile fiber/wash-care labeling, and GST compliance",
        packaging_label_focus="woven care label, fiber composition, standard size chart, MRP tag, and manufacturer/importer origin",
        imagery_focus="seasonal lookbook photography, fabric texture close-ups, and clean brand hangtags",
        supply_chain_focus="size-ratio inventory planning, seasonal peaks (winter/festive), and D2C/multi-brand retail",
        risk_focus="size-return rates, seasonal unsold inventory markdowns, and regional climate mismatch",
    ),
    "electronics": CategoryProfile(
        key="electronics",
        label="Electronics & Hardware",
        keywords=(
            "electronic",
            "gadget",
            "hardware",
            "device",
            "appliance",
            "smart",
            "audio",
            "headphone",
            "charger",
            "laptop",
            "phone",
            "sensor",
            "wearable",
            "led",
            "solar",
            "battery",
            "iot",
            "purifier",
            "water purifier",
            "ro purifier",
            "filtration",
            "refrigerator",
            "washing machine",
        ),
        key_dimensions=(
            "technical specifications",
            "power & regional compatibility",
            "safety & BIS certifications",
            "warranty & after-sales service",
            "omnichannel electronics retail",
        ),
        kb_search_terms="electronics BIS certification warranty service center retail distribution",
        compliance_framework="BIS Compulsory Registration Scheme (CRS), RoHS/E-Waste rules, WPC (if wireless), and Legal Metrology",
        packaging_label_focus="model specs, BIS mark (where certified), electrical rating, serial barcode, and warranty card",
        imagery_focus="technical feature callouts, connector diagrams, and clean studio hardware renders",
        supply_chain_focus="warranty/service-center coverage, shock-resistant transit packaging, and marketplace/distributor ties",
        risk_focus="DOA defect returns, certification delays, warranty service cost, and grey-market price undercutting",
    ),
    "beauty_and_personal_care": CategoryProfile(
        key="beauty_and_personal_care",
        label="Beauty & Personal Care",
        keywords=(
            "beauty",
            "cosmetic",
            "skincare",
            "haircare",
            "personal care",
            "grooming",
            "fragrance",
            "soap",
            "shampoo",
            "serum",
            "lotion",
            "makeup",
            "face cream",
            "moisturizer",
            "cleanser",
            "sunscreen",
            "face wash",
            "cream",
        ),
        key_dimensions=(
            "active ingredients & formulation",
            "skin/hair climate suitability",
            "dermatological safety & claims",
            "pack size & refill format",
            "influencer & modern retail trust",
        ),
        kb_search_terms="cosmetics personal care climate beauty labeling retail claims",
        compliance_framework="CDSCO Cosmetics Rules (Drugs & Cosmetics Act) and Legal Metrology Packaged Commodities declarations",
        packaging_label_focus="INCI/ingredient list, batch/expiry date, net volume, usage instructions, and manufacturer license",
        imagery_focus="clean dermatological trust cues, texture swatches, and climate-relevant lifestyle visuals",
        supply_chain_focus="temperature-stable warehousing, leak-proof primary packs, and D2C/beauty retail",
        risk_focus="unsubstantiated therapeutic claims, humidity/heat stability issues, and high customer-acquisition costs",
    ),
    "home_and_lifestyle": CategoryProfile(
        key="home_and_lifestyle",
        label="Home & Lifestyle",
        keywords=(
            "home",
            "lifestyle",
            "decor",
            "furniture",
            "sofa",
            "chair",
            "office chair",
            "ergonomic chair",
            "table",
            "desk",
            "wardrobe",
            "mattress",
            "wooden",
            "kitchen",
            "sculpture",
            "statue",
            "carving",
            "handicraft",
            "vase",
            "cultural art",
            "pottery",
            "ceramic",
            "craft",
            "bedding",
            "lighting",
            "garden",
            "storage",
            "tableware",
        ),
        key_dimensions=(
            "materials & craftsmanship",
            "dimensions & durability",
            "home aesthetic & cultural taste",
            "protective shipping & breakage control",
            "omni-channel retail & interior fit",
        ),
        kb_search_terms="home lifestyle decor retail housing urban consumer preference",
        compliance_framework="Legal Metrology MRP/dimension declarations, GST compliance, and material-safety rules",
        packaging_label_focus="dimensions, material care instructions, fragile handling icons, and MRP/origin label",
        imagery_focus="in-situ room styling photography, scale context, and artisanal material close-ups",
        supply_chain_focus="drop-tested transit packaging, volumetric freight optimization, and home-decor marketplaces",
        risk_focus="transit breakage/returns, bulky shipping costs, and taste variation across metro vs tier-2 cities",
    ),
    "healthcare_and_wellness": CategoryProfile(
        key="healthcare_and_wellness",
        label="Healthcare & Wellness",
        keywords=(
            "health",
            "wellness",
            "medical",
            "fitness",
            "supplement",
            "nutraceutical",
            "ayurveda",
            "herbal",
            "pharma",
            "diagnostic",
        ),
        key_dimensions=(
            "clinical/functional formulation",
            "regulatory classification (FSSAI/AYUSH/CDSCO)",
            "dosage & safety disclaimers",
            "practitioner & pharmacy trust",
            "evidence-backed claims",
        ),
        kb_search_terms="wellness healthcare supplement AYUSH pharmacy compliance regulation",
        compliance_framework="FSSAI Nutraceutical / AYUSH / CDSCO Medical Device & Drug advertising compliance",
        packaging_label_focus="active composition, recommended usage, cautionary warnings, batch/expiry, and statutory license",
        imagery_focus="clinical clarity, legible dosage tables, and avoidance of unapproved cure imagery",
        supply_chain_focus="pharmacy & modern-wellness distribution, moisture-barrier packaging, and batch traceability",
        risk_focus="strict medical-claim enforcement, practitioner skepticism, and regulatory approval lead times",
    ),
    "consumer_goods": CategoryProfile(
        key="consumer_goods",
        label="Consumer Goods",
        keywords=(
            "consumer",
            "household",
            "cleaning",
            "detergent",
            "toy",
            "sport",
            "stationery",
            "pet",
            "baby",
            "gift",
        ),
        key_dimensions=(
            "functional performance & materials",
            "pack value & repeat usage",
            "child/household safety standards",
            "general trade & e-commerce reach",
            "brand trust",
        ),
        kb_search_terms="consumer goods household retail distribution price sensitivity",
        compliance_framework="Legal Metrology Packaged Commodities Rules, BIS product-specific standards (e.g. toys), and GST",
        packaging_label_focus="usage safety instructions, net quantity, MRP, age/hazard icons (if applicable), and customer-care contact",
        imagery_focus="clear benefit callouts, usage icons, and clutter-free retail shelf visibility",
        supply_chain_focus="wholesaler/distributor margin structure and low-cost high-turn logistics",
        risk_focus="margin compression in price-sensitive retail and low brand switching barriers",
    ),
    "industrial_products": CategoryProfile(
        key="industrial_products",
        label="Industrial & B2B Products",
        keywords=(
            "industrial",
            "machinery",
            "packaging machine",
            "automated packaging",
            "machine",
            "automation",
            "b2b",
            "manufacturing",
            "equipment",
            "tool",
            "packaging material",
            "agro",
            "fertilizer",
            "chemical",
            "supply",
        ),
        key_dimensions=(
            "technical specifications & standards",
            "MOQ, B2B procurement & credit terms",
            "installation & technical support",
            "industrial cluster proximity",
            "total cost of ownership",
        ),
        kb_search_terms="industrial manufacturing B2B logistics clusters compliance",
        compliance_framework="BIS industrial standards, workplace/environmental safety (MSDS where applicable), and GST invoicing",
        packaging_label_focus="technical grade, batch/lot ID, safety handling codes, and compliance markings",
        imagery_focus="spec sheets, CAD/application diagrams, and durability proof without unverified ISO claims",
        supply_chain_focus="industrial distributor hubs, B2B spares SLA, and freight economics",
        risk_focus="long B2B sales cycles, working-capital receivables, and local service/maintenance coverage",
    ),
    "sports_and_outdoor": CategoryProfile(
        key="sports_and_outdoor",
        label="Sports & Outdoor Equipment",
        keywords=(
            "camping",
            "tent",
            "outdoor equipment",
            "outdoor",
            "trekking",
            "hiking",
            "mountaineering",
            "sports equipment",
            "camping gear",
        ),
        key_dimensions=(
            "weatherproof ratings & durability",
            "weight & portability",
            "terrain & climate suitability",
            "safety & load-testing verification",
            "specialty outdoor retail & e-commerce",
        ),
        kb_search_terms="outdoor camping trekking gear weather durability retail",
        compliance_framework="Consumer product safety testing, truthful waterproof/load claims, and statutory consumer labeling",
        packaging_label_focus="verified dimensions, weight, setup guide, care/drying instructions, and safety notices",
        imagery_focus="real terrain setup shots and honest functional feature callouts without unverified ratings",
        supply_chain_focus="specialty outdoor retailers, trekking/eco-tourism hubs, and protective e-commerce shipping",
        risk_focus="extreme monsoon/UV failure, unsupported waterproof claims, and seasonal travel demand swings",
    ),
    "educational_products": CategoryProfile(
        key="educational_products",
        label="Educational & STEM Products",
        keywords=(
            "educational product",
            "educational",
            "stem",
            "robotics",
            "learning kit",
            "science kit",
            "curriculum",
            "school kit",
        ),
        key_dimensions=(
            "curriculum alignment & age suitability",
            "student safety & electrical compliance",
            "language & teacher guide localization",
            "school vs parent direct distribution",
            "after-sales replacement parts",
        ),
        kb_search_terms="STEM education robotics school curriculum safety distribution",
        compliance_framework="Product/toy electrical safety standards, age-appropriateness labeling, and curriculum/school procurement compliance",
        packaging_label_focus="recommended age range, safety warnings, electrical specs, curriculum guide summary, and localized manual",
        imagery_focus="clear classroom/student project visuals and accurate kit component lists",
        supply_chain_focus="school lab integrators, EdTech/STEM distributors, and direct parent e-commerce",
        risk_focus="missing electrical safety marks, rigid curriculum mismatch, and unclear local teacher onboarding",
    ),
    "software_and_digital": CategoryProfile(
        key="software_and_digital",
        label="Software & Digital Products",
        keywords=(
            "saas",
            "software",
            "app",
            "mobile app",
            "digital",
            "platform",
            "ai",
            "cloud",
            "web",
            "marketplace",
            "fintech",
            "edtech",
        ),
        key_dimensions=(
            "core workflow & feature localization",
            "language & UI localization",
            "device/bandwidth compatibility",
            "subscription/monetization model",
            "data privacy & payment compliance",
        ),
        kb_search_terms="digital adoption smartphone language localization UPI fintech SaaS",
        compliance_framework="India DPDP Act privacy rules, IT Act intermediary/security obligations, UPI/RBI payment rules, and GST",
        packaging_label_focus="localized onboarding UI, regional language typography, transparent pricing/billing terms, and privacy notice",
        imagery_focus="responsive mobile UI screenshots, localized illustrations, and clear value-prop visuals",
        supply_chain_focus="app-store/cloud delivery, UPI recurring billing, and regional sales/onboarding support",
        risk_focus="low willingness to pay for subscriptions, regional language UX friction, and data-privacy compliance",
    ),
    "services": CategoryProfile(
        key="services",
        label="Services",
        keywords=(
            "service",
            "consulting",
            "education",
            "coaching",
            "training",
            "logistics",
            "hospitality",
            "repair",
            "agency",
            "subscription service",
        ),
        key_dimensions=(
            "service delivery model & SLA",
            "local staffing & language fluency",
            "unit economics & utilization",
            "customer trust & reviews",
            "local licensing & partner ecosystem",
        ),
        kb_search_terms="services urban demand labor localization customer trust",
        compliance_framework="Shops & Establishments registration, GST services rules, sector licensing, and consumer protection terms",
        packaging_label_focus="service tier brochures, localized SLAs, transparent cancellation/pricing copy",
        imagery_focus="authentic customer experience visuals, localized service guides, and clear booking CTAs",
        supply_chain_focus="city-cluster launch density, local partner training, and quality-assurance operations",
        risk_focus="inconsistent local service quality, staffing attrition, and high customer-support overhead",
    ),
    "other_products": CategoryProfile(
        key="other_products",
        label="General / Custom Product",
        keywords=(),
        key_dimensions=(
            "core product features & materials",
            "target audience & use cases",
            "regional demand & distribution fit",
            "pricing & unit economics",
            "statutory & labeling verification",
        ),
        kb_search_terms="consumer demand retail distribution pricing localization regulation",
        compliance_framework="Legal Metrology Packaged Commodities Rules, GST registration, and sector-specific statutory verification",
        packaging_label_focus="product identity, net quantity/specs, MRP, usage instructions, and manufacturer/brand contact",
        imagery_focus="clear product photography, benefit hierarchy, and culturally appropriate visual cues",
        supply_chain_focus="channel partner alignment, protective fulfillment, and regional pilot validation",
        risk_focus="unvalidated local demand, channel margin friction, and category-specific regulatory verification",
    ),
}


def resolve_category_profile(
    category: Optional[str],
    *,
    product_type: Optional[ProductType] = None,
    product_name: Optional[str] = None,
    description: Optional[str] = None,
) -> CategoryProfile:
    """Match any user-supplied or inferred category to the closest CategoryProfile.

    Weights explicit `category` heavily above `product_name` / `description` and sums
    keyword specificity so composite names like 'Wooden Coffee Table' or
    'Herbal Face Cream' route to the true domain instead of first-keyword order.
    """
    cat_text = (category or "").strip().lower()
    name_text = (product_name or "").strip().lower()
    desc_text = (description or "").strip().lower()
    text_blob = " ".join(part for part in (cat_text, name_text, desc_text) if part)

    if text_blob:
        import re

        best_profile: Optional[CategoryProfile] = None
        best_score = 0.0
        for key, profile in CATEGORY_PROFILES.items():
            if key == "other_products" or not profile.keywords:
                continue
            score = 0.0
            for kw in profile.keywords:
                pattern = re.compile(r"\b" + re.escape(kw) + r"(?:s|es)?\b")
                if cat_text and (pattern.search(cat_text) or kw in cat_text):
                    score += 6.0 + min(len(kw), 20) * 0.15
                elif name_text and pattern.search(name_text):
                    score += 3.0 + min(len(kw), 20) * 0.1
                elif desc_text and pattern.search(desc_text):
                    score += 1.2 + min(len(kw), 20) * 0.05
            if score > best_score:
                best_score = score
                best_profile = profile

        if best_profile is not None and best_score > 0.0:
            return best_profile

        # Fuzzy category matching via RapidFuzz (MIT) for partial/typo category names
        fuzzy_profile: Optional[CategoryProfile] = None
        fuzzy_score = 0.0
        for key, profile in CATEGORY_PROFILES.items():
            if key == "other_products" or not profile.keywords:
                continue
            for kw in profile.keywords:
                score = fuzz.token_set_ratio(text_blob, kw)
                if score > fuzzy_score:
                    fuzzy_score = score
                    fuzzy_profile = profile
        if fuzzy_profile is not None and fuzzy_score >= 78.0:
            return fuzzy_profile

    if product_type in (ProductType.SOFT,):
        return CATEGORY_PROFILES["software_and_digital"]

    return CATEGORY_PROFILES["other_products"]


def validate_and_resolve_category(
    category: Optional[str],
    product_type: Optional[ProductType] = None,
    *,
    product_name: Optional[str] = None,
    description: Optional[str] = None,
) -> Tuple[Optional[str], CategoryProfile]:
    """Validate against disallowed safety categories while accepting all legitimate categories."""
    if category is not None:
        cleaned = category.strip()
        if cleaned.lower() in _DISALLOWED_CATEGORIES:
            raise AgentValidationError(
                f"Product category '{category}' is outside the approved Prodapt scope."
            )
    else:
        cleaned = None

    profile = resolve_category_profile(
        cleaned,
        product_type=product_type,
        product_name=product_name,
        description=description,
    )
    resolved_label = cleaned if cleaned else profile.label
    return resolved_label, profile
