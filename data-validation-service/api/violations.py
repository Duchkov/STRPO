# data-validation-service/api/violations.py
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Query, Depends, HTTPException, Path

from database import ConsumerDatabase


class ViolationSchema(BaseModel):
    """Схема нарушения правила"""
    id: int
    measurement_id: int
    rule_id: int
    location: str
    room_type: str
    parameter_type: str
    actual_value: float
    min_value: float
    max_value: float
    severity: str
    unit: str
    violation_time: datetime
    resolved: bool
    resolved_at: Optional[datetime] = None


class ViolationsListResponse(BaseModel):
    """Ответ со списком нарушений"""
    violations: List[ViolationSchema]
    count: int
    limit: int
    offset: int
    resolved_filter: Optional[bool] = None


router = APIRouter()


@router.get("/", response_model=ViolationsListResponse)
async def get_violations(
    resolved: Optional[bool] = Query(None, description="Фильтр по статусу"),
    limit: int = Query(20, ge=1, le=100, description="Лимит записей"),
    offset: int = Query(0, ge=0, description="Смещение"),
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    violations_data = consumer_db.get_rule_violations(resolved, limit + offset) 
    
    paginated_violations = violations_data[offset:offset + limit]
    
    violations = [ViolationSchema(**v) for v in paginated_violations]
    
    return ViolationsListResponse(
        violations=violations,
        count=len(violations),
        limit=limit,
        offset=offset,
        resolved_filter=resolved
    )


@router.post("/{violation_id}/resolve")
async def resolve_violation(
    violation_id: int = Path(..., description="ID нарушения"),
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Пометить нарушение как исправленное"""
    success = consumer_db.mark_violation_resolved(violation_id)
    
    if not success:
        raise HTTPException(status_code=404, detail=f"Нарушение с ID {violation_id} не найдено")
    
    return {
        "message": "Нарушение помечено как исправленное",
        "violation_id": violation_id
    }