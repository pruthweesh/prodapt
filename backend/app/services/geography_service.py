"""Country-aware geography, language, currency, and regulatory context utilities.

Eliminates domestic-India hardcodes across agents and external research while
preserving 100% backward compatibility for India state-level MVP workflows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

INDIAN_STATES: frozenset[str] = frozenset(
    {
        "andhra pradesh",
        "arunachal pradesh",
        "assam",
        "bihar",
        "chhattisgarh",
        "delhi",
        "new delhi",
        "goa",
        "gujarat",
        "haryana",
        "himachal pradesh",
        "jharkhand",
        "karnataka",
        "kerala",
        "madhya pradesh",
        "maharashtra",
        "manipur",
        "meghalaya",
        "mizoram",
        "nagaland",
        "odisha",
        "punjab",
        "rajasthan",
        "sikkim",
        "tamil nadu",
        "telangana",
        "tripura",
        "uttar pradesh",
        "uttarakhand",
        "west bengal",
        "chandigarh",
        "puducherry",
        "jammu and kashmir",
        "ladakh",
    }
)

INDIAN_CITY_TO_STATE: Dict[str, str] = {
    "bengaluru": "Karnataka",
    "bangalore": "Karnataka",
    "mysuru": "Karnataka",
    "mysore": "Karnataka",
    "kochi": "Kerala",
    "thiruvananthapuram": "Kerala",
    "kozhikode": "Kerala",
    "hyderabad": "Telangana",
    "warangal": "Telangana",
    "mumbai": "Maharashtra",
    "pune": "Maharashtra",
    "nagpur": "Maharashtra",
    "chennai": "Tamil Nadu",
    "coimbatore": "Tamil Nadu",
    "madurai": "Tamil Nadu",
    "new delhi": "Delhi",
    "delhi": "Delhi",
    "ahmedabad": "Gujarat",
    "surat": "Gujarat",
    "kolkata": "West Bengal",
    "jaipur": "Rajasthan",
    "gurugram": "Haryana",
    "noida": "Uttar Pradesh",
    "lucknow": "Uttar Pradesh",
    "indore": "Madhya Pradesh",
    "visakhapatnam": "Andhra Pradesh",
    "bhubaneswar": "Odisha",
    "guwahati": "Assam",
    "panaji": "Goa",
}

COUNTRY_DEFAULT_CITIES: Dict[str, List[str]] = {
    "India": ["Mumbai", "Bengaluru", "Delhi NCR"],
    "Japan": ["Tokyo", "Osaka", "Kyoto"],
    "France": ["Paris", "Lyon", "Marseille"],
    "Indonesia": ["Jakarta", "Surabaya", "Bandung"],
    "Singapore": ["Singapore"],
    "United Arab Emirates": ["Dubai", "Abu Dhabi"],
    "United Kingdom": ["London", "Manchester", "Birmingham"],
    "United States": ["New York", "Los Angeles", "San Francisco"],
    "Germany": ["Berlin", "Munich", "Hamburg"],
    "Malaysia": ["Kuala Lumpur", "Penang"],
    "Vietnam": ["Ho Chi Minh City", "Hanoi"],
    "Thailand": ["Bangkok", "Chiang Mai"],
    "Philippines": ["Manila", "Cebu"],
    "South Korea": ["Seoul", "Busan"],
    "Australia": ["Sydney", "Melbourne"],
    "Canada": ["Toronto", "Vancouver"],
    "Netherlands": ["Amsterdam", "Rotterdam"],
    "Saudi Arabia": ["Riyadh", "Jeddah"],
    "China": ["Shanghai", "Beijing", "Shenzhen"],
    "Taiwan": ["Taipei", "Taichung"],
    "Hong Kong": ["Hong Kong"],
    "Italy": ["Milan", "Rome", "Florence"],
    "Spain": ["Madrid", "Barcelona"],
    "Switzerland": ["Zurich", "Geneva"],
    "New Zealand": ["Auckland", "Wellington"],
    "Brazil": ["Sao Paulo", "Rio de Janeiro", "Brasilia"],
    "South Africa": ["Johannesburg", "Cape Town", "Durban"],
    "Mexico": ["Mexico City", "Guadalajara"],
    "Norway": ["Oslo", "Bergen"],
    "Sweden": ["Stockholm", "Gothenburg"],
    "Ireland": ["Dublin", "Cork"],
}

COUNTRY_ALIASES: Dict[str, str] = {
    "india": "India",
    "japan": "Japan",
    "tokyo": "Japan",
    "osaka": "Japan",
    "kyoto": "Japan",
    "france": "France",
    "paris": "France",
    "lyon": "France",
    "indonesia": "Indonesia",
    "jakarta": "Indonesia",
    "bali": "Indonesia",
    "singapore": "Singapore",
    "uae": "United Arab Emirates",
    "united arab emirates": "United Arab Emirates",
    "dubai": "United Arab Emirates",
    "abu dhabi": "United Arab Emirates",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "united kingdom": "United Kingdom",
    "britain": "United Kingdom",
    "great britain": "United Kingdom",
    "england": "United Kingdom",
    "scotland": "United Kingdom",
    "wales": "United Kingdom",
    "northern ireland": "United Kingdom",
    "london": "United Kingdom",
    "epping forest": "United Kingdom",
    "essex": "United Kingdom",
    "manchester": "United Kingdom",
    "birmingham": "United Kingdom",
    "edinburgh": "United Kingdom",
    "glasgow": "United Kingdom",
    "cardiff": "United Kingdom",
    "belfast": "United Kingdom",
    "ireland": "Ireland",
    "dublin": "Ireland",
    "usa": "United States",
    "us": "United States",
    "united states": "United States",
    "new york": "United States",
    "los angeles": "United States",
    "san francisco": "United States",
    "chicago": "United States",
    "california": "United States",
    "texas": "United States",
    "germany": "Germany",
    "berlin": "Germany",
    "munich": "Germany",
    "hamburg": "Germany",
    "malaysia": "Malaysia",
    "kuala lumpur": "Malaysia",
    "vietnam": "Vietnam",
    "thailand": "Thailand",
    "bangkok": "Thailand",
    "philippines": "Philippines",
    "south korea": "South Korea",
    "korea": "South Korea",
    "seoul": "South Korea",
    "australia": "Australia",
    "sydney": "Australia",
    "melbourne": "Australia",
    "canada": "Canada",
    "toronto": "Canada",
    "vancouver": "Canada",
    "netherlands": "Netherlands",
    "amsterdam": "Netherlands",
    "saudi arabia": "Saudi Arabia",
    "riyadh": "Saudi Arabia",
    "china": "China",
    "shanghai": "China",
    "beijing": "China",
    "fujian": "China",
    "fujian province": "China",
    "taiwan": "Taiwan",
    "hong kong": "Hong Kong",
    "italy": "Italy",
    "milan": "Italy",
    "rome": "Italy",
    "spain": "Spain",
    "switzerland": "Switzerland",
    "new zealand": "New Zealand",
    "brazil": "Brazil",
    "brasil": "Brazil",
    "south africa": "South Africa",
    "norway": "Norway",
    "sweden": "Sweden",
    "morocco": "Morocco",
    "estonia": "Estonia",
    "ethiopia": "Ethiopia",
    "mexico": "Mexico",
    "finland": "Finland",
}

COUNTRY_DEFAULT_LANGUAGE: Dict[str, str] = {
    "India": "English and regional target languages (e.g. Hindi, Tamil, Kannada, Marathi, Malayalam)",
    "Japan": "Japanese",
    "France": "French",
    "Indonesia": "Indonesian (Bahasa Indonesia)",
    "Germany": "German",
    "Singapore": "English (with Mandarin, Malay, or Tamil localization where relevant)",
    "United Arab Emirates": "Arabic and English",
    "United Kingdom": "English",
    "Ireland": "English and Irish",
    "United States": "English (with Spanish where regionally relevant)",
    "Malaysia": "Malay (Bahasa Melayu) and English",
    "Vietnam": "Vietnamese",
    "Thailand": "Thai",
    "Philippines": "English and Filipino",
    "South Korea": "Korean",
    "Australia": "English",
    "Canada": "English and French",
    "Taiwan": "Traditional Chinese (Mandarin)",
    "Hong Kong": "Cantonese, English, and Mandarin",
    "Italy": "Italian",
    "Spain": "Spanish",
    "Switzerland": "German, French, and Italian",
    "New Zealand": "English",
    "Brazil": "Portuguese (Brazilian)",
    "South Africa": "English (with regional Zulu, Xhosa, or Afrikaans outreach where relevant)",
    "Mexico": "Spanish",
}

COUNTRY_CURRENCY: Dict[str, str] = {
    "India": "INR",
    "Japan": "JPY",
    "France": "EUR",
    "Germany": "EUR",
    "Italy": "EUR",
    "Spain": "EUR",
    "Estonia": "EUR",
    "Finland": "EUR",
    "Ireland": "EUR",
    "Netherlands": "EUR",
    "Switzerland": "CHF",
    "Indonesia": "IDR",
    "Singapore": "SGD",
    "United Arab Emirates": "AED",
    "Saudi Arabia": "SAR",
    "United Kingdom": "GBP",
    "United States": "USD",
    "Malaysia": "MYR",
    "Vietnam": "VND",
    "Thailand": "THB",
    "Philippines": "PHP",
    "South Korea": "KRW",
    "Taiwan": "TWD",
    "Hong Kong": "HKD",
    "Australia": "AUD",
    "New Zealand": "NZD",
    "Canada": "CAD",
    "China": "CNY",
    "Brazil": "BRL",
    "South Africa": "ZAR",
    "Mexico": "MXN",
}

_STATE_LANGUAGE_MAP: Dict[str, str] = {
    "Karnataka": "Kannada",
    "Kerala": "Malayalam",
    "Telangana": "Telugu",
    "Andhra Pradesh": "Telugu",
    "Tamil Nadu": "Tamil",
    "Maharashtra": "Marathi",
    "Gujarat": "Gujarati",
    "Rajasthan": "Hindi",
    "Uttar Pradesh": "Hindi",
    "West Bengal": "Bengali",
    "Delhi": "Hindi",
    "Punjab": "Punjabi",
    "Haryana": "Hindi",
    "Madhya Pradesh": "Hindi",
    "Bihar": "Hindi",
    "Odisha": "Odia",
    "Assam": "Assamese",
    "Goa": "Konkani / English",
}


@dataclass(frozen=True)
class CountryRegulatoryContext:
    """Regulatory and customs framing tailored to target country + product domain."""

    country: str
    primary_authority: str
    framework_summary: str
    labeling_focus: str
    search_terms: str
    retail_channel_note: str


def normalize_country_name(raw: Optional[str]) -> Optional[str]:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip().lower()
    if cleaned in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[cleaned]
    for alias, canonical in COUNTRY_ALIASES.items():
        if re.search(r"\b" + re.escape(alias) + r"\b", cleaned):
            return canonical
    return None


def infer_target_country(
    location: Optional[str] = None,
    *,
    state: Optional[str] = None,
    explicit_country: Optional[str] = None,
    default: str = "India",
) -> str:
    """Infer target country accurately from location/state without India bias."""
    if explicit_country and explicit_country.strip():
        norm = normalize_country_name(explicit_country)
        return norm or explicit_country.strip().title()

    for candidate in (location, state):
        if not candidate or not str(candidate).strip():
            continue
        raw = str(candidate).strip()
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        # Check tail parts first (e.g., "Tokyo, Japan" or "Kerala, India")
        for part in reversed(parts):
            low = part.lower()
            if low in INDIAN_STATES or low in INDIAN_CITY_TO_STATE:
                return "India"
            norm = normalize_country_name(part)
            if norm:
                return norm
        low_full = raw.lower()
        if low_full in INDIAN_STATES or low_full in INDIAN_CITY_TO_STATE:
            return "India"
        norm_full = normalize_country_name(raw)
        if norm_full:
            return norm_full
        # If location has an explicit non-Indian country suffix (e.g. "City, Country"), preserve it instead of silently defaulting to India
        if len(parts) >= 2:
            tail = parts[-1]
            if tail and re.match(r"^[A-Za-z][A-Za-z\s.-]{2,40}$", tail):
                return normalize_country_name(tail) or tail.title()
    return default


def resolve_display_language(
    state_or_country: Optional[str],
    *,
    target_country: Optional[str] = None,
) -> str:
    """Return realistic consumer/business language(s) for a state or country."""
    if state_or_country:
        st_clean = state_or_country.strip()
        for k, v in _STATE_LANGUAGE_MAP.items():
            if k.lower() == st_clean.lower():
                return v
    country = target_country or infer_target_country(state_or_country)
    return COUNTRY_DEFAULT_LANGUAGE.get(country, f"Local primary language(s) of {country} and English")


def resolve_local_currency(
    location: Optional[str] = None,
    *,
    target_country: Optional[str] = None,
    fallback: str = "INR",
) -> str:
    country = target_country or infer_target_country(location, default="")
    if country and country in COUNTRY_CURRENCY:
        return COUNTRY_CURRENCY[country]
    return fallback or "USD"


def extract_origin_country(
    *,
    existing_markets: Optional[List[str]] = None,
    description: Optional[str] = None,
    additional_info: Optional[Dict[str, object]] = None,
) -> Optional[str]:
    """Detect the product's existing/origin country if provided."""
    candidates: List[str] = []
    if existing_markets:
        candidates.extend(str(m) for m in existing_markets if m)
    if isinstance(additional_info, dict):
        for key in (
            "origin",
            "origin_country",
            "origin_location",
            "country_of_origin",
            "current_market",
            "manufacturer_location",
            "company_location",
            "factory_location",
            "export_info",
            "company_name",
        ):
            val = additional_info.get(key)
            if val:
                candidates.append(str(val))
    if description:
        for m in re.finditer(
            r"\b(?:origin(?:_location|_country)?|made in|crafted in|manufactured in|based in|shipped from|from|operating in)[:\s]+([A-Za-z0-9 ,.-]{2,80})",
            description,
            re.IGNORECASE,
        ):
            candidates.append(m.group(1))
    for item in candidates:
        norm = normalize_country_name(item)
        if norm:
            return norm
        low = item.strip().lower()
        if low in INDIAN_STATES or "india" in low:
            return "India"
    return None


