"""Product-Aware Domain Intelligence, Validation & Cross-Agent Synthesis Engine.

Provides strict 4-layer evidence separation, domain-specific constraints across all
product categories (Food, Furniture, Apparel, Electronics, Personal Care, Healthcare,
Software/SaaS, Services, Consumer Goods, Industrial, General/Uncertain), domain-aware
external research query facets, structured distribution channel evaluation, and
cross-agent recommendation validation so every output is product-relevant, honest,
and free of cross-domain boilerplate or forced modifications.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..models.product import ProductType
from .geography_service import (
    get_country_regulatory_context,
    infer_target_country,
    resolve_local_currency,
)


NO_MODIFICATION_STATEMENT = (
    "No product modification is currently justified by the available evidence."
)

# Normalized suitability vocabulary (replaces ambiguous "CANDIDATE")
SUITABILITY_RECOMMENDED = "RECOMMENDED"
SUITABILITY_CONDITIONAL = "CONDITIONAL"
SUITABILITY_NOT_RECOMMENDED = "NOT_RECOMMENDED"

# Action disposition vocabulary for business decision grouping
DISPOSITION_CHANGE = "CHANGE_RECOMMENDED"
DISPOSITION_OPTIONAL = "OPTIONAL_NEEDS_VALIDATION"
DISPOSITION_KEEP = "KEEP_AS_IS"
DISPOSITION_NOT_RECOMMENDED = "NOT_RECOMMENDED"


@dataclass(frozen=True)
class ChannelTemplate:
    """Domain-tailored distribution channel evaluation blueprint."""

    channel: str
    suitability: str
    disposition: str
    priority: str
    why_fit: str
    what_to_do: str
    product_relevance: str
    implementation_steps: Tuple[str, ...]
    expected_value: str
    operational_requirements: Tuple[str, ...]
    risks_and_tradeoffs: Tuple[str, ...]


@dataclass(frozen=True)
class DomainRuleSet:
    """Category and subdomain constraints governing research and recommendations."""

    domain_key: str
    category_key: str
    domain_label: str
    is_uncertain: bool
    research_facets: Tuple[str, ...]
    disallowed_cross_domain_patterns: Tuple[str, ...]
    channel_templates: Tuple[ChannelTemplate, ...]
    core_strengths_hint: str
    unnecessary_change_guardrail: str


def _make_domain_rules() -> Dict[str, DomainRuleSet]:
    return {
        "food_and_beverages": DomainRuleSet(
            domain_key="food_and_beverages",
            category_key="food_and_beverages",
            domain_label="Food & Beverages",
            is_uncertain=False,
            research_facets=(
                "FSSAI packaged food labeling rules",
                "regional taste dietary preference",
                "kirana modern trade quick commerce distribution",
                "shelf life moisture barrier packaging",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:bis\s+crs|voltage|room\s+dimensions|seat\s+height|saas|api\s+integration|software\s+onboarding|warranty\s+service\s+center|wood\s+joinery|termite)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Food and everyday consumables achieve repeat purchase density through neighborhood kirana and specialty grocers once MRP and small/trial SKUs match local price points.",
                    what_to_do="Pilot direct-to-retail or sub-distributor placement across 20-40 high-footfall neighborhood grocers in the target city before state-wide expansion.",
                    product_relevance="Packaged food & beverage items benefit from frequent weekly replenishment and accessible counter visibility.",
                    implementation_steps=(
                        "Prepare FSSAI-compliant pack labels with regional script highlights where required.",
                        "Create a compact trial or entry SKU sized to impulse price brackets.",
                        "Appoint a local stockist covering 20-40 target kirana stores with 15-day reorder tracking.",
                    ),
                    expected_value="Validates repeat consumer pull and retail velocity at lower fixed commitment than national chains.",
                    operational_requirements=(
                        "FSSAI-compliant labeling & batch/expiry printing",
                        "Distributor trade margin structure (typically 8-12% distributor, 15-20% retailer to be confirmed locally)",
                        "FIFO shelf-life rotation and transit moisture protection",
                    ),
                    risks_and_tradeoffs=(
                        "Credit cycle exposure and stock expiry write-offs if sell-through lags.",
                        "Shelf space competition against established regional brands.",
                    ),
                ),
                ChannelTemplate(
                    channel="modern_trade",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Supermarkets and regional hypermarkets build brand credibility for specialty or health-positioned food, provided slotting fees and steady supply can be absorbed.",
                    what_to_do="Enter regional modern trade supermarkets selectively after pilot velocity is proven, negotiating trial end-caps without excessive fixed listing fees.",
                    product_relevance="Clear ingredient story, dietary positioning, and clean front-of-pack branding perform well on organized supermarket shelves.",
                    implementation_steps=(
                        "Validate unit margin headroom for modern-trade retailer margins and promotional schemes.",
                        "Target 1-2 regional supermarket chains instead of pan-India chains during pilot.",
                        "Schedule weekend in-store tasting demos with non-medical, FSSAI-safe messaging.",
                    ),
                    expected_value="Stronger brand discovery among urban family shoppers once margins accommodate chain terms.",
                    operational_requirements=(
                        "EAN-13 barcodes and consistent carton case-pack specifications",
                        "Guaranteed minimum remaining shelf life at warehouse delivery (often 60-75%)",
                    ),
                    risks_and_tradeoffs=(
                        "High listing/slotting fees, long payment cycles, and penalty deductions on short-shipments.",
                    ),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Online marketplaces, quick-commerce clusters, and direct brand storefronts capture niche dietary demand across metro neighborhoods without wide physical distribution.",
                    what_to_do="Launch curated combo/trial packs on regional e-commerce/quick-commerce dark stores in high-density pin codes with moisture-proof shipper packs.",
                    product_relevance="Light-to-medium weight shelf-stable food ships economically in multi-pack bundles.",
                    implementation_steps=(
                        "Configure multi-unit bundles to protect contribution margin above shipping and marketplace fees.",
                        "Set up product pages with accurate ingredient lists, allergen notes, and FSSAI license display.",
                        "Test regional pin codes for delivery TAT and repeat subscription interest.",
                    ),
                    expected_value="Fastest direct feedback loop on repeat demand and customer reviews across urban pockets.",
                    operational_requirements=(
                        "FSSAI e-commerce seller compliance & GST registration",
                        "Crush- and moisture-resistant outer courier packaging",
                    ),
                    risks_and_tradeoffs=(
                        "Customer acquisition and marketplace commission costs can erode margins on single low-MRP packs.",
                    ),
                ),
                ChannelTemplate(
                    channel="wholesale_distributor",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="LOW",
                    why_fit="Wholesale hubs drive volume only after pull demand exists; unbranded or new specialty products often stagnate in price-driven wholesale mandis.",
                    what_to_do="Defer open wholesale until local retailer pull is established in at least one city cluster, or restrict wholesale to vetted HoReCa bulk packs if relevant.",
                    product_relevance="Works mainly for commodity staples or proven high-velocity snack lines.",
                    implementation_steps=(
                        "Collect baseline repeat-order data from pilot retail stores first.",
                        "If B2B/HoReCa demand exists, create separate bulk-pack economics.",
                    ),
                    expected_value="Volume scaling once brand awareness prevents pure price undercutting.",
                    operational_requirements=(
                        "Minimum order quantity (MOQ) tiers and anti-dumping territory pricing rules",
                    ),
                    risks_and_tradeoffs=(
                        "Loss of retail price control and parallel channel undercutting.",
                    ),
                ),
            ),
            core_strengths_hint="Core recipe, dietary authenticity, and verified ingredients should be kept intact unless regional compliance or taste data directly conflicts.",
            unnecessary_change_guardrail="Do not reformulate authentic product taste or ingredients if regional consumers in the target market value the authentic specialty profile; adjust pack language/sizing only where validated.",
        ),
        "furniture": DomainRuleSet(
            domain_key="furniture",
            category_key="home_and_lifestyle",
            domain_label="Furniture & Bulky Home Furnishings",
            is_uncertain=False,
            research_facets=(
                "urban apartment dimensions delivery assembly furniture",
                "humidity termite wood upholstery durability India",
                "furniture experience center omnichannel warranty market",
                "interior designer B2B office furniture procurement",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|allergen|veg/non-veg|shelf[\s-]life\s+rotation|kirana|food\s+safety|cold[\s-]chain|edible|spice|flavor\s+profile|cosmetic|cdsco|sachet|pouch\s+size)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="experience_center_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Higher-ticket furniture relies heavily on tactile touch-and-feel validation (seating posture, upholstery fabric, wood grain, joinery quality) before purchase.",
                    what_to_do="Partner with 2-4 established multi-brand furniture showrooms or open a compact city experience studio displaying core SKUs with fabric/wood swatch boards.",
                    product_relevance="Allows buyers to verify comfort, finish quality, and compact room footprint firsthand.",
                    implementation_steps=(
                        "Place flagship display pieces alongside finish swatches and exact L x W x H room-fit cards.",
                        "Train showroom staff on structural warranty, material care, and doorway/elevator clearance checks.",
                        "Provide clear made-to-order vs ready-stock lead times.",
                    ),
                    expected_value="Significantly higher conversion rates and lower return rates on bulky high-AOV furniture.",
                    operational_requirements=(
                        "Display stock financing/consignment agreement with showroom partner",
                        "Local white-glove last-mile delivery and assembly crew",
                        "Transparent warranty & carpenter service SLA",
                    ),
                    risks_and_tradeoffs=(
                        "Showroom floor rent/commission (often high per sq ft) and display capital lock-up.",
                    ),
                ),
                ChannelTemplate(
                    channel="omnichannel_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Digital discovery combined with scheduled white-glove delivery and local assembly lets buyers compare room dimensions and custom finishes online before ordering.",
                    what_to_do="Enable regional D2C ordering with flat-pack or modular assembly support, AR/dimension guides for urban apartments, and guaranteed local delivery/installation.",
                    product_relevance="Modular, ergonomic, and compact-doorway-friendly designs reduce damage and elevator-fit rejections.",
                    implementation_steps=(
                        "Publish doorway clearance, weight, material care, and assembly time on every product page.",
                        "Contract regional furniture logistics partners trained in blank-wrapped transit and home assembly.",
                        "Offer sample fabric/finish swatch dispatch before full order confirmation.",
                    ),
                    expected_value="Scales urban demand across neighborhoods without needing multiple physical showrooms.",
                    operational_requirements=(
                        "Edge-protected multi-layer transit packaging and drop-tested hardware kits",
                        "Reverse-logistics policy for transit damage vs buyer remorse",
                    ),
                    risks_and_tradeoffs=(
                        "High volumetric freight cost and costly return handling if dimensions mismatch buyer spaces.",
                    ),
                ),
                ChannelTemplate(
                    channel="b2b_interior_office",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Interior architects, commercial offices, and turnkey builders drive multi-unit repeat orders when catalog CAD specs, GST invoicing, and batch delivery timelines are standardized.",
                    what_to_do="Build a trade specification sheet and outreach program targeting local interior designers, coworking operators, and commercial fit-out contractors.",
                    product_relevance="Consistent ergonomics, finish customization, and commercial warranty terms unlock institutional orders.",
                    implementation_steps=(
                        "Prepare downloadable spec sheets (dimensions, load rating, finish options, GST terms).",
                        "Run targeted outreach to 15-25 active design studios in the target metro.",
                    ),
                    expected_value="Larger average order sizes with predictable batch scheduling.",
                    operational_requirements=(
                        "Standardized B2B credit/milestone billing and GST invoice compliance",
                        "Capacity commitment for multi-unit batch delivery",
                    ),
                    risks_and_tradeoffs=(
                        "Longer project procurement cycles and milestone payment delays.",
                    ),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="Neighborhood kirana/general grocery stores and 10-minute quick-commerce apps cannot stock, display, or deliver bulky furniture safely.",
                    what_to_do="Skip mass convenience shops and quick-delivery apps; invest exclusively in furniture showrooms, home-living retail, D2C assembly delivery, or B2B trade.",
                    product_relevance="Physical dimensions, weight, assembly needs, and consultative buying do not match general convenience retail.",
                    implementation_steps=(
                        "Exclude convenience retail distributors from channel outreach plans.",
                    ),
                    expected_value="Prevents wasted channel outreach and logistics mismatches.",
                    operational_requirements=("None — channel intentionally excluded.",),
                    risks_and_tradeoffs=("Attempting convenience retail wastes budget with zero conversion viability.",),
                ),
            ),
            core_strengths_hint="Preserve proven structural ergonomics, core timber/frame engineering, and hallmark craft finishes unless coastal humidity or apartment sizing evidence demands targeted protection.",
            unnecessary_change_guardrail="Do not suggest changing solid structural build or aesthetic identity unless regional humidity/apartment access/price-tier evidence requires knockdown modularity or moisture sealing.",
        ),
        "handcrafted_art_and_decor": DomainRuleSet(
            domain_key="handcrafted_art_and_decor",
            category_key="home_and_lifestyle",
            domain_label="Handcrafted Art, Sculpture & Cultural Decor",
            is_uncertain=False,
            research_facets=(
                "imported handicrafts decorative art gallery collectors interior design demand",
                "fragile sculpture ceramic crating customs CITES timber import",
                "cultural decor specialty retail gift boutiques",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|veg/non-veg|allergen|dietary|spice\s+level|flavor\s+profile|edible|cold[\s-]chain|saas\s+onboarding|cdsco\s+cosmetic)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="art_galleries_and_design_studios",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Collectors, boutique hotels, and residential interior architects buy handcrafted cultural sculptures and ceramic art for provenance, material authenticity, and statement styling.",
                    what_to_do="Pitch curated imported or locally adapted pieces to architectural interior studios, luxury decor showrooms, and specialty craft galleries.",
                    product_relevance="Preserves artisan carving, natural marble/stone/wood or ceramic storytelling and supports premium gift/collector positioning.",
                    implementation_steps=(
                        "Prepare provenance story sheets detailing craftsmanship, exact dimensions, weight, and origin materials.",
                        "Provide sample finish tiles/carving photos and secure climate-aware fragile crating terms.",
                        "Test consignment placement in 3-5 urban galleries or interior design studios.",
                    ),
                    expected_value="Captures high-value collector and interior-project buyers without mass-market price erosion.",
                    operational_requirements=(
                        "Shock-absorbing double-walled export crating & breakage insurance",
                        "Customs HSN classification & CITES/origin declaration (if natural wood species apply)",
                    ),
                    risks_and_tradeoffs=("High international freight/breakage ratio on heavy stone/ceramic items and slower gallery inventory turns.",),
                ),
                ChannelTemplate(
                    channel="specialty_home_and_gift_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="MEDIUM",
                    why_fit="Curated cultural decor boutiques and upscale department-store home galleries convert gifting and interior accent buyers.",
                    what_to_do="Offer compact tabletop pieces or decorative collections suited to gifting price brackets alongside clear care cards.",
                    product_relevance="Smaller handcrafted figurines or vases broaden gifting accessibility without altering flagship collector carvings.",
                    implementation_steps=(
                        "Segment hero gallery sculptures from gift-sized decorative accents.",
                        "Localize care/authenticity cards in target market language(s).",
                    ),
                    expected_value="Diversifies revenue with higher gifting turnover alongside centerpiece sales.",
                    operational_requirements=("Protective gift boxing and statutory origin/material labeling",),
                    risks_and_tradeoffs=("Breakage losses if packaging is built only for domestic shipping.",),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Curated digital art/decor storefronts work when reinforced packaging economics and clear close-up craftsmanship visuals offset fragile freight cost.",
                    what_to_do="Test online sales first with lighter tabletop pieces and insured courier tiers before shipping heavy stone statues D2C.",
                    product_relevance="High-resolution craftsmanship photography and authenticity certificates build remote collector confidence.",
                    implementation_steps=("Run small-batch drop tests for lighter fragile units before expanding online freight.",),
                    expected_value="Reaches dispersed cultural collectors directly without physical showroom rent.",
                    operational_requirements=("Drop-tested foam-in-place cartons and pre-cleared import customs",),
                    risks_and_tradeoffs=("Volumetric air/courier charges on dense stone or fragile ceramics compress unit margin.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="General convenience/grocery stores lack aesthetic curation, fragile handling, and buyer intent for fine cultural sculptures or ceramic decor.",
                    what_to_do="Avoid mass general retail and convenience stores; focus strictly on design studios, specialty decor boutiques, and collector channels.",
                    product_relevance="Artistic craftsmanship and collector positioning conflict with everyday convenience counters.",
                    implementation_steps=("Exclude FMCG retail networks from channel plans.",),
                    expected_value="Protects brand prestige and prevents transit damage.",
                    operational_requirements=("None — channel intentionally excluded.",),
                    risks_and_tradeoffs=("Zero collector alignment and high breakage risk.",),
                ),
            ),
            core_strengths_hint="Retain authentic traditional craftsmanship and cultural heritage artistry as a distinct collector offering.",
            unnecessary_change_guardrail="Do not erase authentic origin identity or force religious/cultural themes unless market evidence justifies a separate localized collection alongside the original.",
        ),
        "sports_and_outdoor": DomainRuleSet(
            domain_key="sports_and_outdoor",
            category_key="sports_and_outdoor",
            domain_label="Sports & Outdoor Camping Equipment",
            is_uncertain=False,
            research_facets=(
                "camping outdoor trekking equipment demand monsoon weather",
                "specialty outdoor retail adventure gear distribution",
                "waterproof UV durability product safety testing outdoor gear",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|veg/non-veg|edible|spice|cosmetic|cdsco|saas\s+onboarding|wooden\s+dining)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="specialty_outdoor_retail_and_rental",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Trekkers, adventure tour operators, and weekend campers trust specialist outdoor outfitters where seam durability, pole stability, and weight can be inspected directly.",
                    what_to_do="Partner with specialist trekking/outdoor stores and established adventure camp outfitters in regional mountain and nature gateways.",
                    product_relevance="In-person inspection builds confidence in portable lightweight tents when weather ratings need field proof.",
                    implementation_steps=(
                        "Provide clear factual weight, packed dimensions, setup steps, and honest lab-verified ratings only.",
                        "Avoid claiming unproven hydrostatic head or storm ratings until tested.",
                    ),
                    expected_value="Builds grassroots credibility among serious outdoor buyers.",
                    operational_requirements=("Replacement pole/peg spare kit & weather-drying care instructions",),
                    risks_and_tradeoffs=("Seasonal monsoons/trekking windows create lumpy demand.",),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Lightweight packed tents ship economically via specialty sporting e-commerce and D2C.",
                    what_to_do="Sell via specialty sports marketplaces and D2C with transparent setup videos and regional climate guidance.",
                    product_relevance="Low packed volume makes nationwide parcel delivery economical.",
                    implementation_steps=("Publish honest setup demos and regional weather-use notes (without unverified waterproof numbers).",),
                    expected_value="Efficient reach across emerging urban weekend-camping segments.",
                    operational_requirements=("Clear return inspection SLA and warranty spare coverage",),
                    risks_and_tradeoffs=("Negative reviews if unverified tropical rain or condensation expectations are mismanaged.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="General convenience/grocery stores do not serve technical outdoor gear buyers.",
                    what_to_do="Exclude general FMCG/grocery retail from outdoor equipment outreach.",
                    product_relevance="Technical outdoor gear requires specialty sporting advice.",
                    implementation_steps=("Focus solely on outdoor specialists, tourism operators, and e-commerce.",),
                    expected_value="Avoids dead stock in unrelated retail.",
                    operational_requirements=("None — channel excluded.",),
                    risks_and_tradeoffs=("Zero buyer overlap.",),
                ),
            ),
            core_strengths_hint="Keep lightweight portability and proven structural geometry unchanged unless local heavy-rain/UV testing shows seam or flysheet adaptation is needed.",
            unnecessary_change_guardrail="Do not fabricate hydrostatic waterproof mm or wind ratings, and do not modify tent structure before lab/field weather checks.",
        ),
        "educational_products": DomainRuleSet(
            domain_key="educational_products",
            category_key="educational_products",
            domain_label="Educational & STEM Learning Kits",
            is_uncertain=False,
            research_facets=(
                "STEM robotics education school curriculum labs demand",
                "educational toy electrical safety battery standards",
                "EdTech institutional school distribution parent D2C",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|veg/non-veg|edible|spice|cosmetic|cdsco|white[\s-]glove\s+furniture|kirana)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="schools_and_stem_institutional_partners",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Schools, robotics academies, and STEM lab integrators procure multi-kit classroom sets when curriculum alignment and teacher guides match grade standards.",
                    what_to_do="Partner with regional STEM lab integrators and pilot classroom bundles featuring localized teacher lesson plans (English + regional language guides).",
                    product_relevance="Programmable robotics kits excel when paired with structured age-graded activities.",
                    implementation_steps=(
                        "Confirm exact target age bracket, battery/electrical safety compliance, and classroom durable casing.",
                        "Map sample projects cleanly to national/regional STEM frameworks without claiming unverified official board approval.",
                    ),
                    expected_value="Unlocks multi-unit institutional orders and predictable annual school adoption.",
                    operational_requirements=("Mandatory electrical/toy safety verification, teacher onboarding guides, and spare sensor/cable kits",),
                    risks_and_tradeoffs=("Academic procurement cycles take 3-9 months and require teacher support.",),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="MEDIUM",
                    why_fit="Urban parents buy home STEM kits online when safety age tags, no-solder ease, and video tutorials are transparent.",
                    what_to_do="Offer direct starter kits online paired with step-by-step video walkthroughs and localized parent manuals.",
                    product_relevance="Reduces technical intimidation for parents supporting home STEM learning.",
                    implementation_steps=("Include clear age suitability, power/battery specs, and step-by-step visual setup.",),
                    expected_value="Captures weekend/gifting parent demand alongside slower school cycles.",
                    operational_requirements=("Safe battery packaging & responsive support guide",),
                    risks_and_tradeoffs=("High support tickets if instructions aren't beginner-friendly.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="General grocery stores cannot demonstrate programmable robotics or advise parents on curriculum/age suitability.",
                    what_to_do="Avoid general grocery retail; concentrate on STEM school partners, bookstores/educational specialists, and D2C.",
                    product_relevance="Educational robotics requires guided explanation and curriculum context.",
                    implementation_steps=("Focus outreach on educational channels.",),
                    expected_value="Preserves educational positioning.",
                    operational_requirements=("None — general convenience retail excluded.",),
                    risks_and_tradeoffs=("Zero technical support or educational fit.",),
                ),
            ),
            core_strengths_hint="Keep proven programmable hardware modules unchanged while localizing age-appropriate project guides and complying with electrical toy safety standards.",
            unnecessary_change_guardrail="Do not claim official school-board/curriculum endorsements or safety marks without verified certificates; focus adaptation on language/curriculum mapping first.",
        ),
        "home_and_lifestyle": DomainRuleSet(
            domain_key="home_and_lifestyle",
            category_key="home_and_lifestyle",
            domain_label="Home & Lifestyle",
            is_uncertain=False,
            research_facets=(
                "home decor interior lifestyle retail urban demand",
                "protective packaging breakage freight India",
                "specialty home lifestyle marketplace omnichannel",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|allergen|veg/non-veg|edible|cold[\s-]chain|flavor\s+profile|cdsco\s+cosmetic|saas)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="specialty_home_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Curated home-lifestyle boutiques and organized home centers match lifestyle browsing and gifting demand.",
                    what_to_do="Pitch curated SKU assortments to specialty home-decor stores and regional lifestyle chains in prime urban neighborhoods.",
                    product_relevance="Visual appeal, material craftsmanship, and clear care labels differentiate in boutique environments.",
                    implementation_steps=(
                        "Supply compact point-of-sale story cards highlighting material provenance and dimensions.",
                        "Start with consignment or low-MOQ starter assortments in 5-10 stores.",
                    ),
                    expected_value="Captures high-intent urban gifting and home-upgrade buyers.",
                    operational_requirements=(
                        "Drop-tested inner cushioning and Legal Metrology MRP/dimension labels",
                    ),
                    risks_and_tradeoffs=("Slow inventory turns on niche SKUs if seasonal gifting peaks are missed.",),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Lifestyle and home-living products convert strongly on social discovery and curated D2C storefronts supported by room-styling visuals.",
                    what_to_do="Sell via brand D2C and home-vertical marketplaces with room-scale imagery and protective carton packaging.",
                    product_relevance="High-resolution room context photos help buyers judge fit and color tones.",
                    implementation_steps=(
                        "Add dimensional overlays and care instructions to product listings.",
                        "Validate drop-test packaging on high-risk fragility SKUs before scaling shipping.",
                    ),
                    expected_value="Efficient pan-urban reach without heavy offline inventory lock-up.",
                    operational_requirements=("Transit damage replacement SLA and volumetric shipping pricing",),
                    risks_and_tradeoffs=("Transit breakage returns eat directly into unit margin.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="Everyday kirana stores optimize for fast-moving daily essentials rather than discretionary home decor.",
                    what_to_do="Skip general kirana retail and focus on specialty home outlets, gifting boutiques, and digital marketplaces.",
                    product_relevance="Discretionary lifestyle purchase cadence does not fit neighborhood grocery counters.",
                    implementation_steps=("Allocate field effort to specialty lifestyle stores instead.",),
                    expected_value="Avoids misaligned shelf placement.",
                    operational_requirements=("None — channel deprioritized.",),
                    risks_and_tradeoffs=("Dead stock in non-discretionary convenience stores.",),
                ),
            ),
            core_strengths_hint="Keep distinctive artisanal aesthetic and material finish intact when aligned with urban decor preferences.",
            unnecessary_change_guardrail="Only recommend packaging reinforcement or size labeling additions if breakage/dimension clarity is missing; preserve core design language.",
        ),
        "clothing_and_fashion": DomainRuleSet(
            domain_key="clothing_and_fashion",
            category_key="clothing_and_fashion",
            domain_label="Clothing & Fashion Apparel",
            is_uncertain=False,
            research_facets=(
                "apparel sizing fit regional climate fabric India",
                "fashion marketplace returns MBO retail distribution",
                "Legal Metrology garment MRP wash care labeling",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|veg/non-veg|allergen|shelf[\s-]life\s+expiry|edible|cold[\s-]chain|bis\s+crs\s+voltage|saas|white[\s-]glove\s+furniture)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="fashion_marketplaces_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Apparel shoppers compare fabric GSM, fit charts, and regional styling reviews heavily on fashion marketplaces and mobile D2C stores.",
                    what_to_do="Launch core sizes on fashion-focused marketplaces and mobile D2C with localized size-fit guidance and climate-suitable fabric callouts.",
                    product_relevance="Cotton weight, breathability, and accurate shoulder/chest measurements reduce sizing return rates.",
                    implementation_steps=(
                        "Standardize chest/length/fit guides with clear height-weight model references.",
                        "Ensure Legal Metrology MRP, fiber composition, and wash-care labels are stitched/printed cleanly.",
                        "Start regional ad sets tailored to climate (humid coastal vs cooler winters).",
                    ),
                    expected_value="Broad regional reach with real-time size-ratio demand visibility.",
                    operational_requirements=(
                        "Size-wise inventory planning (M/L/XL ratio optimization)",
                        "Reverse-pickup quality inspection workflow",
                    ),
                    risks_and_tradeoffs=("Elevated size-related returns and high marketplace commission tiers.",),
                ),
                ChannelTemplate(
                    channel="multi_brand_apparel_retail",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Multi-brand garment outlets (MBOs) drive festive and regional try-on conversion when price point and retailer margins match local tier.",
                    what_to_do="Onboard select MBOs in high-footfall shopping streets for seasonal festive/summer collections once sell-through benchmarks are verified.",
                    product_relevance="Touch-and-try reduces uncertainty around fabric handfeel and drape.",
                    implementation_steps=(
                        "Provide compact size-set starter assortments with exchange support for slow sizes.",
                    ),
                    expected_value="Captures offline family shoppers ahead of festive seasons.",
                    operational_requirements=("Hangtags, polybag sizing stickers, and seasonal replenishment SLAs",),
                    risks_and_tradeoffs=("Slow stock liquidation risk after seasonal peaks.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="General grocery/kirana stores lack try-on facilities, sizing assortment depth, and fashion merchandising.",
                    what_to_do="Exclude general grocery retail from fashion distribution plans.",
                    product_relevance="Apparel needs size selection and visual merchandising.",
                    implementation_steps=("Focus field partnerships on MBOs and fashion e-commerce.",),
                    expected_value="Preserves brand equity and prevents unsold mismatched inventory.",
                    operational_requirements=("None — channel excluded.",),
                    risks_and_tradeoffs=("Brand dilution and zero merchandising fit.",),
                ),
            ),
            core_strengths_hint="Keep proven fabric composition, stitch quality, and core cut unchanged when aligned with regional climate.",
            unnecessary_change_guardrail="Do not recommend altering garment fabric or cut if breathability/climate fit is already suitable for target markets; limit changes to size-chart clarity or care labeling gaps.",
        ),
        "electronics": DomainRuleSet(
            domain_key="electronics",
            category_key="electronics",
            domain_label="Electronics & Home Appliances",
            is_uncertain=False,
            research_facets=(
                "BIS certification installation after sales service electronics India",
                "water TDS voltage power suitability regional India",
                "appliance dealer warranty AMC omnichannel distribution",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|veg/non-veg|allergen|dietary|spice\s+level|flavor\s+adaptation|cold[\s-]chain\s+food|sachet\s+pouch)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="authorized_appliance_dealers",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Appliances and electronics requiring installation, local TDS/voltage matching, or warranty confidence depend on trusted local electronics dealers and service-backed retail.",
                    what_to_do="Appoint authorized regional electronics/appliance dealers paired with certified installation and 24-48h service technicians before scaling volume.",
                    product_relevance="Buyers validate filtration/performance specs, spare filter/part availability, and warranty responsiveness before committing.",
                    implementation_steps=(
                        "Verify BIS/safety marks, electrical ratings, and Legal Metrology declarations on box and warranty card.",
                        "Establish local spare-parts inventory and technician onboarding in target cities prior to dealer stock-in.",
                        "Equip dealers with live specification comparison sheets (e.g., operating range, annual maintenance cost).",
                    ),
                    expected_value="High buyer trust and minimized warranty friction during city rollout.",
                    operational_requirements=(
                        "Technician installation SLA & spare-parts buffer stock",
                        "Serialized warranty registration workflow & GST invoicing",
                    ),
                    risks_and_tradeoffs=("After-sales service failures rapidly damage dealer advocacy and online ratings.",),
                ),
                ChannelTemplate(
                    channel="ecommerce_with_installation",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Marketplaces and brand D2C capture high research-driven demand when bundled with scheduled home installation.",
                    what_to_do="List on major electronics marketplaces and D2C with explicit regional pin-code installation coverage and verified technical Q&A.",
                    product_relevance="Transparent spec tables, AMC plans, and power/water compatibility notes prevent buyer confusion.",
                    implementation_steps=(
                        "Restrict serviceable pin codes strictly to areas where installation technicians are active.",
                        "Include QR-code setup/service booking card inside shock-resistant outer packaging.",
                    ),
                    expected_value="Scales demand efficiently across metro and Tier-1 service clusters.",
                    operational_requirements=(
                        "Shock-tested transit carton & DOA replacement policy",
                        "Automated post-delivery technician scheduling integration",
                    ),
                    risks_and_tradeoffs=("Returns surge sharply if installation visits are delayed beyond 48 hours.",),
                ),
                ChannelTemplate(
                    channel="b2b_commercial_channel",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Offices, clinics, and commercial facilities offer recurring AMC revenue if commercial capacity specs and SLA contracts exist.",
                    what_to_do="Evaluate commercial B2B accounts selectively after residential installation reliability is proven.",
                    product_relevance="High-duty reliability and filter/maintenance contracts drive lifetime value.",
                    implementation_steps=("Prepare commercial warranty/AMC pricing tiers.",),
                    expected_value="Predictable recurring AMC maintenance revenue.",
                    operational_requirements=("Commercial AMC billing and SLA response guarantee",),
                    risks_and_tradeoffs=("Longer B2B tender/credit terms.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="General kirana/grocery counters cannot explain technical specs, support installation, or handle high-ticket appliance inventory.",
                    what_to_do="Do not distribute through general grocery/kirana retail; restrict physical presence to appliance/electronics dealers.",
                    product_relevance="Consultative purchase and service warranty needs require electronics retail specialists.",
                    implementation_steps=("Exclude FMCG retail networks from distribution outreach.",),
                    expected_value="Prevents channel mismatch and support breakdowns.",
                    operational_requirements=("None — channel excluded.",),
                    risks_and_tradeoffs=("Stock damage and lack of product demonstration capability.",),
                ),
            ),
            core_strengths_hint="Keep core hardware engineering and certified electrical/filtration specifications intact unless regional voltage/water/compliance constraints require pre-filtration or adapter changes.",
            unnecessary_change_guardrail="Do not propose redesigning core electronics hardware when current specs already meet target city operating conditions; limit recommendations to compliance labeling, service-center coverage, or bundled accessories if needed.",
        ),
        "beauty_and_personal_care": DomainRuleSet(
            domain_key="beauty_and_personal_care",
            category_key="beauty_and_personal_care",
            domain_label="Beauty & Personal Care",
            is_uncertain=False,
            research_facets=(
                "CDSCO cosmetics rules skincare labeling India",
                "humid dry skin climate personal care preference",
                "beauty specialty retail pharmacy D2C India",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai\s+veg|edible|spice|recipe|bis\s+crs\s+voltage|saas\s+onboarding|white[\s-]glove\s+furniture)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="online_d2c_beauty",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Beauty & skincare consumers research INCI ingredient transparency, dermatological usage instructions, and verified peer reviews online before first purchase.",
                    what_to_do="Launch via D2C and specialist beauty marketplaces with climate-suitability notes (e.g., light non-greasy use for humid regions) and travel/trial packs.",
                    product_relevance="Clear ingredient benefits without prohibited medical cure claims build buyer trust.",
                    implementation_steps=(
                        "Audit pack and listing copy against CDSCO cosmetic rules to remove therapeutic cure phrasing.",
                        "Provide full INCI/ingredient disclosure, patch-test note, and batch/expiry clarity.",
                        "Introduce an accessible trial/travel pack to lower first-purchase hesitation.",
                    ),
                    expected_value="Builds verified reviews and lower-risk repeat buyer cohorts.",
                    operational_requirements=(
                        "Leak-proof induction sealing & heat-stable storage",
                        "CDSCO Cosmetic license & Legal Metrology MRP/net volume declarations",
                    ),
                    risks_and_tradeoffs=("High digital acquisition cost if repeat purchase cycle is not structured.",),
                ),
                ChannelTemplate(
                    channel="pharmacy_and_beauty_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Modern pharmacies, beauty chains, and personal-care counters lend strong safety credibility for herbal/functional skincare.",
                    what_to_do="Target modern wellness pharmacies and curated beauty stores in urban catchments using clean ingredient counter cards.",
                    product_relevance="Herbal or functional skincare gains trust in pharmacy-adjacent retail environments.",
                    implementation_steps=(
                        "Supply shelf talkers highlighting key verified ingredients and usage routine without unverified medical claims.",
                    ),
                    expected_value="Reaches trust-oriented repeat skincare shoppers.",
                    operational_requirements=("Batch traceability, clean MRP/expiry legibility, and leak-proof secondary cartons",),
                    risks_and_tradeoffs=("Retail promoter incentives often required for new skincare brands.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="LOW",
                    why_fit="Mass kirana retail only works for personal care at low-ticket mass price points (sachets/entry soaps); premium creams rarely turn quickly on general grocery counters.",
                    what_to_do="Defer general kirana expansion unless an entry price/sachet SKU is specifically validated.",
                    product_relevance="Matches mass-priced replenishment only.",
                    implementation_steps=("Evaluate entry SKU unit margin before considering general trade.",),
                    expected_value="Expands reach only for proven mass-price formats.",
                    operational_requirements=("Low unit-price sachet economics",),
                    risks_and_tradeoffs=("Slow inventory movement on mid/premium creams.",),
                ),
            ),
            core_strengths_hint="Preserve proven botanical/safe cosmetic formulation unless climate texture testing or CDSCO safety screening reveals an issue.",
            unnecessary_change_guardrail="Do not reformulate core ingredients if the formulation is already CDSCO-safe; focus adaptations on compliant claim wording, pack climate sealing, and regional education.",
        ),
        "healthcare_and_wellness": DomainRuleSet(
            domain_key="healthcare_and_wellness",
            category_key="healthcare_and_wellness",
            domain_label="Healthcare & Wellness",
            is_uncertain=False,
            research_facets=(
                "FSSAI nutraceutical AYUSH CDSCO compliance India",
                "pharmacy wellness distribution compliance review",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:bis\s+crs\s+voltage|wood\s+joinery|saas\s+onboarding|white[\s-]glove\s+furniture)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="pharmacy_and_wellness_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Wellness and health products require pharmacist/wellness-counter credibility and strict dosage/license transparency.",
                    what_to_do="Prioritize modern pharmacies and licensed wellness stores after regulatory classification (FSSAI/AYUSH/CDSCO) is confirmed.",
                    product_relevance="Statutory license visibility and conservative usage guidance are essential.",
                    implementation_steps=(
                        "Confirm regulatory category and strip any prohibited disease-cure wording.",
                        "Provide pharmacist information sheets backed strictly by approved label claims.",
                    ),
                    expected_value="Compliant, high-trust retail distribution.",
                    operational_requirements=("Statutory license, batch/expiry tracking, moisture-barrier packaging",),
                    risks_and_tradeoffs=("Strict regulatory enforcement against unsubstantiated therapeutic wording.",),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Direct digital sales build repeat subscriptions once statutory licenses and compliant copy are verified.",
                    what_to_do="Enable D2C after compliance clearance, emphasizing verified composition and usage disclaimers.",
                    product_relevance="Supports repeat refill cadence.",
                    implementation_steps=("Lock ad/marketplace copy behind compliance approval.",),
                    expected_value="Higher retention via structured refill reminders.",
                    operational_requirements=("Tamper-evident packaging and compliant ad creatives",),
                    risks_and_tradeoffs=("Marketplace ad rejections if wellness claims trigger health policies.",),
                ),
            ),
            core_strengths_hint="Preserve verified active formulation while enforcing strict statutory claim hygiene.",
            unnecessary_change_guardrail="Do not alter verified formulation without clinical/regulatory rationale; prioritize compliance verification and claim accuracy.",
        ),
        "software_and_digital": DomainRuleSet(
            domain_key="software_and_digital",
            category_key="software_and_digital",
            domain_label="Software & Digital / SaaS",
            is_uncertain=False,
            research_facets=(
                "India SME SaaS adoption GST UPI invoicing localization",
                "regional B2B software onboarding sales channels India",
                "DPDP data privacy compliance cloud software India",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|shelf[\s-]life|packaging\s+pouch|sachet|carton|drop[\s-]tested|kirana\s+shelf|supermarket|warehouse\s+delivery|courier|mrp\s+sticker|veg/non-veg|cold[\s-]chain|white[\s-]glove)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="product_led_d2c_web",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Self-serve web trial, transparent INR subscription tiers, and UPI/GST-ready billing convert Indian SMB and tech-savvy buyers rapidly.",
                    what_to_do="Launch localized landing flows and self-serve onboarding with UPI/auto-pay billing, GST invoice generation, and WhatsApp/email onboarding prompts.",
                    product_relevance="Removes friction for busy SME owners testing workflow software on mobile or desktop.",
                    implementation_steps=(
                        "Add transparent monthly/annual INR plans with automatic GST invoicing.",
                        "Provide localized regional-language help guides, short video walkthroughs, and GST/UPI workflows.",
                        "Instrument trial-to-paid activation drop-offs during the first 7 days.",
                    ),
                    expected_value="Low marginal distribution cost and measurable funnel conversion.",
                    operational_requirements=(
                        "DPDP data-privacy notice and transparent subscription cancellation flow",
                        "UPI/card payment gateway & automated GST invoice engine",
                    ),
                    risks_and_tradeoffs=("High trial abandonment if initial setup takes more than 10 minutes without guided templates.",),
                ),
                ChannelTemplate(
                    channel="b2b_inside_sales_and_partners",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Regional SMBs often prefer consultative demos, local GST/accounting alignment, and trusted local CA/IT channel partners before migrating workflows.",
                    what_to_do="Pair inside-sales product demos with local chartered accountant (CA) or IT system-integrator channel partners in target commercial hubs.",
                    product_relevance="High-touch migration/data-import reassurance overcomes switching resistance.",
                    implementation_steps=(
                        "Build a partner enablement kit (demo deck, ROI checklist, commission tier).",
                        "Focus regional outreach on vertical clusters (retail, clinics, logistics, distributors).",
                    ),
                    expected_value="Higher contract sizes and significantly stronger 12-month retention.",
                    operational_requirements=("Regional sales/CS onboarding playbook and migration SLA",),
                    risks_and_tradeoffs=("Sales-assisted CAC increases if ticket size is below sustainable threshold.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="Physical grocery shelves, modern trade supermarkets, and physical wholesale distributors are inapplicable to pure cloud/SaaS software.",
                    what_to_do="Do not allocate budget to physical retail shelves or physical distributor stock; focus on digital PLG, inside sales, and B2B software resellers.",
                    product_relevance="Digital delivery requires zero physical shelf logistics.",
                    implementation_steps=("Keep distribution 100% digital and partner-assisted.",),
                    expected_value="Focuses budget cleanly on customer acquisition and onboarding.",
                    operational_requirements=("None — physical shelf retail excluded.",),
                    risks_and_tradeoffs=("Applying FMCG playbooks wastes effort on irrelevant channels.",),
                ),
            ),
            core_strengths_hint="Keep core SaaS architecture and workflow reliability intact; localize only onboarding, language support, and GST/UPI billing if missing.",
            unnecessary_change_guardrail="Do not propose physical packaging, retail shelf display, or major codebase rebuilds unless concrete missing local payment/GST/compliance capability is identified.",
        ),
        "services": DomainRuleSet(
            domain_key="services",
            category_key="services",
            domain_label="Services & Local Operations",
            is_uncertain=False,
            research_facets=(
                "local service demand staffing SLA pricing urban India",
                "partner ecosystem shops establishments GST services compliance",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai\s+veg|pouch\s+packaging|shelf[\s-]life\s+expiry|bis\s+crs\s+electronics)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="direct_booking_and_local_partners",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Services depend on neighborhood trust, transparent SLA pricing, and vetted local referral partners.",
                    what_to_do="Launch city-cluster booking with clear scope/SLA packages and local business referral partnerships before widening service radius.",
                    product_relevance="Tight cluster density keeps technician/staff travel cost viable and protects SLA quality.",
                    implementation_steps=(
                        "Define transparent service tiers, turnaround SLAs, and GST invoicing.",
                        "Pilot in 2-3 adjacent city zones before expanding citywide.",
                    ),
                    expected_value="Higher utilization rate and reliable customer reviews.",
                    operational_requirements=("Local staff vetting, Shops & Establishments compliance, QA checklists",),
                    risks_and_tradeoffs=("Inconsistent service quality if expansion outpaces staff training.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="Physical retail shelves are not applicable to intangible services without tangible pre-paid vouchers.",
                    what_to_do="Focus on direct digital booking, B2B tie-ups, and local partner referrals instead of retail stockists.",
                    product_relevance="Service fulfillment requires direct scheduling rather than physical shelf placement.",
                    implementation_steps=("Use partner referral codes instead of physical stock placement.",),
                    expected_value="Avoids irrelevant distribution outreach.",
                    operational_requirements=("None — physical shelf retail excluded.",),
                    risks_and_tradeoffs=("Wasted field sales effort.",),
                ),
            ),
            core_strengths_hint="Preserve proven core service methodology; concentrate changes on SLA clarity and cluster execution.",
            unnecessary_change_guardrail="Do not redesign the core service offering if SLA delivery and pricing already fit target customers.",
        ),
        "consumer_goods": DomainRuleSet(
            domain_key="consumer_goods",
            category_key="consumer_goods",
            domain_label="Consumer & Household Goods",
            is_uncertain=False,
            research_facets=(
                "consumer household goods retail distribution India",
                "Legal Metrology MRP packaging rules consumer goods",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai\s+edible|bis\s+crs\s+electronics\s+voltage|saas\s+api)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Household & everyday consumer items turn steadily across neighborhood general stores when priced competitively for daily replenishment.",
                    what_to_do="Pilot neighborhood general retail in dense residential catchments with clear MRP and usage labeling.",
                    product_relevance="Repeat household replacement drives steady store reorders.",
                    implementation_steps=("Verify Legal Metrology labels and pilot 20-30 local retail outlets.",),
                    expected_value="Demonstrates true repeat household pull.",
                    operational_requirements=("Distributor margin alignment & transit-safe master cartons",),
                    risks_and_tradeoffs=("Margin compression vs incumbent FMCG brands.",),
                ),
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="MEDIUM",
                    why_fit="Multi-pack bundles and subscription refills solve shipping weight economics online.",
                    what_to_do="Offer value multi-packs or combo refills online to maintain contribution margin above shipping cost.",
                    product_relevance="Higher bundle AOV protects net unit profit.",
                    implementation_steps=("Bundle 2-4 units to exceed minimum economical shipping ticket.",),
                    expected_value="Builds customer reviews alongside offline launch.",
                    operational_requirements=("Leak-proof/crush-proof e-commerce mailer packs",),
                    risks_and_tradeoffs=("High freight ratio on single low-MRP items.",),
                ),
            ),
            core_strengths_hint="Keep functional formulation/design unchanged when validated by user facts.",
            unnecessary_change_guardrail="Avoid unnecessary SKU changes when pack clarity and bundle economics solve channel entry.",
        ),
        "industrial_products": DomainRuleSet(
            domain_key="industrial_products",
            category_key="industrial_products",
            domain_label="Industrial & B2B Equipment",
            is_uncertain=False,
            research_facets=(
                "B2B industrial procurement India technical standards warranty",
                "OEM distributor spare parts industrial clusters India",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|kirana|supermarket|quick\s+commerce|veg/non-veg|sachet)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="b2b_direct_and_industrial_distributors",
                    suitability=SUITABILITY_RECOMMENDED,
                    disposition=DISPOSITION_CHANGE,
                    priority="HIGH",
                    why_fit="Industrial buyers procure via technical specifications, compliance certificates, and authorized regional B2B distributors.",
                    what_to_do="Target relevant industrial clusters via technical specification sheets, sample demos, and authorized regional B2B stockists.",
                    product_relevance="Operating tolerances, spares availability, and GST input-credit invoicing determine buyer approval.",
                    implementation_steps=(
                        "Prepare verified technical datasheet, test/safety certificates, and B2B SLA warranty terms.",
                        "Engage industrial buyers in target manufacturing hubs.",
                    ),
                    expected_value="Larger B2B purchase orders and sticky spare-parts retention.",
                    operational_requirements=("GST compliance, calibration/safety documentation, spare-part SLA",),
                    risks_and_tradeoffs=("Longer procurement qualification timelines.",),
                ),
                ChannelTemplate(
                    channel="general_retail",
                    suitability=SUITABILITY_NOT_RECOMMENDED,
                    disposition=DISPOSITION_NOT_RECOMMENDED,
                    priority="LOW",
                    why_fit="Consumer grocery/supermarket chains do not serve industrial procurement.",
                    what_to_do="Exclude B2C grocery/modern trade retail completely.",
                    product_relevance="Technical B2B buying belongs in specialized distributors and direct engineering sales.",
                    implementation_steps=("Focus outreach strictly on B2B distributors.",),
                    expected_value="Avoids zero-yield consumer channels.",
                    operational_requirements=("None — B2C retail excluded.",),
                    risks_and_tradeoffs=("Zero conversion fit.",),
                ),
            ),
            core_strengths_hint="Preserve proven technical engineering specifications.",
            unnecessary_change_guardrail="Do not change certified engineering specs without explicit buyer technical requirement.",
        ),
        "other_products": DomainRuleSet(
            domain_key="other_products",
            category_key="other_products",
            domain_label="General / Unclassified Product",
            is_uncertain=True,
            research_facets=(
                "market demand distribution channels consumer adoption India",
                "Legal Metrology compliance pricing market entry India",
            ),
            disallowed_cross_domain_patterns=(
                r"\b(?:fssai|veg/non-veg|allergen|spice\s+level|cold[\s-]chain\s+food|bis\s+crs|wood\s+joinery|cdsco)\b",
            ),
            channel_templates=(
                ChannelTemplate(
                    channel="online_d2c",
                    suitability=SUITABILITY_CONDITIONAL,
                    disposition=DISPOSITION_OPTIONAL,
                    priority="MEDIUM",
                    why_fit="Direct digital testing lets you validate product positioning and real buyer questions before locking into category-specific physical retail contracts.",
                    what_to_do="Confirm exact product category, dimensions/format, and target buyer segment first, then test demand through a targeted digital pilot.",
                    product_relevance="Applies across diverse niches while minimizing upfront physical channel commitments.",
                    implementation_steps=(
                        "Clarify missing product attributes (category, specs, pricing, fulfillment format).",
                        "Run small-scale online demand validation in the chosen target city.",
                    ),
                    expected_value="Reveals real buyer objections before larger capital commitments.",
                    operational_requirements=("Basic Legal Metrology & GST compliance once category is finalized",),
                    risks_and_tradeoffs=("Channel optimization remains broad until specific product category is confirmed.",),
                ),
            ),
            core_strengths_hint="Because the product category is still broad or uncertain, confirm core product specifics before committing to specialized modifications.",
            unnecessary_change_guardrail="Do not force category-specific product changes while core category details remain unconfirmed.",
        ),
    }


DOMAIN_RULES: Dict[str, DomainRuleSet] = _make_domain_rules()

_FURNITURE_HINTS = (
    "furniture",
    "sofa",
    "couch",
    "chair",
    "office chair",
    "ergonomic chair",
    "recliner",
    "table",
    "coffee table",
    "dining",
    "desk",
    "wardrobe",
    "cupboard",
    "cabinet",
    "bed frame",
    "mattress",
    "bookshelf",
)

_ART_AND_DECOR_HINTS = (
    "sculpture",
    "statue",
    "carving",
    "handicraft",
    "cultural art",
    "vase",
    "ceramic",
    "pottery",
    "artefact",
    "artifact",
)

_UNCERTAIN_CATEGORY_WORDS = {
    "",
    "other",
    "other product",
    "other products",
    "general",
    "general product",
    "general / custom product",
    "misc",
    "miscellaneous",
    "uncertain",
    "unknown",
    "tbd",
}


def classify_product_domain(
    *,
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    product_type: Optional[ProductType | str] = None,
    description: Optional[str] = None,
    category_profile_key: Optional[str] = None,
) -> DomainRuleSet:
    """Resolve the richest domain ruleset while respecting category-level safety."""
    blob = " ".join(
        str(x).strip().lower()
        for x in (category or "", product_name or "", description or "")
        if x and str(x).strip()
    )
    raw_cat = (category or "").strip().lower()

    # Subdomain check for handcrafted art, sculpture & ceramic decor
    if any(re.search(r"\b" + re.escape(tok) + r"(?:s)?\b", blob) for tok in _ART_AND_DECOR_HINTS):
        return DOMAIN_RULES["handcrafted_art_and_decor"]

    # Subdomain check for furniture inside home_and_lifestyle (or explicit mention)
    if any(re.search(r"\b" + re.escape(tok) + r"(?:s)?\b", blob) for tok in _FURNITURE_HINTS):
        return DOMAIN_RULES["furniture"]

    if category_profile_key and category_profile_key in DOMAIN_RULES:
        if category_profile_key == "other_products" and raw_cat not in _UNCERTAIN_CATEGORY_WORDS:
            # Check direct soft/digital fallback
            if str(product_type or "").upper() in ("SOFT", "DIGITAL"):
                return DOMAIN_RULES["software_and_digital"]
        return DOMAIN_RULES[category_profile_key]

    # Fallback heuristic if called without CategoryProfile
    from ..agents.product_profiler.categories import resolve_category_profile

    pt_enum = None
    if isinstance(product_type, ProductType):
        pt_enum = product_type
    elif isinstance(product_type, str) and product_type.strip().upper() == "SOFT":
        pt_enum = ProductType.SOFT

    prof = resolve_category_profile(
        category,
        product_type=pt_enum,
        product_name=product_name,
        description=description,
    )
    if prof.key == "home_and_lifestyle" and any(tok in blob for tok in _ART_AND_DECOR_HINTS):
        return DOMAIN_RULES["handcrafted_art_and_decor"]
    if prof.key == "home_and_lifestyle" and any(tok in blob for tok in _FURNITURE_HINTS):
        return DOMAIN_RULES["furniture"]
    return DOMAIN_RULES.get(prof.key, DOMAIN_RULES["other_products"])


def get_domain_research_dimensions(
    *,
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    product_type: Optional[ProductType | str] = None,
    description: Optional[str] = None,
    category_profile_key: Optional[str] = None,
    custom_attributes: Optional[Sequence[Dict[str, Any]]] = None,
    target_country: Optional[str] = None,
) -> List[str]:
    """Return domain- and country-specific web research query terms enriched with confirmed attributes."""
    domain = classify_product_domain(
        product_name=product_name,
        category=category,
        product_type=product_type,
        description=description,
        category_profile_key=category_profile_key,
    )
    resolved_country = infer_target_country(target_country, default="India") if target_country else None
    reg_ctx = (
        get_country_regulatory_context(resolved_country, domain.domain_key)
        if resolved_country
        else None
    )

    terms: List[str] = []
    if reg_ctx is not None:
        terms.append(reg_ctx.search_terms)
    for facet in domain.research_facets[:3]:
        cleaned = facet
        if resolved_country and resolved_country.lower() != "india":
            # Strip India-only markers when querying international markets
            for marker in ("India", "FSSAI", "CDSCO", "BIS", "DPDP", "UPI", "GST", "kirana"):
                cleaned = re.sub(r"\b" + re.escape(marker) + r"\b", "", cleaned, flags=re.IGNORECASE)
            cleaned = " ".join(cleaned.split())
        if cleaned and cleaned not in terms:
            terms.append(cleaned)
    if custom_attributes:
        for item in custom_attributes[:4]:
            if isinstance(item, dict):
                nm = str(item.get("name") or item.get("key") or "").strip()
                val = str(item.get("value") or "").strip()
                if nm and val and len(val) <= 45:
                    terms.append(f"{nm} {val}")
                elif val and len(val) <= 45:
                    terms.append(val)
    return terms


def build_layered_product_intelligence(unified_context: Dict[str, Any]) -> Dict[str, Any]:
    """Separate product intelligence strictly into the 4 clean epistemic layers."""
    confirmed_facts = dict(unified_context.get("confirmed_facts") or {})
    confirmed_custom = list(unified_context.get("confirmed_custom_attributes") or [])
    approved_extracted = dict(unified_context.get("approved_extracted_facts") or {})
    unconfirmed_extracted = dict(unified_context.get("unconfirmed_extracted_facts") or {})
    unconfirmed_custom = list(unified_context.get("unconfirmed_custom_attributes") or [])
    assets = list(unified_context.get("assets") or [])
    ext = dict(unified_context.get("external_research") or {})
    missing = list(unified_context.get("missing_information") or [])
    contradictions = list(unified_context.get("contradictions") or [])

    return {
        "confirmed_product_info": {
            "facts": confirmed_facts,
            "custom_attributes": confirmed_custom,
            "profile_status": unified_context.get("profile_status", "DRAFT"),
        },
        "extracted_product_info": {
            "approved_facts": approved_extracted,
            "unconfirmed_facts": unconfirmed_extracted,
            "unconfirmed_custom_attributes": unconfirmed_custom,
            "assets": [
                {
                    "filename": a.get("original_filename"),
                    "asset_kind": a.get("asset_kind"),
                    "role": a.get("role_or_category"),
                    "extraction_status": a.get("extraction_status"),
                    "vision_used": a.get("vision_used"),
                }
                for a in assets
                if isinstance(a, dict)
            ],
        },
        "external_market_info": {
            "status": ext.get("status", "NOT_REQUESTED"),
            "query": ext.get("query"),
            "retrieved_at": ext.get("retrieved_at"),
            "warnings": ext.get("warnings") or [],
            "sources": ext.get("results") or [],
        },
        "unknown_information": {
            "missing_fields": missing,
            "unresolved_contradictions": contradictions,
            "impacted_analyses": list(unified_context.get("impacted_analyses") or []),
        },
    }


def is_text_domain_compatible(text: str, domain: DomainRuleSet) -> bool:
    """Reject cross-domain recommendation text that violates target product domain rules."""
    if not text or not text.strip():
        return False
    lowered = text.lower()
    for pat in domain.disallowed_cross_domain_patterns:
        if re.search(pat, lowered, re.IGNORECASE):
            return False
    return True


def evaluate_distribution_channels(
    *,
    domain: DomainRuleSet,
    product_name: str,
    product_category: str,
    display_location: str,
    selling_price: Optional[float] = None,
    currency: str = "INR",
    distribution_constraints: Optional[str] = None,
    preferred_channels: Optional[Sequence[str]] = None,
    confidence_value: str = "INSUFFICIENT",
    first_chunk_id: Optional[str] = None,
    external_sources: Optional[Sequence[Dict[str, Any]]] = None,
    has_compliance_blocker: bool = False,
) -> List[Dict[str, Any]]:
    """Evaluate channels specifically for the product's actual domain and target market."""
    ext_refs: List[str] = []
    if first_chunk_id:
        ext_refs.append(str(first_chunk_id))
    for src in (external_sources or [])[:3]:
        if isinstance(src, dict):
            title = str(src.get("title") or "").strip()
            url = str(src.get("url") or "").strip()
            if title and url:
                ext_refs.append(f"{title} ({url})")
            elif url:
                ext_refs.append(url)

    templates_by_channel = {tpl.channel: tpl for tpl in domain.channel_templates}
    ordered_templates: List[ChannelTemplate] = list(domain.channel_templates)

    # Preserve explicitly requested user channels even if custom, evaluating honesty & fit
    if preferred_channels:
        pref_list = [c for c in preferred_channels if c]
        known_pref = [templates_by_channel[c] for c in pref_list if c in templates_by_channel]
        others = [t for t in domain.channel_templates if t.channel not in pref_list]
        ordered_templates = known_pref + others
        for custom_ch in pref_list:
            if custom_ch not in templates_by_channel:
                ordered_templates.append(
                    ChannelTemplate(
                        channel=custom_ch,
                        suitability=SUITABILITY_CONDITIONAL,
                        disposition=DISPOSITION_OPTIONAL,
                        priority="MEDIUM",
                        why_fit=(
                            f"Requested channel '{custom_ch.replace('_', ' ')}' may be viable for "
                            f"{domain.domain_label} in {display_location} pending margin and fulfillment validation."
                        ),
                        what_to_do=(
                            f"Validate partner availability, buyer reach, and delivery economics for "
                            f"'{custom_ch.replace('_', ' ')}' with a limited pilot for {product_name}."
                        ),
                        product_relevance=f"Evaluated against {product_category} positioning in {display_location}.",
                        implementation_steps=(
                            f"Confirm unit margin after partner fees for {custom_ch.replace('_', ' ')}.",
                            f"Run a 30-day localized pilot in {display_location} before expanding stock.",
                        ),
                        expected_value=f"Validates channel fit for {product_name} without premature stock lock-in.",
                        operational_requirements=(
                            distribution_constraints or f"Confirm channel margin and partner SLA in {display_location}.",
                        ),
                        risks_and_tradeoffs=("Partner terms and customer demand in this channel are not yet verified.",),
                    )
                )

    target_country = infer_target_country(display_location)
    reg_ctx = get_country_regulatory_context(target_country, domain.domain_key)
    local_curr = currency or resolve_local_currency(display_location, target_country=target_country)

    def _localize_copy(text: str) -> str:
        """Remove India-specific phrasing when evaluating non-India target countries."""
        if not text or target_country.lower() == "india":
            return text
        out = text
        replacements = (
            ("Indian", target_country),
            ("India", target_country),
            ("INR ", f"{local_curr} "),
            ("FSSAI", reg_ctx.primary_authority),
            ("CDSCO", reg_ctx.primary_authority),
            ("BIS/safety", f"{reg_ctx.primary_authority} safety"),
            ("BIS", reg_ctx.primary_authority),
            ("DPDP", f"{target_country} data privacy"),
            ("UPI/GST", "local digital payments & tax invoicing"),
            ("UPI/auto-pay billing, GST invoice generation", "local payment gateways & local tax-compliant invoicing"),
            ("UPI/card payment gateway & automated GST invoice engine", "local payment gateway & local tax invoicing engine"),
            ("GST invoicing", "local tax-compliant invoicing"),
            ("GST compliance", f"{target_country} tax compliance"),
            ("GST", f"{target_country} tax/VAT"),
            ("Legal Metrology", f"{target_country} labeling regulations"),
            ("kirana stores", "neighborhood convenience retailers"),
            ("kirana", "local independent grocery"),
            ("chartered accountant (CA)", "local accounting / tax"),
            ("pan-India", f"nationwide {target_country}"),
        )
        for old, new in replacements:
            out = out.replace(old, new)
        return out

    evaluated: List[Dict[str, Any]] = []
    for tpl in ordered_templates:
        suitability = tpl.suitability
        disposition = tpl.disposition
        why_recommended = _localize_copy(tpl.why_fit)
        what_to_do = _localize_copy(tpl.what_to_do)
        product_relevance = _localize_copy(tpl.product_relevance)
        impl_steps = [_localize_copy(s) for s in tpl.implementation_steps]
        expected_val = _localize_copy(tpl.expected_value)
        op_reqs = [_localize_copy(r) for r in tpl.operational_requirements]
        risks_list = [_localize_copy(rk) for rk in tpl.risks_and_tradeoffs]

        if has_compliance_blocker and suitability == SUITABILITY_RECOMMENDED:
            suitability = SUITABILITY_CONDITIONAL
            why_recommended = (
                f"{why_recommended} (Conditional on resolving pre-launch {reg_ctx.primary_authority} requirements first.)"
            )
        high_ticket_threshold = 100.0 if local_curr in ("USD", "EUR", "GBP", "AUD", "SGD", "CAD") else 5000.0
        if selling_price is not None and selling_price >= high_ticket_threshold and tpl.channel == "general_retail" and suitability == SUITABILITY_RECOMMENDED:
            suitability = SUITABILITY_CONDITIONAL
            disposition = DISPOSITION_OPTIONAL
            why_recommended = (
                f"At {local_curr} {selling_price:,.0f}, higher-ticket items rarely convert through unassisted general counters; "
                "restrict to specialized showrooms or dealers."
            )

        location_rel = (
            f"Tailored to {display_location} ({target_country}) buyer habits, {reg_ctx.primary_authority} compliance, "
            f"and {reg_ctx.retail_channel_note}."
        )
        title = (
            f"{'Prioritize' if suitability == SUITABILITY_RECOMMENDED else 'Test selectively:' if suitability == SUITABILITY_CONDITIONAL else 'Avoid'} "
            f"{tpl.channel.replace('_', ' ').title()} in {display_location}"
        )
        evaluated.append(
            {
                "channel": tpl.channel,
                "suitability": suitability,
                "reason": why_recommended,
                "estimated_operational_requirements": op_reqs,
                "benefits": [expected_val],
                "risks": risks_list,
                "evidence_references": ext_refs,
                "confidence": confidence_value,
                "human_validation_needed": True,
                # Structured 12-field business upgrade fields
                "title": title,
                "what_to_do": what_to_do,
                "why_recommended": why_recommended,
                "product_relevance": product_relevance,
                "location_relevance": location_rel,
                "implementation_guidance": impl_steps,
                "expected_value": expected_val,
                "evidence": ext_refs or [f"Grounded in {domain.domain_label} & {target_country} channel suitability rules (local partner terms unverified)."],
                "risks_and_tradeoffs": risks_list,
                "priority": tpl.priority,
                "validation_needed": (
                    f"Validate local partner margins, {reg_ctx.primary_authority} readiness, and store list in {display_location}."
                    if suitability != SUITABILITY_NOT_RECOMMENDED
                    else "Confirm exclusion aligns with your distribution plan."
                ),
                "action_disposition": disposition,
            }
        )
    return evaluated


