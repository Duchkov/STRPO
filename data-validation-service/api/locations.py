# data-validation-service/api/locations.py
from pydantic import BaseModel, Field
from typing import List
from fastapi import APIRouter, Query, Depends, Path

from database import ConsumerDatabase
from .measurements import MeasurementSchema, MeasurementsListResponse


class LocationsResponse(BaseModel):
    """Ответ со списком локаций"""
    locations: List[str]
    count: int

router = APIRouter()

@router.get("/", response_model=LocationsResponse)
async def get_locations(
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Получение всех уникальных локаций"""
    locations = consumer_db.get_unique_locations()
    
    return LocationsResponse(
        locations=locations,
        count=len(locations)
    )
