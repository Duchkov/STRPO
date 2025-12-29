# data-validation-service/api/rules.py
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Query, Depends, HTTPException, Path

from database import ConsumerDatabase
from models import ValidationRule


class RuleSchema(BaseModel):
    """Схема правила валидации"""
    id: int
    name: str
    description: str
    parameter_type: str
    room_type: str
    min_value: float
    max_value: float
    is_active: bool
    severity: str
    created_at: datetime


class RulesListResponse(BaseModel):
    """Ответ со списком правил"""
    rules: List[RuleSchema]
    count: int
    total: int
    limit: int
    offset: int
    active_only: bool


class RuleCreateRequest(BaseModel):
    """Запрос на создание правила"""
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(..., min_length=1, max_length=500)
    parameter_type: str = Field(..., min_length=1)
    room_type: str = Field(..., min_length=1)
    min_value: float
    max_value: float
    is_active: bool = True
    severity: str = Field("warning", pattern="^(warning|error|critical)$")


class RuleUpdateRequest(BaseModel):
    """Запрос на обновление правила"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    parameter_type: Optional[str] = Field(None, min_length=1)
    room_type: Optional[str] = Field(None, min_length=1)
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    is_active: Optional[bool] = None
    severity: Optional[str] = Field(None, pattern="^(warning|error|critical)$")

router = APIRouter()

@router.get("/", response_model=RulesListResponse)
async def get_rules(
    active_only: bool = Query(True, description="Только активные правила"),
    limit: int = Query(20, ge=1, le=100, description="Лимит записей"),
    offset: int = Query(0, ge=0, description="Смещение"),
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Получение всех правил валидации"""
    rules_data = consumer_db.get_validation_rules(active_only)
    
    total_count = len(rules_data)
    paginated_rules = rules_data[offset:offset + limit]
    
    rules = [RuleSchema(**r) for r in paginated_rules]
    
    return RulesListResponse(
        rules=rules,
        count=len(rules),
        total=total_count,
        limit=limit,
        offset=offset,
        active_only=active_only
    )


@router.get("/{rule_id}", response_model=RuleSchema)
async def get_rule(
    rule_id: int = Path(..., description="ID правила"),
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Получение конкретного правила"""
    rule_data = consumer_db.get_rule_by_id(rule_id)
    
    if not rule_data:
        raise HTTPException(status_code=404, detail=f"Правило с ID {rule_id} не найдено")
    
    return RuleSchema(**rule_data)


@router.post("/", response_model=RuleSchema)
async def create_rule(
    rule_request: RuleCreateRequest,
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Создание нового правила"""
    rule = ValidationRule(**rule_request.dict())
    rule_id = consumer_db.add_validation_rule(rule)
    
    rule_data = consumer_db.get_rule_by_id(rule_id)
    return RuleSchema(**rule_data)


@router.put("/{rule_id}", response_model=RuleSchema)
async def update_rule(
    rule_id: int = Path(..., description="ID правила"),
    rule_request: RuleUpdateRequest = None,
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Обновление правила"""
    if not rule_request:
        raise HTTPException(status_code=400, detail="Необходимо передать данные для обновления")
    
    update_data = {k: v for k, v in rule_request.dict().items() if v is not None}
    
    if not update_data:
        raise HTTPException(status_code=400, detail="Нет данных для обновления")
    
    success = consumer_db.update_validation_rule(rule_id, update_data)
    
    if not success:
        raise HTTPException(status_code=404, detail=f"Правило с ID {rule_id} не найдено")
    
    rule_data = consumer_db.get_rule_by_id(rule_id)
    return RuleSchema(**rule_data)


@router.delete("/{rule_id}")
async def delete_rule(
    rule_id: int = Path(..., description="ID правила"),
    consumer_db: ConsumerDatabase = Depends(lambda: ConsumerDatabase())
):
    """Удаление правила"""
    success = consumer_db.update_validation_rule(rule_id, {"is_active": False})
    
    if not success:
        raise HTTPException(status_code=404, detail=f"Правило с ID {rule_id} не найдено")
    
    return {
        "message": "Правило успешно удалено",
        "rule_id": rule_id
    }