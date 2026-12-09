"""Centralized, policy-aware external web research tool for Prodapt agents and Copilot.

Provides conservative source authority classification (12 categories),
explainable source quality labeling (HIGH / MEDIUM / LOW / UNVERIFIED),
content verification state tracking (SEARCH_RESULT_ONLY / PAGE_CONTENT_RETRIEVED /
METADATA_VERIFIED / OFFICIAL_SOURCE_MATCHED), tracking-parameter URL normalization,
independent publisher counting, category-aware freshness rules, contradiction
detection, TTL caching, injection sanitization, and honest status differentiation.
Never fabricates URLs, dates, page contents, or statistics.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import inspect
import logging
import os
import re
import threading
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from ..config.config import settings

logger = logging.getLogger(__name__)

# Valid controlled vocabularies exported for reuse by agents, Playbooks, Copilot, and tests
AUTHORITY_CATEGORIES = (
    "OFFICIAL_GOVERNMENT",
    "OFFICIAL_REGULATORY",
    "OFFICIAL_STANDARDS_BODY",
    "OFFICIAL_COMPANY",
    "ACADEMIC_RESEARCH",
    "INDUSTRY_RESEARCH",
    "REPUTABLE_NEWS",
    "PROFESSIONAL_ASSOCIATION",
    "COMMERCIAL_INFORMATION",
    "GENERAL_WEB",
    "SOCIAL_MEDIA",
    "UNKNOWN",
)

QUALITY_LABELS = ("HIGH", "MEDIUM", "LOW", "UNVERIFIED")

VERIFICATION_STATES = (
    "SEARCH_RESULT_ONLY",
    "PAGE_CONTENT_RETRIEVED",
    "METADATA_VERIFIED",
    "OFFICIAL_SOURCE_MATCHED",
)

_TAG_BREAKOUT_RE = re.compile(
    r"</?(?:untrusted_evidence_data|user_message|project_context|conversation_history)[^>]*>",
    re.IGNORECASE,
)

_YEAR_ONLY_RE = re.compile(r"^\s*(\d{4})\s*$")
_YEAR_MONTH_RE = re.compile(r"^\s*(\d{4})[-/](\d{1,2})\s*$")
_ISO_DATE_PREFIX_RE = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})")
_PRICE_NUM_RE = re.compile(
    r"(?:INR|Rs\.?|₹|USD|US\$|\$|EUR|€|GBP|£|JPY|¥|CNY|RMB|AUD|A\$|BRL|R\$|ZAR|IDR|Rp)\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
    re.IGNORECASE,
)
_TARIFF_PCT_RE = re.compile(r"\b(?:tariff|duty|vat|gst|tax)[^.\n]{0,30}?(\d{1,2}(?:\.\d+)?)\s*%", re.IGNORECASE)

_TRACKING_QUERY_PARAMS = frozenset(
    {
        "fbclid",
        "gclid",
        "dclid",
        "yclid",
        "msclkid",
        "mc_cid",
        "mc_eid",
        "ref",
        "ref_src",
        "referrer",
        "source",
        "src",
        "_hsenc",
        "_hsmi",
        "igshid",
        "spm",
        "trk",
        "trkinfo",
    }
)

# Authentic statutory/standards domains (matched strictly by host/suffix, never URL path keywords)
_OFFICIAL_STANDARDS_DOMAINS = (
    "bis.gov.in",
    "iso.org",
    "iec.ch",
    "ieee.org",
    "astm.org",
    "codexalimentarius.org",
    "qcin.org",
    "nabl-india.org",
)

_OFFICIAL_REGULATORY_DOMAINS = (
    "fssai.gov.in",
    "cdsco.gov.in",
    "fda.gov",
    "who.int",
    "rbi.org.in",
    "sebi.gov.in",
    "trai.gov.in",
    "cercind.gov.in",
    "apeda.gov.in",
    "gst.gov.in",
    "mca.gov.in",
    "dgft.gov.in",
    "legalmetrology.gov.in",
    "epfindia.gov.in",
    "cbic.gov.in",
    "incometax.gov.in",
    "consumeraffairs.nic.in",
    "ftc.gov",
    "cbp.gov",
    "ustr.gov",
    "efsa.europa.eu",
    "echa.europa.eu",
    "customs.go.jp",
    "mhlw.go.jp",
    "caa.go.jp",
    "meti.go.jp",
    "pom.go.id",
    "halal.go.id",
    "beacukai.go.id",
    "douane.gouv.fr",
    "economie.gouv.fr",
    "service-public.fr",
    "receita.fazenda.gov.br",
    "anvisa.gov.br",
    "sars.gov.za",
    "abf.gov.au",
    "accc.gov.au",
    "tga.gov.au",
    "wto.org",
    "intracen.org",
    "comtradeplus.un.org",
)

_OFFICIAL_GOVERNMENT_SUFFIXES = (
    ".gov.in",
    ".nic.in",
    ".gov",
    ".gov.uk",
    ".europa.eu",
    ".gob.es",
    ".gouv.fr",
    ".go.jp",
    ".go.id",
    ".gov.au",
    ".gov.br",
    ".gov.za",
    ".govt.nz",
    ".gov.sg",
    ".gc.ca",
    ".gov.cn",
)

_ACADEMIC_SUFFIXES = (".edu", ".ac.in", ".edu.in", ".ac.uk", ".edu.au")
_ACADEMIC_DOMAINS = (
    "arxiv.org",
    "pubmed.ncbi.nlm.nih.gov",
    "ncbi.nlm.nih.gov",
    "sciencedirect.com",
    "springer.com",
    "link.springer.com",
    "nature.com",
    "wiley.com",
    "onlinelibrary.wiley.com",
    "jstor.org",
    "tandfonline.com",
    "sagepub.com",
    "researchgate.net",
    "semanticscholar.org",
    "scholar.google.com",
)

_INDUSTRY_RESEARCH_DOMAINS = (
    "ibef.org",
    "statista.com",
    "oecd.org",
    "worldbank.org",
    "imf.org",
    "mospi.gov.in",
    "euromonitor.com",
    "nielseniq.com",
    "mintel.com",
    "kantar.com",
    "mordorintelligence.com",
    "imarcgroup.com",
    "grandviewresearch.com",
    "techsciresearch.com",
    "mckinsey.com",
    "bcg.com",
    "bain.com",
    "deloitte.com",
    "pwc.in",
    "ey.com",
    "kpmg.com",
    "crisil.com",
    "icra.in",
    "careedge.in",
)

_NEWS_DOMAINS = (
    "reuters.com",
    "livemint.com",
    "economictimes.indiatimes.com",
    "business-standard.com",
    "thehindu.com",
    "indianexpress.com",
    "financialexpress.com",
    "moneycontrol.com",
    "bbc.com",
    "bloomberg.com",
    "ft.com",
    "ptinews.com",
    "ani.in",
)

_PROFESSIONAL_ASSOCIATION_DOMAINS = (
    "ficci.in",
    "assocham.org",
    "cii.in",
    "nasscom.in",
    "phdcci.in",
    "icsi.edu",
    "icai.org",
    "indianspices.com",
    "teaboard.gov.in",
    "coffeeboard.gov.in",
    "fipma.org",
    "iamai.in",
    "raisina.org",
)

_SOCIAL_MEDIA_DOMAINS = (
    "linkedin.com",
    "lnkd.in",
    "twitter.com",
    "x.com",
    "facebook.com",
    "fb.com",
    "instagram.com",
    "youtube.com",
    "youtu.be",
    "reddit.com",
    "quora.com",
    "medium.com",
    "threads.net",
    "pinterest.com",
    "tiktok.com",
)

_SUPPLIER_DIRECTORY_DOMAINS = (
    "made-in-china.com",
    "alibaba.com",
    "aliexpress.com",
    "dhgate.com",
    "exportersindia.com",
    "tradeindia.com",
    "indiamart.com",
    "globalsources.com",
    "accio.com",
    "ec21.com",
    "1688.com",
)

_COMMERCIAL_DOMAINS = (
    "indiafilings.com",
    "vakilsearch.com",
    "corpbiz.io",
    "corpseed.com",
    "cleartax.in",
    "bizprocompliance.com",
    "enterslice.com",
    "taxguru.in",
    "setindiabiz.com",
    "legalkart.com",
    "ezylegal.in",
    "lawrato.com",
    "amazon.in",
    "amazon.com",
    "flipkart.com",
    "indiamart.com",
    "tradeindia.com",
    "made-in-china.com",
    "alibaba.com",
    "aliexpress.com",
    "dhgate.com",
    "exportersindia.com",
    "globalsources.com",
    "accio.com",
    "ec21.com",
    "1688.com",
    "justdial.com",
    "bigbasket.com",
    "blinkit.com",
    "zepto.com",
    "nykaa.com",
    "shopify.com",
    "leadiq.com",
)

_BLOG_HOST_DOMAINS = (
    "wordpress.com",
    "blogspot.com",
    "substack.com",
    "wixsite.com",
    "weebly.com",
    "sites.google.com",
)

_COMMERCIAL_TEXT_CUES = (
    "consultant",
    "consultancy",
    "compliance services",
    "certification services",
    "licensing service",
    "registration service",
    "apply online",
    "book consultation",
    "free quote",
    "hire us",
    "our fees",
    "add to cart",
    "buy now",
    "starting at rs",
    "advocate",
)

# Quality score rubric weights (0.0 to 1.0, explicitly capped by authority & verification rules)
_AUTHORITY_BASE_WEIGHTS = {
    "OFFICIAL_GOVERNMENT": 0.45,
    "OFFICIAL_REGULATORY": 0.45,
    "OFFICIAL_STANDARDS_BODY": 0.45,
    "ACADEMIC_RESEARCH": 0.42,
    "INDUSTRY_RESEARCH": 0.34,
    "REPUTABLE_NEWS": 0.34,
    "PROFESSIONAL_ASSOCIATION": 0.32,
    "OFFICIAL_COMPANY": 0.26,
    "GENERAL_WEB": 0.18,
    "COMMERCIAL_INFORMATION": 0.14,
    "SOCIAL_MEDIA": 0.08,
    "UNKNOWN": 0.00,
}

_OFFICIAL_AUTHORITY_SET = frozenset(
    {"OFFICIAL_GOVERNMENT", "OFFICIAL_REGULATORY", "OFFICIAL_STANDARDS_BODY"}
)

_NOISY_SCRAPER_HOSTS = (
    "rocketreach.co",
    "zoominfo.com",
    "apollo.io",
    "lusha.com",
    "signalhire.com",
    "contactout.com",
    "kaspr.io",
    "skrapp.io",
    "hunter.io",
    "leadiq.com",
)

_NON_FMCG_NOISE_MARKERS = (
    "detergent",
    "laundry soap",
    "dishwash",
    "toothpaste",
    "shampoo",
    "hair oil",
    "fmcg distributor",
    "kirana",
)

_FMCG_CATEGORY_MARKERS = (
    "food",
    "beverage",
    "snack",
    "biscuit",
    "spice",
    "cosmetic",
    "personal care",
    "soap",
    "beauty",
    "fmcg",
    "grocery",
)


@dataclass(frozen=True)
class ExternalResearchResult:
    title: str
    url: str
    snippet: str
    score: float = 0.0
    publisher: str = ""
    published_date: Optional[str] = None
    retrieved_at: str = ""
    source_type: str = "GENERAL_WEB"
    authority_category: str = "GENERAL_WEB"
    quality_label: str = "UNVERIFIED"
    quality_score: float = 0.0
    verification_state: str = "SEARCH_RESULT_ONLY"
    verification_status: str = "EXTERNAL_UNVERIFIED_SNIPPET"
    url_valid: bool = True
    relevance_note: str = ""
    freshness_status: str = "UNKNOWN_DATE"  # CURRENT | OLD_AUTHORITATIVE | POTENTIALLY_OUTDATED | UNKNOWN_DATE
    freshness_note: str = ""
    retrieval_age_days: Optional[int] = None
    country: Optional[str] = None
    limitations: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class ExternalResearchBundle:
    # Status: OK | NO_RESULTS | DISABLED | API_KEY_MISSING | RATE_LIMITED | TIMEOUT | PROVIDER_UNAVAILABLE
    status: str
    query: str
    agent_role: str
    retrieved_at: str
    results: List[ExternalResearchResult] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    evidence_limitations: List[str] = field(default_factory=list)
    stale_source_count: int = 0
    unknown_date_count: int = 0
    missing_url_count: int = 0
    invalid_url_count: int = 0
    independent_publisher_count: int = 0
    high_quality_count: int = 0
    medium_quality_count: int = 0
    low_quality_count: int = 0
    unverified_count: int = 0
    contradiction_detected: bool = False
    cached: bool = False


_cache_lock = threading.Lock()
_tavily_semaphore = threading.BoundedSemaphore(3)
_web_cache: "OrderedDict[Tuple[str, str, int], Tuple[float, ExternalResearchBundle]]" = OrderedDict()
_WEB_CACHE_MAX = 256
_WEB_CACHE_TTL_SECONDS = 3600.0
_last_external_call_ts: float = 0.0
_tavily_cooldown_until: float = 0.0
_TAVILY_COOLDOWN_SECONDS = 120.0


def reset_web_research_cache() -> None:
    """Clear in-memory web research cache and rate-limit cooldown (primarily for automated tests)."""
    global _last_external_call_ts, _tavily_cooldown_until
    with _cache_lock:
        _web_cache.clear()
        _last_external_call_ts = 0.0
        _tavily_cooldown_until = 0.0


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_tavily_key() -> str:
    secret = settings.TAVILY_API_KEY
    raw = secret.get_secret_value().strip() if secret else ""
    if not raw:
        raw = os.getenv("TAVILY_API_KEY", "").strip()
    return raw


def is_external_research_enabled() -> bool:
    """Return True when the external web research toggle is enabled."""
    env_flag = os.getenv("ENABLE_COPILOT_EXTERNAL_RESEARCH")
    if env_flag is not None:
        return env_flag.strip().lower() not in {"0", "false", "no", "off"}
    return bool(settings.ENABLE_COPILOT_EXTERNAL_RESEARCH)


def get_external_research_config_status() -> Tuple[bool, str]:
    """Return (ready, status_code) distinguishing DISABLED vs API_KEY_MISSING vs ENABLED."""
    if not is_external_research_enabled():
        return False, "DISABLED"
    raw = _resolve_tavily_key()
    if not raw or raw in {"stub-key", "CHANGE_ME"}:
        return False, "API_KEY_MISSING"
    return True, "ENABLED"


def is_external_research_configured() -> bool:
    ready, _ = get_external_research_config_status()
    return ready


def _extract_domain(url: str) -> str:
    try:
        parsed = urlparse((url or "").strip())
        host = (parsed.hostname or parsed.netloc or "").lower().strip()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def is_valid_http_url(url: str) -> bool:
    """Validate that url is a syntactically usable http(s) URL without whitespace/script schemes."""
    raw = (url or "").strip()
    if not raw or any(ch.isspace() for ch in raw):
        return False
    try:
        parsed = urlparse(raw)
        if parsed.scheme.lower() not in {"http", "https"}:
            return False
        host = (parsed.hostname or "").lower()
        if not host:
            return False
        if "." not in host and host != "localhost":
            return False
        if host.startswith(".") or host.endswith(".") or ".." in host:
            return False
        return True
    except Exception:
        return False


def normalize_external_url(url: str) -> str:
    """Normalize URL by stripping www., trailing slash, fragments, and tracking query params."""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        if not parsed.scheme or not parsed.netloc:
            return raw.lower()
        host = (parsed.hostname or parsed.netloc).lower()
        if host.startswith("www."):
            host = host[4:]
        port = f":{parsed.port}" if parsed.port and parsed.port not in (80, 443) else ""
        filtered_qs = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if not (k.lower().startswith("utm_") or k.lower() in _TRACKING_QUERY_PARAMS)
        ]
        filtered_qs.sort(key=lambda item: (item[0].lower(), item[1]))
        clean_query = urlencode(filtered_qs)
        clean_path = parsed.path.rstrip("/")
        return urlunparse(
            (parsed.scheme.lower(), f"{host}{port}", clean_path, "", clean_query, "")
        )
    except Exception:
        return raw.lower()


def _matches_host(domain: str, candidates: Iterable[str]) -> bool:
    return any(domain == cand or domain.endswith(f".{cand}") for cand in candidates)


def _matches_suffix(domain: str, suffixes: Iterable[str]) -> bool:
    return any(domain == suf.lstrip(".") or domain.endswith(suf) for suf in suffixes)


def classify_external_source(
    url: str,
    *,
    title: str = "",
    snippet: str = "",
    publisher: str = "",
    product_name: Optional[str] = None,
) -> Tuple[str, str]:
    """Conservatively classify a source into 12 authority categories + legacy verification_status.

    Never promotes commercial blogs or .com/.org sites to OFFICIAL_* solely because URL
    paths or titles include words like 'government', 'official', 'india', or 'regulation'.
    """
    if not is_valid_http_url(url):
        return "UNKNOWN", "EXTERNAL_UNVERIFIED_SNIPPET"

    domain = _extract_domain(url)
    if not domain:
        return "UNKNOWN", "EXTERNAL_UNVERIFIED_SNIPPET"

    # 1. Authentic Official Standards Bodies (domain-verified)
    if _matches_host(domain, _OFFICIAL_STANDARDS_DOMAINS):
        return "OFFICIAL_STANDARDS_BODY", "VERIFIED_OFFICIAL_SOURCE"

    # 2. Authentic Official Regulatory Authorities (domain-verified)
    if _matches_host(domain, _OFFICIAL_REGULATORY_DOMAINS):
        return "OFFICIAL_REGULATORY", "VERIFIED_OFFICIAL_SOURCE"

    # 3. Authentic Official Government Portals (strict TLD suffix check)
    if _matches_suffix(domain, _OFFICIAL_GOVERNMENT_SUFFIXES):
        return "OFFICIAL_GOVERNMENT", "VERIFIED_OFFICIAL_SOURCE"

    # 4. Social Media (check before commercial/title signals; LinkedIn articles are still social)
    if _matches_host(domain, _SOCIAL_MEDIA_DOMAINS):
        return "SOCIAL_MEDIA", "EXTERNAL_UNVERIFIED_SNIPPET"

    # 5. Academic Research
    if _matches_suffix(domain, _ACADEMIC_SUFFIXES) or _matches_host(domain, _ACADEMIC_DOMAINS):
        return "ACADEMIC_RESEARCH", "CREDIBLE_SECONDARY_SOURCE"

    # 6. Professional / Industry Associations
    if _matches_host(domain, _PROFESSIONAL_ASSOCIATION_DOMAINS):
        return "PROFESSIONAL_ASSOCIATION", "CREDIBLE_SECONDARY_SOURCE"

    # 7. Recognized Industry Research
    if _matches_host(domain, _INDUSTRY_RESEARCH_DOMAINS):
        return "INDUSTRY_RESEARCH", "CREDIBLE_SECONDARY_SOURCE"

    # 8. Reputable News Publishers
    if _matches_host(domain, _NEWS_DOMAINS):
        return "REPUTABLE_NEWS", "CREDIBLE_SECONDARY_SOURCE"

    # 9. Commercial Consultancies, Marketplaces & Vendor Pages
    if _matches_host(domain, _COMMERCIAL_DOMAINS):
        return "COMMERCIAL_INFORMATION", "EXTERNAL_UNVERIFIED_SNIPPET"

    # Host blogs cannot impersonate official/company domains
    is_blog_host = _matches_host(domain, _BLOG_HOST_DOMAINS)

    combined_text = f"{domain} {publisher} {title} {snippet}".lower()
    if any(cue in combined_text for cue in _COMMERCIAL_TEXT_CUES):
        return "COMMERCIAL_INFORMATION", "EXTERNAL_UNVERIFIED_SNIPPET"

    # 10. Official Company / Brand Site (only when domain matches non-trivial product/brand token)
    if product_name and not is_blog_host:
        brand_tokens = [
            tok.lower()
            for tok in re.findall(r"[a-zA-Z]{4,}", product_name)
            if tok.lower()
            not in {
                "water",
                "purifier",
                "smart",
                "organic",
                "natural",
                "india",
                "product",
                "home",
                "filter",
                "bottle",
                "snacks",
                "chips",
                "coffee",
                "masala",
                "sweater",
            }
        ]
        sld = domain.split(".")[0]
        if any(tok == sld or (len(tok) >= 5 and tok in sld) for tok in brand_tokens):
            return "OFFICIAL_COMPANY", "CREDIBLE_SECONDARY_SOURCE"

    # 11. General Web (independent site or blog host)
    return "GENERAL_WEB", "EXTERNAL_UNVERIFIED_SNIPPET"


def parse_publication_date(raw_value: Optional[str]) -> Optional[date]:
    """Parse external publication date safely; never invent a date."""
    if not raw_value or not isinstance(raw_value, str):
        return None
    cleaned = raw_value.strip()
    if not cleaned:
        return None
    m_iso = _ISO_DATE_PREFIX_RE.match(cleaned)
    if m_iso:
        try:
            return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            pass
    m_ym = _YEAR_MONTH_RE.match(cleaned)
    if m_ym:
        try:
            return date(int(m_ym.group(1)), int(m_ym.group(2)), 1)
        except ValueError:
            pass
    m_y = _YEAR_ONLY_RE.match(cleaned)
    if m_y:
        yr = int(m_y.group(1))
        if 1950 <= yr <= 2100:
            return date(yr, 1, 1)
    return None


def classify_external_freshness(
    published_date_raw: Optional[str],
    *,
    source_type: str,
    agent_role: str,
    retrieved_dt: Optional[datetime] = None,
) -> Tuple[str, str, Optional[int]]:
    """Classify freshness distinguishing OLD_AUTHORITATIVE, POTENTIALLY_OUTDATED, CURRENT, and UNKNOWN_DATE."""
    ref_date = (retrieved_dt or datetime.now(timezone.utc)).date()
    parsed = parse_publication_date(published_date_raw)
    if parsed is None:
        return (
            "UNKNOWN_DATE",
            "Publication date not provided by source; do not assume current.",
            None,
        )

    age_days = max(0, (ref_date - parsed).days)
    market_max_days = int(getattr(settings, "EXTERNAL_FRESHNESS_MAX_AGE_DAYS", 730))
    reg_max_days = int(getattr(settings, "EXTERNAL_REGULATORY_MAX_AGE_DAYS", 1825))

    if source_type in _OFFICIAL_AUTHORITY_SET or agent_role == "compliance_validator":
        if age_days <= reg_max_days:
            return ("CURRENT", f"Official/regulatory publication ({age_days} days old).", age_days)
        return (
            "OLD_AUTHORITATIVE",
            f"Older authoritative regulatory reference ({age_days} days old); statutes may remain active—check for amendments.",
            age_days,
        )

    if agent_role == "success_analog_advisor" and age_days > market_max_days:
        return (
            "OLD_AUTHORITATIVE",
            f"Historical case study ({age_days} days old); treat market benchmarks retrospectively.",
            age_days,
        )

    if age_days <= market_max_days:
        return ("CURRENT", f"Published within current freshness window ({age_days} days old).", age_days)
    return (
        "POTENTIALLY_OUTDATED",
        f"Source published {age_days} days ago (exceeds {market_max_days}-day window); market prices/trends may have shifted.",
        age_days,
    )


def determine_verification_state(
    *,
    authority_category: str,
    url_valid: bool,
    publisher: str,
    published_date: Optional[str],
    raw_content_retrieved: bool = False,
) -> str:
    """Assign strictly accurate verification state reflecting actual retrieval operations."""
    if raw_content_retrieved:
        return "PAGE_CONTENT_RETRIEVED"
    if authority_category in _OFFICIAL_AUTHORITY_SET and url_valid:
        return "OFFICIAL_SOURCE_MATCHED"
    if url_valid and publisher and published_date:
        return "METADATA_VERIFIED"
    return "SEARCH_RESULT_ONLY"


def assess_external_source_quality(
    *,
    url: str,
    title: str = "",
    snippet: str = "",
    publisher: Optional[str] = None,
    published_date: Optional[str] = None,
    agent_role: str = "general",
    product_name: Optional[str] = None,
    raw_content_retrieved: bool = False,
    retrieved_dt: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Explainable, conservative quality assessment for a single external source."""
    url_valid = is_valid_http_url(url)
    extracted_pub = (publisher or _extract_domain(url) or "").strip()
    authority, legacy_ver_status = classify_external_source(
        url,
        title=title,
        snippet=snippet,
        publisher=extracted_pub,
        product_name=product_name,
    )
    freshness_status, freshness_note, age_days = classify_external_freshness(
        published_date,
        source_type=authority,
        agent_role=agent_role,
        retrieved_dt=retrieved_dt,
    )
    verification_state = determine_verification_state(
        authority_category=authority,
        url_valid=url_valid,
        publisher=extracted_pub,
        published_date=published_date,
        raw_content_retrieved=raw_content_retrieved,
    )

    limitations: List[str] = []
    if not url_valid:
        limitations.append("Source URL is missing or invalid; link cannot be independently opened.")
    if not extracted_pub:
        limitations.append("Publisher/domain could not be identified.")
    if freshness_status == "UNKNOWN_DATE":
        limitations.append("Publication date missing; currency cannot be assumed.")
    elif freshness_status == "POTENTIALLY_OUTDATED":
        limitations.append(freshness_note)
    elif freshness_status == "OLD_AUTHORITATIVE":
        limitations.append("Older official/historical record; verify current applicability or amendments.")
    if verification_state == "SEARCH_RESULT_ONLY":
        limitations.append("Only search-result snippet retrieved; full source page was not fetched.")
    elif verification_state == "OFFICIAL_SOURCE_MATCHED":
        limitations.append("Matched official domain, but only search snippet was retrieved unless full text is cited.")
    if authority == "COMMERCIAL_INFORMATION":
        if _matches_host(extracted_pub, _SUPPLIER_DIRECTORY_DOMAINS):
            limitations.append("Wholesale/B2B supplier directory listing — proves supply offers, NOT consumer demand or legal compliance.")
        else:
            limitations.append("Commercial/consultancy source; cannot independently establish legal compliance or market demand.")
    elif authority == "SOCIAL_MEDIA":
        limitations.append("Social media source; cannot independently establish factual or regulatory claims.")

    # Compute documented numeric score [0.0, 1.0]
    score = _AUTHORITY_BASE_WEIGHTS.get(authority, 0.0)
    if url_valid and extracted_pub:
        score += 0.20
    if freshness_status == "CURRENT":
        score += 0.20
    elif freshness_status == "OLD_AUTHORITATIVE":
        score += 0.10
    elif freshness_status == "UNKNOWN_DATE":
        score -= 0.08
    elif freshness_status == "POTENTIALLY_OUTDATED":
        score -= 0.12

    if verification_state == "PAGE_CONTENT_RETRIEVED":
        score += 0.15
    elif verification_state == "OFFICIAL_SOURCE_MATCHED" and freshness_status == "CURRENT":
        score += 0.12
    elif verification_state == "METADATA_VERIFIED":
        score += 0.05

    quality_score = round(max(0.0, min(1.0, score)), 4)

    # Apply conservative quality label caps (explicit & explainable)
    if not url_valid or not extracted_pub or authority in {"UNKNOWN", "SOCIAL_MEDIA"} or not (snippet or "").strip():
        quality_label = "UNVERIFIED"
    elif authority in {"COMMERCIAL_INFORMATION", "GENERAL_WEB"}:
        quality_label = "LOW"
    elif freshness_status == "POTENTIALLY_OUTDATED":
        quality_label = "LOW"
    elif authority in _OFFICIAL_AUTHORITY_SET | {"ACADEMIC_RESEARCH"}:
        if freshness_status == "CURRENT":
            quality_label = "HIGH"
        else:
            # Rule 3 & Rule 4: missing date or older official record is capped at MEDIUM pending verification
            quality_label = "MEDIUM"
    elif authority in {"INDUSTRY_RESEARCH", "REPUTABLE_NEWS", "PROFESSIONAL_ASSOCIATION", "OFFICIAL_COMPANY"}:
        if freshness_status == "UNKNOWN_DATE" and verification_state != "PAGE_CONTENT_RETRIEVED":
            quality_label = "LOW"
        else:
            quality_label = "MEDIUM"
    else:
        quality_label = "LOW"

    return {
        "authority_category": authority,
        "verification_status": legacy_ver_status,
        "verification_state": verification_state,
        "quality_label": quality_label,
        "quality_score": quality_score,
        "url_valid": url_valid,
        "publisher": extracted_pub,
        "freshness_status": freshness_status,
        "freshness_note": freshness_note,
        "retrieval_age_days": age_days,
        "limitations": limitations,
    }


