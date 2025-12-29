# data-validation-service/api/measurements.py
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime
from fastapi import APIRouter, Query, Depends, HTTPException, Path

from database import ConsumerDatabase


class MeasurementSchema(BaseModel):
    """Схема измерения"""
    id: int
    location: str
    room_type: str
    parameter_name: str
    value: float
    unit: str
    original_timestamp: Optional[str] = None
    received_at: datetime
    source: Optional[str] = None
    validation_passed: Optional[bool] = None
    validation_message: Optional[str] = None
    rule_id: Optional[int] = None
    rule_name: Optional[str] = None


class MeasurementsListResponse(BaseModel):
    """Ответ со списком измерений"""
    measurements: List[MeasurementSchema]
    count: int = Field(description="Количество в ответе")
    total: int = Field(description="Общее количество")
    limit: int = Field(description="Лимит")
    offset: int = Field(description="Смещение")
    filters: Dict = Field(description="Примененные фильтры")


class LatestMeasurementsResponse(BaseModel):
    """Ответ с последними измерениями по локациям"""
    measurements: List[MeasurementSchema]
    count: int


router = APIRouter()


@router.get("/", response_model=MeasurementsListResponse)
async def get_measurements(
    limit: int = Query(10, ge=1, le=100, description="Лимит записей"),
    offset: int = Query(0, ge=0, description="Смещение"),
    valid_only: Optional[bool] = Query(None, description="Фильтр по валидности"),
    location: Optional[str] = Query(None, description="Фильтр по локации"),
    room_type: Optional[str] = Query(None, description="Фильтр по типу помещения"),
    parameter_name: Optional[str] = Query(None, description="Фильтр по параметру"),
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Получение всех измерений с фильтрацией и пагинацией"""
    if location:
        measurements_data = consumer_db.get_measurements_by_location(location, 1000)
    elif room_type:
        measurements_data = consumer_db.get_measurements_by_room_type(room_type, 1000)
    elif parameter_name:
        measurements_data = consumer_db.get_measurements_by_parameter(parameter_name, 1000)
    else:
        measurements_data = consumer_db.get_last_received_measurements(1000)
    
    if valid_only is not None:
        if valid_only:
            measurements_data = [m for m in measurements_data if m.get("validation_passed")]
        else:
            measurements_data = [m for m in measurements_data if not m.get("validation_passed")]
    
    total_count = len(measurements_data)
    paginated_measurements = measurements_data[offset:offset + limit]
    
    measurements = [MeasurementSchema(**m) for m in paginated_measurements]
    
    return MeasurementsListResponse(
        measurements=measurements,
        count=len(measurements),
        total=total_count,
        limit=limit,
        offset=offset,
        filters={
            "valid_only": valid_only,
            "location": location,
            "room_type": room_type,
            "parameter_name": parameter_name
        }
    )

@router.get("/latest", response_model=LatestMeasurementsResponse)
async def get_latest_measurements(
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Получение последних измерений для каждой уникальной локации"""
    measurements_data = consumer_db.get_last_measurement_per_unique_location()
    
    if not measurements_data:
        raise HTTPException(status_code=404, detail="Данные еще не получены")
    
    measurements = [MeasurementSchema(**m) for m in measurements_data]
    
    return LatestMeasurementsResponse(
        measurements=measurements,
        count=len(measurements)
    )
