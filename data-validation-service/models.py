# data-validation-service/models.py
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime


class ValidationRule(BaseModel):
    """Модель правила валидации"""
    id: Optional[int] = None
    name: str
    description: str
    parameter_type: str  
    room_type: str  
    min_value: float  
    max_value: float  
    is_active: bool = True 
    severity: str = "warning"  
    created_at: Optional[datetime] = None


class ReceivedMeasurementData(BaseModel):
    """Модель полученного измерения"""
    id: Optional[int] = None
    location: str  
    room_type: str  
    parameter_name: str  
    value: float  
    unit: str  
    timestamp: Optional[str] = None  
    received_at: Optional[datetime] = None 
    source: Optional[str] = None  
    validation_passed: Optional[bool] = None  
    validation_message: Optional[str] = None  


class ValidationResult(BaseModel):
    """Результат валидации"""
    passed: bool
    message: str
    rule_id: Optional[int] = None
    rule_name: Optional[str] = None
    actual_value: float
    min_allowed: Optional[float] = None
    max_allowed: Optional[float] = None

class RuleViolation(BaseModel):
    """Модель нарушения правила валидации"""
    id: Optional[int] = None
    measurement_id: int
    rule_id: int
    location: str
    room_type: str
    parameter_type: str
    actual_value: float
    min_value: float
    max_value: float
    severity: str = "warning"
    unit: str
    violation_time: Optional[datetime] = None
    resolved: bool = False
    resolved_at: Optional[datetime] = None