def validate_and_synthesize_recommendations(
    *,
    domain: DomainRuleSet,
    product_name: str,
    product_category: str,
    display_location: str,
    confirmed_facts: Dict[str, Any],
    candidate_recommendations: Sequence[Dict[str, Any]],
    compliance_issues: Optional[Sequence[str]] = None,
    cultural_barriers: Optional[Sequence[str]] = None,
    risk_blockers: Optional[Sequence[str]] = None,
    product_contradictions: Optional[Sequence[Dict[str, Any]]] = None,
    has_market_conflict: bool = False,
    confidence_value: str = "INSUFFICIENT",
) -> Dict[str, Any]:
    """Validate recommendations against 10 checks, resolve conflicts, and classify dispositions.

    Returns:
      - `validated_recommendations`: deduplicated, domain-safe structured recommendations
      - `keep_unchanged`: concrete product traits/strengths to leave untouched
      - `no_modification_justified`: True when no evidence justifies modifying the core product
      - `filtered_cross_domain`: count + examples dropped for domain mismatch or unsupported claims
      - `cross_agent_conflicts`: resolved tensions detected across upstream agents
    """
    validated: List[Dict[str, Any]] = []
    seen_titles: set[str] = set()
    filtered_cross_domain: List[str] = []
    cross_agent_conflicts: List[str] = []

    has_product_mod_needed = False

    # Check if compliance or cultural barriers actually motivate a real product/label modification
    compliance_list = [str(x).strip() for x in (compliance_issues or []) if x and str(x).strip()]
    barrier_list = [str(x).strip() for x in (cultural_barriers or []) if x and str(x).strip()]
    blocker_list = [str(x).strip() for x in (risk_blockers or []) if x and str(x).strip()]
    contradiction_list = [c for c in (product_contradictions or []) if isinstance(c, dict)]

    # Detect cross-agent tensions transparently
    if compliance_list and any("creative" in c.lower() or "claim" in c.lower() for c in compliance_list):
        cross_agent_conflicts.append(
            "Creative messaging vs. Compliance screening: marketing copy must avoid unverified therapeutic, certification, or absolute claims flagged by Compliance."
        )
    if blocker_list and barrier_list:
        cross_agent_conflicts.append(
            f"Regional opportunity vs. Execution friction: cultural/seasonal demand in {display_location} requires resolving operational/risk blockers first."
        )
    if contradiction_list:
        labels = ", ".join(str(c.get("label") or c.get("field") or "attribute") for c in contradiction_list[:4])
        cross_agent_conflicts.append(
            f"Authoritative Product Context contradictions ({labels}) remain unresolved between uploaded assets/manual inputs; verify ground truth before locking pricing or compliance labels."
        )
    if has_market_conflict and (compliance_list or blocker_list):
        cross_agent_conflicts.append(
            f"Commercial speed vs. Regulatory/Research divergence in {display_location}: conflicting external sources/tariff checks require cautious phased pilot entry."
        )

    for raw in candidate_recommendations:
        if not isinstance(raw, dict):
            continue
        title = str(raw.get("title") or raw.get("description") or "").strip()
        what = str(raw.get("what_to_do") or raw.get("description") or "").strip()
        why = str(raw.get("why_recommended") or raw.get("reason") or "").strip()
        combined_text = f"{title} {what} {why}"

        # Criterion 1: Domain compatibility + unsupported medical/cert claim gate
        from ..agents.creative_modifier.agent import _detect_unsupported_claims

        if not is_text_domain_compatible(combined_text, domain) or _detect_unsupported_claims([combined_text]):
            filtered_cross_domain.append(title or what[:80])
            continue

        # Criterion 2: Deduplicate repeated points across agents
        dedup_key = re.sub(r"[^a-z0-9]+", " ", (what or title).lower()).strip()[:90]
        if not dedup_key or dedup_key in seen_titles:
            continue
        seen_titles.add(dedup_key)

        disposition = str(raw.get("action_disposition") or DISPOSITION_OPTIONAL).strip()
        category_bucket = str(raw.get("recommendation_category") or "market_entry_action").strip()

        if category_bucket == "product_modification" and disposition == DISPOSITION_CHANGE:
            has_product_mod_needed = True

        # Ensure every required structured business field is present and non-generic
        title_clean = title[:140] if title else (what[:120] or f"Action for {product_name}")
        item = {
            "title": title_clean,
            "recommendation_category": category_bucket,
            "what_to_do": what or title_clean,
            "why_recommended": why or f"Supports {domain.domain_label} fit in {display_location}.",
            "product_relevance": str(
                raw.get("product_relevance")
                or f"Applies directly to '{product_name}' ({product_category})."
            ),
            "location_relevance": str(
                raw.get("location_relevance")
                or f"Tailored to buyer expectations and operating conditions in {display_location}."
            ),
            "implementation_guidance": [
                str(s).strip()
                for s in (raw.get("implementation_guidance") or [])
                if s and str(s).strip()
            ]
            or [f"Pilot and verify results for '{product_name}' in {display_location}."],
            "expected_value": str(raw.get("expected_value") or raw.get("expected_benefit") or "Supports sustainable regional launch performance."),
            "evidence": [str(e).strip() for e in (raw.get("evidence") or raw.get("evidence_references") or []) if e and str(e).strip()],
            "risks_and_tradeoffs": [str(r).strip() for r in (raw.get("risks_and_tradeoffs") or raw.get("risks") or []) if r and str(r).strip()],
            "priority": str(raw.get("priority") or "MEDIUM"),
            "confidence": str(raw.get("confidence") or confidence_value),
            "validation_needed": str(
                raw.get("validation_needed")
                or "Review against final supplier quotes, statutory labels, and local partner feedback."
            ),
            "action_disposition": disposition,
            "suitability": str(
                raw.get("suitability")
                or (
                    SUITABILITY_NOT_RECOMMENDED
                    if disposition == DISPOSITION_NOT_RECOMMENDED
                    else SUITABILITY_RECOMMENDED
                    if disposition == DISPOSITION_CHANGE
                    else SUITABILITY_CONDITIONAL
                )
            ),
        }
        validated.append(item)

    # Identify concrete strengths/elements to KEEP UNCHANGED (never force pointless changes)
    keep_unchanged: List[str] = []
    if confirmed_facts.get("name"):
        keep_unchanged.append(
            f"Keep core product identity ('{confirmed_facts['name']}') consistent unless regional trademark screening requires otherwise."
        )
    if confirmed_facts.get("ingredients_or_materials"):
        mats = confirmed_facts["ingredients_or_materials"]
        mat_str = ", ".join(str(x) for x in mats[:4]) if isinstance(mats, list) else str(mats)
        keep_unchanged.append(
            f"Keep verified core formulation/materials ({mat_str}) unchanged; no market evidence justifies altering core composition."
        )
    if confirmed_facts.get("base_price") is not None and not compliance_list:
        curr = confirmed_facts.get("currency")
        price_str = f"{curr} {confirmed_facts['base_price']}" if curr else f"{confirmed_facts['base_price']} (source currency unverified)"
        keep_unchanged.append(
            f"Keep baseline selling price ({price_str}) as the reference anchor pending local comparable checks."
        )
    keep_unchanged.append(domain.core_strengths_hint)

    no_modification_justified = not has_product_mod_needed and not compliance_list and not barrier_list
    if no_modification_justified:
        keep_unchanged.insert(0, NO_MODIFICATION_STATEMENT)
        # Add an explicit KEEP_AS_IS structured card so the UI and Playbook surface it clearly
        validated.append(
            {
                "title": f"Keep Core Product Unchanged for {display_location}",
                "recommendation_category": "keep_unchanged",
                "what_to_do": NO_MODIFICATION_STATEMENT,
                "why_recommended": (
                    f"{domain.unnecessary_change_guardrail} Focus effort on channel execution, "
                    "clear customer communication, and local compliance hygiene instead of changing the core product."
                ),
                "product_relevance": f"Core attributes supplied for '{product_name}' already fit {domain.domain_label} expectations.",
                "location_relevance": f"No evidence indicates that {display_location} buyers reject the core offering.",
                "implementation_guidance": [
                    "Maintain existing product formulation, build, and core feature set during the initial pilot.",
                    "Track post-pilot customer feedback before considering any variant changes.",
                ],
                "expected_value": "Avoids costly, speculative product rework and speeds time-to-pilot.",
                "evidence": ["Confirmed product facts + absence of contradictory cultural or regulatory evidence."],
                "risks_and_tradeoffs": ["Monitor early customer feedback in case future localization preferences emerge."],
                "priority": "MEDIUM",
                "confidence": confidence_value,
                "validation_needed": "Re-evaluate only after collecting real pilot buyer feedback in the target city.",
                "action_disposition": DISPOSITION_KEEP,
                "suitability": SUITABILITY_RECOMMENDED,
            }
        )

    return {
        "validated_recommendations": validated,
        "keep_unchanged": keep_unchanged,
        "no_modification_justified": no_modification_justified,
        "filtered_cross_domain": filtered_cross_domain,
        "cross_agent_conflicts": cross_agent_conflicts,
    }