def _source_priority_rank(authority_category: str) -> int:
    order = {
        "OFFICIAL_REGULATORY": 0,
        "OFFICIAL_STANDARDS_BODY": 0,
        "OFFICIAL_GOVERNMENT": 1,
        "ACADEMIC_RESEARCH": 2,
        "INDUSTRY_RESEARCH": 3,
        "PROFESSIONAL_ASSOCIATION": 4,
        "REPUTABLE_NEWS": 5,
        "OFFICIAL_COMPANY": 6,
        "GENERAL_WEB": 7,
        "COMMERCIAL_INFORMATION": 8,
        "SOCIAL_MEDIA": 9,
        "UNKNOWN": 10,
    }
    return order.get(authority_category, 10)


def _freshness_priority_rank(freshness_status: str) -> int:
    order = {
        "CURRENT": 0,
        "OLD_AUTHORITATIVE": 1,
        "UNKNOWN_DATE": 2,
        "POTENTIALLY_OUTDATED": 3,
    }
    return order.get(freshness_status, 4)


def _sanitize_snippet(text: str) -> str:
    cleaned = _TAG_BREAKOUT_RE.sub("[TAG_REMOVED]", text or "")
    cleaned = re.sub(r"[#*_`]+", " ", cleaned)
    cleaned = re.sub(r"\s*\|\s*", " ", cleaned)
    return " ".join(cleaned.split())[:600]


