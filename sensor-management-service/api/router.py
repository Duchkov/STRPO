# sensor-management-service/api/router.py
from fastapi import APIRouter

from .sensors import router as sensors_router
from .measurements import router as measurements_router
from .system import router as system_router

# Создаем основной роутер API с версией
api_router = APIRouter(prefix="/api/v1")

api_router.include_router(sensors_router, prefix="/sensors", tags=["sensors"])
api_router.include_router(measurements_router, prefix="/measurements", tags=["measurements"])
api_router.include_router(system_router, prefix="/system", tags=["system"])