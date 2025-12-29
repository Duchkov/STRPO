# sensor-management-service/models.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class Sensor(BaseModel):
    """Модель датчика"""
    id: int
    location: str
    room_type: str  
    parameter: str 
    description: Optional[str] = None
    is_active: bool = True


class Measurement(BaseModel):
    """Модель показания"""
    id: Optional[int] = None
    sensor_id: int
    value: float
    timestamp: datetime
    parameter_name: str
    unit: str


class SensorData(BaseModel):
    """Данные для передачи"""
    location: str
    room_type: str
    parameter_name: str
    value: float
    unit: str
    sensor_id: Optional[int] = None
    timestamp: Optional[datetime] = None