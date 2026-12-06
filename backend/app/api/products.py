"""Products API router with user authentication and strict resource ownership."""

from decimal import Decimal, InvalidOperation
import json
import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..config.config import settings
from ..database import get_db
from ..models import Product
from ..models.product_asset import ProductAsset
from ..models.user import User
from ..schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductProfileConfirmRequest,
    ProductRead,
    ProductUpdate,
)
from ..services import product_profile_service
from ..services.auth_service import ensure_resource_owner, get_current_user
from ..services.document_storage_service import PayloadTooLargeError, StorageValidationError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["products"])


@router.get("/vision/status")
def get_local_vision_status(
    current_user: User = Depends(get_current_user),
):
    """Return local Ollama vision readiness, installed model status, and provider priority."""
    from ..services.local_vision_service import check_ollama_health

    health = check_ollama_health()
    health["provider_priority"] = product_profile_service._get_vision_provider_priority()
    return health


@router.get("/", response_model=ProductListResponse)
def list_products(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Product).filter(Product.owner_id == current_user.id)
    total = query.count()
    items = (
        query.order_by(Product.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return ProductListResponse(
        total=total,
        products=[ProductRead.model_validate(item) for item in items],
    )


@router.post("/", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.query(Product).filter(Product.name == payload.name).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product with this name already exists.",
        )

    product = Product(**payload.model_dump(), owner_id=current_user.id)
    try:
        db.add(product)
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Integrity error while creating product: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product with this name already exists.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error while creating product")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist product.",
        ) from exc


@router.post("/from-documents", status_code=status.HTTP_201_CREATED)
async def create_product_from_documents_endpoint(
    files: List[UploadFile] = File(...),
    name: Optional[str] = Form(default=None),
    brand_name: Optional[str] = Form(default=None),
    product_type: str = Form(default="HARD"),
    category: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    base_price: Optional[str] = Form(default=None),
    currency: Optional[str] = Form(default=None),
    custom_attributes_json: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a product directly from uploaded documents/images with optional hints."""
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    file_blobs = []
    for f in files:
        content = await f.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File '{f.filename}' exceeds maximum allowed size of {max_bytes} bytes.",
            )
        file_blobs.append((f.filename or "upload", content, f.content_type))

    parsed_price: Optional[Decimal] = None
    if base_price is not None and str(base_price).strip():
        try:
            parsed_price = Decimal(str(base_price).strip())
            if parsed_price < 0:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="base_price must be non-negative.")
        except InvalidOperation as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid base_price value.") from exc

    parsed_custom = None
    if custom_attributes_json and custom_attributes_json.strip():
        try:
            raw_custom = json.loads(custom_attributes_json)
            if isinstance(raw_custom, dict):
                parsed_custom = raw_custom
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid custom_attributes_json payload.") from exc

    try:
        product, profile = product_profile_service.create_product_from_documents(
            db,
            owner_id=current_user.id,
            files=file_blobs,
            name=name,
            brand_name=brand_name,
            product_type=product_type,
            category=category,
            description=description,
            base_price=parsed_price,
            currency=currency,
            custom_attributes=parsed_custom,
        )
    except PayloadTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except StorageValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {
        "product": ProductRead.model_validate(product).model_dump(mode="json"),
        "profile": profile,
    }


@router.get("/{product_id}", response_model=ProductRead)
def read_product(
    product_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )
    ensure_resource_owner(product.owner_id, current_user, resource_label="Product")
    return product


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: UUID,
    payload: ProductUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    ensure_resource_owner(product.owner_id, current_user, resource_label="Product")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] != product.name:
        dup = db.query(Product).filter(Product.name == updates["name"], Product.id != product.id).first()
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Product with this name already exists.",
            )
    if "product_metadata" in updates and isinstance(updates["product_metadata"], dict):
        merged_meta = dict(product.product_metadata or {})
        merged_meta.update(updates["product_metadata"])
        updates["product_metadata"] = merged_meta
    meta_copy = dict(updates.get("product_metadata") or product.product_metadata or {})
    if "name" in updates and updates["name"]:
        meta_copy["auto_named_from_documents"] = False
    if "currency" in updates and updates["currency"]:
        meta_copy["manual_currency"] = True
    approved_ext = [
        k for k in (meta_copy.get("_approved_extracted_fields") or [])
        if k not in updates
    ]
    if "_approved_extracted_fields" in meta_copy:
        meta_copy["_approved_extracted_fields"] = approved_ext
    if meta_copy != (product.product_metadata or {}):
        updates["product_metadata"] = meta_copy
    for k, v in updates.items():
        setattr(product, k, v)
    try:
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product with this name already exists.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update product.",
        ) from exc


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_product(
    product_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    ensure_resource_owner(product.owner_id, current_user, resource_label="Product")
    asset_paths = []
    for asset in list(product.assets or []):
        try:
            asset_paths.append(
                product_profile_service.resolve_asset_path(product.id, asset.stored_filename)
            )
        except StorageValidationError:
            pass
    db.delete(product)
    db.commit()
    for p in asset_paths:
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _get_owned_product(db: Session, product_id: UUID, current_user: User) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    ensure_resource_owner(product.owner_id, current_user, resource_label="Product")
    return product


@router.get("/{product_id}/profile")
def get_product_profile(
    product_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    return product_profile_service.extract_and_consolidate_profile(
        db, product=product, run_extraction=False
    )


@router.post("/{product_id}/assets/images", status_code=status.HTTP_201_CREATED)
async def upload_product_images(
    product_id: UUID,
    files: List[UploadFile] = File(...),
    role: str = Form(default="reference"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    saved = []
    for f in files:
        content = await f.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Image '{f.filename}' exceeds maximum allowed size of {max_bytes} bytes.",
            )
        try:
            asset = product_profile_service.save_product_image(
                db,
                product=product,
                owner_id=current_user.id,
                filename=f.filename,
                content=content,
                content_type=f.content_type,
                role=role,
            )
            saved.append(product_profile_service._asset_to_dict(asset))
        except PayloadTooLargeError as exc:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
        except StorageValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"product_id": str(product.id), "uploaded": saved}


@router.post("/{product_id}/assets/documents", status_code=status.HTTP_201_CREATED)
async def upload_product_documents(
    product_id: UUID,
    files: List[UploadFile] = File(...),
    category: str = Form(default="specification"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    saved = []
    for f in files:
        content = await f.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Document '{f.filename}' exceeds maximum allowed size of {max_bytes} bytes.",
            )
        try:
            asset = product_profile_service.save_product_document(
                db,
                product=product,
                owner_id=current_user.id,
                filename=f.filename,
                content=content,
                content_type=f.content_type,
                category=category,
            )
            saved.append(product_profile_service._asset_to_dict(asset))
        except PayloadTooLargeError as exc:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
        except StorageValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"product_id": str(product.id), "uploaded": saved}


@router.get("/{product_id}/assets/{asset_id}/content")
def get_product_asset_content(
    product_id: UUID,
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    asset = (
        db.query(ProductAsset)
        .filter(ProductAsset.id == asset_id, ProductAsset.product_id == product.id)
        .first()
    )
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product asset not found.")
    path = product_profile_service.resolve_asset_path(product.id, asset.stored_filename)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored asset file not found.")
    return FileResponse(
        path=path,
        media_type=asset.mime_type,
        filename=asset.original_filename,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


@router.get("/{product_id}/assets/{asset_id}/preview")
def preview_product_asset(
    product_id: UUID,
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    asset = (
        db.query(ProductAsset)
        .filter(ProductAsset.id == asset_id, ProductAsset.product_id == product.id)
        .first()
    )
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product asset not found.")
    return product_profile_service.get_asset_preview(asset)


@router.delete("/{product_id}/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def remove_product_asset(
    product_id: UUID,
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    asset = (
        db.query(ProductAsset)
        .filter(ProductAsset.id == asset_id, ProductAsset.product_id == product.id)
        .first()
    )
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product asset not found.")
    product_profile_service.delete_product_asset(db, asset)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{product_id}/extract")
def extract_product_profile_endpoint(
    product_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    return product_profile_service.extract_and_consolidate_profile(
        db, product=product, run_extraction=True
    )


@router.post("/{product_id}/assets/images/reprocess")
def reprocess_product_images_endpoint(
    product_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Re-run image intelligence across uploaded product images cleanly (using cache & retry rules)."""
    product = _get_owned_product(db, product_id, current_user)
    return product_profile_service.extract_and_consolidate_profile(
        db, product=product, run_extraction=True
    )


@router.post("/{product_id}/confirm")
def confirm_product_profile_endpoint(
    product_id: UUID,
    payload: ProductProfileConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = _get_owned_product(db, product_id, current_user)
    return product_profile_service.confirm_product_profile(
        db,
        product=product,
        field_overrides=payload.field_overrides,
        accepted_fields=payload.accepted_fields,
        rejected_fields=payload.rejected_fields,
        resolved_conflicts=payload.resolved_conflicts,
        accept_all_extracted=payload.accept_all_extracted,
        custom_attributes=payload.custom_attributes,
        accepted_custom_attributes=payload.accepted_custom_attributes,
        rejected_custom_attributes=payload.rejected_custom_attributes,
    )
