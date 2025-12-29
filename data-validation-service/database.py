# data-validation-service/database.py
import sqlite3
import os
from contextlib import contextmanager
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from models import (
    ReceivedMeasurementData,
    ValidationRule, ValidationResult, RuleViolation
)

class ConsumerDatabase:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or os.getenv('DB_PATH', 'consumer_data.db')
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Таблица полученных измерений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS received_measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location TEXT NOT NULL,
                    room_type TEXT NOT NULL,
                    parameter_name TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT NOT NULL,
                    original_timestamp TEXT,
                    received_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    source TEXT,
                    validation_passed BOOLEAN,
                    validation_message TEXT,
                    rule_id INTEGER,
                    rule_name TEXT
                )
            ''')
            
            # Таблица правил валидации
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS validation_rules (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    parameter_type TEXT NOT NULL,
                    room_type TEXT NOT NULL,
                    min_value REAL NOT NULL,
                    max_value REAL NOT NULL,
                    is_active BOOLEAN DEFAULT 1,
                    severity TEXT DEFAULT 'warning',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица нарушений правил
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS rule_violations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    measurement_id INTEGER,
                    rule_id INTEGER,
                    location TEXT NOT NULL,
                    room_type TEXT NOT NULL,
                    parameter_type TEXT,
                    actual_value REAL,
                    min_value REAL,
                    max_value REAL,
                    severity TEXT,
                    violation_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                    resolved BOOLEAN DEFAULT 0,
                    resolved_at DATETIME,
                    unit TEXT
                )
            ''')
            
            # Индексы
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_received_at 
                ON received_measurements(received_at DESC)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_location 
                ON received_measurements(location)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_validation_passed 
                ON received_measurements(validation_passed)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_parameter_room 
                ON validation_rules(parameter_type, room_type)
            ''')
            
            # Заполняем правила по умолчанию, если таблица пуста
            cursor.execute("SELECT COUNT(*) FROM validation_rules")
            if cursor.fetchone()[0] == 0:
                self._populate_default_rules(cursor)
            
            conn.commit()
    
    def _populate_default_rules(self, cursor):
        """Заполнение таблицы правил по умолчанию"""
        for rule in DEFAULT_VALIDATION_RULES:
            cursor.execute('''
                INSERT INTO validation_rules 
                (id, name, description, parameter_type, room_type, 
                 min_value, max_value, is_active, severity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                rule.id,
                rule.name,
                rule.description,
                rule.parameter_type,
                rule.room_type,
                rule.min_value,
                rule.max_value,
                rule.is_active,
                rule.severity
            ))
    
    @contextmanager
    def get_connection(self):
        """Контекстный менеджер для соединения с БД"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def get_validation_rules(self, active_only: bool = True) -> List[Dict]:
        """Получение правил валидации"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            if active_only:
                cursor.execute('''
                    SELECT * FROM validation_rules 
                    WHERE is_active = 1 
                    ORDER BY parameter_type, room_type
                ''')
            else:
                cursor.execute('''
                    SELECT * FROM validation_rules 
                    ORDER BY parameter_type, room_type
                ''')
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_rule_by_id(self, rule_id: int) -> Optional[Dict]:
        """Получение правила по ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM validation_rules WHERE id = ?
            ''', (rule_id,))
            
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def get_rules_for_parameter_and_room(self, parameter_type: str, room_type: str) -> List[Dict]:
        """Получение правил для конкретного типа параметра и помещения"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM validation_rules 
                WHERE parameter_type = ? 
                  AND room_type = ?
                  AND is_active = 1
                ORDER BY severity DESC
            ''', (parameter_type, room_type))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def add_validation_rule(self, rule: ValidationRule) -> int:
        """Добавление нового правила валидации"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            if rule.id is None:
                cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM validation_rules")
                rule_id = cursor.fetchone()[0]
            else:
                rule_id = rule.id
            
            cursor.execute('''
                INSERT OR REPLACE INTO validation_rules 
                (id, name, description, parameter_type, room_type, 
                 min_value, max_value, is_active, severity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                rule_id,
                rule.name,
                rule.description,
                rule.parameter_type,
                rule.room_type,
                rule.min_value,
                rule.max_value,
                rule.is_active,
                rule.severity
            ))
            
            conn.commit()
            return rule_id
    
    def update_validation_rule(self, rule_id: int, rule_data: dict) -> bool:
        """Обновление правила валидации"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            set_clause = []
            values = []
            
            for key, value in rule_data.items():
                set_clause.append(f"{key} = ?")
                values.append(value)
            
            values.append(rule_id)
            
            if not set_clause:
                return False
            
            query = f'''
                UPDATE validation_rules 
                SET {', '.join(set_clause)}
                WHERE id = ?
            '''
            
            cursor.execute(query, values)
            conn.commit()
            
            return cursor.rowcount > 0
    
    def validate_measurement(self, measurement: ReceivedMeasurementData) -> ValidationResult:
        """Валидация измерения по правилам"""
        try:
            # Определяем тип параметра из названия
            parameter_type = measurement.parameter_name.lower()
            
            # Получаем правила для данного типа параметра и помещения
            rules = self.get_rules_for_parameter_and_room(parameter_type, measurement.room_type)
            
            if not rules:
                # Если нет правил, считаем валидным
                return ValidationResult(
                    passed=True,
                    message="Нет правил валидации для данного типа измерений",
                    actual_value=measurement.value
                )
            
            # Проверяем по всем правилам (берем первое подходящее)
            for rule in rules:
                min_val = rule["min_value"]
                max_val = rule["max_value"]
                
                if measurement.value < min_val or measurement.value > max_val:
                    return ValidationResult(
                        passed=False,
                        message=f"Значение {measurement.value} {measurement.unit} выходит за пределы "
                               f"допустимого диапазона [{min_val}, {max_val}] {measurement.unit}",
                        rule_id=rule["id"],
                        rule_name=rule["name"],
                        actual_value=measurement.value,
                        min_allowed=min_val,
                        max_allowed=max_val
                    )
            
            # Все правила пройдены
            return ValidationResult(
                passed=True,
                message="Измерение соответствует всем правилам",
                rule_id=rules[0]["id"] if rules else None,
                rule_name=rules[0]["name"] if rules else None,
                actual_value=measurement.value,
                min_allowed=rules[0]["min_value"] if rules else None,
                max_allowed=rules[0]["max_value"] if rules else None
            )
            
        except Exception as e:
            return ValidationResult(
                passed=False,
                message=f"Ошибка при валидации: {str(e)}",
                actual_value=measurement.value
            )
    
    def save_received_measurement_with_validation(self, data: ReceivedMeasurementData) -> Tuple[int, ValidationResult]:
        """Сохранение полученного измерения с валидацией"""
        validation_result = self.validate_measurement(data)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO received_measurements 
                (location, room_type, parameter_name,
                 value, unit, original_timestamp, received_at, source,
                 validation_passed, validation_message, rule_id, rule_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data.location,
                data.room_type,
                data.parameter_name,
                data.value,
                data.unit,
                data.timestamp,
                data.received_at.isoformat() if data.received_at else None,
                data.source,
                validation_result.passed,
                validation_result.message,
                validation_result.rule_id,
                validation_result.rule_name
            ))
            
            measurement_id = cursor.lastrowid
            
            if not validation_result.passed and validation_result.rule_id:
                self._record_rule_violation(
                    cursor, 
                    measurement_id, 
                    validation_result, 
                    data
                )
            
            conn.commit()
            return measurement_id, validation_result
    
    def _record_rule_violation(self, cursor, measurement_id: int, 
                              validation_result: ValidationResult, 
                              data: ReceivedMeasurementData):
        """Регистрация нарушения правила"""
        violation = RuleViolation(
        measurement_id=measurement_id,
        rule_id=validation_result.rule_id,
        location=data.location,
        room_type=data.room_type,
        parameter_type=data.parameter_name.lower(),
        actual_value=data.value,
        min_value=validation_result.min_allowed or 0.0,
        max_value=validation_result.max_allowed or 0.0,
        severity="warning", 
        unit=data.unit
        )
        cursor.execute('''
            INSERT INTO rule_violations 
            (measurement_id, rule_id, location, room_type, parameter_type,
             actual_value, min_value, max_value, severity, unit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (          
            violation.measurement_id,
            violation.rule_id,
            violation.location,
            violation.room_type,
            violation.parameter_type,
            violation.actual_value,
            violation.min_value,
            violation.max_value,
            violation.severity,
            violation.unit
        ))
    
    def save_multiple_measurements_with_validation(self, measurements: List[ReceivedMeasurementData]) -> Tuple[List[int], int, int, int]:
        """Сохранение нескольких измерений с валидацией"""
        ids = []
        valid_count = 0
        invalid_count = 0
        
        for measurement in measurements:
            measurement_id, validation_result = self.save_received_measurement_with_validation(measurement)
            ids.append(measurement_id)
            
            if validation_result.passed:
                valid_count += 1
            else:
                invalid_count += 1
        
        return ids, valid_count+invalid_count, valid_count, invalid_count
    
    
    def get_rule_violations(self, resolved: Optional[bool] = None, limit: int = 20) -> List[Dict]:
        """Получение нарушений правил"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            if resolved is None:
                cursor.execute('''
                    SELECT v.*  -- Больше не нужно JOIN для получения unit
                    FROM rule_violations v
                    ORDER BY v.violation_time DESC
                    LIMIT ?
                ''', (limit,))
            else:
                cursor.execute('''
                    SELECT v.*  -- Больше не нужно JOIN для получения unit
                    FROM rule_violations v
                    WHERE v.resolved = ?
                    ORDER BY v.violation_time DESC
                    LIMIT ?
                ''', (1 if resolved else 0, limit))   
            return [dict(row) for row in cursor.fetchall()]
    
    def mark_violation_resolved(self, violation_id: int) -> bool:
        """Пометить нарушение как исправленное"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE rule_violations 
                SET resolved = 1, resolved_at = ?
                WHERE id = ?
            ''', (datetime.now().isoformat(), violation_id))
            
            conn.commit()
            return cursor.rowcount > 0
    
    def get_last_received_measurements(self, limit: int = 10) -> List[Dict]:
        """Получение последних измерений"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT *
                FROM received_measurements
                ORDER BY received_at DESC
                LIMIT ?
            ''', (limit,))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_last_measurement_per_unique_location(self) -> List[Dict]:
        """Получение последнего измерения для каждой уникальной комбинации location+room_type+parameter_name"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT rm.*
                FROM received_measurements rm
                INNER JOIN (
                    SELECT location, room_type, parameter_name, MAX(received_at) as max_received_at
                    FROM received_measurements
                    GROUP BY location, room_type, parameter_name
                ) latest ON rm.location = latest.location 
                        AND rm.room_type = latest.room_type 
                        AND rm.parameter_name = latest.parameter_name 
                        AND rm.received_at = latest.max_received_at
                ORDER BY rm.location, rm.room_type, rm.parameter_name
            ''')
            
            return [dict(row) for row in cursor.fetchall()]

    def get_measurements_by_location(self, location: str, limit: int = 10) -> List[Dict]:
        """Получение измерений по местоположению"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT *
                FROM received_measurements
                WHERE location = ?
                ORDER BY received_at DESC
                LIMIT ?
            ''', (location, limit))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_measurements_by_room_type(self, room_type: str, limit: int = 10) -> List[Dict]:
        """Получение измерений по типу помещения"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT *
                FROM received_measurements
                WHERE room_type = ?
                ORDER BY received_at DESC
                LIMIT ?
            ''', (room_type, limit))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_measurements_by_parameter(self, parameter_name: str, limit: int = 10) -> List[Dict]:
        """Получение измерений по параметру"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT *
                FROM received_measurements
                WHERE parameter_name = ?
                ORDER BY received_at DESC
                LIMIT ?
            ''', (parameter_name, limit))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_received_measurements_count(self) -> int:
        """Получение количества измерений в БД"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM received_measurements")
            return cursor.fetchone()[0]
    
    def get_unique_locations(self) -> List[str]:
        """Получение списка уникальных местоположений"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT DISTINCT location FROM received_measurements ORDER BY location
            ''')
            return [row["location"] for row in cursor.fetchall()]
    
    
    def get_stats(self) -> Dict:
        """Получение общей статистики"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM received_measurements")
            total = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT 
                    SUM(CASE WHEN validation_passed = 1 THEN 1 ELSE 0 END) as valid,
                    SUM(CASE WHEN validation_passed = 0 THEN 1 ELSE 0 END) as invalid
                FROM received_measurements
            ''')
            
            validation_row = cursor.fetchone()
            valid_count = validation_row["valid"] if validation_row and validation_row["valid"] else 0
            invalid_count = validation_row["invalid"] if validation_row and validation_row["invalid"] else 0
            
            cursor.execute('''
                SELECT COUNT(DISTINCT location) as unique_locations
                FROM received_measurements
            ''')
            unique_locations = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT COUNT(DISTINCT room_type) as unique_room_types
                FROM received_measurements
            ''')
            unique_room_types = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT COUNT(*) FROM received_measurements 
                WHERE received_at > datetime('now', '-1 hour')
            ''')
            last_hour = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM validation_rules WHERE is_active = 1")
            active_rules = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM rule_violations WHERE resolved = 0")
            active_violations = cursor.fetchone()[0]
            
            return {
                "total_measurements": total,
                "validation_stats": {
                    "valid": valid_count,
                    "invalid": invalid_count,
                    "valid_percent": round((valid_count / total * 100), 2) if total > 0 else 0
                },
                "unique_locations": unique_locations,
                "unique_room_types": unique_room_types,
                "last_hour": last_hour,
                "active_rules": active_rules,
                "active_violations": active_violations,
                "database_size": os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            }
        