def _is_noisy_or_off_domain_result(
    *,
    url: str,
    title: str,
    snippet: str,
    category: Optional[str] = None,
    product_name: Optional[str] = None,
) -> bool:
    """Filter out directory/contact scrapers and blatant FMCG cross-domain pollution."""
    host = _extract_domain(url)
    if host and _matches_host(host, _NOISY_SCRAPER_HOSTS):
        return True
    blob = f"{title} {snippet}".lower()
    if "get email" in blob and "phone" in blob and ("ceo" in blob or "director" in blob or "employees" in blob):
        return True
    cat_prod = f"{category or ''} {product_name or ''}".lower()
    is_fmcg_product = any(tok in cat_prod for tok in _FMCG_CATEGORY_MARKERS)
    if cat_prod and not is_fmcg_product:
        if any(m in blob for m in _NON_FMCG_NOISE_MARKERS):
            # Reject only when snippet does not meaningfully overlap product subject terms
            subj_tokens = [w for w in re.findall(r"[a-z]{4,}", cat_prod) if w not in ("product", "export", "market")]
            if not any(tok in blob for tok in subj_tokens[:4]):
                return True
    # Reject blatantly off-subject toy/thrift/unrelated-tradition noise when evaluating stone/cultural sculptures
    if any(tok in cat_prod for tok in ("sculpture", "statue", "marble", "carv", "handicraft")):
        off_topic_tokens = ("marble run", "marble race", "thrift store", "flea market haul", "action figure")
        if any(ot in blob for ot in off_topic_tokens):
            return True
        if "chinese" in cat_prod and any(ot in blob for ot in ("venus de milo", "greek goddess", "roman bust", "christian angel")) and "chinese" not in blob:
            return True
    return False