def suggest_international_candidate_markets(
    *,
    domain_key: str,
    origin_country: Optional[str] = None,
    expansion_objective: Optional[str] = None,
    max_locations: int = 4,
) -> List[str]:
    """Select plausible candidate target countries for international Strategy A discovery.

    Excludes the product's own origin market and adapts to regional expansion cues
    (e.g., Southeast Asia, Asian markets) or domain strength profiles for external
    evidence collection (never treated as guaranteed demand without research).
    """
    obj = (expansion_objective or "").lower()
    origin_low = (origin_country or "").strip().lower()

    if "southeast asia" in obj or "asean" in obj:
        pool = ["Singapore", "Indonesia", "Malaysia", "Vietnam", "Thailand", "Philippines"]
    elif "asian" in obj or "asia" in obj:
        pool = ["India", "Singapore", "Indonesia", "Japan", "Vietnam", "Malaysia", "South Korea", "United Arab Emirates"]
    elif "europe" in obj or "eu" in obj:
        pool = ["Germany", "France", "United Kingdom", "Netherlands"]
    else:
        domain_pools: Dict[str, List[str]] = {
            "handcrafted_art_and_decor": ["Singapore", "Japan", "United States", "United Kingdom", "Germany", "United Arab Emirates", "Australia"],
            "food_and_beverages": ["United Arab Emirates", "Singapore", "United Kingdom", "United States", "Japan", "Germany", "Australia"],
            "furniture": ["United States", "United Kingdom", "United Arab Emirates", "Singapore", "Germany", "Australia", "Japan"],
            "clothing_and_fashion": ["Japan", "United States", "United Kingdom", "Singapore", "Germany", "France", "Australia"],
            "electronics": ["Indonesia", "Vietnam", "Malaysia", "Singapore", "Philippines", "United Arab Emirates", "Germany"],
            "beauty_and_personal_care": ["France", "United Kingdom", "United States", "United Arab Emirates", "Singapore", "Japan"],
            "software_and_digital": ["Singapore", "Indonesia", "Malaysia", "Philippines", "Vietnam", "United Kingdom", "United States"],
            "industrial_products": ["Indonesia", "Vietnam", "United States", "United Arab Emirates", "Malaysia", "Germany", "Singapore"],
            "sports_and_outdoor": ["United States", "Germany", "Japan", "United Kingdom", "Canada", "Australia"],
            "educational_products": ["Singapore", "United Kingdom", "United Arab Emirates", "United States", "Malaysia", "Australia"],
        }
        pool = domain_pools.get(
            domain_key,
            ["Singapore", "United Arab Emirates", "United Kingdom", "United States", "India", "Japan", "Germany"],
        )

    filtered = [c for c in pool if c.lower() != origin_low]
    return filtered[: max(3, min(max_locations + 1, 5))]