def build_strategy_b_adaptation_proposal(
    *,
    domain: DomainRuleSet,
    product_name: str,
    product_category: str,
    display_location: str,
    origin_country: Optional[str] = None,
    materials_or_ingredients: Optional[Sequence[str]] = None,
    selling_price: Optional[float] = None,
    currency: str = "INR",
    has_manufacturing_cost: bool = False,
) -> Dict[str, Any]:
    """Build structured Strategy B product-retention vs localization proposal without fabricating specs."""
    target_country = infer_target_country(display_location)
    reg_ctx = get_country_regulatory_context(target_country, domain.domain_key)
    local_curr = resolve_local_currency(display_location, target_country=target_country, fallback=currency)
    origin_lbl = origin_country or "home market"
    mat_summary = ", ".join(str(x) for x in (materials_or_ingredients or [])[:4]) or "materials/specifications not yet detailed"

    cost_components: List[str] = [
        f"Base manufacturing/COGS (unknown — supply per-unit production cost in {origin_lbl} or {local_curr})",
        f"Export/domestic packaging & statutory labeling conversion ({reg_ctx.primary_authority})",
        f"International freight, transit insurance & customs duties (if importing from {origin_lbl} to {target_country})",
        f"Channel/partner trade margins ({reg_ctx.retail_channel_note})",
    ]
    if domain.domain_key == "software_and_digital":
        cost_components = [
            f"Localized UI/onboarding copy & payment gateway fees ({local_curr})",
            f"Regulatory/tax compliance overhead ({reg_ctx.primary_authority})",
            "Customer acquisition & regional onboarding support cost",
        ]

    if domain.domain_key == "software_and_digital":
        price_note = (
            f"Baseline reference subscription price provided ({currency} {selling_price:,.2f}); calibrate regional pricing tiers in {local_curr} only after validating payment-gateway, localization, and tax overhead in {target_country}."
            if selling_price is not None
            else f"Subscription pricing and localization cost figures were not supplied; estimate localization, local payment gateway, and tax/privacy compliance overhead across {len(cost_components)} components in {local_curr} before setting tier pricing."
        )
    else:
        price_note = (
            f"Baseline reference price provided ({currency} {selling_price:,.2f}); no target-market selling price can be guaranteed until landed import/tax costs and verified {target_country} comparables are added."
            if selling_price is not None
            else f"Selling price and unit production cost were not supplied; calculate landed unit cost across {len(cost_components)} cost components in {local_curr} before setting target MRPs."
        )

    retain_original = (
        f"Retain the original '{product_name}' ({mat_summary}) as the authentic {origin_lbl} flagship offering where cultural/quality collectors or niche buyers value original provenance."
    )
    material_options: List[str] = []
    product_concept = (
        f"Enter {display_location} primarily via compliant labeling, channel alignment, and pilot testing without altering core '{product_name}' architecture."
    )
    design_direction = f"Keep authentic core product identity; adapt customer documentation, warranty/care cards, and {reg_ctx.labeling_focus}."
    manufacturing_implications = "No immediate tooling or core recipe rebuild justified until pilot buyer demand and compliance checks validate a secondary localized variant."
    pilot_plan = [
        f"Step 1: Verify {reg_ctx.primary_authority} requirements ({reg_ctx.framework_summary}).",
        f"Step 2: Launch a controlled pilot batch in {display_location} through {reg_ctx.retail_channel_note}.",
        "Step 3: Measure repeat inquiries, return causes, and price elasticity before committing full expansion capital.",
    ]

    dk = domain.domain_key
    if dk == "handcrafted_art_and_decor":
        retain_original = (
            f"Keep the original {origin_lbl} handcrafted line ('{product_name}' in {mat_summary}) as a distinct imported cultural-art/collector collection for galleries, hospitality, and design-studio buyers."
        )
        product_concept = (
            f"Dual-track market entry for {display_location}: (1) preserve imported {origin_lbl} heirloom sculptures/vases for collectors and interior studios; "
            f"(2) selectively test a secondary localized decor capsule or local-artisan collaboration ONLY if gallery demand validates price/freight feasibility."
        )
        design_direction = (
            f"Avoid stereotyping regional motifs across all of {target_country}; highlight artisan heritage, room-scale styling, protective gift/gallery crating, and verified non-hazardous glaze/finish care."
        )
        material_options = (
            [
                "Keep existing natural stone, marble, and carved hardwood for flagship collector editions (verify CITES documentation for timber).",
                f"Optional secondary line: evaluate regional {target_country} stone/sandstone or seasoned hardwood via vetted local artisan workshops to reduce heavy import freight if pilot demand warrants.",
            ]
            if target_country.lower() == "india"
            else [
                "Maintain authentic artisan ceramic clay & glazes while verifying food-contact safety exemption (decorative-only labeling) where relevant.",
            ]
        )
        manufacturing_implications = (
            "Zero core workshop change required for imported flagship collection; focus investment on shock-absorbing export crating, moisture-resistant padding, and optional smaller tabletop SKUs."
        )
    elif dk == "food_and_beverages":
        product_concept = (
            f"Keep authentic '{product_name}' recipe intact for diaspora and specialty culinary buyers in {display_location}, while optionally pilot-testing a small-pack format or milder aroma/roast variant only if local tasting feedback shows heat/intensity friction."
        )
        design_direction = f"Maintain core formulation safety without inventing unverified ingredient percentages; ensure {reg_ctx.labeling_focus}."
        material_options = [
            f"Retain original {origin_lbl} ingredients ({mat_summary}); confirm every additive/spice passes {reg_ctx.primary_authority} import residue/additive lists.",
        ]
        manufacturing_implications = "Prioritize over-stickered/reprinted statutory export labels and moisture-barrier pouches over premature recipe reformulation."
    elif dk == "software_and_digital":
        retain_original = f"Keep core cloud SaaS architecture and workflow modules unchanged for {display_location}."
        product_concept = (
            f"Localize '{product_name}' onboarding, language packs, local payment methods, and tax/invoicing workflows for SMEs in {display_location} without modifying core product engine."
        )
        design_direction = f"Translate primary UI/onboarding guides, configure {reg_ctx.primary_authority} privacy/tax workflows, and provide mobile-friendly quick-start templates."
        material_options = ["Pure cloud/software localization — physical packaging and raw materials are not applicable."]
        manufacturing_implications = "Configure i18n copy, local payment gateway webhooks, and regional tax templates cleanly behind feature flags."
    elif dk == "industrial_products":
        product_concept = (
            f"Hold technical modifications until actual power supply (voltage/Hz/3-phase), capacity needs, and {reg_ctx.primary_authority} safety certifications are verified against buyer plant specs in {display_location}."
        )
        design_direction = "Keep proven industrial engineering unchanged; prepare verified specification sheets, commissioning SOPs, and local spare-parts kits."
        material_options = ["Verify local electrical control compatibility and wear-part spares stocking rather than redesigning core machinery."]
        manufacturing_implications = "Zero mechanical redesign without confirmed plant requirements; prioritize local service-partner training and spares availability."
    elif dk in ("electronics", "sports_and_outdoor", "educational_products"):
        product_concept = (
            f"Keep core '{product_name}' engineering unchanged until missing technical specs, climate/water/power compatibility, and {reg_ctx.primary_authority} certifications are verified for {display_location}."
        )
        design_direction = "Close missing test specifications first (do not claim unverified filtration, waterproof, or curriculum certifications); localize manuals and service/safety guidance."
        material_options = ["Verify accessory/adapter/consumable filter or spare-part availability in target city hubs."]
        manufacturing_implications = "Limit changes strictly to mandatory statutory labeling, localized user manuals, and verified regional power/climate consumables."

    return {
        "target_country": target_country,
        "retain_original_collection": retain_original,
        "proposed_product_concept": product_concept,
        "design_direction": design_direction,
        "material_options_and_rationale": material_options,
        "manufacturing_and_packaging_implications": manufacturing_implications,
        "cost_and_pricing_components": cost_components,
        "pricing_honesty_note": price_note,
        "regulatory_authority": reg_ctx.primary_authority,
        "regulatory_framework": reg_ctx.framework_summary,
        "pilot_testing_plan": pilot_plan,
        "validation_before_investment": [
            f"Confirm {reg_ctx.primary_authority} requirements and import duties/taxes in {target_country}.",
            f"Verify real landed unit economics ({'manufacturing_cost missing' if not has_manufacturing_cost else 'cost inputs supplied'}) before bulk inventory commitment.",
        ],
    }