def _detect_external_contradictions(results: List[ExternalResearchResult]) -> Tuple[bool, Optional[str]]:
    """Detect opposing claims or wide price dispersion across distinct publishers."""
    if len(results) < 2:
        return False, None

    texts = [(r.publisher or r.url, r.snippet.lower()) for r in results]
    opposing_pairs = (
        ("mandatory", "exempt"),
        ("required", "not required"),
        ("banned", "permitted"),
        ("prohibited", "allowed"),
        ("rising demand", "declining demand"),
        ("growth", "contraction"),
    )
    for pos, neg in opposing_pairs:
        pos_pubs = {pub for pub, t in texts if pos in t}
        neg_pubs = {pub for pub, t in texts if neg in t}
        if pos_pubs and neg_pubs and (pos_pubs != neg_pubs or len(pos_pubs | neg_pubs) >= 2):
            return (
                True,
                f"External sources contain opposing claims ('{pos}' vs '{neg}'); verify primary sources before deciding.",
            )

    prices: List[float] = []
    pcts: List[float] = []
    for _, t in texts:
        for m in _PRICE_NUM_RE.findall(t):
            try:
                val = float(m.replace(",", ""))
                if val > 0:
                    prices.append(val)
            except ValueError:
                continue
        for pm in _TARIFF_PCT_RE.findall(t):
            try:
                pcts.append(float(pm))
            except ValueError:
                continue
    if len(prices) >= 2 and min(prices) > 0 and (max(prices) / min(prices)) >= 2.0:
        return (
            True,
            f"External price figures diverge widely ({min(prices):.0f} to {max(prices):.0f}); check currency and SKU/pack-size comparability.",
        )
    if len(pcts) >= 2 and (max(pcts) - min(pcts)) >= 10.0:
        return (
            True,
            f"External tariff/tax percentage figures diverge ({min(pcts):.1f}% to {max(pcts):.1f}%); verify current HS code schedule.",
        )
    return False, None


