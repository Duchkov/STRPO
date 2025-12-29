# sensor-management-service/api/measurements.py
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime
from fastapi import APIRouter, Query, Depends, HTTPException, Path

from database import SensorDatabase
from models import SensorData


class MeasurementSchema(BaseModel):
    """Схема измерения"""
    id: Optional[int] = None
    sensor_id: int
    value: float
    parameter_name: str
    unit: str
    timestamp: datetime
    location: Optional[str] = None
    room_type: Optional[str] = None


class MeasurementsListResponse(BaseModel):
    """Ответ со списком измерений"""
    measurements: List[MeasurementSchema]
    count: int
    limit: int
    total_in_database: int
    filters: Dict


class AllSensorsMeasurementsResponse(BaseModel):
    """Ответ с последними измерениями всех датчиков"""
    measurements: List[MeasurementSchema]
    count: int
    timestamp: datetime
    source: str = "database"


router = APIRouter()


@router.get("/", response_model=MeasurementsListResponse)
async def list_measurements(
    limit: int = Query(10, ge=1, le=100, description="Лимит записей"),
    sensor_id: Optional[int] = Query(None, description="Фильтр по ID датчика"),
    db: SensorDatabase = Depends(lambda: SensorDatabase()) 
):
    """Получение списка измерений с фильтрацией"""
    if sensor_id:
        measurements_data = db.get_recent_measurements_for_sensor(sensor_id, limit)
        total_in_db = db.get_measurements_count_by_sensor().get(sensor_id, 0)
    else:
        measurements_data = db.get_last_measurements(limit)
        total_in_db = db.get_measurements_count()
    
    measurements = []
    for m in measurements_data:
        measurements.append(MeasurementSchema(
            id=m.get("id"),
            sensor_id=m["sensor_id"],
            value=m["value"],
            parameter_name=m["parameter_name"],
            unit=m["unit"],
            timestamp=datetime.fromisoformat(m["timestamp"]),
            location=m.get("location"),
            room_type=m.get("room_type")
        ))
    
    return MeasurementsListResponse(
        measurements=measurements,
        count=len(measurements),
        limit=limit,
        total_in_database=total_in_db,
        filters={"sensor_id": sensor_id}
    )


@router.get("/latest", response_model=AllSensorsMeasurementsResponse)
async def get_latest_for_all_sensors(
    db: SensorDatabase = Depends(lambda: SensorDatabase())
):
    """Получение последних измерений для всех датчиков"""
    measurements_data = db.get_last_measurements_for_all_sensors()
    
    if not measurements_data:
        raise HTTPException(status_code=404, detail="В базе данных нет измерений")
    
    measurements = []
    for m in measurements_data:
        measurements.append(MeasurementSchema(
            sensor_id=m["sensor_id"],
            value=m["value"],
            parameter_name=m["parameter_name"],
            unit=m["unit"],
            timestamp=datetime.fromisoformat(m["timestamp"]),
            location=m.get("location"),
            room_type=m.get("room_type")
        ))
    
    return AllSensorsMeasurementsResponse(
        measurements=measurements,
        count=len(measurements),
        timestamp=datetime.now()
    )