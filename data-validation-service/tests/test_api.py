# data-validation-service/tests/test_api.py
import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import json

# Импортируем приложение из main.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from models import ValidationRule, ReceivedMeasurementData

# Фикстура для тестового клиента
@pytest.fixture
def client():
    """Фикстура для тестового клиента FastAPI"""
    with TestClient(app) as test_client:
        yield test_client

# Фикстура для тестовых правил валидации
@pytest.fixture
def sample_rules():
    """Фикстура с тестовыми правилами валидации"""
    return [
        {
            "id": 1,
            "name": "Температура в офисе",
            "description": "Нормальная температура в офисе",
            "parameter_type": "температура",
            "room_type": "офис",
            "min_value": 21.0,
            "max_value": 28.0,
            "is_active": True,
            "severity": "warning",
            "created_at": "2024-01-15T10:00:00"
        },
        {
            "id": 2,
            "name": "Влажность в офисе",
            "description": "Нормальная влажность в офисе",
            "parameter_type": "влажность",
            "room_type": "офис",
            "min_value": 30.0,
            "max_value": 65.0,
            "is_active": True,
            "severity": "warning",
            "created_at": "2024-01-15T10:00:00"
        }
    ]

# Фикстура для тестовых измерений
@pytest.fixture
def sample_measurements():
    """Фикстура с тестовыми данными измерений"""
    return [
        {
            "id": 1,
            "location": "кабинет 2",
            "room_type": "офис",
            "parameter_name": "температура",
            "value": 25.5,
            "unit": "°C",
            "original_timestamp": "2024-01-15T10:30:00",
            "received_at": "2024-01-15T10:30:05",
            "source": "test",
            "validation_passed": True,
            "validation_message": "Измерение соответствует всем правилам",
            "rule_id": 1,
            "rule_name": "Температура в офисе"
        },
        {
            "id": 2,
            "location": "кабинет 2",
            "room_type": "офис",
            "parameter_name": "влажность",
            "value": 55.2,
            "unit": "%",
            "original_timestamp": "2024-01-15T10:30:00",
            "received_at": "2024-01-15T10:30:05",
            "source": "test",
            "validation_passed": True,
            "validation_message": "Измерение соответствует всем правилам",
            "rule_id": 2,
            "rule_name": "Влажность в офисе"
        }
    ]

# Фикстура для тестовых нарушений
@pytest.fixture
def sample_violations():
    """Фикстура с тестовыми нарушениями правил"""
    return [
        {
            "id": 1,
            "measurement_id": 3,
            "rule_id": 1,
            "location": "кабинет 2",
            "room_type": "офис",
            "parameter_type": "температура",
            "actual_value": 30.5,
            "min_value": 21.0,
            "max_value": 28.0,
            "severity": "warning",
            "unit": "°C",
            "violation_time": "2024-01-15T10:31:00",
            "resolved": False,
            "resolved_at": None
        },
        {
            "id": 2,
            "measurement_id": 4,
            "rule_id": 2,
            "location": "кабинет 2",
            "room_type": "офис",
            "parameter_type": "влажность",
            "actual_value": 70.2,
            "min_value": 30.0,
            "max_value": 65.0,
            "severity": "warning",
            "unit": "%",
            "violation_time": "2024-01-15T10:32:00",
            "resolved": True,
            "resolved_at": "2024-01-15T11:00:00"
        }
    ]

