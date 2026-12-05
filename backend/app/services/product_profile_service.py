"""Product file ingestion, multimodal/document extraction, conflict detection, and profile confirmation."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import logging
import os
from pathlib import Path
import re
import tempfile
import uuid
from uuid import UUID
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config.config import settings
from ..llm import LLMError, generate_structured, generate_structured_from_image
from ..models.knowledge_document import DocumentType
from ..models.product import Product
from ..models.product_asset import AssetKind, ExtractionStatus, ProductAsset
from .document_storage_service import (
    PayloadTooLargeError,
    StorageValidationError,
    sanitize_original_filename,
    validate_file_signature,
)
from .text_extraction_service import (
    ExtractionError,
    ScannedPDFUnsupportedError,
    _extract_docx,
    _extract_pdf,
    normalize_extracted_text,
)

logger = logging.getLogger(__name__)

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent

_IMAGE_EXTENSIONS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

_DOC_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".csv",
    ".xlsx",
}

_SAFE_STORED_ASSET_RE = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{2,5}$")

_VALID_IMAGE_ROLES = {
    "front",
    "back",
    "packaging",
    "ingredient_label",
    "nutrition_label",
    "appearance",
    "reference",
}

_VALID_DOC_CATEGORIES = {
    "specification",
    "catalogue",
    "label_doc",
    "nutrition_sheet",
    "compliance_doc",
    "reference",
}

_FOOD_KEYWORDS = (
    "food",
    "beverage",
    "drink",
    "snack",
    "spice",
    "masala",
    "biscuit",
    "dairy",
    "bakery",
    "tea",
    "coffee",
    "juice",
    "grain",
    "millet",
    "pickle",
    "sauce",
    "confectionery",
)

# Canonical ordered profile fields displayed in Extraction Review & Confirmation
PROFILE_FIELDS: Tuple[Tuple[str, str, bool], ...] = (
    ("name", "Product Name", False),
    ("brand_name", "Brand Name", False),
    ("category", "Product Category", False),
    ("subcategory", "Product Subcategory", False),
    ("description", "Product Description", False),
    ("product_type", "Product Type", False),
    ("base_price", "Current Selling Price", False),
    ("currency", "Currency", False),
    ("package_size", "Package Size / Quantity", False),
    ("production_cost", "Approximate Production Cost", False),
    ("distribution_model", "Distribution Model", False),
    ("sales_channels", "Sales Channels", False),
    ("target_customers", "Existing Target Customers", False),
    ("current_markets", "Current Selling Regions", False),
    ("market_positioning", "Current Market Positioning", False),
    ("competitors", "Known Competitors", False),
    ("ingredients_or_materials", "Ingredients / Core Materials", True),
    ("ingredient_proportions", "Ingredient Quantities / Proportions", True),
    ("nutritional_info", "Nutritional Information", True),
    ("allergens", "Allergens", True),
    ("shelf_life", "Shelf Life", True),
    ("storage_conditions", "Storage Conditions", True),
    ("manufacturing_info", "Manufacturing Information", False),
    ("packaging_materials", "Packaging Materials", False),
    ("certifications", "Existing Certifications", False),
    ("dietary_attributes", "Dietary Attributes", True),
)


class ProductProfileServiceError(Exception):
    """Base error for product asset storage or profile extraction."""


class ProductNotFoundError(ProductProfileServiceError):
    """Raised when the target product does not exist."""


class AssetNotFoundError(ProductProfileServiceError):
    """Raised when the requested product asset does not exist."""


class _LLMCustomAttribute(BaseModel):
    """Domain-specific extracted attribute outside canonical fields."""

    name: str
    value: str
    page_number: Optional[int] = None


class _LLMExtractedProductFields(BaseModel):
    """Structured extraction output returned by text/vision LLM extractors."""

    product_name: Optional[str] = None
    brand_name: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    description: Optional[str] = None
    package_size: Optional[str] = None
    selling_price: Optional[float] = None
    currency: Optional[str] = None
    production_cost: Optional[float] = None
    distribution_model: Optional[str] = None
    sales_channels: Optional[str] = None
    target_customers: Optional[str] = None
    current_markets: List[str] = Field(default_factory=list)
    market_positioning: Optional[str] = None
    competitors: List[str] = Field(default_factory=list)
    ingredients_or_materials: List[str] = Field(default_factory=list)
    ingredient_proportions: Optional[str] = None
    nutritional_info: Optional[str] = None
    allergens: List[str] = Field(default_factory=list)
    shelf_life: Optional[str] = None
    storage_conditions: Optional[str] = None
    manufacturing_info: Optional[str] = None
    packaging_materials: Optional[str] = None
    certifications: List[str] = Field(default_factory=list)
    dietary_attributes: List[str] = Field(default_factory=list)
    custom_attributes: List[_LLMCustomAttribute] = Field(default_factory=list)
    visible_label_text: Optional[str] = None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_product_storage_root(storage_dir: Optional[str | Path] = None) -> Path:
    raw = Path(storage_dir if storage_dir is not None else settings.PRODUCT_STORAGE_DIR)
    if not raw.is_absolute():
        raw = _BACKEND_DIR / raw
    resolved = raw.resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def resolve_asset_path(product_id: UUID, stored_filename: str, *, storage_dir: Optional[str | Path] = None) -> Path:
    if not stored_filename or not _SAFE_STORED_ASSET_RE.match(stored_filename):
        raise StorageValidationError("Invalid stored asset filename.")
    root = get_product_storage_root(storage_dir)
    product_dir = (root / str(product_id)).resolve()
    if not product_dir.is_relative_to(root):
        raise StorageValidationError("Invalid product storage path.")
    candidate = (product_dir / stored_filename).resolve()
    if not candidate.is_relative_to(product_dir):
        raise StorageValidationError("Invalid asset storage path.")
    return candidate


def _write_atomic_asset(product_id: UUID, ext: str, content: bytes, *, storage_dir: Optional[str | Path] = None) -> tuple[str, Path]:
    root = get_product_storage_root(storage_dir)
    target_dir = (root / str(product_id)).resolve()
    if not target_dir.is_relative_to(root):
        raise StorageValidationError("Invalid product storage directory.")
    target_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{ext}"
    target_path = (target_dir / stored_filename).resolve()
    fd, tmp_name = tempfile.mkstemp(prefix="prodapt_asset_", suffix=ext, dir=str(target_dir))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return stored_filename, target_path


def is_food_or_beverage_category(category: Optional[str], product_name: Optional[str] = None) -> bool:
    combined = f"{category or ''} {product_name or ''}".lower()
    return any(kw in combined for kw in _FOOD_KEYWORDS)


def _extract_csv_text(content: bytes) -> str:
    decoded = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        raise ExtractionError("Could not decode CSV file.")
    reader = csv.reader(io.StringIO(decoded))
    lines: List[str] = []
    for row in reader:
        cleaned_cells = [c.strip() for c in row if c and c.strip()]
        if cleaned_cells:
            lines.append(" | ".join(cleaned_cells))
    text = normalize_extracted_text("\n".join(lines))
    if not text:
        raise ExtractionError("CSV document contains no extractable cells.")
    return text


def _extract_xlsx_text(content: bytes) -> str:
    if not content.startswith(b"PK\x03\x04"):
        raise StorageValidationError("File signature does not match a valid XLSX workbook.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or not any(n.startswith("xl/worksheets/") for n in names):
                raise ExtractionError("XLSX archive is missing required worksheet XML files.")

            shared_strings: List[str] = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in root.iter():
                    if si.tag.endswith("}si") or si.tag == "si":
                        txt_parts = [el.text for el in si.iter() if (el.tag.endswith("}t") or el.tag == "t") and el.text]
                        shared_strings.append("".join(txt_parts).strip())

            sheet_names = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            all_lines: List[str] = []
            for sname in sheet_names:
                sroot = ET.fromstring(zf.read(sname))
                for row_el in sroot.iter():
                    if row_el.tag.endswith("}row") or row_el.tag == "row":
                        row_vals: List[str] = []
                        for c_el in row_el:
                            if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                                continue
                            ctype = c_el.attrib.get("t")
                            val = None
                            for child in c_el:
                                if (child.tag.endswith("}v") or child.tag == "v") and child.text is not None:
                                    raw_v = child.text.strip()
                                    if ctype == "s" and raw_v.isdigit() and int(raw_v) < len(shared_strings):
                                        val = shared_strings[int(raw_v)]
                                    else:
                                        val = raw_v
                                elif child.tag.endswith("}is") or child.tag == "is":
                                    parts = [t.text for t in child.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text]
                                    val = "".join(parts).strip()
                            if val:
                                row_vals.append(val)
                        if row_vals:
                            all_lines.append(" | ".join(row_vals))
    except StorageValidationError:
        raise
    except zipfile.BadZipFile as exc:
        raise StorageValidationError("Uploaded XLSX file is not a valid ZIP archive.") from exc
    except ET.ParseError as exc:
        raise ExtractionError("Malformed XML inside XLSX workbook.") from exc

    combined = normalize_extracted_text("\n".join(all_lines))
    if not combined:
        raise ExtractionError("XLSX workbook contains no readable text cells.")
    return combined


def _extract_document_text(content: bytes, ext: str) -> str:
    if ext == ".pdf":
        extracted = _extract_pdf(content)
        if extracted.pages:
            return "\n\n".join(
                f"[Page {page_no}]\n{page_text}"
                for page_no, page_text in extracted.pages
                if page_text and page_text.strip()
            ) or extracted.normalized_text
        return extracted.normalized_text
    if ext == ".docx":
        return _extract_docx(content).normalized_text
    if ext == ".txt":
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                text = normalize_extracted_text(content.decode(enc))
                if not text:
                    raise ExtractionError("Text file is empty.")
                return text
            except UnicodeDecodeError:
                continue
        raise ExtractionError("Unable to decode text file encoding.")
    if ext == ".csv":
        return _extract_csv_text(content)
    if ext == ".xlsx":
        return _extract_xlsx_text(content)
    raise StorageValidationError(f"Unsupported document extension '{ext}'.")


def _infer_page_number_from_text(text: Optional[str], value: Any) -> Optional[int]:
    """Infer the `[Page N]` containing an extracted attribute value."""
    if not text or value is None:
        return None
    sample = value[0] if isinstance(value, list) and value else value
    needle = str(sample or "").strip().lower()[:48]
    if len(needle) < 2:
        return 1 if "[Page 1]" in text else None
    current_page: Optional[int] = None
    for line in text.splitlines():
        pm = re.match(r"^\[Page\s+(\d+)\]$", line.strip(), flags=re.IGNORECASE)
        if pm:
            current_page = int(pm.group(1))
            continue
        if current_page is not None and needle in line.lower():
            return current_page
    return 1 if "[Page 1]" in text else None


def save_product_image(
    db: Session,
    *,
    product: Product,
    owner_id: UUID,
    filename: Optional[str],
    content: bytes,
    content_type: Optional[str],
    role: str = "reference",
    storage_dir: Optional[str | Path] = None,
) -> ProductAsset:
    """Validate, verify with Pillow, store securely, and persist a ProductAsset image."""
    clean_name = sanitize_original_filename(filename)
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    if not content:
        raise StorageValidationError("Uploaded image file is empty.")
    if len(content) > max_bytes:
        raise PayloadTooLargeError(f"Uploaded image exceeds maximum size of {max_bytes} bytes.")

    ext = Path(clean_name).suffix.lower()
    if ext not in _IMAGE_EXTENSIONS:
        raise StorageValidationError(
            f"Unsupported image type '{ext or 'none'}'. Allowed images: PNG, JPG, JPEG, WEBP."
        )

    expected_mime = _IMAGE_EXTENSIONS[ext]
    if content_type:
        norm_mime = content_type.split(";", 1)[0].strip().lower()
        allowed_mimes = {expected_mime, "application/octet-stream"}
        if ext in {".jpg", ".jpeg"}:
            allowed_mimes.add("image/jpg")
        if norm_mime and norm_mime not in allowed_mimes:
            raise StorageValidationError(f"MIME type '{norm_mime}' is invalid for {ext} image uploads.")

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
    except Exception as exc:
        raise StorageValidationError("Uploaded file is not a valid readable image.") from exc

    clean_role = role.strip().lower() if role and role.strip() else "reference"
    if clean_role not in _VALID_IMAGE_ROLES:
        clean_role = "reference"

    sha = hashlib.sha256(content).hexdigest()
    stored_filename, stored_path = _write_atomic_asset(product.id, ext, content, storage_dir=storage_dir)

    asset = ProductAsset(
        product_id=product.id,
        owner_id=owner_id,
        asset_kind=AssetKind.IMAGE,
        role_or_category=clean_role,
        original_filename=clean_name,
        stored_filename=stored_filename,
        mime_type=expected_mime,
        file_extension=ext,
        sha256_hash=sha,
        size_bytes=len(content),
        extraction_status=ExtractionStatus.PENDING,
        vision_used=False,
    )
    try:
        db.add(asset)
        # Keep existing Product.image_urls map updated safely using protected endpoint path
        current_urls = dict(product.image_urls or {})
        current_urls[f"{clean_role}_{str(sha)[:6]}"] = stored_filename
        product.image_urls = current_urls
        db.commit()
        db.refresh(asset)
        return asset
    except Exception:
        db.rollback()
        if stored_path.exists():
            try:
                stored_path.unlink()
            except OSError:
                pass
        raise


def save_product_document(
    db: Session,
    *,
    product: Product,
    owner_id: UUID,
    filename: Optional[str],
    content: bytes,
    content_type: Optional[str],
    category: str = "specification",
    storage_dir: Optional[str | Path] = None,
) -> ProductAsset:
    """Validate, extract text, store securely, and persist a ProductAsset document."""
    clean_name = sanitize_original_filename(filename)
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    if not content:
        raise StorageValidationError("Uploaded document file is empty.")
    if len(content) > max_bytes:
        raise PayloadTooLargeError(f"Uploaded document exceeds maximum size of {max_bytes} bytes.")

    ext = Path(clean_name).suffix.lower()
    if ext not in _DOC_EXTENSIONS:
        raise StorageValidationError(
            f"Unsupported document format '{ext or 'none'}'. Allowed: PDF, DOCX, TXT, CSV, XLSX."
        )

    if ext == ".pdf":
        validate_file_signature(content, DocumentType.PDF)
    elif ext == ".docx":
        validate_file_signature(content, DocumentType.DOCX)

    norm_mime = (content_type or "application/octet-stream").split(";", 1)[0].strip().lower() or "application/octet-stream"
    clean_cat = category.strip().lower() if category and category.strip() else "specification"
    if clean_cat not in _VALID_DOC_CATEGORIES:
        clean_cat = "specification"

    sha = hashlib.sha256(content).hexdigest()
    extracted_text: Optional[str] = None
    ext_status = ExtractionStatus.PENDING
    ext_err: Optional[str] = None
    try:
        extracted_text = _extract_document_text(content, ext)
    except ScannedPDFUnsupportedError as exc:
        ext_status = ExtractionStatus.UNSUPPORTED_VISION
        ext_err = str(exc)
    except StorageValidationError:
        raise
    except ExtractionError as exc:
        ext_status = ExtractionStatus.FAILED
        ext_err = str(exc)

    stored_filename, stored_path = _write_atomic_asset(product.id, ext, content, storage_dir=storage_dir)

    asset = ProductAsset(
        product_id=product.id,
        owner_id=owner_id,
        asset_kind=AssetKind.DOCUMENT,
        role_or_category=clean_cat,
        original_filename=clean_name,
        stored_filename=stored_filename,
        mime_type=norm_mime,
        file_extension=ext,
        sha256_hash=sha,
        size_bytes=len(content),
        extracted_text=extracted_text,
        extraction_status=ext_status,
        extraction_error=ext_err,
        vision_used=False,
    )
    try:
        db.add(asset)
        db.commit()
        db.refresh(asset)
        return asset
    except Exception:
        db.rollback()
        if stored_path.exists():
            try:
                stored_path.unlink()
            except OSError:
                pass
        raise


def delete_product_asset(db: Session, asset: ProductAsset, *, storage_dir: Optional[str | Path] = None) -> None:
    path = resolve_asset_path(asset.product_id, asset.stored_filename, storage_dir=storage_dir)
    db.delete(asset)
    db.commit()
    if path.exists():
        try:
            path.unlink()
        except OSError:
            pass


_CANONICAL_AND_IGNORE_KV_KEYS = {
    "name",
    "product_name",
    "item_name",
    "sku_name",
    "brand",
    "brand_name",
    "category",
    "product_category",
    "subcategory",
    "sub_category",
    "description",
    "overview",
    "summary",
    "package_size",
    "net_weight",
    "net_volume",
    "pack_size",
    "quantity",
    "price",
    "mrp",
    "selling_price",
    "current_price",
    "current_selling_price",
    "currency",
    "production_cost",
    "unit_cost",
    "cogs",
    "distribution_model",
    "distribution",
    "sales_channels",
    "sales_channel",
    "channels",
    "channel",
    "target_customers",
    "target_audience",
    "target_consumers",
    "customer_segment",
    "current_markets",
    "current_selling_regions",
    "regions",
    "market_positioning",
    "positioning",
    "competitors",
    "ingredients",
    "key_materials",
    "composition",
    "ingredient_proportions",
    "proportions",
    "ratios",
    "nutritional_info",
    "nutrition_info",
    "nutrition_information",
    "nutrition_facts",
    "nutrition_profile",
    "allergens",
    "allergen",
    "shelf_life",
    "best_before",
    "storage",
    "storage_conditions",
    "manufacturer",
    "manufactured_by",
    "manufacturing_info",
    "packaging",
    "packaging_material",
    "packaging_materials",
    "packaging_type",
    "certifications",
    "licenses",
    "dietary_attributes",
    "dietary_claims",
    "note",
    "notes",
    "warning",
    "caution",
    "important",
    "example",
    "examples",
    "tip",
    "http",
    "https",
}


def _normalize_custom_attr_key(raw_key: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", (raw_key or "").strip().lower()).strip("_")
    return cleaned[:64]


def _format_custom_attr_label(key: str) -> str:
    return " ".join(part.capitalize() for part in key.split("_") if part) or key


def _clean_matched_kv_value(val: str) -> str:
    cleaned = (val or "").strip()
    if "|" in cleaned:
        parts = [p.strip() for p in cleaned.split("|") if p.strip()]
        cleaned = parts[0] if len(parts) == 1 else ", ".join(parts[:3])
    return cleaned[:400]


def _heuristic_extract_from_text(text: str) -> Dict[str, Any]:
    """Deterministic key-value and domain-attribute extraction from product documents."""
    out: Dict[str, Any] = {}
    if not text:
        return out

    sep = r"(?:\s*[:|]\s*|\s+-\s+)"
    name_m = re.search(
        rf"^(?:product\s*name|item\s*name|sku\s*name){sep}(.+)$",
        text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    if name_m:
        candidate_name = _clean_matched_kv_value(name_m.group(1))
        if candidate_name:
            out["name"] = candidate_name[:255]

    key_patterns = {
        "brand_name": rf"(?:brand(?:\s+name)?){sep}(.+)",
        "category": rf"(?:product\s+)?category{sep}(.+)",
        "subcategory": rf"sub[-\s]?category{sep}(.+)",
        "description": rf"(?:description|overview|summary){sep}(.+)",
        "package_size": rf"(?:package\s*size|net\s*(?:weight|volume|wt)|quantity|pack\s*size){sep}(.+)",
        "shelf_life": rf"(?:shelf\s*life|best\s*before){sep}(.+)",
        "storage_conditions": rf"(?:storage(?:\s+conditions)?){sep}(.+)",
        "packaging_materials": rf"(?:packaging(?:\s+material[s]?|\s+type)?){sep}(.+)",
        "nutritional_info": rf"(?:nutrition(?:al)?\s*(?:info(?:rmation)?|facts|profile)){sep}(.+)",
        "ingredient_proportions": rf"(?:proportions|ingredient\s*proportions|ratios){sep}(.+)",
        "manufacturing_info": rf"(?:manufacturer|manufactured\s*by|manufacturing\s*info){sep}(.+)",
        "target_customers": rf"(?:target\s*(?:customers|audience|consumers)|customer\s*segment){sep}(.+)",
        "distribution_model": rf"(?:distribution(?:\s+model)?){sep}(.+)",
        "sales_channels": rf"(?:sales\s*channels?|channels?){sep}(.+)",
        "market_positioning": rf"(?:market\s*positioning|positioning){sep}(.+)",
    }
    for field, pat in key_patterns.items():
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            val = _clean_matched_kv_value(m.group(1))
            if val:
                out[field] = val

    list_patterns = {
        "ingredients_or_materials": rf"(?:ingredients|key\s*materials|composition){sep}(.+)",
        "allergens": rf"(?:allergens?){sep}(.+)",
        "certifications": rf"(?:certifications?|licenses?){sep}(.+)",
        "dietary_attributes": rf"(?:dietary\s*(?:attributes|claims)){sep}(.+)",
        "competitors": rf"(?:competitors?){sep}(.+)",
        "current_markets": rf"(?:current\s*(?:markets?|selling\s*regions?)|regions?){sep}(.+)",
    }
    for field, pat in list_patterns.items():
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            items = [x.strip(" .;|") for x in re.split(r"[,;/|]+", m.group(1)) if x.strip(" .;|")]
            if items:
                out[field] = items

    price_m = re.search(
        r"(?:current\s*(?:selling\s*)?price|mrp|price)\s*(?:[:|]|\s+-\s+)?\s*(INR|USD|EUR|GBP|₹|\$|€|£)?\s*([0-9]+(?:\.[0-9]{1,2})?)",
        text,
        flags=re.IGNORECASE,
    )
    if price_m:
        curr_raw, num_raw = price_m.group(1), price_m.group(2)
        try:
            out["base_price"] = float(Decimal(num_raw))
        except (InvalidOperation, ValueError):
            pass
        if curr_raw:
            sym_map = {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
            out["currency"] = sym_map.get(curr_raw.strip(), curr_raw.strip().upper())

    cost_m = re.search(
        r"(?:production\s*cost|unit\s*cost|cogs)\s*(?:[:|]|\s+-\s+)?\s*(?:INR|USD|EUR|₹|\$)?\s*([0-9]+(?:\.[0-9]{1,2})?)",
        text,
        flags=re.IGNORECASE,
    )
    if cost_m:
        try:
            out["production_cost"] = float(Decimal(cost_m.group(1)))
        except (InvalidOperation, ValueError):
            pass

    # Extract domain-specific custom attributes from remaining key-value / tabular lines
    custom_attrs: Dict[str, Any] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or re.match(r"^\[Page\s+\d+\]$", stripped, flags=re.IGNORECASE):
            continue
        kv_m = re.match(r"^\s*([A-Za-z][A-Za-z0-9\s/\-&()]{1,42}?)\s*(?::|\|)\s*(.+?)\s*$", stripped)
        if not kv_m:
            continue
        raw_key = kv_m.group(1).strip()
        if len(raw_key.split()) > 5:
            continue
        norm_key = _normalize_custom_attr_key(raw_key)
        if not norm_key or norm_key in _CANONICAL_AND_IGNORE_KV_KEYS or norm_key in out:
            continue
        val = _clean_matched_kv_value(kv_m.group(2))
        if val and not val.startswith("//"):
            custom_attrs[norm_key] = val

    if custom_attrs:
        out["custom_attributes"] = custom_attrs

    return out


def _llm_extract_document_fields(text: str, filename: str) -> Optional[Dict[str, Any]]:
    snippet = text[:7000]
    prompt = (
        f"Extract ONLY directly stated product details from this uploaded document ({filename}).\n"
        "NEVER guess or fabricate fields not written in the document; return null or [] if missing.\n"
        "If the product belongs to non-food categories (electronics, SaaS, cosmetics, apparel, industrial, etc.), "
        "leave food-specific fields empty and capture domain-specific specs inside custom_attributes.\n\n"
        f"<document_text>\n{snippet}\n</document_text>"
    )
    try:
        parsed = generate_structured(
            prompt=prompt,
            system="You extract literal product specifications from user documents as strict JSON.",
            schema=_LLMExtractedProductFields,
        )
        raw = parsed.model_dump()
        mapped: Dict[str, Any] = {}
        custom_map: Dict[str, Any] = {}
        custom_pages: Dict[str, int] = {}
        for k, v in raw.items():
            if k == "selling_price":
                if v is not None:
                    mapped["base_price"] = v
            elif k == "product_name":
                if isinstance(v, str) and v.strip():
                    mapped["name"] = v.strip()[:255]
            elif k == "custom_attributes":
                for item in v or []:
                    attr_name = _normalize_custom_attr_key(item.get("name", ""))
                    attr_val = str(item.get("value") or "").strip()
                    if attr_name and attr_val and attr_name not in _CANONICAL_AND_IGNORE_KV_KEYS:
                        custom_map[attr_name] = attr_val[:400]
                        if item.get("page_number"):
                            custom_pages[attr_name] = int(item["page_number"])
            elif k == "visible_label_text":
                continue
            elif isinstance(v, list):
                cleaned = [str(item).strip() for item in v if item and str(item).strip()]
                if cleaned:
                    mapped[k] = cleaned
            elif v is not None and str(v).strip():
                mapped[k] = v.strip() if isinstance(v, str) else v
        if custom_map:
            mapped["custom_attributes"] = custom_map
        if custom_pages:
            mapped["_custom_page_map"] = custom_pages
        return mapped
    except LLMError as exc:
        logger.info("Document LLM extraction fallback for %s: %s", filename, type(exc).__name__)
        return None


def _llm_extract_image_fields(asset: ProductAsset, image_path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str]]:
    if not image_path.exists():
        return None, None, "Stored image file could not be found."
    img_bytes = image_path.read_bytes()
    prompt = (
        f"Inspect this uploaded product image (filename: {asset.original_filename}, role: {asset.role_or_category}). "
        "Extract ONLY clearly visible text, ingredients/materials, nutritional facts, certifications, packaging format, "
        "package quantity, brand name, visible pricing, and any domain-specific attributes in custom_attributes. Never guess unreadable fields."
    )
    try:
        parsed = generate_structured_from_image(
            image_bytes=img_bytes,
            mime_type=asset.mime_type,
            prompt=prompt,
            system="You inspect product packaging and label images strictly reporting only visible facts.",
            schema=_LLMExtractedProductFields,
        )
        raw = parsed.model_dump()
        mapped: Dict[str, Any] = {}
        custom_map: Dict[str, Any] = {}
        visible_text = raw.pop("visible_label_text", None)
        for k, v in raw.items():
            if k == "selling_price":
                if v is not None:
                    mapped["base_price"] = v
            elif k == "product_name":
                if isinstance(v, str) and v.strip():
                    mapped["name"] = v.strip()[:255]
            elif k == "custom_attributes":
                for item in v or []:
                    attr_name = _normalize_custom_attr_key(item.get("name", ""))
                    attr_val = str(item.get("value") or "").strip()
                    if attr_name and attr_val and attr_name not in _CANONICAL_AND_IGNORE_KV_KEYS:
                        custom_map[attr_name] = attr_val[:400]
            elif isinstance(v, list):
                cleaned = [str(item).strip() for item in v if item and str(item).strip()]
                if cleaned:
                    mapped[k] = cleaned
            elif v is not None and str(v).strip():
                mapped[k] = v.strip() if isinstance(v, str) else v
        if custom_map:
            mapped["custom_attributes"] = custom_map
        return mapped, visible_text, None
    except LLMError as exc:
        return None, None, f"Vision extraction unavailable for image ({exc})"


def _normalize_compare_value(val: Any) -> str:
    if isinstance(val, list):
        return "|".join(sorted(str(x).strip().lower() for x in val if str(x).strip()))
    if isinstance(val, Decimal):
        return str(float(val))
    if isinstance(val, (int, float)):
        return str(float(val))
    return str(val or "").strip().lower()


def _extract_manual_field_map(product: Product) -> Dict[str, Any]:
    td = dict(product.type_details or {})
    meta = dict(product.product_metadata or {})
    auto_named = bool(meta.get("auto_named_from_documents"))
    approved_extracted = set(meta.get("_approved_extracted_fields") or [])
    manual: Dict[str, Any] = {
        "name": None if auto_named else product.name,
        "brand_name": product.brand_name or meta.get("brand_name"),
        "category": product.category,
        "subcategory": product.subcategory,
        "description": product.description,
        "product_type": None
        if auto_named and not meta.get("manual_product_type")
        else (product.product_type.value if hasattr(product.product_type, "value") else product.product_type),
        "base_price": float(product.base_price) if product.base_price is not None else None,
        "currency": None if auto_named and not meta.get("manual_currency") else product.currency,
        "ingredients_or_materials": product.ingredients_or_materials,
        "current_markets": product.current_markets,
    }
    for key in (
        "package_size",
        "production_cost",
        "distribution_model",
        "sales_channels",
        "target_customers",
        "market_positioning",
        "competitors",
        "ingredient_proportions",
        "nutritional_info",
        "allergens",
        "shelf_life",
        "storage_conditions",
        "manufacturing_info",
        "packaging_materials",
        "certifications",
        "dietary_attributes",
    ):
        val = meta.get(key) if meta.get(key) is not None else td.get(key)
        if val is not None and val != "" and val != []:
            manual[key] = val
    return {
        k: v
        for k, v in manual.items()
        if k not in approved_extracted and v is not None and v != "" and v != []
    }


def _extract_manual_custom_attributes(product: Product) -> Dict[str, Any]:
    meta = dict(product.product_metadata or {})
    raw = meta.get("custom_attributes")
    if not isinstance(raw, dict):
        return {}
    approved_custom = set(meta.get("_approved_extracted_custom") or [])
    cleaned: Dict[str, Any] = {}
    for k, v in raw.items():
        norm_k = _normalize_custom_attr_key(str(k))
        if not norm_k or norm_k in approved_custom or v is None or v == "" or v == []:
            continue
        cleaned[norm_k] = v
    return cleaned


def _asset_to_dict(asset: ProductAsset) -> Dict[str, Any]:
    raw_fields = dict(asset.extracted_fields or {})
    meta_info = raw_fields.get("_meta") if isinstance(raw_fields.get("_meta"), dict) else {}
    visible_fields = {
        k: v
        for k, v in raw_fields.items()
        if not str(k).startswith("_")
    }
    return {
        "id": str(asset.id),
        "product_id": str(asset.product_id),
        "asset_kind": asset.asset_kind.value if hasattr(asset.asset_kind, "value") else asset.asset_kind,
        "role_or_category": asset.role_or_category,
        "original_filename": asset.original_filename,
        "mime_type": asset.mime_type,
        "file_extension": asset.file_extension,
        "size_bytes": asset.size_bytes,
        "extraction_status": (
            asset.extraction_status.value if hasattr(asset.extraction_status, "value") else asset.extraction_status
        ),
        "extraction_error": asset.extraction_error,
        "vision_used": bool(asset.vision_used),
        "extraction_method": meta_info.get("extraction_method"),
        "confidence": meta_info.get("confidence"),
        "extracted_at": meta_info.get("extracted_at"),
        "page_map": meta_info.get("page_map") or {},
        "extracted_fields": visible_fields,
        "extracted_text_preview": (asset.extracted_text or "")[:600] or None,
        "created_at": asset.created_at.isoformat() if asset.created_at else None,
    }


def _compute_impacted_analyses(
    consolidated_fields: Dict[str, Dict[str, Any]],
    contradictions: List[Dict[str, Any]],
    assets: List[ProductAsset],
) -> List[str]:
    impacted: List[str] = []
    if not (consolidated_fields.get("base_price") or {}).get("value"):
        impacted.append("Pricing & Margin Strategy (current selling price missing)")
    if not (consolidated_fields.get("description") or {}).get("value") and not (consolidated_fields.get("category") or {}).get("value"):
        impacted.append("Category Positioning & Cultural Adaptation (description/category missing)")
    if not (consolidated_fields.get("target_customers") or {}).get("value"):
        impacted.append("Demand & Customer Fit Analysis (target customer segment missing)")
    if not (consolidated_fields.get("certifications") or {}).get("value"):
        impacted.append("Regulatory & Compliance Validation (existing certifications unverified)")
    if contradictions:
        impacted.append(f"Profile Consistency ({len(contradictions)} conflicting field(s) need user choice)")
    failed_assets = [a for a in assets if a.extraction_status in (ExtractionStatus.FAILED, ExtractionStatus.UNSUPPORTED_VISION)]
    if failed_assets:
        impacted.append(f"Document/Image Coverage ({len(failed_assets)} uploaded file(s) could not be fully read)")
    return impacted


def _build_provenance_tier(
    *,
    chosen_source: str,
    manual_val: Any,
    has_conflict: bool,
    is_resolved: bool,
    verified: bool,
) -> str:
    if has_conflict and not is_resolved:
        return "CONFLICTING"
    if manual_val is not None:
        return "USER_CONFIRMED"
    if chosen_source == "NOT_AVAILABLE":
        return "UNKNOWN"
    if verified:
        return "USER_APPROVED_EXTRACTED"
    if chosen_source == "IMAGE":
        return "EXTRACTED_IMAGE"
    if chosen_source == "DOCUMENT":
        return "EXTRACTED_DOCUMENT"
    return "UNKNOWN"


def _generate_unique_product_name(
    db: Session,
    desired_name: str,
    *,
    exclude_product_id: Optional[UUID] = None,
) -> str:
    base = re.sub(r"\s+", " ", (desired_name or "").strip())[:240] or "Untitled Product"
    q = db.query(Product).filter(Product.name == base)
    if exclude_product_id is not None:
        q = q.filter(Product.id != exclude_product_id)
    if q.first() is None:
        return base
    for idx in range(2, 50):
        candidate = f"{base[:230]} ({idx})"
        q2 = db.query(Product).filter(Product.name == candidate)
        if exclude_product_id is not None:
            q2 = q2.filter(Product.id != exclude_product_id)
        if q2.first() is None:
            return candidate
    return f"{base[:220]}-{uuid.uuid4().hex[:6]}"


def extract_and_consolidate_profile(
    db: Session,
    *,
    product: Product,
    run_extraction: bool = True,
    storage_dir: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Run extraction across uploaded assets (if requested) and build consolidated reviewable profile."""
    assets = (
        db.query(ProductAsset)
        .filter(ProductAsset.product_id == product.id)
        .order_by(ProductAsset.created_at.asc())
        .all()
    )
    warnings: List[str] = []

    if run_extraction:
        now_iso = _utcnow().isoformat()
        for asset in assets:
            if asset.asset_kind == AssetKind.DOCUMENT:
                if asset.extraction_status in (ExtractionStatus.FAILED, ExtractionStatus.UNSUPPORTED_VISION):
                    if asset.extraction_error:
                        warnings.append(f"{asset.original_filename}: {asset.extraction_error}")
                    continue
                if asset.extracted_text:
                    heur = _heuristic_extract_from_text(asset.extracted_text)
                    llm_fields = _llm_extract_document_fields(asset.extracted_text, asset.original_filename)
                    merged_doc: Dict[str, Any] = dict(heur)
                    llm_custom_pages: Dict[str, int] = {}
                    if llm_fields:
                        llm_custom_pages = dict(llm_fields.pop("_custom_page_map", {}) or {})
                        for k, v in llm_fields.items():
                            if k == "custom_attributes" and isinstance(v, dict):
                                combined_custom = dict(merged_doc.get("custom_attributes") or {})
                                combined_custom.update(v)
                                merged_doc["custom_attributes"] = combined_custom
                            else:
                                merged_doc[k] = v

                    page_map: Dict[str, int] = {}
                    for k, v in merged_doc.items():
                        if str(k).startswith("_"):
                            continue
                        if k == "custom_attributes" and isinstance(v, dict):
                            for ck, cv in v.items():
                                pg = llm_custom_pages.get(ck) or _infer_page_number_from_text(asset.extracted_text, cv)
                                if pg:
                                    page_map[f"custom:{ck}"] = pg
                        else:
                            pg = _infer_page_number_from_text(asset.extracted_text, v)
                            if pg:
                                page_map[k] = pg

                    method = "llm_structured+heuristic" if llm_fields else "deterministic_heuristic"
                    confidence = 0.84 if llm_fields else 0.70
                    merged_doc["_meta"] = {
                        "extraction_method": method,
                        "confidence": confidence,
                        "extracted_at": now_iso,
                        "page_map": page_map,
                    }
                    asset.extracted_fields = merged_doc
                    asset.extraction_status = ExtractionStatus.EXTRACTED
                    asset.extraction_error = None
                else:
                    asset.extraction_status = ExtractionStatus.FAILED
                    asset.extraction_error = asset.extraction_error or "No readable text found in document."
                    warnings.append(f"{asset.original_filename}: {asset.extraction_error}")
            elif asset.asset_kind == AssetKind.IMAGE:
                try:
                    img_path = resolve_asset_path(product.id, asset.stored_filename, storage_dir=storage_dir)
                except StorageValidationError as exc:
                    asset.extraction_status = ExtractionStatus.FAILED
                    asset.extraction_error = str(exc)
                    warnings.append(f"{asset.original_filename}: {exc}")
                    continue
                llm_img, visible_txt, err = _llm_extract_image_fields(asset, img_path)
                if llm_img is not None:
                    llm_img["_meta"] = {
                        "extraction_method": "vision_llm",
                        "confidence": 0.78,
                        "extracted_at": now_iso,
                        "page_map": {},
                    }
                    asset.extracted_fields = llm_img
                    asset.extracted_text = visible_txt or asset.extracted_text
                    asset.extraction_status = ExtractionStatus.EXTRACTED
                    asset.vision_used = True
                    asset.extraction_error = None
                else:
                    asset.extraction_status = ExtractionStatus.UNSUPPORTED_VISION
                    asset.vision_used = False
                    asset.extraction_error = err or "Vision extraction unavailable."
                    warnings.append(f"{asset.original_filename}: {asset.extraction_error}")

        if assets and product.profile_status == "DRAFT":
            product.profile_status = "EXTRACTED"
        db.commit()
        for a in assets:
            db.refresh(a)

    manual_map = _extract_manual_field_map(product)
    manual_custom = _extract_manual_custom_attributes(product)
    meta = dict(product.product_metadata or {})
    prev_confirmed = dict(product.confirmed_profile or {})
    prev_fields = dict(prev_confirmed.get("fields") or {})
    prev_custom = dict(prev_confirmed.get("custom_attributes") or {})
    rejected_set = set(prev_confirmed.get("rejected_fields") or [])
    rejected_custom_set = set(prev_confirmed.get("rejected_custom_attributes") or [])

    # Collect extracted candidates per canonical field and custom attribute across all assets
    candidates_by_field: Dict[str, List[Dict[str, Any]]] = {}
    custom_candidates: Dict[str, List[Dict[str, Any]]] = {}
    for asset in assets:
        src_kind = "IMAGE" if asset.asset_kind == AssetKind.IMAGE else "DOCUMENT"
        raw_fields = dict(asset.extracted_fields or {})
        meta_info = raw_fields.get("_meta") if isinstance(raw_fields.get("_meta"), dict) else {}
        page_map = meta_info.get("page_map") or {}
        method = meta_info.get("extraction_method") or ("vision_llm" if src_kind == "IMAGE" else "deterministic_heuristic")
        confidence = meta_info.get("confidence") or (0.78 if src_kind == "IMAGE" else 0.72)
        extracted_at = meta_info.get("extracted_at") or (asset.created_at.isoformat() if asset.created_at else None)

        for field_key, raw_val in raw_fields.items():
            if str(field_key).startswith("_"):
                continue
            if field_key == "custom_attributes" and isinstance(raw_val, dict):
                for ck, cv in raw_val.items():
                    norm_ck = _normalize_custom_attr_key(str(ck))
                    if not norm_ck or cv is None or cv == "" or cv == []:
                        continue
                    custom_candidates.setdefault(norm_ck, []).append(
                        {
                            "value": cv,
                            "source": src_kind,
                            "asset_id": str(asset.id),
                            "filename": asset.original_filename,
                            "page_number": page_map.get(f"custom:{norm_ck}"),
                            "extraction_method": method,
                            "confidence": confidence,
                            "extracted_at": extracted_at,
                        }
                    )
                continue
            if raw_val is None or raw_val == "" or raw_val == []:
                continue
            candidates_by_field.setdefault(field_key, []).append(
                {
                    "value": raw_val,
                    "source": src_kind,
                    "asset_id": str(asset.id),
                    "filename": asset.original_filename,
                    "page_number": page_map.get(field_key),
                    "extraction_method": method,
                    "confidence": confidence,
                    "extracted_at": extracted_at,
                }
            )

    if run_extraction and meta.get("auto_named_from_documents") and not manual_map.get("name"):
        name_cands = candidates_by_field.get("name") or []
        if name_cands:
            extracted_name = str(name_cands[0]["value"]).strip()[:240]
            if extracted_name:
                product.name = _generate_unique_product_name(db, extracted_name, exclude_product_id=product.id)
                db.commit()
                db.refresh(product)

    consolidated_fields: Dict[str, Dict[str, Any]] = {}
    contradictions: List[Dict[str, Any]] = []
    missing_information: List[str] = []

    is_food = is_food_or_beverage_category(
        manual_map.get("category") or (candidates_by_field.get("category") or [{}])[0].get("value"),
        manual_map.get("name") or product.name,
    )

    for field_key, label, food_only in PROFILE_FIELDS:
        manual_val = manual_map.get(field_key)
        ext_cands = candidates_by_field.get(field_key, [])
        all_candidates: List[Dict[str, Any]] = []
        if manual_val is not None:
            all_candidates.append(
                {
                    "value": manual_val,
                    "source": "MANUAL",
                    "asset_id": None,
                    "filename": "Manual entry",
                    "page_number": None,
                    "extraction_method": "manual_input",
                    "confidence": 1.0,
                    "extracted_at": product.updated_at.isoformat() if product.updated_at else None,
                }
            )
        all_candidates.extend(ext_cands)

        # Check distinct values for contradictions
        distinct_norms: Dict[str, Dict[str, Any]] = {}
        for cand in all_candidates:
            norm = _normalize_compare_value(cand["value"])
            if norm and norm not in distinct_norms:
                distinct_norms[norm] = cand

        has_conflict = len(distinct_norms) > 1
        prev_entry = prev_fields.get(field_key) if isinstance(prev_fields.get(field_key), dict) else None
        is_resolved = bool(prev_entry and prev_entry.get("resolved_conflict"))
        is_rejected = (field_key in rejected_set) and manual_val is None

        if manual_val is not None:
            chosen_val = manual_val
            chosen_source = "MANUAL" if not (has_conflict and not is_resolved) else "CONFLICTING"
            chosen_cand = all_candidates[0]
        elif is_rejected:
            chosen_val = None
            chosen_source = "NOT_AVAILABLE"
            chosen_cand = {}
        elif ext_cands:
            chosen_val = ext_cands[0]["value"]
            chosen_source = "CONFLICTING" if (has_conflict and not is_resolved) else ext_cands[0]["source"]
            chosen_cand = ext_cands[0]
        else:
            chosen_val = None
            chosen_source = "NOT_AVAILABLE"
            chosen_cand = {}

        if has_conflict and not is_resolved and not is_rejected:
            contradictions.append(
                {
                    "field": field_key,
                    "label": label,
                    "candidates": all_candidates,
                }
            )

        if chosen_val is None and (not food_only or is_food):
            if field_key in {
                "category",
                "description",
                "base_price",
                "package_size",
                "target_customers",
                "ingredients_or_materials",
                "allergens",
                "shelf_life",
                "packaging_materials",
            }:
                missing_information.append(label)

        is_verified = bool(
            manual_val is not None
            or is_resolved
            or (prev_entry and prev_entry.get("verified"))
            or (product.profile_status == "CONFIRMED" and chosen_val is not None)
        )
        provenance_tier = _build_provenance_tier(
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict and not is_rejected,
            is_resolved=is_resolved,
            verified=is_verified,
        )

        consolidated_fields[field_key] = {
            "field": field_key,
            "label": label,
            "value": chosen_val,
            "source": chosen_source,
            "provenance_tier": provenance_tier,
            "verified": is_verified,
            "rejected": is_rejected,
            "asset_id": chosen_cand.get("asset_id"),
            "filename": chosen_cand.get("filename"),
            "page_number": chosen_cand.get("page_number"),
            "extraction_method": chosen_cand.get("extraction_method"),
            "confidence": chosen_cand.get("confidence"),
            "extracted_at": chosen_cand.get("extracted_at"),
            "food_relevant": food_only,
            "resolved_conflict": is_resolved,
            "candidates": all_candidates,
        }

    all_custom_keys = sorted(set(manual_custom.keys()) | set(custom_candidates.keys()) | set(prev_custom.keys()))
    consolidated_custom: Dict[str, Dict[str, Any]] = {}
    for ck in all_custom_keys:
        manual_val = manual_custom.get(ck)
        ext_cands = custom_candidates.get(ck, [])
        all_cands: List[Dict[str, Any]] = []
        if manual_val is not None:
            all_cands.append(
                {
                    "value": manual_val,
                    "source": "MANUAL",
                    "asset_id": None,
                    "filename": "Manual entry",
                    "page_number": None,
                    "extraction_method": "manual_input",
                    "confidence": 1.0,
                    "extracted_at": product.updated_at.isoformat() if product.updated_at else None,
                }
            )
        all_cands.extend(ext_cands)

        distinct_norms = {}
        for cand in all_cands:
            norm = _normalize_compare_value(cand["value"])
            if norm and norm not in distinct_norms:
                distinct_norms[norm] = cand
        has_conflict = len(distinct_norms) > 1
        prev_c_entry = prev_custom.get(ck) if isinstance(prev_custom.get(ck), dict) else None
        is_resolved = bool(prev_c_entry and prev_c_entry.get("resolved_conflict"))
        is_rejected = (ck in rejected_custom_set) and manual_val is None

        if manual_val is not None:
            chosen_val = manual_val
            chosen_source = "MANUAL" if not (has_conflict and not is_resolved) else "CONFLICTING"
            chosen_cand = all_cands[0]
        elif is_rejected:
            chosen_val = None
            chosen_source = "NOT_AVAILABLE"
            chosen_cand = {}
        elif ext_cands:
            chosen_val = ext_cands[0]["value"]
            chosen_source = "CONFLICTING" if (has_conflict and not is_resolved) else ext_cands[0]["source"]
            chosen_cand = ext_cands[0]
        elif prev_c_entry and prev_c_entry.get("value") is not None:
            chosen_val = prev_c_entry["value"]
            chosen_source = prev_c_entry.get("source", "MANUAL")
            chosen_cand = {}
        else:
            continue

        label = _format_custom_attr_label(ck)
        if has_conflict and not is_resolved and not is_rejected:
            contradictions.append(
                {
                    "field": f"custom:{ck}",
                    "label": label,
                    "candidates": all_cands,
                }
            )

        is_verified = bool(
            manual_val is not None
            or is_resolved
            or (prev_c_entry and prev_c_entry.get("verified"))
            or (product.profile_status == "CONFIRMED" and chosen_val is not None)
        )
        provenance_tier = _build_provenance_tier(
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict and not is_rejected,
            is_resolved=is_resolved,
            verified=is_verified,
        )
        consolidated_custom[ck] = {
            "key": ck,
            "label": label,
            "value": chosen_val,
            "source": chosen_source,
            "provenance_tier": provenance_tier,
            "verified": is_verified,
            "rejected": is_rejected,
            "asset_id": chosen_cand.get("asset_id"),
            "filename": chosen_cand.get("filename"),
            "page_number": chosen_cand.get("page_number"),
            "extraction_method": chosen_cand.get("extraction_method"),
            "confidence": chosen_cand.get("confidence"),
            "extracted_at": chosen_cand.get("extracted_at"),
            "resolved_conflict": is_resolved,
            "candidates": all_cands,
        }

    impacted_analyses = _compute_impacted_analyses(consolidated_fields, contradictions, assets)

    return {
        "product_id": str(product.id),
        "profile_status": product.profile_status,
        "profile_confirmed_at": product.profile_confirmed_at.isoformat() if product.profile_confirmed_at else None,
        "is_food_or_beverage": is_food,
        "input_mode": meta.get("input_mode") or ("COMBINED" if assets else "MANUAL"),
        "fields": consolidated_fields,
        "custom_attributes": consolidated_custom,
        "contradictions": contradictions,
        "missing_information": missing_information,
        "impacted_analyses": impacted_analyses,
        "warnings": warnings,
        "revision_history": list(prev_confirmed.get("revision_history") or []),
        "assets": [_asset_to_dict(a) for a in assets],
    }


