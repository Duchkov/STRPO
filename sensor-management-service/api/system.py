# sensor-management-service/api/system.py
from pydantic import BaseModel, Field
from typing import Dict
from datetime import datetime
from fastapi import APIRouter, Depends

from database import SensorDatabase
from generation import DataGenerator


class HealthResponse(BaseModel):
    """Ответ состояния здоровья"""
    status: str
    service: str
    version: str
    database: Dict
    timestamp: datetime

router = APIRouter()

@router.get("/health", response_model=HealthResponse)
async def health_check(
    db: SensorDatabase = Depends(lambda: SensorDatabase())
):
    """Проверка состояния сервиса"""
    try:
        stats = db.get_measurements_stats()
        
        status = "healthy"
        
        return HealthResponse(
            status=status,
            service="sensor-management-service-api",
            version="1.0.0",
            database={
                "measurements": stats["total_measurements"],
                "active_sensors": stats["active_sensors"]
            },
            timestamp=datetime.now()
        )
    except Exception as e:
        return {
            "status": "unhealthy",
            "service": "sensor-management-service-api",
            "error": str(e),
            "timestamp": datetime.now()
        }