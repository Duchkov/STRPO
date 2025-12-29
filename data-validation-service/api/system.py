# data-validation-service/api/system.py
import httpx
from pydantic import BaseModel, Field
from typing import Dict
from datetime import datetime
from fastapi import APIRouter, Depends, BackgroundTasks

from database import ConsumerDatabase


class HealthResponse(BaseModel):
    """Ответ проверки состояния"""
    status: str
    service: str
    version: str
    generator_available: bool
    database_available: bool
    stats: Dict = Field(description="Общая статистика")
    unique_locations_monitored: int = Field(description="Количество отслеживаемых локаций")


router = APIRouter()
GENERATOR_URL = "http://sensor-management-service/api/v1"


@router.get("/health", response_model=HealthResponse)
async def health_check(
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Проверка состояния сервиса"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{GENERATOR_URL}/health")
            generator_health = response.status_code == 200
    except:
        generator_health = False  
    
    stats = consumer_db.get_stats()

    health_status = "healthy"
    if not generator_health:
        health_status = "degraded"
    
    return HealthResponse(
        status=health_status,
        service="data-validation-service-api",
        version="1.0.0",
        generator_available=generator_health,
        database_available=True,
        stats=stats,
        unique_locations_monitored=len(consumer_db.get_unique_locations())
    )