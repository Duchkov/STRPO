# sensor-management-service/api/sensors.py
from pydantic import BaseModel, Field
from typing import List, Optional
from fastapi import APIRouter, Query, Depends, HTTPException, Path
from datetime import datetime
from typing import Dict

from database import SensorDatabase
from .measurements import MeasurementsListResponse, MeasurementSchema


class SensorSchema(BaseModel):
    """Схема датчика"""
    id: int
    location: str
    room_type: str
    parameter: str
    description: Optional[str] = None
    is_active: bool = True


class SensorsListResponse(BaseModel):
    """Ответ со списком датчиков"""
    sensors: List[SensorSchema]
    count: int
    active_only: bool


class SensorLatestDataResponse(BaseModel):
    """Ответ с последними данными датчика"""
    sensor_id: int
    data: MeasurementSchema
    source: str


router = APIRouter()


@router.get("/", response_model=SensorsListResponse)
async def list_sensors(
    active_only: bool = Query(True, description="Только активные датчики"),
    db: SensorDatabase = Depends(lambda: SensorDatabase())
):
    """Получение списка всех датчиков"""
    sensors_data = db.get_sensors()
    
    if active_only:
        sensors_data = [s for s in sensors_data if s.get("is_active", True)]
    
    sensors = []
    for s in sensors_data:
        sensors.append(SensorSchema(
            id=s["id"],
            location=s["location"],
            room_type=s["room_type"],
            parameter=s["parameter"],
            description=s.get("description"),
            is_active=s.get("is_active", True)
        ))
    
    return SensorsListResponse(
        sensors=sensors,
        count=len(sensors),
        active_only=active_only
    )


@router.get("/{sensor_id}", response_model=SensorSchema)
async def get_sensor(
    sensor_id: int = Path(..., description="ID датчика"),
    db: SensorDatabase = Depends(lambda: SensorDatabase())
):
    """Получение информации о конкретном датчике"""
    sensor_data = db.get_sensor_by_id(sensor_id)
    
    if not sensor_data:
        raise HTTPException(status_code=404, detail=f"Датчик с ID {sensor_id} не найден")
    
    return SensorSchema(**sensor_data)


@router.get("/{sensor_id}/measurements", response_model=MeasurementsListResponse)
async def get_sensor_measurements(
    sensor_id: int = Path(..., description="ID датчика"),
    limit: int = Query(10, ge=1, le=100, description="Лимит записей"),
    db: SensorDatabase = Depends(lambda: SensorDatabase())
):
    """Получение измерений конкретного датчика"""
    sensor = db.get_sensor_by_id(sensor_id)
    if not sensor:
        raise HTTPException(status_code=404, detail=f"Датчик с ID {sensor_id} не найден")
    
    measurements_data = db.get_recent_measurements_for_sensor(sensor_id, limit)
    
    from .measurements import MeasurementSchema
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
        total_in_database=db.get_measurements_count_by_sensor().get(sensor_id, 0),
        filters={"sensor_id": sensor_id}
    )


@router.get("/{sensor_id}/latest")
async def get_sensor_latest_data(
    sensor_id: int = Path(..., description="ID датчика"),
    db: SensorDatabase = Depends(lambda: SensorDatabase())
):
    measurements_data = db.get_recent_measurements_for_sensor(sensor_id, limit=1)
    
    if not measurements_data:
        raise HTTPException(status_code=404, detail=f"Данные для датчика {sensor_id} не найдены")
    
    from .measurements import MeasurementSchema
    measurement = measurements_data[0]
    
    data = MeasurementSchema(
        sensor_id=measurement["sensor_id"],
        value=measurement["value"],
        parameter_name=measurement["parameter_name"],
        unit=measurement["unit"],
        timestamp=datetime.fromisoformat(measurement["timestamp"]),
        location=measurement.get("location"),
        room_type=measurement.get("room_type")
    )
    
    return {
        "sensor_id": sensor_id,
        "data": data,
        "source": "database"
    }