def _extract_raw_search_entries(
    query: str,
    *,
    max_results: int,
    agent_role: str,
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    country: Optional[str] = None,
) -> ExternalResearchBundle:
    global _last_external_call_ts, _tavily_cooldown_until
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()
    cleaned = " ".join((query or "").split())[:300]
    if not cleaned:
        return ExternalResearchBundle(
            status="NO_RESULTS",
            query="",
            agent_role=agent_role,
            retrieved_at=now_iso,
            warnings=["Empty external research query skipped."],
            evidence_limitations=["No research query could be formed from supplied inputs."],
        )

    ready, cfg_status = get_external_research_config_status()
    if not ready:
        if cfg_status == "DISABLED":
            msg = "External web research feature is disabled (ENABLE_COPILOT_EXTERNAL_RESEARCH=false)."
        else:
            msg = "External web research API key is missing (TAVILY_API_KEY not configured)."
        return ExternalResearchBundle(
            status=cfg_status,
            query=cleaned,
            agent_role=agent_role,
            retrieved_at=now_iso,
            warnings=[msg],
            evidence_limitations=[msg],
        )

    capped_max = max(1, min(max_results, 5))
    cache_key = (agent_role, f"{cleaned.lower()}|{(product_name or '').lower()}", capped_max)
    now_mono = time.monotonic()

    with _cache_lock:
        cached_item = _web_cache.get(cache_key)
        if cached_item is not None:
            cached_at, cached_bundle = cached_item
            if now_mono - cached_at < _WEB_CACHE_TTL_SECONDS:
                _web_cache.move_to_end(cache_key)
                return ExternalResearchBundle(
                    status=cached_bundle.status,
                    query=cached_bundle.query,
                    agent_role=agent_role,
                    retrieved_at=cached_bundle.retrieved_at,
                    results=list(cached_bundle.results),
                    warnings=list(cached_bundle.warnings),
                    evidence_limitations=list(cached_bundle.evidence_limitations),
                    stale_source_count=cached_bundle.stale_source_count,
                    unknown_date_count=cached_bundle.unknown_date_count,
                    missing_url_count=cached_bundle.missing_url_count,
                    invalid_url_count=cached_bundle.invalid_url_count,
                    independent_publisher_count=cached_bundle.independent_publisher_count,
                    high_quality_count=cached_bundle.high_quality_count,
                    medium_quality_count=cached_bundle.medium_quality_count,
                    low_quality_count=cached_bundle.low_quality_count,
                    unverified_count=cached_bundle.unverified_count,
                    contradiction_detected=cached_bundle.contradiction_detected,
                    cached=True,
                )
            _web_cache.pop(cache_key, None)

        elapsed = now_mono - _last_external_call_ts
        if _last_external_call_ts > 0.0 and elapsed < 0.25:
            time.sleep(0.25 - elapsed)
        _last_external_call_ts = time.monotonic()

    if now_mono < _tavily_cooldown_until:
        cooldown_msg = "External web research quota cooldown active after recent rate-limit; continuing with local evidence."
        return ExternalResearchBundle(
            status="RATE_LIMITED",
            query=cleaned,
            agent_role=agent_role,
            retrieved_at=now_iso,
            warnings=[cooldown_msg],
            evidence_limitations=[cooldown_msg],
        )

    api_key = _resolve_tavily_key()
    try:
        from tavily import TavilyClient  # type: ignore

        client = TavilyClient(api_key=api_key)
        timeout_sec = float(getattr(settings, "EXTERNAL_RESEARCH_TIMEOUT_SECONDS", 12.0))
        search_kwargs: Dict[str, Any] = {
            "query": cleaned,
            "max_results": capped_max,
            "search_depth": "basic",
        }
        try:
            sig = inspect.signature(client.search)
            if "timeout" in sig.parameters or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            ):
                search_kwargs["timeout"] = timeout_sec
        except (TypeError, ValueError):
            pass

        with _tavily_semaphore:
            try:
                resp = client.search(**search_kwargs)
            except Exception as first_exc:
                err_low = str(first_exc).lower()
                is_transient = isinstance(first_exc, TimeoutError) or "timeout" in err_low or "timed out" in err_low or "502" in err_low or "503" in err_low
                if is_transient:
                    time.sleep(0.35)
                    resp = client.search(**search_kwargs)
                else:
                    raise
        items: List[ExternalResearchResult] = []
        seen_urls: set[str] = set()
        missing_url_count = 0
        invalid_url_count = 0
        stale_count = 0
        unknown_date_count = 0
        duplicate_url_count = 0
        filtered_noise_count = 0

        for entry in (resp or {}).get("results") or []:
            url = str(entry.get("url") or "").strip()
            snippet = _sanitize_snippet(str(entry.get("content") or ""))
            if not snippet:
                continue
            if not url:
                missing_url_count += 1
                continue
            if not is_valid_http_url(url):
                invalid_url_count += 1
                continue
            title_raw = str(entry.get("title") or "External Web Source").strip()
            if _is_noisy_or_off_domain_result(
                url=url,
                title=title_raw,
                snippet=snippet,
                category=category,
                product_name=product_name,
            ):
                filtered_noise_count += 1
                continue
            norm_url = normalize_external_url(url)
            if norm_url in seen_urls:
                duplicate_url_count += 1
                continue
            seen_urls.add(norm_url)

            title = _sanitize_snippet(title_raw)[:200] or "External Web Source"
            pub_date = entry.get("published_date") or entry.get("publishedDate")
            pub_date_str = str(pub_date).strip()[:32] if pub_date else None
            raw_content = str(entry.get("raw_content") or "").strip()
            has_page_content = bool(raw_content and len(raw_content) > len(snippet))

            assessment = assess_external_source_quality(
                url=url,
                title=title,
                snippet=snippet,
                published_date=pub_date_str,
                agent_role=agent_role,
                product_name=product_name,
                raw_content_retrieved=has_page_content,
                retrieved_dt=now_dt,
            )
            if assessment["freshness_status"] == "POTENTIALLY_OUTDATED":
                stale_count += 1
            elif assessment["freshness_status"] == "UNKNOWN_DATE":
                unknown_date_count += 1

            items.append(
                ExternalResearchResult(
                    title=title[:200],
                    url=url,
                    snippet=snippet,
                    score=float(entry.get("score") or 0.0),
                    publisher=assessment["publisher"],
                    published_date=pub_date_str,
                    retrieved_at=now_iso,
                    source_type=assessment["authority_category"],
                    authority_category=assessment["authority_category"],
                    quality_label=assessment["quality_label"],
                    quality_score=assessment["quality_score"],
                    verification_state=assessment["verification_state"],
                    verification_status=assessment["verification_status"],
                    url_valid=assessment["url_valid"],
                    relevance_note=f"Retrieved for {agent_role}: {cleaned[:100]}",
                    freshness_status=assessment["freshness_status"],
                    freshness_note=assessment["freshness_note"],
                    retrieval_age_days=assessment["retrieval_age_days"],
                    country=country,
                    limitations=list(assessment["limitations"]),
                )
            )

        # Prefer higher quality + official authority + fresher evidence, breaking ties by score
        _q_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "UNVERIFIED": 3}
        items.sort(
            key=lambda r: (
                _q_rank.get(r.quality_label, 4),
                _source_priority_rank(r.authority_category),
                _freshness_priority_rank(r.freshness_status),
                -r.score,
            )
        )

        unique_publishers = {r.publisher for r in items if r.publisher}
        independent_publisher_count = len(unique_publishers)
        high_count = sum(1 for r in items if r.quality_label == "HIGH")
        med_count = sum(1 for r in items if r.quality_label == "MEDIUM")
        low_count = sum(1 for r in items if r.quality_label == "LOW")
        unver_count = sum(1 for r in items if r.quality_label == "UNVERIFIED")

        limitations: List[str] = []
        warnings: List[str] = []
        if not items:
            warnings.append("External search returned no verifiable web results with valid source URLs.")
            limitations.append("No verifiable external web results found for this query.")
        if missing_url_count > 0:
            limitations.append(f"Excluded {missing_url_count} external result(s) missing source URLs.")
        if invalid_url_count > 0:
            limitations.append(f"Excluded {invalid_url_count} external result(s) with invalid URLs.")
        if len(items) > 1 and independent_publisher_count < len(items):
            limitations.append(
                f"{len(items)} URLs came from only {independent_publisher_count} independent publisher(s); same-publisher URLs are not counted as independent corroboration."
            )
        if duplicate_url_count > 0:
            limitations.append(f"Deduplicated {duplicate_url_count} duplicate/tracking-parameter URL variation(s).")
        if filtered_noise_count > 0:
            limitations.append(
                f"Filtered out {filtered_noise_count} low-relevance directory/off-domain search hit(s)."
            )
        if stale_count > 0:
            msg = f"{stale_count} external source(s) may be outdated for time-sensitive claims."
            warnings.append(msg)
            limitations.append(msg)
        if unknown_date_count > 0:
            limitations.append(
                f"{unknown_date_count} external source(s) lack a publication date; currency cannot be assumed."
            )
        if items and all(r.verification_state == "SEARCH_RESULT_ONLY" for r in items):
            limitations.append("External results reflect search-result snippets only; full page text was not verified.")

        contradiction_detected, conflict_msg = _detect_external_contradictions(items)
        if contradiction_detected and conflict_msg:
            warnings.append(conflict_msg)
            limitations.append(conflict_msg)

        bundle = ExternalResearchBundle(
            status="OK" if items else "NO_RESULTS",
            query=cleaned,
            agent_role=agent_role,
            retrieved_at=now_iso,
            results=items,
            warnings=warnings,
            evidence_limitations=limitations,
            stale_source_count=stale_count,
            unknown_date_count=unknown_date_count,
            missing_url_count=missing_url_count,
            invalid_url_count=invalid_url_count,
            independent_publisher_count=independent_publisher_count,
            high_quality_count=high_count,
            medium_quality_count=med_count,
            low_quality_count=low_count,
            unverified_count=unver_count,
            contradiction_detected=contradiction_detected,
            cached=False,
        )
        with _cache_lock:
            _web_cache[cache_key] = (time.monotonic(), bundle)
            while len(_web_cache) > _WEB_CACHE_MAX:
                _web_cache.popitem(last=False)
        return bundle

    except Exception as exc:
        err_name = type(exc).__name__
        err_msg = str(exc).lower()
        is_rl = "429" in err_msg or "rate" in err_msg or "quota" in err_msg
        is_timeout = isinstance(exc, TimeoutError) or "timeout" in err_msg or "timed out" in err_msg
        if is_rl:
            status = "RATE_LIMITED"
            _tavily_cooldown_until = time.monotonic() + _TAVILY_COOLDOWN_SECONDS
            warn = "External web research rate-limited or quota exhausted."
        elif is_timeout:
            status = "TIMEOUT"
            warn = f"External web research timed out ({err_name}); proceeding without invented external facts."
        else:
            status = "PROVIDER_UNAVAILABLE"
            warn = f"External web research provider unavailable ({err_name}); proceeding without invented external facts."
        logger.warning("External web research %s (%s); continuing with local evidence.", status, err_name)
        return ExternalResearchBundle(
            status=status,
            query=cleaned,
            agent_role=agent_role,
            retrieved_at=now_iso,
            warnings=[warn],
            evidence_limitations=[warn],
        )