class TestRulesAPI:
    """Тесты для API правил валидации"""
    
    def test_get_all_rules(self, client, sample_rules):
        """Тест получения всех правил"""
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_validation_rules.return_value = sample_rules
            
            response = client.get("/api/v1/rules/")
            
            assert response.status_code == 200
            data = response.json()
            
            # Проверяем структуру ответа
            assert "rules" in data
            assert "count" in data
            assert "total" in data
            assert "limit" in data
            assert "offset" in data
            assert "active_only" in data
            
            # Проверяем данные
            assert len(data["rules"]) == 2
            assert data["count"] == 2
            assert data["total"] == 2
            assert data["active_only"] == True
            
            # Проверяем структуру первого правила
            rule = data["rules"][0]
            assert rule["id"] == 1
            assert rule["name"] == "Температура в офисе"
            assert rule["parameter_type"] == "температура"
            assert rule["room_type"] == "офис"
            assert rule["min_value"] == 21.0
            assert rule["max_value"] == 28.0
            assert rule["is_active"] == True
    
    def test_get_all_rules_with_inactive(self, client, sample_rules):
        """Тест получения правил с включением неактивных"""
        # Добавляем неактивное правило
        rules_with_inactive = sample_rules + [{
            "id": 3,
            "name": "Неактивное правило",
            "description": "Неактивное правило для теста",
            "parameter_type": "температура",
            "room_type": "склад",
            "min_value": 15.0,
            "max_value": 25.0,
            "is_active": False,
            "severity": "warning",
            "created_at": "2024-01-15T10:00:00"
        }]
        
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_validation_rules.return_value = rules_with_inactive
            
            response = client.get("/api/v1/rules/?active_only=false&limit=5&offset=0")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["rules"]) == 3
            assert data["active_only"] == False
            assert data["limit"] == 5
            assert data["offset"] == 0
    
    def test_get_rule_by_id_success(self, client, sample_rules):
        """Тест успешного получения правила по ID"""
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_rule_by_id.return_value = sample_rules[0]
            
            response = client.get("/api/v1/rules/1")
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["id"] == 1
            assert data["name"] == "Температура в офисе"
            assert data["is_active"] == True
    
    def test_get_rule_by_id_not_found(self, client):
        """Тест получения несуществующего правила"""
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_rule_by_id.return_value = None
            
            response = client.get("/api/v1/rules/999")
            
            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
            assert "не найдено" in data["detail"].lower()
    
    def test_create_rule_success(self, client):
        """Тест успешного создания нового правила"""
        new_rule_data = {
            "name": "Новое правило",
            "description": "Описание нового правила",
            "parameter_type": "освещенность",
            "room_type": "офис",
            "min_value": 300.0,
            "max_value": 600.0,
            "is_active": True,
            "severity": "warning"
        }
        
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            # Мокаем создание правила - возвращаем ID 3
            mock_instance.add_validation_rule.return_value = 3
            
            # Мокаем получение созданного правила
            created_rule = {
                "id": 3,
                "name": "Новое правило",
                "description": "Описание нового правила",
                "parameter_type": "освещенность",
                "room_type": "офис",
                "min_value": 300.0,
                "max_value": 600.0,
                "is_active": True,
                "severity": "warning",
                "created_at": "2024-01-15T12:00:00"
            }
            mock_instance.get_rule_by_id.return_value = created_rule
            
            response = client.post("/api/v1/rules/", json=new_rule_data)
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["id"] == 3
            assert data["name"] == "Новое правило"
            assert data["parameter_type"] == "освещенность"
            assert data["room_type"] == "офис"

    
    def test_update_rule_success(self, client, sample_rules):
        """Тест успешного обновления правила"""
        update_data = {
            "name": "Обновленное название",
            "description": "Обновленное описание",
            "is_active": False
        }
        
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.update_validation_rule.return_value = True
            
            # Мокаем получение обновленного правила
            updated_rule = sample_rules[0].copy()
            updated_rule.update(update_data)
            mock_instance.get_rule_by_id.return_value = updated_rule
            
            response = client.put("/api/v1/rules/1", json=update_data)
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["name"] == "Обновленное название"
            assert data["description"] == "Обновленное описание"
            assert data["is_active"] == False
    
    def test_update_rule_not_found(self, client):
        """Тест обновления несуществующего правила"""
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.update_validation_rule.return_value = False
            
            response = client.put("/api/v1/rules/999", json={"name": "Новое имя"})
            
            assert response.status_code == 404
    
    def test_delete_rule_success(self, client):
        """Тест успешного удаления (деактивации) правила"""
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.update_validation_rule.return_value = True
            
            response = client.delete("/api/v1/rules/1")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "message" in data
            assert "rule_id" in data
            assert data["rule_id"] == 1
    
    def test_delete_rule_not_found(self, client):
        """Тест удаления несуществующего правила"""
        with patch('api.rules.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.update_validation_rule.return_value = False
            
            response = client.delete("/api/v1/rules/999")
            
            assert response.status_code == 404

class TestMeasurementsAPI:
    """Тесты для API измерений"""
    
    def test_get_all_measurements(self, client, sample_measurements):
        """Тест получения всех измерений"""
        with patch('api.measurements.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_received_measurements.return_value = sample_measurements
            
            response = client.get("/api/v1/measurements/")
            
            assert response.status_code == 200
            data = response.json()
            
            # Проверяем структуру ответа
            assert "measurements" in data
            assert "count" in data
            assert "total" in data
            assert "limit" in data
            assert "offset" in data
            assert "filters" in data
            
            # Проверяем данные
            assert len(data["measurements"]) == 2
            assert data["count"] == 2
            assert data["limit"] == 10  # default limit
            assert data["offset"] == 0
            
            # Проверяем фильтры
            assert data["filters"]["valid_only"] is None
            assert data["filters"]["location"] is None
            assert data["filters"]["room_type"] is None
            assert data["filters"]["parameter_name"] is None
    
    def test_get_measurements_with_filters(self, client, sample_measurements):
        """Тест получения измерений с фильтрами"""
        with patch('api.measurements.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            # Мокаем методы для разных фильтров
            mock_instance.get_measurements_by_location.return_value = sample_measurements[:1]
            
            response = client.get("/api/v1/measurements/?location=кабинет 2&limit=5&offset=0")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["measurements"]) == 1
            assert data["filters"]["location"] == "кабинет 2"
            assert data["limit"] == 5
            assert data["offset"] == 0
    
    def test_get_measurements_valid_only(self, client, sample_measurements):
        """Тест получения только валидных измерений"""
        valid_measurements = [m for m in sample_measurements if m["validation_passed"]]
        
        with patch('api.measurements.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_received_measurements.return_value = sample_measurements
            
            response = client.get("/api/v1/measurements/?valid_only=true")
            
            assert response.status_code == 200
            data = response.json()
            
            # В тестовых данных все измерения валидны
            assert len(data["measurements"]) == 2
    
    def test_get_measurements_latest_unique(self, client, sample_measurements):
        """Тест получения последних измерений для уникальных локаций"""
        with patch('api.measurements.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_measurement_per_unique_location.return_value = sample_measurements
            
            response = client.get("/api/v1/measurements/latest")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "measurements" in data
            assert "count" in data
            
            assert len(data["measurements"]) == 2
            assert data["count"] == 2
    
    def test_get_measurements_latest_empty(self, client):
        """Тест получения последних измерений при пустой базе"""
        with patch('api.measurements.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_measurement_per_unique_location.return_value = []
            
            response = client.get("/api/v1/measurements/latest")
            
            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
    
    def test_get_measurements_invalid_limit(self, client):
        """Тест получения измерений с некорректным лимитом"""
        response = client.get("/api/v1/measurements/?limit=0")
        assert response.status_code == 422  # Validation error
        
        response = client.get("/api/v1/measurements/?limit=101")
        assert response.status_code == 422

class TestViolationsAPI:
    """Тесты для API нарушений"""
    
    def test_get_all_violations(self, client, sample_violations):
        """Тест получения всех нарушений"""
        with patch('api.violations.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_rule_violations.return_value = sample_violations
            
            response = client.get("/api/v1/violations/")
            
            assert response.status_code == 200
            data = response.json()
            
            # Проверяем структуру ответа
            assert "violations" in data
            assert "count" in data
            assert "limit" in data
            assert "offset" in data
            assert "resolved_filter" in data
            
            # Проверяем данные
            assert len(data["violations"]) == 2
            assert data["count"] == 2
            assert data["limit"] == 20  # default limit
            assert data["offset"] == 0
            assert data["resolved_filter"] is None
            
            # Проверяем структуру первого нарушения
            violation = data["violations"][0]
            assert violation["id"] == 1
            assert violation["rule_id"] == 1
            assert violation["location"] == "кабинет 2"
            assert violation["actual_value"] == 30.5
            assert violation["resolved"] == False
    
    def test_get_violations_resolved_filter(self, client, sample_violations):
        """Тест получения нарушений с фильтром по статусу"""
        # Только неразрешенные нарушения
        unresolved = [v for v in sample_violations if not v["resolved"]]
        
        with patch('api.violations.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_rule_violations.return_value = unresolved
            
            response = client.get("/api/v1/violations/?resolved=false&limit=10&offset=0")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["violations"]) == 1
            assert data["resolved_filter"] == False
            assert data["violations"][0]["resolved"] == False
    
    def test_resolve_violation_success(self, client):
        """Тест успешного разрешения нарушения"""
        with patch('api.violations.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.mark_violation_resolved.return_value = True
            
            response = client.post("/api/v1/violations/1/resolve")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "message" in data
            assert "violation_id" in data
            assert data["violation_id"] == 1
    
    def test_resolve_violation_not_found(self, client):
        """Тест разрешения несуществующего нарушения"""
        with patch('api.violations.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.mark_violation_resolved.return_value = False
            
            response = client.post("/api/v1/violations/999/resolve")
            
            assert response.status_code == 404

class TestSystemAPI:
    """Тесты для API системы"""
    
    def test_health_check_success(self, client):
        """Тест успешной проверки здоровья системы"""
        with patch('api.system.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            
            # Мокаем статистику
            mock_instance.get_stats.return_value = {
                "total_measurements": 500,
                "validation_stats": {
                    "valid": 450,
                    "invalid": 50,
                    "valid_percent": 90.0
                },
                "unique_locations": 10,
                "unique_room_types": 5,
                "last_hour": 30,
                "active_rules": 8,
                "active_violations": 3,
                "database_size": 20480
            }
            
            # Мокаем уникальные локации
            mock_instance.get_unique_locations.return_value = ["локация1", "локация2"]
            
            # Мокаем проверку генератора (другого сервиса)
            with patch('api.system.httpx.AsyncClient') as mock_client:
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_client.return_value.__aenter__.return_value.get.return_value = mock_response
                
                response = client.get("/api/v1/system/health")
                
                assert response.status_code == 200
                data = response.json()
                
                # Проверяем структуру HealthResponse
                assert "status" in data
                assert "service" in data
                assert "version" in data
                assert "generator_available" in data
                assert "database_available" in data
                assert "stats" in data
                assert "unique_locations_monitored" in data
                
                assert data["status"] == "healthy"
                assert data["service"] == "data-validation-service-api"
                assert data["version"] == "1.0.0"
                assert data["generator_available"] == True
                assert data["database_available"] == True
                assert data["unique_locations_monitored"] == 2
                
                # Проверяем статистику
                stats = data["stats"]
                assert stats["total_measurements"] == 500
                assert stats["validation_stats"]["valid"] == 450
                assert stats["validation_stats"]["invalid"] == 50
                assert stats["active_violations"] == 3
    
    def test_health_check_generator_unavailable(self, client):
        """Тест проверки здоровья при недоступном генераторе"""
        with patch('api.system.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_stats.return_value = {
                "total_measurements": 500,
                "validation_stats": {"valid": 450, "invalid": 50, "valid_percent": 90.0},
                "unique_locations": 10,
                "unique_room_types": 5,
                "last_hour": 30,
                "active_rules": 8,
                "active_violations": 3,
                "database_size": 20480
            }
            mock_instance.get_unique_locations.return_value = ["локация1"]
            
            # Генератор недоступен
            with patch('api.system.httpx.AsyncClient') as mock_client:
                mock_client.return_value.__aenter__.return_value.get.side_effect = Exception("Connection failed")
                
                response = client.get("/api/v1/system/health")
                
                assert response.status_code == 200
                data = response.json()
                
                assert data["status"] == "degraded"
                assert data["generator_available"] == False

class TestRootAndDocumentation:
    """Тесты для корневого пути и документации"""
    
    def test_root_redirect(self, client):
        """Тест перенаправления с корневого пути на документацию"""
        response = client.get("/", follow_redirects=False)
        
        assert response.status_code == 307  # Temporary Redirect
        assert "/docs" in response.headers["location"]
    
    def test_docs_available(self, client):
        """Тест доступности документации Swagger/OpenAPI"""
        response = client.get("/docs")
        
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
    
    def test_openapi_schema_available(self, client):
        """Тест доступности OpenAPI схемы"""
        response = client.get("/openapi.json")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "openapi" in data
        assert "info" in data
        assert "paths" in data
        assert data["info"]["title"] == "Measurement Data Consumer API"

class TestErrorHandling:
    """Тесты обработки ошибок"""
    
    def test_404_not_found(self, client):
        """Тест обработки несуществующего endpoint"""
        response = client.get("/api/v1/nonexistent")
        
        assert response.status_code == 404
    
    def test_validation_error_on_create(self, client):
        """Тест ошибки валидации при создании правила"""
        # Отправляем неполные данные
        invalid_data = {
            "name": "Неполное правило"  # Нет обязательных полей
        }
        
        response = client.post("/api/v1/rules/", json=invalid_data)
        
        assert response.status_code == 422  # Validation error

# Тесты для эндпоинтов локаций (если они есть)
class TestLocationsAPI:
    """Тесты для API локаций"""
    
    def test_get_all_locations(self, client):
        """Тест получения всех уникальных локаций"""
        with patch('api.locations.ConsumerDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_unique_locations.return_value = ["локация1", "локация2", "локация3"]
            
            response = client.get("/api/v1/locations/")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "locations" in data
            assert "count" in data
            
            assert len(data["locations"]) == 3
            assert data["count"] == 3
            assert "локация1" in data["locations"]

# Запуск тестов
if __name__ == "__main__":
    pytest.main([__file__, "-v"])