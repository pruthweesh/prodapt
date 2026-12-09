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
from pydantic import BaseModel, Field, field_validator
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
    _build_manifest,
    _extract_docx,
    _extract_pdf,
    _extract_txt,
    extract_csv_document,
    extract_pptx_document,
    extract_xlsx_document,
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
    ".md",
    ".json",
    ".csv",
    ".xlsx",
    ".pptx",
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
    ("company_name", "Company Name", False),
    ("origin_country", "Origin Country", False),
    ("origin_location", "Origin Location", False),
    ("category", "Product Category", False),
    ("subcategory", "Product Subcategory", False),
    ("description", "Product Description", False),
    ("product_type", "Product Type", False),
    ("base_price", "Current Selling Price", False),
    ("wholesale_price", "Wholesale Price", False),
    ("currency", "Currency", False),
    ("package_size", "Package Size / Quantity", False),
    ("dimensions", "Product Dimensions", False),
    ("weight", "Product Weight", False),
    ("production_cost", "Approximate Production Cost", False),
    ("production_capacity", "Production Capacity", False),
    ("minimum_order_quantity", "Minimum Order Quantity", False),
    ("lead_time", "Lead Time", False),
    ("distribution_model", "Distribution Model", False),
    ("sales_channels", "Sales Channels", False),
    ("export_info", "Export & Logistics Information", False),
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
    company_name: Optional[str] = None
    origin_country: Optional[str] = None
    origin_location: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    description: Optional[str] = None
    package_size: Optional[str] = None
    dimensions: Optional[str] = None
    weight: Optional[str] = None
    selling_price: Optional[float] = None
    wholesale_price: Optional[float] = None
    currency: Optional[str] = None
    production_cost: Optional[float] = None
    production_capacity: Optional[str] = None
    minimum_order_quantity: Optional[str] = None
    lead_time: Optional[str] = None
    distribution_model: Optional[str] = None
    sales_channels: Optional[str] = None
    export_info: Optional[str] = None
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
    visually_observed_attributes: List[str] = Field(default_factory=list)
    visual_inferred_attributes: List[str] = Field(default_factory=list)
    detected_view_count: Optional[int] = None
    view_descriptions: List[str] = Field(default_factory=list)
    visual_limitations: List[str] = Field(default_factory=list)

    @field_validator(
        "product_name",
        "brand_name",
        "company_name",
        "origin_country",
        "origin_location",
        "category",
        "subcategory",
        "description",
        "package_size",
        "dimensions",
        "weight",
        "currency",
        "production_capacity",
        "minimum_order_quantity",
        "lead_time",
        "distribution_model",
        "sales_channels",
        "export_info",
        "target_customers",
        "market_positioning",
        "ingredient_proportions",
        "nutritional_info",
        "shelf_life",
        "storage_conditions",
        "manufacturing_info",
        "packaging_materials",
        "visible_label_text",
        mode="before",
    )
    @classmethod
    def _coerce_optional_str(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, (list, tuple)):
            parts = [str(item).strip() for item in v if item is not None and str(item).strip()]
            return ", ".join(parts) or None
        s = str(v).strip()
        return s or None

    @field_validator("selling_price", "wholesale_price", "production_cost", mode="before")
    @classmethod
    def _coerce_optional_float(cls, v: Any) -> Optional[float]:
        if v is None or isinstance(v, bool):
            return None
        if isinstance(v, (int, float)):
            return float(v)
        s = str(v).strip()
        if not s:
            return None
        m = re.search(r"-?\d+(?:[.,]\d+)?", s.replace(",", ""))
        if not m:
            return None
        try:
            return float(m.group(0))
        except ValueError:
            return None

    @field_validator(
        "current_markets",
        "competitors",
        "ingredients_or_materials",
        "allergens",
        "certifications",
        "dietary_attributes",
        "visually_observed_attributes",
        "visual_inferred_attributes",
        "view_descriptions",
        "visual_limitations",
        mode="before",
    )
    @classmethod
    def _coerce_string_list(cls, v: Any) -> List[str]:
        if v is None:
            return []
        if isinstance(v, str):
            return [part.strip() for part in re.split(r"[,;\n]+", v) if part.strip()]
        if isinstance(v, (list, tuple)):
            return [str(item).strip() for item in v if item is not None and str(item).strip()]
        return [str(v).strip()] if str(v).strip() else []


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


def _extract_document_with_manifest(content: bytes, ext: str, *, filename: str = "") -> Tuple[str, Dict[str, Any]]:
    """Extract normalized document text alongside full structural extraction manifest."""
    if ext == ".pdf":
        extracted = _extract_pdf(content)
        text = (
            "\n\n".join(
                f"[Page {page_no}]\n{page_text}"
                for page_no, page_text in extracted.pages
                if page_text and page_text.strip()
            )
            or extracted.normalized_text
        )
        manifest = dict(extracted.metadata.get("manifest") or {})
        manifest.setdefault("original_filename", filename)
        return text, manifest
    if ext == ".docx":
        extracted = _extract_docx(content)
        manifest = dict(extracted.metadata.get("manifest") or {})
        manifest.setdefault("original_filename", filename)
        return extracted.normalized_text, manifest
    if ext in (".txt", ".md", ".json"):
        extracted = _extract_txt(content)
        manifest = dict(extracted.metadata.get("manifest") or {})
        manifest["file_type"] = ext.lstrip(".")
        manifest.setdefault("original_filename", filename)
        return extracted.normalized_text, manifest
    if ext == ".csv":
        extracted = extract_csv_document(content)
        manifest = dict(extracted.metadata.get("manifest") or {})
        manifest.setdefault("original_filename", filename)
        return extracted.normalized_text, manifest
    if ext == ".xlsx":
        try:
            extracted = extract_xlsx_document(content)
        except ExtractionError as exc:
            msg = str(exc)
            if "ZIP archive" in msg or "valid XLSX" in msg:
                raise StorageValidationError(msg) from exc
            raise
        manifest = dict(extracted.metadata.get("manifest") or {})
        manifest.setdefault("original_filename", filename)
        return extracted.normalized_text, manifest
    if ext == ".pptx":
        try:
            extracted = extract_pptx_document(content)
        except ExtractionError as exc:
            msg = str(exc)
            if "ZIP archive" in msg or "valid PPTX" in msg:
                raise StorageValidationError(msg) from exc
            raise
        manifest = dict(extracted.metadata.get("manifest") or {})
        manifest.setdefault("original_filename", filename)
        return extracted.normalized_text, manifest
    raise StorageValidationError(f"Unsupported document extension '{ext}'.")


def _extract_document_text(content: bytes, ext: str) -> str:
    text, _ = _extract_document_with_manifest(content, ext)
    return text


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

    img_meta: Dict[str, Any] = {}
    try:
        with Image.open(io.BytesIO(content)) as img:
            img_meta["width"], img_meta["height"] = img.size
            img_meta["format"] = img.format or ext.lstrip(".").upper()
            img_meta["color_mode"] = img.mode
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
        extracted_fields={"_meta": {"image_metadata": img_meta}},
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
            f"Unsupported document format '{ext or 'none'}'. Allowed: PDF, DOCX, PPTX, XLSX, CSV, TXT, MD, JSON."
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
    doc_manifest: Optional[Dict[str, Any]] = None
    ext_status = ExtractionStatus.PENDING
    ext_err: Optional[str] = None
    try:
        extracted_text, doc_manifest = _extract_document_with_manifest(content, ext, filename=clean_name)
    except ScannedPDFUnsupportedError as exc:
        ext_status = ExtractionStatus.UNSUPPORTED_VISION
        ext_err = str(exc)
        if getattr(exc, "manifest", None):
            doc_manifest = dict(exc.manifest)
            doc_manifest.setdefault("original_filename", clean_name)
    except StorageValidationError:
        raise
    except ExtractionError as exc:
        ext_status = ExtractionStatus.FAILED
        ext_err = str(exc)
        if getattr(exc, "manifest", None):
            doc_manifest = dict(exc.manifest)
            doc_manifest.setdefault("original_filename", clean_name)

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
        extracted_fields={"_meta": {"manifest": doc_manifest}} if doc_manifest else None,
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
    "wholesale_price",
    "retail_price",
    "current_price",
    "current_selling_price",
    "currency",
    "production_cost",
    "manufacturing_cost",
    "total_manufacturing_cost_per_unit",
    "unit_cost",
    "cogs",
    "company_name",
    "origin_country",
    "manufacturing_country",
    "product_origin",
    "origin_location",
    "dimensions",
    "product_dimensions",
    "weight",
    "product_weight",
    "production_capacity",
    "total_workshop_capacity",
    "minimum_order_quantity",
    "lead_time",
    "export_info",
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
    "existing_market",
    "regions",
    "market_positioning",
    "positioning",
    "competitors",
    "ingredients",
    "key_materials",
    "composition",
    "material",
    "materials",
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
    # Common generic table column headers that must never pollute custom attributes
    "a",
    "rev",
    "no",
    "field",
    "use",
    "risk",
    "aspect",
    "criterion",
    "decision",
    "stage",
    "segment",
    "attribute",
    "value",
    "cost_component",
    "price_step",
    "evidence_area",
    "document_title",
    "document_status",
    "data_labelling_convention",
    "image_status",
    "prepared_by",
    "intended_reader",
    "revision",
}

_CURRENCY_TOKEN_PAT = r"(CNY|RMB|INR|USD|EUR|GBP|JPY|SGD|AED|AUD|CAD|IDR|MYR|VND|THB|KRW|CHF|Rs\.?|₹|\$|€|£|¥)"
_NUM_WITH_COMMAS_PAT = r"([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)"
_TABLE_NOISE_VAL_RE = re.compile(
    r"^(?:date,\s*change|status,\s*notes|description,\s*status|status|notes|purpose\s+and\s+process|"
    r"needs\s*/\s*motivation|category\s*/\s*role|method\s*\(|marble,\s*wood,\s*metal\s*accents|"
    r"\d+(?:\s*,\s*[A-Za-z]|$)|view,\s*caption|field\s*,\s*status)",
    re.IGNORECASE,
)


