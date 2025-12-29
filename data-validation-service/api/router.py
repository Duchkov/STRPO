# data-validation-service/api/router.py
from fastapi import APIRouter

from .measurements import router as measurements_router
from .locations import router as locations_router
from .rules import router as rules_router
from .violations import router as violations_router
from .system import router as system_router

# Создаем основной роутер API
api_router = APIRouter(prefix="/api/v1")

api_router.include_router(measurements_router, prefix="/measurements", tags=["measurements"])
api_router.include_router(locations_router, prefix="/locations", tags=["locations"])
api_router.include_router(rules_router, prefix="/rules", tags=["rules"])
api_router.include_router(violations_router, prefix="/violations", tags=["violations"])
api_router.include_router(system_router, prefix="/system", tags=["system"])