def _extract_numeric_weight_kg(weight_text: Optional[str]) -> Optional[float]:
    if not weight_text:
        return None
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:kg|kilogram)", str(weight_text), re.IGNORECASE)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return None


def build_strategy_b_value_discovery(
    *,
    domain: DomainRuleSet,
    display_location: str,
    origin_country: Optional[str] = None,
    external_sources: Optional[Sequence[Dict[str, Any]]] = None,
    cultural_summary: Optional[str] = None,
    geo_summary: Optional[str] = None,
) -> Dict[str, Any]:
    """Build structured 6-pillar Strategy B target-location value discovery grounded in research."""
    target_country = infer_target_country(display_location)
    src_list = [s for s in (external_sources or []) if isinstance(s, dict)]
    dk = domain.domain_key

    def _matching_claims(keywords: Tuple[str, ...], limit: int = 2) -> List[str]:
        hits: List[str] = []
        for s in src_list:
            blob = f"{s.get('title') or ''} {s.get('relevant_claim') or ''} {s.get('snippet') or ''}"
            if any(k in blob.lower() for k in keywords):
                title = str(s.get("title") or "Source").strip()[:70]
                claim = str(s.get("relevant_claim") or s.get("snippet") or "").strip()[:140]
                hits.append(f"{title}: {claim}" if claim else title)
                if len(hits) >= limit:
                    break
        return hits

    is_heavy_craft = dk in ("handcrafted_art_and_decor", "furniture")
    res_claims = _matching_claims(("stone", "marble", "granite", "wood", "timber", "clay", "raw material", "quarry", "agro", "spice", "resource"))
    craft_claims = _matching_claims(("artisan", "craft", "carving", "workshop", "weaver", "studio", "guild", "handcraft", "handcrafted"))
    culture_claims = _matching_claims(("cultur", "heritage", "temple", "festival", "feng shui", "architect", "interior", "decor", "tradition"))
    comm_claims = _matching_claims(("market", "retail", "gallery", "hotel", "b2b", "hospitality", "buyer", "collector", "ecommerce", "distributor"))
    mfg_claims = _matching_claims(("manufactur", "assembly", "finish", "partner", "oem", "local production", "workshop"))
    log_claims = _matching_claims(("port", "freight", "shipping", "container", "warehouse", "customs", "logistics", "transport"))

    def _pillar(status_hits: List[str], default_summary: str, action_prompt: str) -> Dict[str, Any]:
        return {
            "status": "EVIDENCE_OBSERVED" if status_hits else "REQUIRES_LOCAL_VERIFICATION",
            "signals": status_hits,
            "assessment": status_hits[0] if status_hits else default_summary,
            "verification_step": action_prompt,
        }

    if target_country.lower() == "india" and is_heavy_craft:
        default_res = f"Explore regional natural stone, sandstone/granite quarries, seasoned wood, or ceramic inputs around {display_location} only via verified ethical/local suppliers."
        default_craft = f"Evaluate independent regional carving/stonecraft guilds near {display_location} to co-create localized editions without shipping heavy raw stone overseas."
        default_mfg = f"Local finishing, plinth fabrication, or co-produced regional craft series in {display_location} may materially lower sea freight burden per unit."
    elif dk == "software_and_digital":
        default_res = f"Assess local cloud infrastructure, fintech/payment rails, and regional developer ecosystems in {display_location}."
        default_craft = f"Tap local technical implementation partners, UX translators, and regional support specialists in {display_location}."
        default_mfg = f"Software customization via localized onboarding templates and regional compliance modules requires zero physical manufacturing."
    else:
        default_res = f"Identify verified regional raw-material or packaging suppliers near {display_location} suited to {domain.domain_label}."
        default_craft = f"Map specialized local craftspeople, technical assemblers, or finishing studios in {display_location}."
        default_mfg = f"Evaluate light final assembly, localized packaging, or contract finishing near {display_location} vs importing 100% finished units."

    return {
        "target_location": display_location,
        "target_country": target_country,
        "origin_country": origin_country,
        "natural_resources": _pillar(
            res_claims,
            default_res,
            f"Verify raw material grades, unit cost, and environmental permits in {display_location}.",
        ),
        "traditional_craftsmanship": _pillar(
            craft_claims,
            default_craft,
            f"Audit sample workmanship quality, turnaround capacity, and fair-trade terms with local studios in {display_location}.",
        ),
        "cultural_heritage": _pillar(
            culture_claims or ([cultural_summary[:180]] if cultural_summary else []),
            f"Identify authentic cultural motifs, patronage traditions, and buyer symbolism in {display_location} rather than imposing foreign symbolism inappropriately.",
            "Consult local cultural/architectural curators before commissioning target-region motifs.",
        ),
        "commercial_opportunities": _pillar(
            comm_claims,
            f"Test high-intent hospitality, interior design, specialty retail, and collector buyers in {display_location}.",
            f"Secure 5-10 discovery meetings with target commercial buyers in {display_location}.",
        ),
        "manufacturing_opportunities": _pillar(
            mfg_claims,
            default_mfg,
            f"Compare landed import unit cost against co-manufacturing or local finishing economics in {display_location}.",
        ),
        "logistics": _pillar(
            log_claims or ([geo_summary[:180]] if geo_summary else []),
            f"Confirm nearest maritime port, inland freight corridor, customs clearance lead time, and safe heavy-cargo handling in {display_location}.",
            f"Obtain binding freight, crating, and customs brokerage quotes into {display_location}.",
        ),
    }