# База правил по умолчанию
DEFAULT_VALIDATION_RULES = [
    ValidationRule(
        id=1,
        name="Температура в офисе",
        description="Нормальная температура в офисе",
        parameter_type="температура",
        room_type="офис",
        min_value=21.0,
        max_value=28.0,
        severity="warning"
    ),
    ValidationRule(
        id=2,
        name="Температура на производстве",
        description="Допустимая температура в производственном цехе",
        parameter_type="температура",
        room_type="производственный_цех",
        min_value=18.0,
        max_value=28.0,
        severity="warning"
    ),
    ValidationRule(
        id=3,
        name="Температура на складе",
        description="Температурный режим на складе",
        parameter_type="температура",
        room_type="склад",
        min_value=15.0,
        max_value=25.0,
        severity="warning"
    ),
    ValidationRule(
        id=4,
        name="Влажность в офисе",
        description="Нормальная влажность в офисе",
        parameter_type="влажность",
        room_type="офис",
        min_value=30.0,
        max_value=65.0,
        severity="warning"
    ),
    ValidationRule(
        id=5,
        name="Влажность на складе",
        description="Допустимая влажность на складе",
        parameter_type="влажность",
        room_type="склад",
        min_value=30.0,
        max_value=50.0,
        severity="warning"
    ),
    ValidationRule(
        id=6,
        name="Уровень CO2 в офисе",
        description="Критический уровень CO2",
        parameter_type="уровень_CO2",
        room_type="офис",
        min_value=400.0,
        max_value=1000.0,
        severity="critical"
    ),
    ValidationRule(
        id=7,
        name="Напряжение в серверной",
        description="Допустимое напряжение",
        parameter_type="напряжение",
        room_type="серверная",
        min_value=210.0,
        max_value=230.0,
        severity="error"
    ),
    ValidationRule(
        id=8,
        name="Освещенность в офисе",
        description="Нормальная освещенность",
        parameter_type="освещенность",
        room_type="офис",
        min_value=300.0,
        max_value=600.0,
        severity="warning"
    ),
    ValidationRule(
        id=9,
        name="Влажность в лаборатории",
        description="Допустимая влажность",
        parameter_type="влажность",
        room_type="лаборатория",
        min_value=10.0,
        max_value=30.0,
        severity="warning"
    ),
    ValidationRule(
        id=10,
        name="Уровень шума в зоне отдыха",
        description="Допустимый уровень шума",
        parameter_type="уровень_шума",
        room_type="зона_отдыха",
        min_value=30.0,
        max_value=50.0,
        severity="warning"
    ),
]