def search_external_market_context(query: str, *, max_results: int = 3) -> List[ExternalResearchResult]:
    """Query Tavily when configured; return [] silently if disabled or unavailable."""
    bundle = _extract_raw_search_entries(query, max_results=max_results, agent_role="general")
    return list(bundle.results)


def build_agent_research_query(
    agent_role: str,
    *,
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    country: str = "India",
    key_terms: Optional[Iterable[str]] = None,
) -> str:
    """Build focused search query tailored to each agent's role, domain, and target country."""
    from ..services.geography_service import get_country_regulatory_context, infer_target_country
    from ..services.product_domain_service import classify_product_domain

    prod = (product_name or "").strip()
    cat = (category or "").strip()
    loc = (location or "").strip()
    resolved_country = infer_target_country(loc, default=country or "India")
    # Avoid redundant or conflicting country suffixes ("Japan India" or "Japan Japan")
    if not loc:
        geo = resolved_country
    elif resolved_country.lower() in loc.lower():
        geo = loc
    else:
        geo = f"{loc} {resolved_country}".strip()

    domain = classify_product_domain(product_name=prod or None, category=cat or None)
    reg_ctx = get_country_regulatory_context(resolved_country, domain.domain_key)

    # Prefer clear domain + product phrasing so web search pulls authoritative market/reg results
    if prod and cat and cat.lower() not in prod.lower():
        subject = f"{prod} {cat}"
    else:
        subject = prod or cat or domain.domain_label

    domain_facet = domain.research_facets[0] if domain.research_facets else ""
    secondary_facet = domain.research_facets[1] if len(domain.research_facets) > 1 else domain_facet
    third_facet = domain.research_facets[2] if len(domain.research_facets) > 2 else domain_facet
    # Scrub any hardcoded 'India' inside static facets if targeting non-India country
    if resolved_country.lower() != "india":
        import re as _re

        domain_facet = " ".join(_re.sub(r"\b(?:India|Indian|kirana|FSSAI|IndiaMART|GST)\b", "", domain_facet, flags=_re.I).split())
        secondary_facet = " ".join(_re.sub(r"\b(?:India|Indian|kirana|FSSAI|IndiaMART|GST)\b", "", secondary_facet, flags=_re.I).split())
        third_facet = " ".join(_re.sub(r"\b(?:India|Indian|kirana|FSSAI|IndiaMART|GST)\b", "", third_facet, flags=_re.I).split())

    extras = " ".join(str(x).strip() for x in (key_terms or []) if x and str(x).strip())[:90]

    role_templates = {
        "product_profiler": f"{subject} market standards specifications attributes {domain_facet} {resolved_country}",
        "location_recommender": f"{subject} import market demand competition trade barriers retail channels {secondary_facet} {geo}",
        "cultural_analyst": f"{subject} consumer preferences cultural adoption language buying habits {geo}",
        "success_analog_advisor": f"{subject} brand expansion case study market entry {geo}",
        "creative_modifier": f"{subject} product positioning language localization consumer appeal {geo}",
        "visual_adaptation": f"{subject} labeling packaging design requirements {reg_ctx.search_terms} {geo}",
        "geo_intelligence": f"{geo} maritime ports freight logistics distribution corridors retail hubs {cat or subject}",
        "compliance_validator": f"{cat or subject} {reg_ctx.search_terms} official regulations customs compliance {geo}",
        "risk_simulator": f"{subject} import tariffs breakage supply chain regulatory risks {secondary_facet} {geo}",
        "business_growth_optimizer": f"{subject} landed cost wholesale retail pricing channels distribution margins {third_facet} {geo}",
    }
    base = role_templates.get(agent_role, f"{subject} market analysis {domain_facet} {geo}")
    combined = f"{base} {extras}".strip()
    return " ".join(combined.split())[:300]


def research_for_agent_role(
    agent_role: str,
    *,
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    country: str = "India",
    key_terms: Optional[Iterable[str]] = None,
    max_results: int = 3,
) -> ExternalResearchBundle:
    """Execute role-targeted cached external research with full metadata, authority, quality, and honest status."""
    query = build_agent_research_query(
        agent_role,
        product_name=product_name,
        category=category,
        location=location,
        country=country,
        key_terms=key_terms,
    )
    return _extract_raw_search_entries(
        query,
        max_results=max_results,
        agent_role=agent_role,
        product_name=product_name,
        category=category,
        country=country,
    )