def confirm_product_profile(
    db: Session,
    *,
    product: Product,
    field_overrides: Dict[str, Any],
    accepted_fields: List[str],
    rejected_fields: List[str],
    resolved_conflicts: List[str],
    accept_all_extracted: bool = False,
    custom_attributes: Optional[Dict[str, Any]] = None,
    accepted_custom_attributes: Optional[List[str]] = None,
    rejected_custom_attributes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Persist confirmed product profile, applying user edits, bulk accept, custom attributes, and manual precedence."""
    profile_snapshot = extract_and_consolidate_profile(db, product=product, run_extraction=False)
    fields = profile_snapshot["fields"]
    custom_map = dict(profile_snapshot.get("custom_attributes") or {})
    prev_confirmed = dict(product.confirmed_profile or {})

    rejected_set = set(rejected_fields or [])
    accepted_set = set(accepted_fields or [])
    resolved_set = set(resolved_conflicts or [])
    rejected_custom_set = set(rejected_custom_attributes or [])
    accepted_custom_set = set(accepted_custom_attributes or [])

    if accept_all_extracted:
        for fk, fdata in fields.items():
            if fk in rejected_set or fk in (field_overrides or {}):
                continue
            if fdata.get("value") is not None and fdata.get("source") != "CONFLICTING":
                accepted_set.add(fk)
        for ck, cdata in custom_map.items():
            if ck in rejected_custom_set:
                continue
            if cdata.get("value") is not None and cdata.get("source") != "CONFLICTING":
                accepted_custom_set.add(ck)

    for field_key in rejected_set:
        if field_key in fields:
            fields[field_key]["value"] = None
            fields[field_key]["source"] = "NOT_AVAILABLE"
            fields[field_key]["provenance_tier"] = "UNKNOWN"
            fields[field_key]["verified"] = False
            fields[field_key]["rejected"] = True

    meta = dict(product.product_metadata or {})
    td = dict(product.type_details or {})

    for field_key, val in (field_overrides or {}).items():
        if field_key not in fields:
            continue
        rejected_set.discard(field_key)
        fields[field_key]["value"] = val
        has_val = val not in (None, "", [])
        fields[field_key]["source"] = "MANUAL" if has_val else "NOT_AVAILABLE"
        fields[field_key]["provenance_tier"] = "USER_CONFIRMED" if has_val else "UNKNOWN"
        fields[field_key]["verified"] = True
        fields[field_key]["rejected"] = False
        if field_key in resolved_set or len(fields[field_key].get("candidates") or []) > 1:
            fields[field_key]["resolved_conflict"] = True
        if field_key == "name" and has_val:
            meta["auto_named_from_documents"] = False

    for field_key in accepted_set:
        if field_key in fields and fields[field_key]["value"] is not None:
            rejected_set.discard(field_key)
            fields[field_key]["verified"] = True
            fields[field_key]["rejected"] = False
            if fields[field_key]["source"] == "CONFLICTING":
                src = (fields[field_key].get("candidates") or [{}])[0].get("source", "DOCUMENT")
                fields[field_key]["source"] = src
                fields[field_key]["resolved_conflict"] = True
            fields[field_key]["provenance_tier"] = (
                "USER_CONFIRMED" if fields[field_key].get("source") == "MANUAL" else "USER_APPROVED_EXTRACTED"
            )

    for field_key in resolved_set:
        if field_key in fields:
            rejected_set.discard(field_key)
            fields[field_key]["resolved_conflict"] = True
            fields[field_key]["verified"] = True
            fields[field_key]["rejected"] = False
            if fields[field_key]["source"] == "CONFLICTING":
                fields[field_key]["source"] = "MANUAL"
                fields[field_key]["provenance_tier"] = "USER_CONFIRMED"

    for ck in rejected_custom_set:
        if ck in custom_map:
            custom_map[ck]["value"] = None
            custom_map[ck]["source"] = "NOT_AVAILABLE"
            custom_map[ck]["provenance_tier"] = "UNKNOWN"
            custom_map[ck]["verified"] = False
            custom_map[ck]["rejected"] = True

    if isinstance(custom_attributes, dict):
        for raw_ck, val in custom_attributes.items():
            ck = _normalize_custom_attr_key(str(raw_ck))
            if not ck:
                continue
            rejected_custom_set.discard(ck)
            has_val = val not in (None, "", [])
            if not has_val:
                custom_map.pop(ck, None)
                continue
            existing = dict(custom_map.get(ck) or {})
            custom_map[ck] = {
                **existing,
                "key": ck,
                "label": existing.get("label") or _format_custom_attr_label(ck),
                "value": val,
                "source": "MANUAL",
                "provenance_tier": "USER_CONFIRMED",
                "verified": True,
                "rejected": False,
                "resolved_conflict": True,
            }

    for ck in accepted_custom_set:
        if ck in custom_map and custom_map[ck].get("value") is not None:
            rejected_custom_set.discard(ck)
            custom_map[ck]["verified"] = True
            custom_map[ck]["rejected"] = False
            if custom_map[ck].get("source") == "CONFLICTING":
                src = (custom_map[ck].get("candidates") or [{}])[0].get("source", "DOCUMENT")
                custom_map[ck]["source"] = src
                custom_map[ck]["resolved_conflict"] = True
            if custom_map[ck].get("source") != "MANUAL":
                custom_map[ck]["provenance_tier"] = "USER_APPROVED_EXTRACTED"

    def _val(k: str) -> Any:
        return (fields.get(k) or {}).get("value")

    if _val("name"):
        desired = str(_val("name")).strip()[:255]
        if desired and desired != product.name:
            product.name = _generate_unique_product_name(db, desired, exclude_product_id=product.id)
    if _val("brand_name") is not None:
        product.brand_name = str(_val("brand_name")).strip() or None
    if _val("category") is not None:
        product.category = str(_val("category")).strip() or None
    if _val("subcategory") is not None:
        product.subcategory = str(_val("subcategory")).strip() or None
    if _val("description") is not None:
        product.description = str(_val("description")).strip() or None
    if _val("base_price") is not None:
        try:
            product.base_price = Decimal(str(_val("base_price")))
        except (InvalidOperation, ValueError):
            pass
    if _val("currency"):
        product.currency = str(_val("currency")).strip()[:10]
    if _val("ingredients_or_materials") is not None:
        raw_ing = _val("ingredients_or_materials")
        if isinstance(raw_ing, str):
            product.ingredients_or_materials = [x.strip() for x in raw_ing.split(",") if x.strip()]
        elif isinstance(raw_ing, list):
            product.ingredients_or_materials = [str(x).strip() for x in raw_ing if str(x).strip()]
    if _val("current_markets") is not None:
        raw_mkt = _val("current_markets")
        if isinstance(raw_mkt, str):
            product.current_markets = [x.strip() for x in raw_mkt.split(",") if x.strip()]
        elif isinstance(raw_mkt, list):
            product.current_markets = [str(x).strip() for x in raw_mkt if str(x).strip()]

    for extra_key in (
        "brand_name",
        "package_size",
        "production_cost",
        "distribution_model",
        "sales_channels",
        "target_customers",
        "market_positioning",
        "competitors",
        "ingredient_proportions",
        "nutritional_info",
        "allergens",
        "shelf_life",
        "storage_conditions",
        "manufacturing_info",
        "packaging_materials",
        "certifications",
        "dietary_attributes",
    ):
        v = _val(extra_key)
        if v not in (None, "", []):
            meta[extra_key] = v
            td[extra_key] = v

    synced_custom_values: Dict[str, Any] = {}
    for ck, cdata in custom_map.items():
        if not cdata.get("rejected") and cdata.get("value") not in (None, "", []):
            synced_custom_values[ck] = cdata["value"]
    meta["custom_attributes"] = synced_custom_values
    meta["_approved_extracted_fields"] = sorted(
        fk for fk, fdata in fields.items() if fdata.get("provenance_tier") == "USER_APPROVED_EXTRACTED"
    )
    meta["_approved_extracted_custom"] = sorted(
        ck for ck, cdata in custom_map.items() if cdata.get("provenance_tier") == "USER_APPROVED_EXTRACTED"
    )

    confirmed_now = _utcnow()
    revision_history = list(prev_confirmed.get("revision_history") or [])
    revision_history.append(
        {
            "timestamp": confirmed_now.isoformat(),
            "action": "confirm_profile",
            "updated_fields": sorted((field_overrides or {}).keys()),
            "accepted_fields": sorted(accepted_set),
            "rejected_fields": sorted(rejected_set),
            "resolved_conflicts": sorted(resolved_set),
            "custom_attribute_keys": sorted(synced_custom_values.keys()),
        }
    )

    product.product_metadata = meta
    product.type_details = td
    product.profile_status = "CONFIRMED"
    product.profile_confirmed_at = confirmed_now
    product.confirmed_profile = {
        "fields": fields,
        "custom_attributes": custom_map,
        "rejected_fields": sorted(rejected_set),
        "rejected_custom_attributes": sorted(rejected_custom_set),
        "accepted_fields": sorted(accepted_set),
        "revision_history": revision_history[-20:],
        "confirmed_at": confirmed_now.isoformat(),
    }
    db.commit()
    db.refresh(product)

    return extract_and_consolidate_profile(db, product=product, run_extraction=False)


def create_product_from_documents(
    db: Session,
    *,
    owner_id: UUID,
    files: List[Tuple[str, bytes, Optional[str]]],
    name: Optional[str] = None,
    brand_name: Optional[str] = None,
    product_type: str = "HARD",
    category: Optional[str] = None,
    description: Optional[str] = None,
    base_price: Optional[Decimal] = None,
    currency: str = "INR",
    custom_attributes: Optional[Dict[str, Any]] = None,
    storage_dir: Optional[str | Path] = None,
) -> Tuple[Product, Dict[str, Any]]:
    """Create a product directly from uploaded documents/images with optional manual hints."""
    if not files:
        raise StorageValidationError("Please upload at least one document or product image.")

    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    classified: List[Tuple[str, str, bytes, Optional[str]]] = []
    for raw_name, content, ctype in files:
        clean_name = sanitize_original_filename(raw_name)
        if not content:
            raise StorageValidationError(f"Uploaded file '{clean_name}' is empty.")
        if len(content) > max_bytes:
            raise PayloadTooLargeError(f"Uploaded file '{clean_name}' exceeds maximum size of {max_bytes} bytes.")
        ext = Path(clean_name).suffix.lower()
        if ext in _IMAGE_EXTENSIONS:
            classified.append(("IMAGE", clean_name, content, ctype))
        elif ext in _DOC_EXTENSIONS:
            classified.append(("DOCUMENT", clean_name, content, ctype))
        else:
            raise StorageValidationError(
                f"Unsupported file format '{ext or 'none'}' for '{clean_name}'. Allowed: PDF, DOCX, TXT, CSV, XLSX, PNG, JPG, JPEG, WEBP."
            )

    clean_hint_name = (name or "").strip()
    auto_named = not bool(clean_hint_name)
    provisional_base = (
        clean_hint_name
        or Path(classified[0][1]).stem.replace("_", " ").replace("-", " ").strip()
        or "Uploaded Product"
    )
    unique_name = _generate_unique_product_name(db, provisional_base)

    has_manual_hints = any(
        bool(x) for x in (clean_hint_name, brand_name, category, description, base_price is not None, custom_attributes)
    )
    meta: Dict[str, Any] = {
        "input_mode": "COMBINED" if has_manual_hints else "DOCUMENTS_ONLY",
        "auto_named_from_documents": auto_named,
        "manual_product_type": False,
        "manual_currency": False,
    }
    if brand_name:
        meta["brand_name"] = brand_name.strip()
    if isinstance(custom_attributes, dict) and custom_attributes:
        meta["custom_attributes"] = {
            _normalize_custom_attr_key(str(k)): v
            for k, v in custom_attributes.items()
            if _normalize_custom_attr_key(str(k)) and v not in (None, "", [])
        }

    from ..models.product import ProductType

    try:
        resolved_type = ProductType(product_type.upper())
    except Exception:
        resolved_type = ProductType.HARD

    product = Product(
        owner_id=owner_id,
        name=unique_name,
        brand_name=brand_name.strip() if brand_name else None,
        product_type=resolved_type,
        category=category.strip() if category else None,
        description=description.strip() if description else None,
        base_price=base_price,
        currency=(currency or "INR").strip()[:10] or "INR",
        product_metadata=meta,
        profile_status="DRAFT",
    )
    db.add(product)
    db.commit()
    db.refresh(product)

    try:
        for kind, fname, content, ctype in classified:
            if kind == "IMAGE":
                save_product_image(
                    db,
                    product=product,
                    owner_id=owner_id,
                    filename=fname,
                    content=content,
                    content_type=ctype,
                    role="packaging",
                    storage_dir=storage_dir,
                )
            else:
                save_product_document(
                    db,
                    product=product,
                    owner_id=owner_id,
                    filename=fname,
                    content=content,
                    content_type=ctype,
                    category="specification",
                    storage_dir=storage_dir,
                )
    except Exception:
        for asset in list(product.assets or []):
            try:
                p = resolve_asset_path(product.id, asset.stored_filename, storage_dir=storage_dir)
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        db.delete(product)
        db.commit()
        raise

    profile = extract_and_consolidate_profile(
        db,
        product=product,
        run_extraction=True,
        storage_dir=storage_dir,
    )
    db.refresh(product)
    return product, profile


def get_asset_preview(asset: ProductAsset, *, max_chars: int = 12000) -> Dict[str, Any]:
    """Return safe text/field preview metadata for an uploaded product document or image."""
    payload = _asset_to_dict(asset)
    full_text = asset.extracted_text or ""
    payload["full_text_preview"] = full_text[:max_chars] if full_text else None
    payload["text_truncated"] = len(full_text) > max_chars
    payload["character_count"] = len(full_text)
    return payload