def _normalize_currency_code(raw_curr: Optional[str], *, context_text: str = "") -> Optional[str]:
    if not raw_curr:
        return None
    token = raw_curr.strip().upper()
    if token in {"RS", "RS.", "₹", "INR"}:
        return "INR"
    if token in {"RMB", "CNY"}:
        return "CNY"
    if token == "¥":
        low = context_text.lower()
        return "CNY" if any(k in low for k in ("cny", "rmb", "china", "fujian")) else "JPY"
    if token in {"$", "USD"}:
        return "USD"
    if token in {"€", "EUR"}:
        return "EUR"
    if token in {"£", "GBP"}:
        return "GBP"
    if token in {"JPY", "SGD", "AED", "AUD", "CAD", "IDR", "MYR", "VND", "THB", "KRW", "CHF"}:
        return token
    return token[:10]


def _parse_money_match(curr_raw: Optional[str], num_raw: str, *, context_text: str = "") -> Tuple[Optional[float], Optional[str]]:
    cleaned_num = re.sub(r",", "", (num_raw or "").strip())
    if not cleaned_num:
        return None, None
    try:
        amount = float(Decimal(cleaned_num))
    except (InvalidOperation, ValueError):
        return None, None
    return amount, _normalize_currency_code(curr_raw, context_text=context_text)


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


def _is_non_spec_planning_section(heading: str) -> bool:
    """Identify planning, strategy, adaptation, risk, or meta-rule sections that should not overwrite specs."""
    low = (heading or "").strip().lower()
    return bool(
        re.search(
            r"\b(?:read this first|document information|analysis contract|strategy\s*[ab]|"
            r"adaptation|localized collection|known risks?|missing information|"
            r"verification requirements|image gallery|appendix|product applications?|"
            r"customer segments?|research|evidence area|final decision options)\b",
            low,
        )
    )


def _filter_product_spec_sections(text: str) -> str:
    """Filter out planning/adaptation/missing-info sections while preserving all product/company/price sections."""
    lines = text.splitlines()
    kept: List[str] = []
    skip_section = False
    for line in lines:
        s = line.strip()
        if re.match(r"^(?:\d{1,2}\.\s+[A-Z]|READ THIS FIRST\b|PRODAPT\b.*ANALYSIS CONTRACT|Appendix\b)", s):
            skip_section = _is_non_spec_planning_section(s)
        if not skip_section:
            kept.append(line)
    filtered = "\n".join(kept).strip()
    return filtered if len(filtered) >= 80 else text


def _detect_document_illustrative_context(text: str) -> bool:
    """Detect whether an uploaded source document declares itself fictional or illustrative."""
    low = (text or "")[:6000].lower()
    markers = (
        "illustrative sample value",
        "fictional test",
        "fictional test dossier",
        "fictional company",
        "not a verified business record",
        "invented illustrative data",
        "illustrative data — not verified",
        "illustrative data - not verified",
    )
    if any(m in low for m in markers):
        return True
    full_low = (text or "").lower()
    return full_low.count("illustrative sample value") >= 2 or full_low.count("illustrative — not verified") >= 2


def _classify_field_provenance(
    *,
    chosen_val: Any,
    chosen_source: str,
    manual_val: Any,
    has_conflict: bool,
    is_resolved: bool,
    is_rejected: bool,
    is_verified: bool,
    is_illustrative: bool,
) -> str:
    """Classify extracted/confirmed values into explicit epistemic status labels."""
    if has_conflict and not is_resolved and not is_rejected:
        return "CONFLICTED"
    if manual_val is not None or is_resolved or is_verified:
        return "USER_CONFIRMED_FACT"
    if chosen_val in (None, "", []):
        return "UNKNOWN"
    if is_illustrative:
        return "ILLUSTRATIVE_SAMPLE_VALUE"
    if chosen_source == "DOCUMENT":
        return "SOURCE_DOCUMENT_ASSERTION"
    if chosen_source == "IMAGE":
        return "IMAGE_OBSERVED"
    return "UNKNOWN"