def build_strategy_b_opportunity_portfolio(
    *,
    domain: DomainRuleSet,
    product_name: str,
    product_category: str,
    display_location: str,
    origin_country: Optional[str] = None,
    materials_or_ingredients: Optional[Sequence[str]] = None,
    weight_text: Optional[str] = None,
    dimensions_text: Optional[str] = None,
    selling_price: Optional[float] = None,
    manufacturing_cost: Optional[float] = None,
    currency: str = "INR",
    has_kb_evidence: bool = False,
    external_source_count: int = 0,
    cultural_barriers: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """Evaluate and rank 4 coexisting Strategy B opportunity tracks across all 17 criteria."""
    target_country = infer_target_country(display_location)
    reg_ctx = get_country_regulatory_context(target_country, domain.domain_key)
    weight_kg = _extract_numeric_weight_kg(weight_text)
    is_heavy = (weight_kg is not None and weight_kg >= 50.0) or domain.domain_key in ("handcrafted_art_and_decor", "furniture", "industrial_products") and bool(weight_kg and weight_kg >= 50.0)
    cross_border = bool(origin_country and origin_country.lower() != target_country.lower())
    has_cultural_gap = cross_border or bool(cultural_barriers)
    dk = domain.domain_key
    origin_lbl = origin_country or "origin market"
    mat_str = ", ".join(str(x) for x in (materials_or_ingredients or [])[:4]) or "verified core materials"
    ev_conf = "MEDIUM" if has_kb_evidence else ("LOW" if external_source_count > 0 else "INSUFFICIENT")

    # Compute dynamic economic headroom and logistics friction from actual product inputs & evidence
    ex_factory_margin_ratio: Optional[float] = None
    if selling_price is not None and manufacturing_cost is not None and selling_price > 0:
        ex_factory_margin_ratio = max(0.0, min(0.95, (selling_price - manufacturing_cost) / selling_price))
    margin_signal = (
        round(0.38 + 0.50 * ex_factory_margin_ratio, 2)
        if ex_factory_margin_ratio is not None
        else 0.50
    )
    ev_boost = min(0.10, (0.06 if has_kb_evidence else 0.0) + min(0.04, external_source_count * 0.01))
    barrier_pen = min(0.18, len([b for b in (cultural_barriers or []) if b]) * 0.05)
    dim_heavy_cue = bool(dimensions_text and any(tok in str(dimensions_text).lower() for tok in ("1,200", "1200", "1000", "1500", "2000", "meter", "metre")))
    eff_heavy = is_heavy or (dim_heavy_cue and dk in ("handcrafted_art_and_decor", "furniture", "industrial_products"))
    freight_score = 0.25 if (eff_heavy and cross_border) else (0.58 if cross_border else 0.80)

    def _scores(base: Dict[str, float]) -> Tuple[Dict[str, float], float]:
        criteria_keys = (
            "product_capabilities", "craftsmanship_resources", "brand_identity",
            "origin_cultural_meaning", "target_market_culture", "target_location_resources",
            "local_talent_artisans", "customer_preferences", "buyer_segments",
            "competitive_landscape", "shipping_logistics_constraints", "pricing_profitability",
            "regulatory_trade_rules", "channel_feasibility", "sustainability_durability",
            "execution_complexity", "commercial_upside",
        )
        default_fill = round(0.50 + ev_boost, 2)
        full = {k: round(max(0.05, min(0.98, float(base.get(k, default_fill)))), 2) for k in criteria_keys}
        avg = round(sum(full.values()) / len(criteria_keys) * 100.0, 1)
        return full, avg

    is_digital = dk in ("software_and_digital", "services")
    is_food = dk == "food_and_beverages"

    if is_digital:
        s_orig = {"shipping_logistics_constraints": 0.95, "pricing_profitability": round(max(0.65, margin_signal + ev_boost), 2), "target_market_culture": round(max(0.45, 0.70 - barrier_pen), 2), "execution_complexity": 0.85, "commercial_upside": round(0.70 + ev_boost, 2)}
        s_mod = {"shipping_logistics_constraints": 0.95, "pricing_profitability": round(max(0.70, margin_signal + ev_boost + 0.04), 2), "target_market_culture": 0.84, "regulatory_trade_rules": 0.82, "channel_feasibility": 0.84, "commercial_upside": round(0.80 + ev_boost, 2), "execution_complexity": 0.76}
        s_loc = {"target_market_culture": 0.78, "commercial_upside": round(0.66 + ev_boost, 2), "execution_complexity": 0.56}
        s_comp = {"pricing_profitability": round(max(0.60, margin_signal), 2), "commercial_upside": 0.68, "execution_complexity": 0.72}
    elif dk == "handcrafted_art_and_decor" and eff_heavy and cross_border:
        s_orig = {"shipping_logistics_constraints": freight_score, "pricing_profitability": round(max(0.35, margin_signal - 0.14), 2), "target_market_culture": round(max(0.35, 0.50 - barrier_pen), 2), "customer_preferences": 0.45, "commercial_upside": round(0.44 + ev_boost, 2), "brand_identity": 0.84, "origin_cultural_meaning": 0.90, "execution_complexity": 0.44}
        s_mod = {"shipping_logistics_constraints": round(min(0.75, freight_score + 0.30), 2), "pricing_profitability": round(max(0.50, margin_signal + ev_boost), 2), "target_market_culture": round(max(0.55, 0.70 - barrier_pen * 0.5), 2), "customer_preferences": 0.68, "commercial_upside": round(0.64 + ev_boost, 2), "brand_identity": 0.82, "origin_cultural_meaning": 0.86, "execution_complexity": 0.60, "product_capabilities": 0.78}
        s_loc = {"shipping_logistics_constraints": 0.84, "pricing_profitability": round(min(0.88, margin_signal + 0.12 + ev_boost), 2), "target_market_culture": 0.88, "target_location_resources": 0.84, "local_talent_artisans": 0.85, "customer_preferences": 0.82, "buyer_segments": 0.80, "commercial_upside": round(0.80 + ev_boost, 2), "channel_feasibility": 0.78, "brand_identity": 0.74, "origin_cultural_meaning": 0.75, "execution_complexity": 0.58}
        s_comp = {"shipping_logistics_constraints": 0.76, "pricing_profitability": round(min(0.84, margin_signal + 0.08), 2), "target_market_culture": 0.72, "customer_preferences": 0.74, "commercial_upside": round(0.68 + ev_boost, 2), "execution_complexity": 0.75, "channel_feasibility": 0.76}
    else:
        cult_fit = max(0.42, round(0.76 - barrier_pen - (0.12 if has_cultural_gap else 0.0), 2))
        s_orig = {"shipping_logistics_constraints": freight_score, "pricing_profitability": round(margin_signal, 2), "target_market_culture": cult_fit, "brand_identity": 0.78, "origin_cultural_meaning": 0.80, "commercial_upside": round((0.50 if eff_heavy else 0.60) + ev_boost, 2)}
        s_mod = {"shipping_logistics_constraints": round(min(0.88, freight_score + 0.18), 2), "pricing_profitability": round(min(0.90, margin_signal + 0.05 + ev_boost), 2), "target_market_culture": 0.78, "regulatory_trade_rules": 0.76, "channel_feasibility": 0.78, "commercial_upside": round(0.74 + ev_boost, 2), "execution_complexity": 0.68}
        s_loc = {"target_market_culture": 0.82, "target_location_resources": 0.74, "local_talent_artisans": 0.72, "shipping_logistics_constraints": 0.82, "commercial_upside": round((0.72 if eff_heavy else 0.62) + ev_boost, 2), "execution_complexity": 0.54}
        s_comp = {"shipping_logistics_constraints": 0.76, "pricing_profitability": round(margin_signal, 2), "commercial_upside": round(0.64 + ev_boost, 2), "execution_complexity": 0.72}

    if is_digital:
        track3_title = f"Build Dedicated '{display_location}' Local-Workflow Module Line"
        track3_summary = f"Launch a separate region-specific edition tailored to {display_location} fiscal, tax, and compliance workflows alongside (not replacing) core '{product_name}'."
        track3_segments = [f"SME & enterprise IT buyers in {display_location}", f"Regulated sector adopters in {target_country}"]
        track3_channels = ["Localized cloud SaaS storefronts", f"Regional IT & ERP reseller partners in {display_location}"]
        track3_changes = [f"Develop local {target_country} tax/payment connectors and native-language templates.", "Partner with local system integrators for onboarding."]
        track3_keep = [f"Preserve core '{product_name}' architecture, reliability, and product identity."]
        track3_ops = [f"Local data privacy/tax readiness ({reg_ctx.primary_authority})", "Regional partner enablement"]
        track3_risks = ["Additional engineering & localization maintenance overhead"]
        track3_val = [f"Pilot localized workflow module with 3–5 beta accounts in {display_location}."]

        track4_title = f"Offer Lightweight Implementation, Templates & Analytics Add-Ons in {display_location}"
        track4_summary = f"Introduce modular onboarding templates, API connectors, and compliance reporting add-ons complementary to '{product_name}' in {display_location}."
        track4_segments = [f"Existing '{product_name}' teams & SMB buyers in {display_location}"]
        track4_channels = ["Self-serve marketplace add-ons", "Partner-led implementation packages"]
        track4_changes = [f"Publish starter workflow packs calibrated to {target_country} regulations."]
        track4_keep = ["Maintain core software pricing tier structure unchanged."]
        track4_ops = ["Template documentation & localized onboarding guides"]
    elif is_food:
        track3_title = f"Develop Separate '{display_location}' Culinary-Inspired Edition"
        track3_summary = f"Create a distinct companion line calibrated around {display_location} flavor profiles and local ingredients without altering original '{product_name}' heritage recipes."
        track3_segments = [f"Mainstream grocery & specialty food buyers in {display_location}", "Gifting & modern-trade food shoppers"]
        track3_channels = [reg_ctx.retail_channel_note, "Regional food specialty & modern trade partners"]
        track3_changes = [f"Co-develop local-ingredient SKU variants vetted for {reg_ctx.primary_authority} compliance."]
        track3_keep = ["Preserve flagship brand quality standards and authentic original recipe unchanged."]
        track3_ops = [f"Local co-packer vetting & {reg_ctx.primary_authority} registration"]
        track3_risks = ["Shelf-life stability & co-packer QA validation"]
        track3_val = [f"Run sensory taste-panel trials with target consumers in {display_location}."]

        track4_title = f"Launch Companion Pairing Packs & Compact Tasting Bundles in {display_location}"
        track4_summary = f"Introduce lower-price-point sample packs and companion pantry pairings alongside flagship '{product_name}' to lower trial friction in {display_location}."
        track4_segments = [f"First-time specialty food buyers in {display_location}"]
        track4_channels = ["Online D2C & quick-commerce trial bundles", "In-store tasting displays"]
        track4_changes = [f"Create compact multi-pack formats labeled per {reg_ctx.labeling_focus}."]
        track4_keep = ["Keep authentic core recipe intact in trial formats."]
        track4_ops = ["Localized nutrition/allergen sticker printing"]
    else:
        track3_title = f"Co-Create a Distinct '{display_location}' Local-Heritage Collection"
        track3_summary = f"Launch a separate new line conceived specifically around {display_location} aesthetic preferences, local materials, and vetted regional workshops — alongside (not replacing or hybridizing) the original {origin_lbl} '{product_name}'."
        track3_segments = [f"Mainstream residential & commercial buyers in {display_location}", f"Specifiers seeking regionally crafted statement goods in {target_country}"]
        track3_channels = [reg_ctx.retail_channel_note, f"{display_location} galleries & trade showrooms"]
        track3_changes = [f"Create a distinct collection identity rooted respectfully in {display_location} materials and craft traditions.", "Partner with vetted regional workshops under shared QC standards."]
        track3_keep = ["Keep brand reputation for master finish, dimensions accuracy, and bespoke project execution intact."]
        track3_ops = [f"Local partner vetting in {display_location}", "Raw material sourcing QA", "Shared design QC protocol"]
        track3_risks = ["Partner quality-control consistency and longer onboarding timeline", "Upfront local design R&D before volume orders"]
        track3_val = [f"Shortlist 2–3 regional partners near {display_location}, verify unit costs, and commission 2 pilot samples."]

        track4_title = f"Build Complementary Display, Care & Compact Accessory Line in {display_location}"
        track4_summary = f"Introduce lower-weight, higher-velocity complementary items around '{product_name}' — such as care kits, compact tabletop editions, stands, or curated accessories tailored to {display_location}."
        track4_segments = [f"Existing category buyers and specialty retailers in {display_location}"]
        track4_channels = [reg_ctx.retail_channel_note, "E-commerce marketplaces (lightweight SKUs)", "Trade upsell bundles"]
        track4_changes = [f"Curate lightweight (<15 kg) accessory SKUs compatible with courier fulfillment across {target_country}."]
        track4_keep = ["Maintain consistent finish matching the flagship product line."]
        track4_ops = ["Standardized multi-size packaging", "Marketplace listing & imagery"]

    raw_tracks = [
        {
            "track_key": "ORIGINAL_CONTINUATION",
            "title": f"Continue Original '{product_name}' As Authentic Flagship",
            "scores": s_orig,
            "suitability": SUITABILITY_CONDITIONAL if (is_heavy and cross_border) or has_cultural_gap else SUITABILITY_RECOMMENDED,
            "potential": "NICHE" if (is_heavy and cross_border) else "MODERATE",
            "summary": (
                f"Retain '{product_name}' in its authentic {origin_lbl} form without altering core iconography or build. "
                + (
                    f"Given its substantial unit mass ({weight_text or 'heavy unit'}) and distinct heritage, position strictly as a made-to-order/flagship collector piece for hospitality, museums, or specialty galleries in {display_location} rather than mass retail."
                    if (is_heavy and cross_border)
                    else f"Suitable for specialist buyers and authenticity-seeking segments in {display_location} with compliant labeling."
                )
            ),
            "segments": ["Specialist art collectors", "Luxury hospitality & themed commercial spaces", "Cultural institutions & heritage interior studios"] if dk == "handcrafted_art_and_decor" else [f"Niche authenticity-seeking buyers in {display_location}"],
            "channels": [reg_ctx.retail_channel_note, "Direct B2B architectural & trade commissions"],
            "changes": [f"Add {target_country} import documentation, origin story provenance cards, and bilingual care guide."],
            "keep": [f"Preserve original {origin_lbl} silhouette, {mat_str}, and cultural authenticity completely intact."],
            "alignment": f"Avoids cultural distortion by presenting '{product_name}' respectfully as an authentic {origin_lbl} heritage work.",
            "ops": ["Reinforced export crating", f"{reg_ctx.primary_authority} import compliance"],
            "risks": ["High per-unit sea freight and narrow mass-market cultural fit" if (is_heavy and cross_border) else "Narrow specialist appeal without local positioning"],
            "validation": [f"Obtain door-to-door landed freight + duty quote into {display_location} and test interest with 5+ B2B/gallery buyers."],
        },
        {
            "track_key": "MODIFIED_ORIGINAL",
            "title": f"Adapt Commercial Packaging, Scale & Go-to-Market Format in {display_location}",
            "scores": s_mod,
            "suitability": SUITABILITY_RECOMMENDED,
            "potential": "MODERATE" if (is_heavy and cross_border and dk == "handcrafted_art_and_decor") else "HIGH",
            "summary": (
                f"Keep core heritage integrity of '{product_name}' intact (NEVER alter traditional/sacred iconography into another culture's deity), "
                f"while adapting commercial format for {display_location}: add tabletop/compact scaled editions (reducing weight/freight per order), bilingual storytelling & care kits, and protective modular crating."
                if is_heavy and dk == "handcrafted_art_and_decor"
                else f"Retain core identity while adapting pack sizing, labeling ({reg_ctx.labeling_focus}), pricing tiers, and commercial presentation to match {display_location} channel realities."
            ),
            "segments": ["Boutique design studios & upscale residential buyers", "Premium gifting & hospitality procurement"] if dk == "handcrafted_art_and_decor" else [f"Mainstream & premium category buyers in {display_location}"],
            "channels": [reg_ctx.retail_channel_note, "Curated online B2B trade portals", "Specialty retail showrooms"],
            "changes": [
                "Introduce lighter/scaled tabletop or courtyard-friendly SKU option alongside full-size custom order." if is_heavy else f"Localize labeling, pack format, and warranty/usage guides per {reg_ctx.primary_authority}.",
                "Develop multilingual cultural provenance booklet explaining traditional artistry accurately.",
            ],
            "keep": [f"Keep authentic {origin_lbl} artistic identity and {mat_str} workmanship uncorrupted."],
            "alignment": f"Bridges {origin_lbl} craftsmanship with practical buyer logistics and showroom display constraints in {display_location} without cultural misrepresentation.",
            "ops": ["Compact-SKU mold/pattern QA", "Shock-tested export packaging", "Local warehousing for smaller units"],
            "risks": ["Over-simplifying craft details in smaller scales; additional SKU tooling cost" if is_heavy else "Labeling and localization lead times"],
            "validation": [f"Prototype 1 compact/adapted unit and validate landed retail price tolerance with {display_location} design buyers."],
        },
        {
            "track_key": "LOCATION_INSPIRED_COLLECTION",
            "title": track3_title,
            "scores": s_loc,
            "suitability": SUITABILITY_RECOMMENDED,
            "potential": "HIGH" if (eff_heavy or has_cultural_gap) else "MODERATE",
            "summary": track3_summary,
            "segments": track3_segments,
            "channels": track3_channels,
            "changes": track3_changes,
            "keep": track3_keep,
            "alignment": f"Separates the authentic {origin_lbl} classic from a purpose-built regional line — maximizing local relevance without altering core heritage.",
            "ops": track3_ops,
            "risks": track3_risks,
            "validation": track3_val,
        },
        {
            "track_key": "COMPLEMENTARY_PRODUCTS",
            "title": track4_title,
            "scores": s_comp,
            "suitability": SUITABILITY_RECOMMENDED,
            "potential": "MODERATE",
            "summary": track4_summary,
            "segments": track4_segments,
            "channels": track4_channels,
            "changes": track4_changes,
            "keep": track4_keep,
            "alignment": "Generates repeat buyer adoption and channel margins while lowering trial/freight barriers.",
            "ops": track4_ops,
            "risks": ["Lower average order value requires higher unit velocity to reach target revenue"],
            "validation": [f"Bundle complementary SKUs with pilot orders and test online conversion rates in {display_location}."],
        },
    ]

    portfolio: List[Dict[str, Any]] = []
    for raw in raw_tracks:
        crit_map, composite = _scores(raw["scores"])
        portfolio.append(
            {
                "track_key": raw["track_key"],
                "title": raw["title"],
                "rank": 1,
                "composite_score": composite,
                "suitability": raw["suitability"],
                "evidence_confidence": ev_conf,
                "commercial_opportunity_potential": raw["potential"],
                "summary": raw["summary"],
                "target_customer_segments": raw["segments"],
                "recommended_channels": raw["channels"],
                "what_to_change_or_build": raw["changes"],
                "what_to_keep_intact": raw["keep"],
                "cultural_and_craft_alignment": raw["alignment"],
                "operational_requirements": raw["ops"],
                "key_risks": raw["risks"],
                "validation_steps": raw["validation"],
                "criterion_breakdown": crit_map,
            }
        )
    portfolio.sort(key=lambda x: (-x["composite_score"], x["track_key"]))
    for idx, item in enumerate(portfolio, start=1):
        item["rank"] = idx
    return portfolio
