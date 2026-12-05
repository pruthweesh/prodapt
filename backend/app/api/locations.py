"""Location search & reverse-geocoding helper API router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ..models.user import User
from ..services import location_lookup_service
from ..services.auth_service import get_current_user

router = APIRouter(tags=["locations"])


class ReverseGeocodeRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


@router.get("/search")
def search_candidate_locations(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=10, ge=1, le=25),
    _current_user: User = Depends(get_current_user),
):
    return location_lookup_service.search_locations(q, limit=limit)


@router.post("/reverse")
def reverse_lookup_location(
    payload: ReverseGeocodeRequest,
    _current_user: User = Depends(get_current_user),
):
    return location_lookup_service.reverse_geocode_coordinates(
        payload.latitude, payload.longitude
    )