def get_country_regulatory_context(target_country: str, domain_key: str) -> CountryRegulatoryContext:
    """Return country- and domain-accurate regulatory guidance (never leaks Indian FSSAI into Japan/France)."""
    c = infer_target_country(target_country, default="India")
    cl = c.lower()

    if cl == "india":
        if domain_key == "food_and_beverages":
            return CountryRegulatoryContext(
                country="India",
                primary_authority="FSSAI & Legal Metrology (India)",
                framework_summary="FSSAI Food Safety & Standards (Labelling and Display) Regulations, Food Import Clearance (FICS where imported), veg/non-veg symbol, and Legal Metrology declarations",
                labeling_focus="FSSAI license/import code, veg/non-veg dot, descending ingredients, allergens, nutrition panel, net weight, batch/expiry, and MRP",
                search_terms="FSSAI food import labelling regulations India",
                retail_channel_note="general kirana, modern supermarkets, specialty grocers, and quick-commerce/D2C",
            )
        if domain_key in ("electronics", "industrial_products", "educational_products"):
            return CountryRegulatoryContext(
                country="India",
                primary_authority="BIS / DGFT / Legal Metrology (India)",
                framework_summary="BIS Compulsory Registration Scheme (CRS) or ISI safety standards (where notified), electrical safety (230V/50Hz or 3-phase 415V/50Hz), E-Waste/RoHS, and Legal Metrology Packaged Commodities rules",
                labeling_focus="BIS mark (where certified), electrical rating, importer/manufacturer details, model specs, MRP, and warranty disclosures",
                search_terms="BIS CRS electrical appliance safety import regulations India",
                retail_channel_note="authorized technical dealers, OEM integrators, B2B institutional buyers, and service-backed e-commerce",
            )
        if domain_key == "beauty_and_personal_care":
            return CountryRegulatoryContext(
                country="India",
                primary_authority="CDSCO (Cosmetics Rules 2020) & Legal Metrology (India)",
                framework_summary="CDSCO Cosmetics Registration/Import Rules, prohibition on unsubstantiated drug/medical claims, INCI ingredient list, and Legal Metrology MRP declarations",
                labeling_focus="CDSCO registration (if imported), full ingredient disclosure, net volume, batch/expiry, and conservative cosmetic claims",
                search_terms="CDSCO cosmetics import registration labelling rules India",
                retail_channel_note="specialty beauty retail, wellness pharmacies, and D2C beauty marketplaces",
            )
        return CountryRegulatoryContext(
            country="India",
            primary_authority="Indian Customs / DGFT / Legal Metrology & GST",
            framework_summary="Indian Customs import tariff & HSN classification, Legal Metrology Packaged Commodities Rules, GST registration, and sector-specific material/safety checks (e.g. CITES for protected woods)",
            labeling_focus="MRP, net quantity/dimensions, country of origin, importer contact, and material care/safety notices",
            search_terms="India import duty customs Legal Metrology compliance",
            retail_channel_note="specialist retail, trade showrooms, D2C digital storefronts, and B2B partners",
        )

    if cl == "japan":
        if domain_key == "food_and_beverages":
            return CountryRegulatoryContext(
                country="Japan",
                primary_authority="MHLW (Food Sanitation Act) & Consumer Affairs Agency (CAA) (Japan)",
                framework_summary="Japan Food Sanitation Act import inspection, positive list for food additives/pesticide residues, and CAA Food Labelling Standards requiring Japanese-language ingredient, allergen (8 mandatory + recommended), net weight, best-before, and importer labels",
                labeling_focus="Japanese-language food sticker/label covering ingredients, mandatory allergens, additive names, country of origin, storage/best-before date, and licensed Japanese importer details",
                search_terms="Japan Food Sanitation Act MHLW CAA spice import labelling requirements",
                retail_channel_note="imported food specialty retailers, department-store food halls, ethnic grocery importers, and Japanese e-commerce",
            )
        if domain_key in ("handcrafted_art_and_decor", "home_and_lifestyle"):
            return CountryRegulatoryContext(
                country="Japan",
                primary_authority="Japan Customs & Food Sanitation Act (if food-contact ceramics) / Household Goods Quality Labeling Act",
                framework_summary="Japan Customs import tariff classification, Household Goods Quality Labeling Act, and MHLW Food Sanitation Act heavy-metal (lead/cadmium) testing ONLY if ceramic vessel is intended for food/beverage contact rather than purely decorative display",
                labeling_focus="Japanese care & material disclosure, decorative-use clarification (if non-food-contact ceramic), dimensions, and fragility handling symbols",
                search_terms="Japan ceramic home decor import customs Household Goods Quality Labeling Act",
                retail_channel_note="lifestyle boutiques, interior design studios, department-store home galleries, and Japanese online marketplaces",
            )
        return CountryRegulatoryContext(
            country="Japan",
            primary_authority="METI / Japan Customs / Consumer Affairs Agency (CAA)",
            framework_summary="Japanese product safety (PSE/PSC where applicable), CAA labeling standards, and Customs import classification",
            labeling_focus="Japanese-language usage instructions, material/spec declarations, and Japanese importer contact",
            search_terms="Japan import product safety Consumer Affairs Agency labelling compliance",
            retail_channel_note="specialized Japanese retail distributors, B2B importers, and localized e-commerce",
        )

    if cl == "france":
        if domain_key == "beauty_and_personal_care":
            return CountryRegulatoryContext(
                country="France",
                primary_authority="EU Regulation (EC) No 1223/2009 / ANSM & DGCCRF (France)",
                framework_summary="EU Cosmetics Regulation 1223/2009 requiring EU-based Responsible Person, Cosmetic Product Safety Report (CPSR), CPNP portal notification, strict banned/restricted ingredient checks, EU Regulation 655/2013 claim substantiation, and mandatory French-language consumer labeling",
                labeling_focus="French-language function/precautions, EU Responsible Person address, INCI ingredients, nominal content, PAO/best-before, batch number, and substantiated non-therapeutic claims",
                search_terms="France EU Cosmetics Regulation 1223/2009 CPNP CPSR ANSM DGCCRF labelling",
                retail_channel_note="French parapharmacies, clean-beauty boutiques, department stores, and EU-compliant D2C storefronts",
            )
        return CountryRegulatoryContext(
            country="France",
            primary_authority="EU Market Rules / DGCCRF & French Customs",
            framework_summary="EU product safety/CE compliance (where applicable), French Loi Toubon French-language labeling requirements, EPR packaging/recycling rules (Triman logo), and EU Customs declarations",
            labeling_focus="French-language consumer labels, Triman sorting symbol (France EPR), safety instructions, and EU importer details",
            search_terms="France DGCCRF EU import compliance labelling Triman rules",
            retail_channel_note="French specialist retailers, wholesale importers, and localized EU e-commerce",
        )

    if cl == "indonesia":
        if domain_key in ("software_and_digital", "services"):
            return CountryRegulatoryContext(
                country="Indonesia",
                primary_authority="Kominfo (PSE) / Law No. 27/2022 (PDP Law) & Directorate General of Taxes (DJP)",
                framework_summary="Indonesia Personal Data Protection Law (UU PDP No. 27/2022), Kominfo Electronic System Operator (PSE Lingkup Privat) registration obligations, and Indonesian VAT (PPN) digital tax / e-invoicing (e-Faktur) alignment where taxable threshold is reached",
                labeling_focus="Indonesian (Bahasa Indonesia) privacy policy, terms of service, transparent IDR/subscription billing disclosures, and local tax/payment support (QRIS/Virtual Account)",
                search_terms="Indonesia PDP Law Kominfo PSE SaaS tax PPN e-Faktur localization compliance",
                retail_channel_note="direct SaaS self-serve web onboarding, B2B inside sales, and local Indonesian IT/accounting reseller partners",
            )
        if domain_key == "food_and_beverages":
            return CountryRegulatoryContext(
                country="Indonesia",
                primary_authority="BPOM & BPJPH (Halal Certification) (Indonesia)",
                framework_summary="BPOM processed food registration (ML number for imports), BPJPH mandatory Halal certification rules (for applicable categories), and Bahasa Indonesia nutrition/ingredient labels",
                labeling_focus="BPOM ML code, Bahasa Indonesia label, Halal status/non-halal notice, net weight, and expiry",
                search_terms="Indonesia BPOM ML import food registration BPJPH halal compliance",
                retail_channel_note="modern supermarkets, specialty importers, and Indonesian e-commerce marketplaces",
            )
        return CountryRegulatoryContext(
            country="Indonesia",
            primary_authority="Indonesian Customs / SNI & Ministry of Trade",
            framework_summary="Indonesian import licensing, SNI mandatory standards (where applicable), and Bahasa Indonesia labeling requirements",
            labeling_focus="Bahasa Indonesia usage/safety labels, importer registration details, and warranty/service disclosures",
            search_terms="Indonesia import SNI compliance labeling Ministry of Trade",
            retail_channel_note="local Indonesian distributors, authorized dealers, and regional digital marketplaces",
        )

    if cl == "united states":
        if domain_key == "food_and_beverages":
            return CountryRegulatoryContext(
                country="United States",
                primary_authority="US FDA / CBP / FTC (United States)",
                framework_summary="FDA Prior Notice & FSVP food import clearance, FDA Nutrition Facts & allergen declarations (FALCPA + sesame), and FTC Fair Packaging & Labeling Act",
                labeling_focus="English Nutrition Facts panel, allergen line, net quantity in US customary + metric, and US importer/distributor address",
                search_terms="US FDA FSVP CBP food import labelling compliance",
                retail_channel_note="specialty food importers, national natural grocers, and localized US D2C/Amazon channels",
            )
        return CountryRegulatoryContext(
            country="United States",
            primary_authority="US Customs and Border Protection (CBP) / CPSC / FTC",
            framework_summary="US CBP HTS tariff entry & Country-of-Origin marking (19 CFR 134), CPSC product safety standards (where consumer/children goods apply), and state-level sales tax / Prop 65 (California) notices where applicable",
            labeling_focus="Permanent English Country of Origin mark ('Made in ...'), safety warnings, net dimensions/weight, and FTC claim substantiation",
            search_terms="US CBP HTS tariff Country of Origin 19 CFR 134 CPSC FTC compliance",
            retail_channel_note="specialty galleries, wholesale trade distributors, and US e-commerce marketplaces",
        )

    if cl == "brazil":
        return CountryRegulatoryContext(
            country="Brazil",
            primary_authority="Receita Federal / INMETRO / ANVISA (Brazil)",
            framework_summary="Brazilian SISCOMEX import licensing & customs duties (II/IPI/PIS/COFINS/ICMS cascading taxes), INMETRO conformity (where regulated), and ANVISA clearance for food/cosmetics",
            labeling_focus="Mandatory Brazilian Portuguese labeling, importer CNPJ details, tax classification (NCM code), and statutory safety disclosures",
            search_terms="Brazil Receita Federal SISCOMEX INMETRO ANVISA import duty NCM compliance",
            retail_channel_note="licensed Brazilian import distributors, metropolitan design/retail showrooms, and localized BRL channels",
        )

    if cl == "south africa":
        return CountryRegulatoryContext(
            country="South Africa",
            primary_authority="SARS Customs / NRCS / SABS (South Africa)",
            framework_summary="SARS Customs HS tariff & 15% import VAT assessment, NRCS Letter of Authority (regulated goods), and Consumer Protection Act (CPA) English trade descriptions",
            labeling_focus="English statutory trade descriptions, country of origin, importer details, and safety/compliance marks where applicable",
            search_terms="South Africa SARS customs tariff NRCS SABS Consumer Protection Act compliance",
            retail_channel_note="regional importers in Gauteng/Western Cape, architectural/hospitality buyers, and South African retail partners",
        )

    if cl == "australia":
        return CountryRegulatoryContext(
            country="Australia",
            primary_authority="Australian Border Force (ABF) / DAFF / ACCC (Australia)",
            framework_summary="ABF import customs & 10% GST, DAFF strict biosecurity inspection (wooden crates/stone/plant packaging requiring ISPM-15/treatment proof), and ACCC Australian Consumer Law product safety",
            labeling_focus="English consumer safety/care disclosures, country of origin, and ISPM-15 timber-packaging biosecurity compliance",
            search_terms="Australia ABF DAFF biosecurity ISPM-15 ACCC import duty GST compliance",
            retail_channel_note="urban interior galleries, licensed Australian distributors, and localized AUD D2C storefronts",
        )

    lang_label = resolve_display_language(c, target_country=c)
    return CountryRegulatoryContext(
        country=c,
        primary_authority=f"National Customs & Sector Regulators ({c})",
        framework_summary=f"Import customs classification, mandatory {lang_label} product labeling, product safety testing, and tax/GST/VAT compliance in {c}",
        labeling_focus=f"{lang_label} statutory declarations, importer contact, safety notices, and verified certifications required in {c}",
        search_terms=f"{c} import regulations product safety labelling requirements",
        retail_channel_note=f"verified specialist importers, retail partners, and localized digital channels in {c}",
    )