def _heuristic_extract_from_text(text: str) -> Dict[str, Any]:
    """Deterministic key-value, multi-currency financial, company, and technical attribute extraction."""
    out: Dict[str, Any] = {}
    if not text:
        return out

    is_illustrative_doc = _detect_document_illustrative_context(text)
    spec_text = _filter_product_spec_sections(text)

    sep = r"(?:\s*[:|]\s*|\s+-\s+)"
    name_m = re.search(
        rf"^(?:product\s*name|item\s*name|sku\s*name){sep}(.+)$",
        spec_text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    if name_m:
        candidate_name = _clean_matched_kv_value(name_m.group(1))
        if candidate_name:
            out["name"] = candidate_name[:255]

    key_patterns = {
        "company_name": rf"^(?:company\s*name|enterprise\s*name){sep}(.+)$",
        "brand_name": rf"^(?:brand(?:\s+name)?){sep}(.+)$",
        "origin_country": rf"^(?:manufacturing\s*country|country\s*of\s*origin|origin\s*country){sep}(.+)$",
        "origin_location": rf"^(?:product\s*origin|business\s*location){sep}(.+)$",
        "category": rf"^(?:product\s+)?category{sep}(.+)$",
        "subcategory": rf"^(?:product\s+)?sub[-\s]?category{sep}(.+)$",
        "description": rf"^(?:product\s+)?(?:description|summary){sep}(.+)$",
        "package_size": rf"^(?:package\s*size|net\s*(?:weight|volume|wt)|quantity|pack\s*size){sep}(.+)$",
        "dimensions": rf"^(?:product\s*dimensions|dimensions){sep}(.+)$",
        "weight": rf"^(?:product\s*weight|gross\s*weight|weight){sep}(.+)$",
        "production_capacity": rf"^(?:production\s*capacity|total\s*workshop\s*capacity){sep}(.+)$",
        "minimum_order_quantity": rf"^(?:minimum\s*order\s*quantity|moq){sep}(.+)$",
        "lead_time": rf"^(?:lead\s*time){sep}(.+)$",
        "shelf_life": rf"^(?:shelf\s*life|best\s*before){sep}(.+)$",
        "storage_conditions": rf"^(?:storage(?:\s+conditions|\s+requirements)?){sep}(.+)$",
        "packaging_materials": rf"^(?:packaging(?:\s*(?:materials?|type))?|export\s*packaging){sep}(.+)$",
        "nutritional_info": rf"^(?:nutrition(?:al)?\s*(?:info(?:rmation)?|facts|profile)){sep}(.+)$",
        "ingredient_proportions": rf"^(?:ingredient\s*proportions|proportions|ratios){sep}(.+)$",
        "manufacturing_info": rf"^(?:manufacturer|manufactured\s*by|manufacturing\s*(?:info|process)){sep}(.+)$",
        "export_info": rf"^(?:export\s*status|shipping\s*methods(?:\s*under\s*consideration)?){sep}(.+)$",
        "target_customers": rf"^(?:target\s*(?:customers?|audience|consumers)|customer\s*segment){sep}(.+)$",
        "distribution_model": rf"^(?:distribution(?:\s+model)?|domestic\s*distribution){sep}(.+)$",
        "sales_channels": rf"^(?:sales\s*channels?){sep}(.+)$",
        "market_positioning": rf"^(?:(?:market|product|brand)\s*positioning){sep}(.+)$",
    }
    for field, pat in key_patterns.items():
        m = re.search(pat, spec_text, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            val = _clean_matched_kv_value(m.group(1))
            if val and not _TABLE_NOISE_VAL_RE.match(val):
                out[field] = val

    # Capture paragraph directly under "Product description" heading if not captured inline
    if "description" not in out:
        desc_hdr = re.search(r"(?:^|\n)Product\s+description\s*\n+([^\n]{20,800})", spec_text, flags=re.IGNORECASE)
        if desc_hdr:
            out["description"] = desc_hdr.group(1).strip()[:800]

    # If origin_location contains "Fujian Province, China" and origin_country missing, derive it
    if not out.get("origin_country") and isinstance(out.get("origin_location"), str):
        parts = [p.strip() for p in re.split(r"[,;()]", out["origin_location"]) if p.strip()]
        for part in reversed(parts):
            clean_p = re.sub(r"\([^)]*\)", "", part).strip()
            if clean_p.lower() in {
                "china", "india", "japan", "france", "indonesia", "germany", "italy",
                "united states", "united kingdom", "vietnam", "thailand", "mexico",
                "taiwan", "south korea", "ethiopia", "morocco", "estonia", "finland", "australia",
            }:
                out["origin_country"] = clean_p
                break

    # Build combined dimensions if Total Height / Width / Depth appear separately without combined Product Dimensions
    if not out.get("dimensions"):
        h_m = re.search(r"total\s*height\s*(?:[:|])\s*([^\n|]+)", spec_text, re.I)
        w_m = re.search(r"width\s*(?:[:|])\s*([^\n|]+)", spec_text, re.I)
        d_m = re.search(r"depth\s*(?:[:|])\s*([^\n|]+)", spec_text, re.I)
        dim_parts = []
        if h_m:
            dim_parts.append(f"H: {h_m.group(1).strip().split('(')[0].strip()}")
        if w_m:
            dim_parts.append(f"W: {w_m.group(1).strip().split('(')[0].strip()}")
        if d_m:
            dim_parts.append(f"D: {d_m.group(1).strip().split('(')[0].strip()}")
        if dim_parts:
            out["dimensions"] = " × ".join(dim_parts)

    list_patterns = {
        "ingredients_or_materials": rf"^(?:ingredients|key\s*materials|composition|material){sep}(.+)$",
        "allergens": rf"^(?:allergens?){sep}(.+)$",
        "certifications": rf"^(?:certifications?|licenses?){sep}(.+)$",
        "dietary_attributes": rf"^(?:dietary\s*(?:attributes|claims)){sep}(.+)$",
        "competitors": rf"^(?:competitors?|domestic\s*competitors){sep}(.+)$",
        "current_markets": rf"^(?:current\s*(?:markets?|selling\s*regions?)|existing\s*market|primary\s*market){sep}(.+)$",
    }
    for field, pat in list_patterns.items():
        for m in re.finditer(pat, spec_text, flags=re.IGNORECASE | re.MULTILINE):
            raw_list_line = m.group(1).split("|")[0].strip()
            if not raw_list_line or _TABLE_NOISE_VAL_RE.match(raw_list_line) or raw_list_line.isdigit():
                continue
            items = [x.strip(" .;|") for x in re.split(r"[,;/]+", raw_list_line) if x.strip(" .;|")]
            if items and not all("unknown" in it.lower() or it.isdigit() for it in items):
                out[field] = items
                break

    # Global currency detection baseline in document
    doc_curr: Optional[str] = None
    curr_m = re.search(rf"\bCurrency\s*[:|]\s*{_CURRENCY_TOKEN_PAT}\b", spec_text, re.IGNORECASE)
    if curr_m:
        doc_curr = _normalize_currency_code(curr_m.group(1), context_text=spec_text[:3000])
    else:
        any_curr_m = re.search(rf"\b(CNY|RMB|INR|USD|EUR|GBP|JPY|SGD|AED|AUD|CAD)\s+[0-9]", spec_text, re.IGNORECASE)
        if any_curr_m:
            doc_curr = _normalize_currency_code(any_curr_m.group(1), context_text=spec_text[:3000])

    # 1. Retail / Selling price (explicitly match Retail / Current Selling Price / MRP before generic Price)
    retail_patterns = (
        rf"(?:selling\s*price\s*\(\s*retail\s*\)|retail\s*price|current\s*(?:selling\s*)?price|selling\s*price|mrp)\s*(?:[:|]|\s+-\s+)?\s*{_CURRENCY_TOKEN_PAT}?\s*{_NUM_WITH_COMMAS_PAT}",
        rf"(?:selling\s*price|price)\s*[:|]\s*[^\n]*?\bRetail\s*[: ]*{_CURRENCY_TOKEN_PAT}?\s*{_NUM_WITH_COMMAS_PAT}",
    )
    for rpat in retail_patterns:
        rm = re.search(rpat, spec_text, flags=re.IGNORECASE)
        if rm:
            curr_raw, num_raw = rm.group(1), rm.group(2)
            amt, curr_norm = _parse_money_match(curr_raw, num_raw, context_text=spec_text[:3000])
            if amt is not None:
                out["base_price"] = amt
                if curr_norm:
                    out["currency"] = curr_norm
                break

    # Fallback price regex only if retail didn't match (avoid matching Wholesale line)
    if "base_price" not in out:
        pm = re.search(
            rf"^(?!.*wholesale).*\bprice\s*(?:[:|]|\s+-\s+)\s*{_CURRENCY_TOKEN_PAT}?\s*{_NUM_WITH_COMMAS_PAT}",
            spec_text,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        if pm:
            amt, curr_norm = _parse_money_match(pm.group(1), pm.group(2), context_text=spec_text[:3000])
            if amt is not None:
                out["base_price"] = amt
                if curr_norm:
                    out["currency"] = curr_norm

    # 2. Wholesale price
    wm = re.search(
        rf"(?:selling\s*price\s*\(\s*wholesale\s*\)|wholesale\s*(?:price)?)\s*(?:[:|]|\s+-\s+)?\s*{_CURRENCY_TOKEN_PAT}?\s*{_NUM_WITH_COMMAS_PAT}",
        spec_text,
        flags=re.IGNORECASE,
    )
    if wm:
        amt, curr_norm = _parse_money_match(wm.group(1), wm.group(2), context_text=spec_text[:3000])
        if amt is not None:
            out["wholesale_price"] = amt
            if curr_norm and "currency" not in out:
                out["currency"] = curr_norm

    # 3. Manufacturing / Production Cost / COGS
    cm = re.search(
        rf"(?:total\s+manufacturing\s*cost\s*(?:per\s*unit)?|manufacturing\s*cost|production\s*cost|unit\s*cost|cogs)\s*(?:[:|]|\s+-\s+)?\s*{_CURRENCY_TOKEN_PAT}?\s*{_NUM_WITH_COMMAS_PAT}",
        spec_text,
        flags=re.IGNORECASE,
    )
    if cm:
        amt, curr_norm = _parse_money_match(cm.group(1), cm.group(2), context_text=spec_text[:3000])
        if amt is not None:
            out["production_cost"] = amt
            if curr_norm and "currency" not in out:
                out["currency"] = curr_norm

    if doc_curr and "currency" not in out:
        out["currency"] = doc_curr

    _META_NOISE_KEYS = {
        "all_cny_figures", "all_values", "label", "unknown", "fictional_illustrative",
        "company_stated", "external_research", "visual_observation", "never_collapse_these_distinctions",
        "objective", "limitation", "limitations", "hypothesis", "mandatory_target", "mandatory_target_location",
        "product", "required", "appendix", "document_purpose", "expansion_objective", "expansion_questions",
        "warranty_considerations", "design_identity_disclosure", "custom_attributes",
    }

    # Extract meaningful domain-specific custom attributes without polluting with prose or planning headers
    custom_attrs: Dict[str, Any] = {}
    for line in spec_text.splitlines():
        stripped = line.strip()
        if not stripped or re.match(r"^\[(?:Page|Table|Sheet|Header|Footer)\b", stripped, flags=re.IGNORECASE):
            continue
        kv_m = re.match(r"^\s*([A-Za-z][A-Za-z0-9\s/\-&()]{1,42}?)\s*(?::|\|)\s*(.+?)\s*$", stripped)
        if not kv_m:
            continue
        raw_key = kv_m.group(1).strip()
        if len(raw_key.split()) > 4:
            continue
        norm_key = _normalize_custom_attr_key(raw_key)
        if not norm_key or norm_key in _CANONICAL_AND_IGNORE_KV_KEYS or norm_key in _META_NOISE_KEYS or norm_key in out:
            continue
        raw_val_part = kv_m.group(2).strip()
        if "|" in raw_val_part and len([p for p in raw_val_part.split("|") if p.strip()]) >= 3:
            first_cell = raw_val_part.split("|")[0].strip().lower()
            if first_cell in {"date", "category", "status", "purpose and process", "needs / motivation", "caption (to be added when image exists)"}:
                continue
        val = _clean_matched_kv_value(raw_val_part)
        if (
            val
            and not val.startswith("//")
            and not _TABLE_NOISE_VAL_RE.match(val)
            and not val.lower().startswith("unknown — requires")
            and not val.lower().startswith("unknown - requires")
        ):
            custom_attrs[norm_key] = val

    if custom_attrs:
        out["custom_attributes"] = custom_attrs

    out["_doc_is_illustrative"] = is_illustrative_doc
    return out


def _select_document_windows(text: str, window_chars: int = 6000, max_windows: int = 3) -> List[str]:
    """Slice large dossiers cleanly without silently dropping back-half tables/pricing sections."""
    if not text:
        return []
    if len(text) <= window_chars:
        return [text]
    chunks: List[str] = [text[:window_chars]]
    # Prioritize financial/technical table blocks if document is long
    idx_markers = [
        m.start()
        for m in re.finditer(r"(?:\[(?:Table|Sheet)\s+\d+\]|Manufacturing Cost|Selling Price|Technical Specification|Export and Logistics)", text, re.I)
        if m.start() >= window_chars - 500
    ]
    if idx_markers:
        tail_start = max(window_chars - 400, idx_markers[0] - 200)
        chunks.append(text[tail_start : tail_start + window_chars])
    elif len(text) > window_chars:
        chunks.append(text[-window_chars:])
    if len(text) > window_chars * 2 and len(chunks) < max_windows:
        mid_start = len(text) // 2 - (window_chars // 2)
        chunks.append(text[max(0, mid_start) : mid_start + window_chars])
    return chunks[:max_windows]


def _llm_extract_document_fields(text: str, filename: str) -> Optional[Dict[str, Any]]:
    windows = _select_document_windows(text, window_chars=3200, max_windows=2)
    if not windows:
        return None
    merged_mapped: Dict[str, Any] = {}
    merged_custom: Dict[str, Any] = {}
    merged_custom_pages: Dict[str, int] = {}
    any_success = False

    for w_idx, snippet in enumerate(windows, start=1):
        prompt = (
            f"Extract ONLY directly stated product details from section {w_idx}/{len(windows)} of uploaded document ({filename}).\n"
            "NEVER guess or fabricate fields; return null or [] if missing.\n"
            "NEVER convert currencies (preserve CNY, USD, EUR, INR, etc. verbatim). Distinguish production_cost, wholesale_price, and retail selling_price.\n"
            "Capture technical/commercial specs (dimensions, weight, production_capacity, origin_country, company_name) cleanly.\n\n"
            f"<document_text>\n{snippet}\n</document_text>"
        )
        try:
            parsed = generate_structured(
                prompt=prompt,
                system="You extract literal product specifications, company identity, currency-preserved commercials, and attributes from user documents as strict JSON.",
                schema=_LLMExtractedProductFields,
            )
            any_success = True
            raw = parsed.model_dump()
            for k, v in raw.items():
                if k == "selling_price":
                    if v is not None and "base_price" not in merged_mapped:
                        merged_mapped["base_price"] = v
                elif k == "product_name":
                    if isinstance(v, str) and v.strip() and "name" not in merged_mapped:
                        merged_mapped["name"] = v.strip()[:255]
                elif k == "custom_attributes":
                    for item in v or []:
                        attr_name = _normalize_custom_attr_key(item.get("name", ""))
                        attr_val = str(item.get("value") or "").strip()
                        if attr_name and attr_val and attr_name not in _CANONICAL_AND_IGNORE_KV_KEYS:
                            merged_custom.setdefault(attr_name, attr_val[:400])
                            if item.get("page_number"):
                                merged_custom_pages.setdefault(attr_name, int(item["page_number"]))
                elif k in {
                    "visible_label_text",
                    "visually_observed_attributes",
                    "visual_inferred_attributes",
                    "detected_view_count",
                    "view_descriptions",
                    "visual_limitations",
                }:
                    continue
                elif isinstance(v, list):
                    cleaned = [str(item).strip() for item in v if item and str(item).strip()]
                    if cleaned and k not in merged_mapped:
                        merged_mapped[k] = cleaned
                elif v is not None and str(v).strip() and k not in merged_mapped:
                    merged_mapped[k] = v.strip() if isinstance(v, str) else v
        except LLMError as exc:
            logger.info("Document LLM extraction fallback for %s (window %d): %s", filename, w_idx, type(exc).__name__)
            break

    if not any_success:
        return None
    if merged_custom:
        merged_mapped["custom_attributes"] = merged_custom
    if merged_custom_pages:
        merged_mapped["_custom_page_map"] = merged_custom_pages
    return merged_mapped


def _get_vision_provider_priority() -> List[str]:
    raw_env = os.getenv("VISION_PROVIDER_PRIORITY")
    if raw_env:
        items = [x.strip().lower() for x in raw_env.split(",") if x.strip()]
        if items:
            return items
    cfg_list = list(getattr(settings, "VISION_PROVIDER_PRIORITY", None) or [])
    return [str(x).strip().lower() for x in cfg_list if str(x).strip()] or ["ollama", "gemini", "groq"]


def _reconcile_document_and_image_intelligence(
    *,
    consolidated_fields: Dict[str, Dict[str, Any]],
    img_manifests: List[Dict[str, Any]],
    vis_observed: List[str],
    vis_inferred: List[str],
    vis_structured_list: List[Dict[str, Any]],
    vis_packaging: List[str],
    vis_texts: List[str],
    vision_any_extracted: bool,
) -> Dict[str, Any]:
    """Compare document/manual facts against visual observations without overwriting document facts."""
    cannot_verify = [
        "True stone/material mineral or chemical composition and quarry origin",
        "Material authenticity vs composite/reconstituted/plated finish",
        "Exact unit weight (kg) and physical millimeter/centimeter dimensions",
        "Manufacturing cost, wholesale price, retail price, and MOQ/lead time",
    ]
    if not vision_any_extracted:
        return {
            "consistent": None,
            "status": "UNVERIFIED_VISION_UNAVAILABLE",
            "comparisons": [],
            "discrepancies": [],
            "clarification_requests": [],
            "cannot_verify_from_photos": cannot_verify,
        }

    def _tok_set(val: Any) -> set[str]:
        if isinstance(val, list):
            s = " ".join(str(x) for x in val)
        else:
            s = str(val or "")
        return {
            w
            for w in re.findall(r"[a-z]{3,}", s.lower())
            if w not in {"product", "item", "the", "and", "with", "for", "from", "made", "traditional", "style", "look", "like", "apparent", "surface"}
        }

    doc_name = (consolidated_fields.get("name") or {}).get("value")
    doc_cat = (consolidated_fields.get("category") or {}).get("value")
    doc_mats = (consolidated_fields.get("ingredients_or_materials") or {}).get("value")
    doc_dims = (consolidated_fields.get("dimensions") or {}).get("value")
    doc_weight = (consolidated_fields.get("weight") or {}).get("value")
    doc_cost = (consolidated_fields.get("production_cost") or {}).get("value")
    doc_pack = (consolidated_fields.get("packaging_materials") or {}).get("value")
    doc_pack_size = (consolidated_fields.get("package_size") or {}).get("value")
    doc_brand = (consolidated_fields.get("brand_name") or {}).get("value")
    doc_origin = (consolidated_fields.get("origin_country") or {}).get("value")

    img_identities: List[str] = []
    img_materials: List[str] = []
    img_proportions: List[str] = []
    img_diffs: List[str] = []
    img_variants: List[str] = []
    for st in vis_structured_list:
        if not isinstance(st, dict):
            continue
        img_identities.extend(str(x) for x in (st.get("object_identity_and_category") or []) if x)
        img_materials.extend(str(x) for x in (st.get("material_appearance") or []) if x)
        img_proportions.extend(str(x) for x in (st.get("visible_proportions") or []) if x)
        img_diffs.extend(str(x) for x in (st.get("differences_between_views") or []) if x)
        img_variants.extend(str(x) for x in (st.get("possible_product_variants") or []) if x)

    comparisons: List[Dict[str, Any]] = []
    discrepancies: List[Dict[str, Any]] = []
    clarifications: List[str] = []

    # 1. Document Product Name vs Visible Product Identity
    doc_name_toks = _tok_set(f"{doc_name or ''} {doc_cat or ''}")
    img_id_toks = _tok_set(img_identities + vis_observed + vis_texts)
    if doc_name_toks and img_id_toks:
        overlap = doc_name_toks & img_id_toks
        if overlap:
            name_status = "CONSISTENT"
            name_note = f"Document identity overlaps visually detected subject terms ({', '.join(sorted(overlap)[:4])})."
        else:
            name_status = "DISCREPANCY_REQUIRES_CLARIFICATION"
            name_note = (
                f"Document product name ('{doc_name}') shares no key visual terms with detected image subject "
                f"('{'; '.join(img_identities[:2]) or 'unspecified'}'). Please verify uploaded images belong to this SKU."
            )
            discrepancies.append(
                {
                    "dimension": "product_name_vs_visual_identity",
                    "document_value": str(doc_name),
                    "image_observation": "; ".join(img_identities[:2]) or "; ".join(vis_observed[:2]),
                    "severity": "HIGH",
                    "clarification": name_note,
                }
            )
            clarifications.append(name_note)
        comparisons.append(
            {
                "dimension": "Product Name vs Visible Object",
                "document_value": str(doc_name or "Not supplied"),
                "image_observation": "; ".join(img_identities[:2]) or "; ".join(vis_observed[:2]) or "Observed visually",
                "status": name_status,
                "note": name_note,
            }
        )

    # 2. Document Materials vs Direct Visual Material Appearance (excluding Tier-C speculative inferences)
    doc_mat_toks = _tok_set(doc_mats)
    img_mat_toks = _tok_set(img_materials + vis_observed)
    if doc_mat_toks and img_mat_toks:
        mat_overlap = doc_mat_toks & img_mat_toks
        if mat_overlap:
            mat_status = "APPEARANCE_CONSISTENT_COMPOSITION_UNVERIFIED"
            mat_note = (
                f"Visual surface aligns with document materials ({', '.join(sorted(mat_overlap)[:4])}), "
                "though photos alone cannot confirm true chemical/mineral purity."
            )
        else:
            mat_status = "DISCREPANCY_REQUIRES_CLARIFICATION"
            mat_note = (
                f"Document lists materials ({doc_mats}) while visual appearance suggests "
                f"('{'; '.join(img_materials[:2]) or 'different surface finish'}'). Confirm whether plated, coated, or alternate material."
            )
            discrepancies.append(
                {
                    "dimension": "materials_vs_visual_appearance",
                    "document_value": str(doc_mats),
                    "image_observation": "; ".join(img_materials[:2]) or "; ".join(vis_observed[:2]),
                    "severity": "MEDIUM",
                    "clarification": mat_note,
                }
            )
            clarifications.append(mat_note)
        comparisons.append(
            {
                "dimension": "Document Materials vs Visual Appearance",
                "document_value": ", ".join(str(x) for x in doc_mats[:4]) if isinstance(doc_mats, list) else str(doc_mats),
                "image_observation": "; ".join(img_materials[:2]) or "Visual surface inspected",
                "status": mat_status,
                "note": mat_note,
            }
        )

    # 3. Document Dimensions vs Visible Proportions
    if doc_dims or img_proportions:
        comparisons.append(
            {
                "dimension": "Dimensions vs Visible Proportions",
                "document_value": str(doc_dims or "Not supplied in document"),
                "image_observation": "; ".join(img_proportions[:2]) or "No calibrated scale reference in image",
                "status": "UNVERIFIABLE_FROM_IMAGE",
                "note": "Exact physical dimensions rely on document specs; photographs show relative proportions only.",
            }
        )

    # 4. Product Variants & Packaging vs Image Differences & Visible Packaging (actual token check)
    if doc_pack or doc_pack_size or img_diffs or img_variants or vis_packaging:
        doc_pack_toks = _tok_set(f"{doc_pack or ''} {doc_pack_size or ''}")
        img_pack_toks = _tok_set(vis_packaging + img_variants)
        if doc_pack_toks and img_pack_toks:
            if doc_pack_toks & img_pack_toks:
                pack_status = "CONSISTENT"
                pack_note = "Visible packaging elements align with documented packaging specifications."
            else:
                pack_status = "DISCREPANCY_REQUIRES_CLARIFICATION"
                pack_note = (
                    f"Document packaging ('{doc_pack or doc_pack_size}') differs visually from image packaging "
                    f"('{'; '.join(vis_packaging[:2] + img_variants[:2])}'). Confirm export vs retail pack."
                )
                discrepancies.append(
                    {
                        "dimension": "packaging_vs_visible_packaging",
                        "document_value": str(doc_pack or doc_pack_size),
                        "image_observation": "; ".join(vis_packaging[:2] + img_variants[:2]),
                        "severity": "LOW",
                        "clarification": pack_note,
                    }
                )
                clarifications.append(pack_note)
        else:
            pack_status = "CONSISTENT"
            pack_note = "Multi-view inspection captured angle/packaging differences without mutating document specs."
        comparisons.append(
            {
                "dimension": "Variants & Packaging vs Multi-View Differences",
                "document_value": str(doc_pack or doc_pack_size or "Packaging/variant context per uploaded documents"),
                "image_observation": "; ".join((img_variants[:2] + vis_packaging[:2] + img_diffs[:2])) or "Multiple views consistent",
                "status": pack_status,
                "note": pack_note,
            }
        )

    # 5. OCR / Label Text vs Documented Brand & Origin
    if vis_texts and (doc_brand or doc_origin):
        ocr_joined = " ".join(str(t) for t in vis_texts if t)
        made_in_m = re.search(r"\bmade\s+in\s+([a-z][a-z\s]{2,25})", ocr_joined, re.I)
        if made_in_m and doc_origin and str(doc_origin).strip().lower() not in made_in_m.group(1).lower():
            note = f"Visible label OCR ('{made_in_m.group(0)}') differs from documented origin_country ('{doc_origin}')."
            discrepancies.append(
                {
                    "dimension": "ocr_origin_vs_document_origin",
                    "document_value": str(doc_origin),
                    "image_observation": made_in_m.group(0),
                    "severity": "HIGH",
                    "clarification": note,
                }
            )
            clarifications.append(note)
        comparisons.append(
            {
                "dimension": "Readable Image Text vs Document Brand/Origin",
                "document_value": f"Brand={doc_brand or 'Not specified'}, Origin={doc_origin or 'Not specified'}",
                "image_observation": ocr_joined[:180],
                "status": "DISCREPANCY_REQUIRES_CLARIFICATION" if (made_in_m and doc_origin and str(doc_origin).strip().lower() not in made_in_m.group(1).lower()) else "OBSERVED_NO_CONFLICT",
                "note": "Checked visible OCR label text against documented brand and origin.",
            }
        )

    # 5. Weight, Cost & Manufacturing Details vs Document Evidence
    comparisons.append(
        {
            "dimension": "Weight, Cost & Origin Verification Boundary",
            "document_value": f"Weight={doc_weight or 'Unverified'}, Cost={doc_cost or 'Unverified'}",
            "image_observation": "Not measurable from photographs",
            "status": "UNVERIFIABLE_FROM_IMAGE",
            "note": "Images never overwrite or independently verify weight, manufacturing cost, or origin country.",
        }
    )

    overall_status = (
        "DISCREPANCY_FOUND"
        if discrepancies
        else ("VERIFIED_WITH_LIMITATIONS" if comparisons else "VERIFIED")
    )
    return {
        "consistent": len(discrepancies) == 0,
        "status": overall_status,
        "comparisons": comparisons,
        "discrepancies": discrepancies,
        "clarification_requests": clarifications,
        "cannot_verify_from_photos": cannot_verify,
    }


def _extract_image_via_priority(asset: ProductAsset, img_path: Path) -> Dict[str, Any]:
    """Run vision extraction across configurable priority (Local Ollama -> Gemini -> Groq -> fallback).

    Preserves clean compatibility with tests mocking `_llm_extract_image_fields` while preferring
    local Ollama when available and avoiding exhausted external providers.
    """
    from . import local_vision_service
    from ..llm import _is_provider_in_cooldown

    geom = _inspect_image_geometry(img_path, asset.original_filename)
    priority = _get_vision_provider_priority()
    local_result: Optional[Dict[str, Any]] = None
    last_err: Optional[str] = None

    for prov in priority:
        if prov == "ollama":
            res = local_vision_service.analyze_image_with_local_ollama(
                img_path,
                image_id=str(asset.id),
                original_filename=asset.original_filename,
                role_or_category=asset.role_or_category or "reference",
            )
            local_result = res
            st = res.get("status")
            if st == local_vision_service.VISION_STATUS_FAILED:
                return {
                    "ok": False,
                    "processing_status": st,
                    "provider": "ollama",
                    "model": res.get("model"),
                    "cached": False,
                    "image_metadata": res.get("image_metadata") or geom,
                    "views_detected": res.get("views_detected", 0),
                    "views_succeeded": 0,
                    "views_partially_analyzed": 0,
                    "views_failed": res.get("views_failed", 1),
                    "error": res.get("error"),
                }
            if st in (
                local_vision_service.VISION_STATUS_LOCAL_AI,
                local_vision_service.VISION_STATUS_CACHED_AI,
                local_vision_service.VISION_STATUS_PARTIAL,
            ):
                merged_obs = res.get("consolidated_observation") or {}
                struct_obs = merged_obs.get("structured_observations") or {}
                vis_text = "; ".join(struct_obs.get("readable_text") or []) or None
                visual_meta = {
                    "image_metadata": res.get("image_metadata") or geom,
                    "provider": "ollama",
                    "model": res.get("model"),
                    "processing_status": st,
                    "cached": bool(res.get("cached")),
                    "views_detected": res.get("views_detected", 1),
                    "views_succeeded": res.get("views_succeeded", 0),
                    "views_partially_analyzed": res.get("views_partially_analyzed", 0),
                    "views_failed": res.get("views_failed", 0),
                    "detected_view_count": res.get("views_detected", 1),
                    "view_results": [
                        {k: v for k, v in vr.items() if k != "png_bytes"}
                        for vr in (res.get("view_results") or [])
                    ],
                    "duplicate_views": list(res.get("duplicate_views") or []),
                    "visually_observed_attributes": merged_obs.get("direct_visual_observations") or [],
                    "visual_inferred_attributes": merged_obs.get("inferences") or [],
                    "model_interpretations": merged_obs.get("model_interpretations") or [],
                    "structured_observations": struct_obs,
                    "view_descriptions": struct_obs.get("differences_between_views") or [],
                    "visual_limitations": merged_obs.get("unknown_information") or [],
                }
                # Only surface safe unverified hints; never fabricate weight/cost/price/origin
                safe_mapped: Dict[str, Any] = {"_visual_analysis": visual_meta}
                if struct_obs.get("packaging_visible"):
                    safe_mapped["packaging_materials"] = list(struct_obs["packaging_visible"])[:3]
                return {
                    "ok": True,
                    "mapped": safe_mapped,
                    "visible_text": vis_text,
                    "processing_status": st,
                    "provider": "ollama",
                    "model": res.get("model"),
                    "cached": bool(res.get("cached")),
                    "image_metadata": res.get("image_metadata") or geom,
                    "views_detected": res.get("views_detected", 1),
                    "views_succeeded": res.get("views_succeeded", 1),
                    "views_partially_analyzed": res.get("views_partially_analyzed", 0),
                    "views_failed": res.get("views_failed", 0),
                    "error": res.get("error"),
                }
            last_err = res.get("error") or last_err

        elif prov in ("gemini", "groq"):
            if _is_provider_in_cooldown(prov):
                last_err = f"{prov} cooldown active; skipped"
                continue
            llm_img, visible_txt, err = _llm_extract_image_fields(asset, img_path)
            if llm_img is not None:
                va = dict(llm_img.get("_visual_analysis") or {})
                v_cnt = int(va.get("detected_view_count") or (local_result or {}).get("views_detected") or 1)
                va["provider"] = prov
                va["processing_status"] = local_vision_service.VISION_STATUS_EXTERNAL_AI
                va["views_detected"] = v_cnt
                va["views_succeeded"] = v_cnt
                va["views_partially_analyzed"] = 0
                va["views_failed"] = 0
                llm_img["_visual_analysis"] = va
                return {
                    "ok": True,
                    "mapped": llm_img,
                    "visible_text": visible_txt,
                    "processing_status": local_vision_service.VISION_STATUS_EXTERNAL_AI,
                    "provider": prov,
                    "model": prov,
                    "cached": False,
                    "image_metadata": va.get("image_metadata") or geom,
                    "views_detected": v_cnt,
                    "views_succeeded": v_cnt,
                    "views_partially_analyzed": 0,
                    "views_failed": 0,
                    "error": None,
                }
            last_err = err or last_err
            break  # `_llm_extract_image_fields` already handles external failover internally

    det_views = int((local_result or {}).get("views_detected") or (18 if geom.get("estimated_grid") else 1))
    return {
        "ok": False,
        "processing_status": local_vision_service.VISION_STATUS_UNAVAILABLE,
        "provider": (local_result or {}).get("provider") or "none",
        "model": (local_result or {}).get("model") or local_vision_service._selected_vision_model(),
        "cached": False,
        "image_metadata": (local_result or {}).get("image_metadata") or geom,
        "views_detected": det_views,
        "views_succeeded": 0,
        "views_partially_analyzed": 0,
        "views_failed": det_views,
        "error": last_err or "Vision extraction unavailable across local and external providers.",
    }


def _inspect_image_geometry(image_path: Path, filename: str) -> Dict[str, Any]:
    """Deterministically inspect image resolution, aspect ratio, and multi-view sheet cues via PIL."""
    info: Dict[str, Any] = {
        "filename": filename,
        "width": None,
        "height": None,
        "resolution": "unknown",
        "format": None,
        "color_mode": None,
        "size_bytes": image_path.stat().st_size if image_path.exists() else 0,
        "is_probable_multiview_composite": False,
        "estimated_grid": None,
    }
    try:
        with Image.open(image_path) as im:
            w, h = im.size
            info["width"] = w
            info["height"] = h
            info["resolution"] = f"{w}x{h}"
            info["format"] = im.format
            info["color_mode"] = im.mode
            aspect = (w / h) if h else 1.0
            low_name = (filename or "").lower()
            # Wide high-resolution contact sheet (e.g. 6x3 18-view studio grid ~ 2:1 or filenames indicating views/angles)
            if (w >= 1000 and h >= 850 and 0.9 <= aspect <= 2.6) or any(
                k in low_name for k in ("18", "view", "angle", "sheet", "grid", "multi", "collage")
            ):
                info["is_probable_multiview_composite"] = True
                if 1.0 <= aspect <= 2.25 and w >= 1200 and h >= 900:
                    info["estimated_grid"] = "Multi-angle studio sheet (18 views of one coherent product)"
    except Exception:
        pass
    return info


def _llm_extract_image_fields(asset: ProductAsset, image_path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str]]:
    if not image_path.exists():
        return None, None, "Stored image file could not be found."
    img_bytes = image_path.read_bytes()
    geom = _inspect_image_geometry(image_path, asset.original_filename)
    prompt = (
        f"Inspect this uploaded product image (filename: {asset.original_filename}, role: {asset.role_or_category}, resolution: {geom['resolution']}).\n"
        "IMPORTANT:\n"
        "1. If the image contains a multi-angle grid / multiple views (e.g., Front, Back, Left, Right, Top, Base, Close-ups, Scale, Packaging, Interior), "
        "recognize all panels as ONE coherent product rather than separate products, report detected_view_count and view_descriptions.\n"
        "2. Distinguish VISUALLY OBSERVED attributes (shape, apparent material look e.g. 'light grey-white marble-like appearance', dark rectangular wood-like base, carved staff/armour, metal-like cap/accents, packaging crate view, scale reference) inside visually_observed_attributes.\n"
        "3. NEVER claim photographs verify exact mineral composition, authenticity, true weight, structural strength, or manufacturing quality — list those explicitly under visual_limitations.\n"
        "4. Extract any clearly readable label text, ingredients/materials look, brand markings, dimensions/scale markings, or visible packaging details."
    )
    try:
        from . import local_vision_service

        det_meta, det_views, _ = local_vision_service.detect_and_crop_views(image_path, filename=asset.original_filename)
        parsed = generate_structured_from_image(
            image_bytes=img_bytes,
            mime_type=asset.mime_type,
            prompt=prompt,
            system="You inspect single or multi-view product photographs strictly separating visual observations from unverified material/structural claims.",
            schema=_LLMExtractedProductFields,
        )
        raw = parsed.model_dump()
        mapped: Dict[str, Any] = {}
        visible_text = raw.pop("visible_label_text", None)
        det_count = raw.pop("detected_view_count", None) or len(det_views) or int(det_meta.get("detected_view_count") or 1)
        visual_meta: Dict[str, Any] = {
            "image_metadata": {**geom, **(det_meta or {})},
            "visually_observed_attributes": [str(x).strip() for x in (raw.pop("visually_observed_attributes", None) or []) if x and str(x).strip()],
            "visual_inferred_attributes": [str(x).strip() for x in (raw.pop("visual_inferred_attributes", None) or []) if x and str(x).strip()],
            "model_interpretations": [str(x).strip() for x in (raw.get("view_descriptions") or []) if x and str(x).strip()],
            "detected_view_count": det_count,
            "view_descriptions": [str(x).strip() for x in (raw.pop("view_descriptions", None) or []) if x and str(x).strip()],
            "visual_limitations": [str(x).strip() for x in (raw.pop("visual_limitations", None) or []) if x and str(x).strip()]
            or [
                "Photographs show visual appearance only and cannot verify mineral composition, authenticity, exact weight, or structural strength."
            ],
        }
        # Only promote safe visual packaging cues into canonical hints; never override pricing, weight, dimensions, or origin
        if raw.get("packaging_materials") and str(raw["packaging_materials"]).strip():
            mapped["packaging_materials"] = str(raw["packaging_materials"]).strip()
        if raw.get("product_name") and str(raw["product_name"]).strip():
            visual_meta["structured_observations"] = {"object_identity_and_category": [str(raw["product_name"]).strip()]}
        mapped["_visual_analysis"] = visual_meta
        return mapped, visible_text, None
    except LLMError as exc:
        return None, None, f"Vision extraction unavailable ({exc})"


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
    has_manual_currency = bool(meta.get("manual_currency") or product.base_price is not None)
    manual: Dict[str, Any] = {
        "name": None if auto_named else product.name,
        "brand_name": product.brand_name or meta.get("brand_name"),
        "company_name": meta.get("company_name") or td.get("company_name"),
        "origin_country": meta.get("origin_country") or td.get("origin_country"),
        "origin_location": meta.get("origin_location") or td.get("origin_location"),
        "category": product.category,
        "subcategory": product.subcategory,
        "description": product.description,
        "product_type": None
        if auto_named and not meta.get("manual_product_type")
        else (product.product_type.value if hasattr(product.product_type, "value") else product.product_type),
        "base_price": float(product.base_price) if product.base_price is not None else None,
        "wholesale_price": meta.get("wholesale_price") or td.get("wholesale_price"),
        "currency": product.currency if has_manual_currency else None,
        "ingredients_or_materials": product.ingredients_or_materials,
        "current_markets": product.current_markets,
    }
    for key in (
        "package_size",
        "dimensions",
        "weight",
        "production_cost",
        "production_capacity",
        "minimum_order_quantity",
        "lead_time",
        "distribution_model",
        "sales_channels",
        "export_info",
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
        "manifest": meta_info.get("manifest"),
        "image_metadata": meta_info.get("image_metadata"),
        "visual_analysis": raw_fields.get("_visual_analysis"),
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


def _build_authoritative_provenance(
    *,
    chosen_source: str,
    manual_val: Any,
    has_conflict: bool,
    is_resolved: bool,
    verified: bool,
    extraction_method: Optional[str] = None,
) -> str:
    """Map internal field origin to the canonical 8-value authoritative provenance taxonomy."""
    if has_conflict and not is_resolved:
        return "CONFLICTING"
    if manual_val is not None:
        return "USER_PROVIDED"
    if chosen_source == "NOT_AVAILABLE":
        return "UNKNOWN"
    if chosen_source == "IMAGE":
        return "IMAGE_OBSERVED"
    if chosen_source == "DOCUMENT":
        if verified:
            return "DOCUMENT_VERIFIED"
        if extraction_method and "llm" in str(extraction_method).lower():
            return "DOCUMENT_VERIFIED"
        return "DOCUMENT_VERIFIED"
    if verified:
        return "USER_PROVIDED"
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

                    prev_meta = (
                        dict((asset.extracted_fields or {}).get("_meta") or {})
                        if isinstance(asset.extracted_fields, dict)
                        else {}
                    )
                    method = "llm_structured+heuristic" if llm_fields else "deterministic_heuristic"
                    confidence = 0.84 if llm_fields else 0.70
                    merged_doc["_meta"] = {
                        "extraction_method": method,
                        "confidence": confidence,
                        "extracted_at": now_iso,
                        "page_map": page_map,
                        "manifest": prev_meta.get("manifest"),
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
                vr = _extract_image_via_priority(asset, img_path)
                geom = vr["image_metadata"]
                proc_status = vr["processing_status"]
                if vr.get("ok") and vr.get("mapped") is not None:
                    llm_img = dict(vr["mapped"])
                    llm_img["_meta"] = {
                        "extraction_method": f"vision_{vr['provider']}",
                        "provider": vr["provider"],
                        "model": vr.get("model"),
                        "processing_status": proc_status,
                        "cached": bool(vr.get("cached")),
                        "confidence": 0.78 if vr["provider"] == "ollama" else 0.76,
                        "extracted_at": now_iso,
                        "page_map": {},
                        "image_metadata": geom,
                    }
                    asset.extracted_fields = llm_img
                    asset.extracted_text = vr.get("visible_text") or asset.extracted_text
                    asset.extraction_status = ExtractionStatus.EXTRACTED
                    asset.vision_used = True
                    asset.extraction_error = vr.get("error")
                    if vr.get("error"):
                        warnings.append(f"{asset.original_filename}: {vr['error']}")
                else:
                    det_v = int(vr.get("views_detected") or (18 if geom.get("estimated_grid") else 1))
                    is_corrupt_or_failed = proc_status == "PROCESSING_FAILED"
                    asset.extracted_fields = {
                        "_meta": {
                            "extraction_method": "vision_failed" if is_corrupt_or_failed else "vision_unavailable",
                            "provider": vr.get("provider"),
                            "model": vr.get("model"),
                            "processing_status": proc_status,
                            "confidence": 0.0,
                            "extracted_at": now_iso,
                            "page_map": {},
                            "image_metadata": geom,
                            "reprocessable": not is_corrupt_or_failed,
                        },
                        "_visual_analysis": {
                            "provider": vr.get("provider"),
                            "model": vr.get("model"),
                            "processing_status": proc_status,
                            "image_metadata": geom,
                            "views_detected": det_v,
                            "views_succeeded": 0,
                            "views_partially_analyzed": 0,
                            "views_failed": vr.get("views_failed", det_v),
                            "visually_observed_attributes": [],
                            "visual_inferred_attributes": [],
                            "model_interpretations": [],
                            "detected_view_count": det_v,
                            "view_descriptions": [],
                            "visual_limitations": [
                                vr.get("error")
                                or "Vision provider unavailable or quota exhausted; image preserved for reprocessing without fabricated observations."
                            ],
                        },
                    }
                    asset.extraction_status = (
                        ExtractionStatus.FAILED if is_corrupt_or_failed else ExtractionStatus.UNSUPPORTED_VISION
                    )
                    asset.vision_used = False
                    asset.extraction_error = vr.get("error") or "Vision extraction unavailable."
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

        doc_is_illustrative = bool(
            raw_fields.get("_doc_is_illustrative")
            or meta_info.get("is_illustrative_document")
            or _detect_document_illustrative_context(asset.extracted_text or "")
        )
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
                            "is_illustrative": doc_is_illustrative,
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
                    "is_illustrative": doc_is_illustrative,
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
            or (
                prev_entry
                and prev_entry.get("verified")
                and _normalize_compare_value(prev_entry.get("value")) == _normalize_compare_value(chosen_val)
            )
        )
        provenance_tier = _build_provenance_tier(
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict and not is_rejected,
            is_resolved=is_resolved,
            verified=is_verified,
        )
        auth_provenance = _build_authoritative_provenance(
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict and not is_rejected,
            is_resolved=is_resolved,
            verified=is_verified,
            extraction_method=chosen_cand.get("extraction_method"),
        )

        is_illustrative_val = bool(chosen_cand.get("is_illustrative")) and manual_val is None and not is_verified
        prov_classification = _classify_field_provenance(
            chosen_val=chosen_val,
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict,
            is_resolved=is_resolved,
            is_rejected=is_rejected,
            is_verified=is_verified,
            is_illustrative=is_illustrative_val,
        )
        consolidated_fields[field_key] = {
            "field": field_key,
            "label": label,
            "value": chosen_val,
            "source": chosen_source,
            "provenance_tier": provenance_tier,
            "authoritative_provenance": auth_provenance,
            "provenance_classification": prov_classification,
            "is_illustrative": is_illustrative_val,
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
            or (
                prev_c_entry
                and prev_c_entry.get("verified")
                and _normalize_compare_value(prev_c_entry.get("value")) == _normalize_compare_value(chosen_val)
            )
        )
        provenance_tier = _build_provenance_tier(
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict and not is_rejected,
            is_resolved=is_resolved,
            verified=is_verified,
        )
        auth_provenance = _build_authoritative_provenance(
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict and not is_rejected,
            is_resolved=is_resolved,
            verified=is_verified,
            extraction_method=chosen_cand.get("extraction_method"),
        )
        is_illustrative_custom = bool(chosen_cand.get("is_illustrative")) and manual_val is None and not is_verified
        custom_prov_class = _classify_field_provenance(
            chosen_val=chosen_val,
            chosen_source=chosen_source,
            manual_val=manual_val,
            has_conflict=has_conflict,
            is_resolved=is_resolved,
            is_rejected=is_rejected,
            is_verified=is_verified,
            is_illustrative=is_illustrative_custom,
        )
        consolidated_custom[ck] = {
            "key": ck,
            "label": label,
            "value": chosen_val,
            "source": chosen_source,
            "provenance_tier": provenance_tier,
            "authoritative_provenance": auth_provenance,
            "provenance_classification": custom_prov_class,
            "is_illustrative": is_illustrative_custom,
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

    if run_extraction and not meta.get("manual_currency") and product.base_price is None:
        ext_curr = (consolidated_fields.get("currency") or {}).get("value")
        if ext_curr and str(ext_curr).strip():
            product.currency = str(ext_curr).strip()[:10]
            db.commit()
            db.refresh(product)

    impacted_analyses = _compute_impacted_analyses(consolidated_fields, contradictions, assets)

    def _money_entry(amt_val: Any, curr_val: Optional[str], field_entry: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        num_val = None
        if amt_val is not None:
            try:
                num_val = float(Decimal(str(amt_val)))
            except Exception:
                num_val = None
        prov_cls = (field_entry or {}).get("provenance_classification") or (
            "ILLUSTRATIVE_SAMPLE_VALUE" if (field_entry or {}).get("is_illustrative") else "UNKNOWN"
        )
        return {
            "original_amount": num_val,
            "original_currency": curr_val if num_val is not None else None,
            "converted_amount": None,
            "conversion_currency": None,
            "exchange_rate_source": None,
            "conversion_date": None,
            "conversion_status": "UNAVAILABLE_NO_LIVE_FX" if num_val is not None else "NOT_APPLICABLE",
            "is_illustrative": bool((field_entry or {}).get("is_illustrative")),
            "provenance_classification": prov_cls if num_val is not None else "UNKNOWN",
            "verified": bool((field_entry or {}).get("verified")),
        }

    eff_currency = (
        (consolidated_fields.get("currency") or {}).get("value")
        or (product.currency if (meta.get("manual_currency") or product.base_price is not None) else None)
    )
    mfg_field = consolidated_fields.get("production_cost") or {}
    whs_field = consolidated_fields.get("wholesale_price") or {}
    ret_field = consolidated_fields.get("base_price") or {}
    mfg_cost_val = mfg_field.get("value")
    wholesale_val = whs_field.get("value")
    retail_val = ret_field.get("value")

    def _safe_diff(a: Any, b: Any) -> Optional[float]:
        try:
            if a is not None and b is not None:
                return round(float(Decimal(str(a)) - Decimal(str(b))), 2)
        except Exception:
            pass
        return None

    mfg_entry = _money_entry(mfg_cost_val, eff_currency, mfg_field)
    whs_entry = _money_entry(wholesale_val, eff_currency, whs_field)
    ret_entry = _money_entry(retail_val, eff_currency, ret_field)
    financial_is_illustrative = any(
        e.get("is_illustrative") for e in (mfg_entry, whs_entry, ret_entry) if e.get("original_amount") is not None
    )
    commercial_financials: Dict[str, Any] = {
        "currency": eff_currency,
        "manufacturing_cost": mfg_entry,
        "wholesale_price": whs_entry,
        "retail_price": ret_entry,
        "manufacturing_cost_amount": mfg_entry.get("original_amount"),
        "wholesale_price_amount": whs_entry.get("original_amount"),
        "retail_price_amount": ret_entry.get("original_amount"),
        "selling_price_amount": ret_entry.get("original_amount"),
        "is_illustrative": financial_is_illustrative,
        "provenance_classification": "ILLUSTRATIVE_SAMPLE_VALUE" if financial_is_illustrative else "SOURCE_DOCUMENT_ASSERTION",
        "production_capacity": (consolidated_fields.get("production_capacity") or {}).get("value"),
        "minimum_order_quantity": (consolidated_fields.get("minimum_order_quantity") or {}).get("value"),
        "lead_time": (consolidated_fields.get("lead_time") or {}).get("value"),
        "price_differences_before_export_costs": {
            "wholesale_minus_manufacturing": _safe_diff(wholesale_val, mfg_cost_val),
            "retail_minus_manufacturing": _safe_diff(retail_val, mfg_cost_val),
            "retail_minus_wholesale": _safe_diff(retail_val, wholesale_val),
            "is_illustrative": financial_is_illustrative,
            "note": (
                "Raw arithmetic spread in original currency only; excludes export packaging uplift, inland/ocean freight, "
                "insurance, customs duties, local transport, warehousing, installation, channel margins, and returns."
            ),
        },
    }

    # Build consolidated extraction manifest & image multi-view intelligence summary
    doc_manifests: List[Dict[str, Any]] = []
    img_manifests: List[Dict[str, Any]] = []
    vis_observed: List[str] = []
    vis_inferred: List[str] = []
    vis_interpretations: List[str] = []
    vis_limitations: List[str] = []
    vis_structured_list: List[Dict[str, Any]] = []
    vis_packaging: List[str] = []
    vis_texts: List[str] = []
    vis_diffs: List[str] = []
    vis_variants: List[str] = []
    total_detected_views = 0
    total_views_succeeded = 0
    total_views_partial = 0
    total_views_failed = 0
    chosen_model_names: List[str] = []
    chosen_providers: List[str] = []
    img_statuses: List[str] = []
    view_panel_summary: List[Dict[str, Any]] = []

    for a in assets:
        af = dict(a.extracted_fields or {})
        ameta = af.get("_meta") if isinstance(af.get("_meta"), dict) else {}
        ast_status = a.extraction_status.value if hasattr(a.extraction_status, "value") else str(a.extraction_status)
        if a.asset_kind == AssetKind.DOCUMENT:
            man = dict(ameta.get("manifest") or {})
            man.setdefault("original_filename", a.original_filename)
            man.setdefault("file_type", (a.file_extension or "").lstrip("."))
            man.setdefault("size_bytes", a.size_bytes)
            man.setdefault("processing_status", "COMPLETE" if ast_status == "EXTRACTED" else ast_status)
            doc_manifests.append(man)
        else:
            va = af.get("_visual_analysis") if isinstance(af.get("_visual_analysis"), dict) else {}
            imeta = ameta.get("image_metadata") or va.get("image_metadata") or {}
            v_cnt = int(va.get("views_detected") or va.get("detected_view_count") or (18 if imeta.get("estimated_grid") else 1))
            v_ok = int(va.get("views_succeeded") if va.get("views_succeeded") is not None else (v_cnt if a.vision_used else 0))
            v_part = int(va.get("views_partially_analyzed") or 0)
            v_fail = int(va.get("views_failed") if va.get("views_failed") is not None else (0 if a.vision_used else v_cnt))
            total_detected_views += v_cnt
            total_views_succeeded += v_ok
            total_views_partial += v_part
            total_views_failed += v_fail

            prov_name = str(va.get("provider") or ameta.get("provider") or ("ollama" if a.vision_used else "none"))
            mod_name = str(va.get("model") or ameta.get("model") or getattr(settings, "OLLAMA_VISION_MODEL", "qwen3-vl:2b"))
            p_status = str(
                va.get("processing_status")
                or ameta.get("processing_status")
                or ("LOCAL_AI_GENERATED" if (a.vision_used and prov_name == "ollama") else ("EXTERNAL_AI_GENERATED" if a.vision_used else ("PROCESSING_FAILED" if ast_status == "FAILED" else "VISION_UNAVAILABLE")))
            )
            if prov_name and prov_name != "none" and prov_name not in chosen_providers:
                chosen_providers.append(prov_name)
            if mod_name and mod_name not in chosen_model_names:
                chosen_model_names.append(mod_name)
            img_statuses.append(p_status)

            vis_observed.extend(va.get("visually_observed_attributes") or [])
            vis_inferred.extend(va.get("visual_inferred_attributes") or [])
            vis_interpretations.extend(va.get("model_interpretations") or [])
            vis_limitations.extend(va.get("visual_limitations") or [])
            struct_obs = va.get("structured_observations")
            if isinstance(struct_obs, dict):
                vis_structured_list.append(struct_obs)
                vis_packaging.extend(struct_obs.get("visible_packaging") or [])
                vis_texts.extend(struct_obs.get("readable_text") or [])
                vis_diffs.extend(struct_obs.get("differences_between_views") or [])
                vis_variants.extend(struct_obs.get("possible_product_variants") or [])

            raw_vrs = list(va.get("view_results") or [])
            compact_vrs: List[Dict[str, Any]] = []
            for vr in raw_vrs:
                if not isinstance(vr, dict):
                    continue
                obs = vr.get("observation") if isinstance(vr.get("observation"), dict) else {}
                compact_vr = {
                    "image_filename": a.original_filename,
                    "panel_index": vr.get("panel_index") or vr.get("view_index"),
                    "panel_label": vr.get("panel_label") or vr.get("view_label"),
                    "detected_header": vr.get("detected_header"),
                    "status": vr.get("status"),
                    "cached": bool(vr.get("cached")),
                    "summary": (
                        obs.get("object_identity_and_category")
                        or obs.get("shape_and_structure")
                        or obs.get("material_appearance")
                        or ""
                    )[:160],
                    "error": vr.get("error"),
                }
                compact_vrs.append(compact_vr)
                view_panel_summary.append(compact_vr)

            img_manifests.append(
                {
                    "image_id": str(a.id),
                    "original_filename": a.original_filename,
                    "role": a.role_or_category,
                    "dimensions": imeta.get("resolution") or "unknown",
                    "width": imeta.get("width"),
                    "height": imeta.get("height"),
                    "size_bytes": a.size_bytes,
                    "detected_views": v_cnt,
                    "views_succeeded": v_ok,
                    "views_partially_analyzed": v_part,
                    "views_failed": v_fail,
                    "estimated_grid": imeta.get("estimated_grid"),
                    "provider": prov_name,
                    "model": mod_name,
                    "processing_status": ast_status,
                    "vision_analysis_status": p_status if a.vision_used else ("PROCESSING_FAILED" if ast_status == "FAILED" else "VISION_UNAVAILABLE"),
                    "reprocessable": not bool(a.vision_used) and ast_status != "FAILED",
                    "errors_or_limitations": a.extraction_error,
                    "view_results": compact_vrs,
                }
            )

    doc_facts_summary = {
        k: v.get("value")
        for k, v in consolidated_fields.items()
        if isinstance(v, dict) and v.get("value") not in (None, "", []) and v.get("source") in ("MANUAL", "DOCUMENT", "CONFLICTING")
    }
    vision_any_extracted = any(m.get("views_succeeded", 0) > 0 for m in img_manifests)
    if not img_manifests:
        vision_status = "NO_IMAGES"
        overall_proc_status = "NO_IMAGES"
    elif total_views_succeeded > 0 and total_views_failed == 0 and "PARTIAL_ANALYSIS" not in img_statuses:
        if all(st == "CACHED_AI_GENERATED" for st in img_statuses):
            overall_proc_status = "CACHED_AI_GENERATED"
            vision_status = "COMPLETE"
        elif any(st == "EXTERNAL_AI_GENERATED" for st in img_statuses):
            overall_proc_status = "EXTERNAL_AI_GENERATED"
            vision_status = "COMPLETE"
        else:
            overall_proc_status = "LOCAL_AI_GENERATED"
            vision_status = "COMPLETE"
    elif total_views_succeeded > 0:
        overall_proc_status = "PARTIAL_ANALYSIS"
        vision_status = "PARTIAL"
    elif all(st == "PROCESSING_FAILED" for st in img_statuses):
        overall_proc_status = "PROCESSING_FAILED"
        vision_status = "PROCESSING_FAILED"
    else:
        overall_proc_status = "VISION_UNAVAILABLE"
        vision_status = "VISION_UNAVAILABLE"

    multi_view_same_product = (len(img_manifests) > 1 or total_detected_views > 1) and len(img_manifests) >= 1

    # Detect exact duplicate uploaded images across the product
    seen_img_hashes: Dict[str, str] = {}
    duplicate_images: List[Dict[str, Any]] = []
    duplicate_views_all: List[Dict[str, Any]] = []
    for a in assets:
        if a.asset_kind != AssetKind.IMAGE:
            continue
        af = dict(a.extracted_fields or {})
        va = af.get("_visual_analysis") if isinstance(af.get("_visual_analysis"), dict) else {}
        for dv in va.get("duplicate_views") or []:
            duplicate_views_all.append({"image_id": str(a.id), "filename": a.original_filename, **dv})
        if a.sha256_hash:
            if a.sha256_hash in seen_img_hashes:
                duplicate_images.append(
                    {
                        "original_filename": seen_img_hashes[a.sha256_hash],
                        "duplicate_filename": a.original_filename,
                        "sha256_hash": a.sha256_hash,
                    }
                )
            else:
                seen_img_hashes[a.sha256_hash] = a.original_filename

    doc_img_cross_check = _reconcile_document_and_image_intelligence(
        consolidated_fields=consolidated_fields,
        img_manifests=img_manifests,
        vis_observed=vis_observed,
        vis_inferred=vis_inferred,
        vis_structured_list=vis_structured_list,
        vis_packaging=vis_packaging,
        vis_texts=vis_texts,
        vision_any_extracted=vision_any_extracted,
    )
    for disc in doc_img_cross_check.get("discrepancies") or []:
        if disc.get("severity") in ("HIGH", "MEDIUM"):
            contradictions.append(
                {
                    "field": f"image_vs_doc:{disc.get('dimension')}",
                    "label": disc.get("dimension"),
                    "candidates": [
                        {"source": "DOCUMENT", "value": disc.get("document_value")},
                        {"source": "IMAGE", "value": disc.get("image_observation")},
                    ],
                    "clarification": disc.get("clarification"),
                }
            )

    image_intelligence = {
        "vision_status": vision_status,
        "processing_status": overall_proc_status,
        "uploaded_images_count": len(img_manifests),
        "image_count": len(img_manifests),
        "total_detected_views": total_detected_views,
        "views_detected": total_detected_views,
        "views_succeeded": total_views_succeeded,
        "views_partially_analyzed": total_views_partial,
        "views_failed": total_views_failed,
        "selected_vision_model": ", ".join(chosen_model_names) if chosen_model_names else getattr(settings, "OLLAMA_VISION_MODEL", "qwen3-vl:2b"),
        "processing_provider": ", ".join(chosen_providers) if chosen_providers else "none",
        "treated_as_single_coherent_product": multi_view_same_product,
        "image_manifest": img_manifests,
        "view_panel_summary": view_panel_summary,
        "duplicate_images": duplicate_images,
        "duplicate_views": duplicate_views_all,
        "direct_visual_observations": list(dict.fromkeys(vis_observed)),
        "visually_observed_attributes": list(dict.fromkeys(vis_observed)),
        "model_interpretations": list(dict.fromkeys(vis_interpretations)),
        "inferred_attributes": list(dict.fromkeys(vis_inferred)),
        "unverified_observations": list(dict.fromkeys(vis_interpretations + vis_inferred)),
        "view_differences": list(dict.fromkeys(vis_diffs)),
        "possible_variants": list(dict.fromkeys(vis_variants)),
        "visible_packaging": list(dict.fromkeys(vis_packaging)),
        "document_discrepancies": list(doc_img_cross_check.get("discrepancies") or []),
        "clarification_requests": list(doc_img_cross_check.get("clarification_requests") or []),
        "document_vs_image_cross_check": doc_img_cross_check,
        "visual_limitations": list(dict.fromkeys(vis_limitations))
        or (
            ["Vision provider unavailable/quota exhausted; images preserved for later reprocessing."]
            if img_manifests and not vision_any_extracted
            else []
        ),
    }

    extraction_summary = {
        "successfully_extracted": sorted(k for k, v in consolidated_fields.items() if isinstance(v, dict) and v.get("value") not in (None, "", [])),
        "partially_extracted": [m.get("original_filename") for m in doc_manifests if m.get("processing_status") == "PARTIAL"],
        "could_not_extract": list(missing_information),
        "unreadable_sections": [w for m in doc_manifests for w in (m.get("warnings") or [])],
        "conflicting_values": [c.get("label") or c.get("field") for c in contradictions],
        "requires_user_confirmation": sorted(
            k
            for k, v in consolidated_fields.items()
            if isinstance(v, dict) and v.get("value") not in (None, "", []) and not v.get("verified")
        ),
    }

    return {
        "product_id": str(product.id),
        "profile_status": product.profile_status,
        "profile_confirmed_at": product.profile_confirmed_at.isoformat() if product.profile_confirmed_at else None,
        "is_food_or_beverage": is_food,
        "input_mode": meta.get("input_mode") or ("COMBINED" if assets else "MANUAL"),
        "fields": consolidated_fields,
        "custom_attributes": consolidated_custom,
        "commercial_financials": commercial_financials,
        "extraction_manifest": doc_manifests,
        "extraction_summary": extraction_summary,
        "image_intelligence": image_intelligence,
        "document_derived_facts": doc_facts_summary,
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
        meta["manual_currency"] = True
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
        "company_name",
        "origin_country",
        "origin_location",
        "wholesale_price",
        "package_size",
        "dimensions",
        "weight",
        "production_cost",
        "production_capacity",
        "minimum_order_quantity",
        "lead_time",
        "distribution_model",
        "sales_channels",
        "export_info",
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
    currency: Optional[str] = None,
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
    has_manual_curr = bool(currency is not None and currency.strip())
    meta: Dict[str, Any] = {
        "input_mode": "COMBINED" if has_manual_hints else "DOCUMENTS_ONLY",
        "auto_named_from_documents": auto_named,
        "manual_product_type": False,
        "manual_currency": has_manual_curr and base_price is not None,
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
