# sensor-management-service/tests/test_api.py
import pytest
import asyncio
from datetime import datetime
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
import json

# Импортируем приложение из main.py
from main import app

# Фикстура для тестового клиента
@pytest.fixture
def client():
    """Фикстура для тестового клиента FastAPI"""
    with TestClient(app) as test_client:
        yield test_client

# Фикстура для тестовых данных датчиков
@pytest.fixture
def sample_sensors():
    """Фикстура с тестовыми данными датчиков"""
    return [
        {
            "id": 1,
            "location": "цех 11",
            "room_type": "производственный_цех",
            "parameter": "температура",
            "description": "Датчик температуры в производственном цехе",
            "is_active": True
        },
        {
            "id": 2,
            "location": "склад 154",
            "room_type": "склад",
            "parameter": "влажность",
            "description": "Датчик влажности на складе",
            "is_active": True
        }
    ]

# Фикстура для тестовых измерений
@pytest.fixture
def sample_measurements():
    """Фикстура с тестовыми данными измерений"""
    return [
        {
            "id": 1,
            "sensor_id": 1,
            "value": 23.5,
            "parameter_name": "температура",
            "unit": "°C",
            "timestamp": "2024-01-15T10:30:00",
            "location": "цех 11",
            "room_type": "производственный_цех"
        },
        {
            "id": 2,
            "sensor_id": 2,
            "value": 45.2,
            "parameter_name": "влажность",
            "unit": "%",
            "timestamp": "2024-01-15T10:30:00",
            "location": "склад 154",
            "room_type": "склад"
        }
    ]

class TestSensorsAPI:
    """Тесты для API датчиков"""
    
    def test_get_all_sensors(self, client, sample_sensors):
        """Тест получения всех датчиков"""
        # Мокаем базу данных
        with patch('api.sensors.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_sensors.return_value = sample_sensors
            
            response = client.get("/api/v1/sensors/")
            
            assert response.status_code == 200
            data = response.json()
            
            # Проверяем структуру ответа
            assert "sensors" in data
            assert "count" in data
            assert "active_only" in data
            
            # Проверяем данные
            assert len(data["sensors"]) == 2
            assert data["count"] == 2
            assert data["active_only"] == True
            
            # Проверяем структуру первого датчика
            sensor = data["sensors"][0]
            assert sensor["id"] == 1
            assert sensor["location"] == "цех 11"
            assert sensor["room_type"] == "производственный_цех"
            assert sensor["parameter"] == "температура"
    
    def test_get_all_sensors_with_inactive(self, client, sample_sensors):
        """Тест получения датчиков с включением неактивных"""
        # Добавляем неактивный датчик
        sensors_with_inactive = sample_sensors + [{
            "id": 3,
            "location": "лаборатория",
            "room_type": "лаборатория",
            "parameter": "температура",
            "description": "Неактивный датчик",
            "is_active": False
        }]
        
        with patch('api.sensors.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_sensors.return_value = sensors_with_inactive
            
            response = client.get("/api/v1/sensors/?active_only=false")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["sensors"]) == 3
            assert data["active_only"] == False
    
    def test_get_sensor_by_id_success(self, client, sample_sensors):
        """Тест успешного получения датчика по ID"""
        with patch('api.sensors.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_sensor_by_id.return_value = sample_sensors[0]
            
            response = client.get("/api/v1/sensors/1")
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["id"] == 1
            assert data["location"] == "цех 11"
            assert data["is_active"] == True
    
    def test_get_sensor_by_id_not_found(self, client):
        """Тест получения несуществующего датчика"""
        with patch('api.sensors.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_sensor_by_id.return_value = None
            
            response = client.get("/api/v1/sensors/999")
            
            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
            assert "не найден" in data["detail"].lower()
    
    def test_get_sensor_measurements(self, client, sample_measurements):
        """Тест получения измерений конкретного датчика"""
        with patch('api.sensors.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            
            # Мокаем датчик
            mock_instance.get_sensor_by_id.return_value = {
                "id": 1,
                "location": "цех 11",
                "room_type": "производственный_цех",
                "parameter": "температура",
                "is_active": True
            }
            
            # Мокаем измерения
            mock_instance.get_recent_measurements_for_sensor.return_value = [
                sample_measurements[0]
            ]
            mock_instance.get_measurements_count_by_sensor.return_value = {1: 10}
            
            response = client.get("/api/v1/sensors/1/measurements?limit=5")
            
            assert response.status_code == 200
            data = response.json()
            
            # Проверяем структуру ответа
            assert "measurements" in data
            assert "count" in data
            assert "limit" in data
            assert "total_in_database" in data
            assert "filters" in data
            
            # Проверяем данные
            assert len(data["measurements"]) == 1
            assert data["count"] == 1
            assert data["limit"] == 5
            assert data["total_in_database"] == 10
            assert data["filters"]["sensor_id"] == 1
            
            # Проверяем структуру измерения
            measurement = data["measurements"][0]
            assert measurement["sensor_id"] == 1
            assert measurement["value"] == 23.5
            assert measurement["parameter_name"] == "температура"
    
    def test_get_sensor_latest_data(self, client, sample_measurements):
        """Тест получения последних данных датчика"""
        with patch('api.sensors.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_recent_measurements_for_sensor.return_value = [
                sample_measurements[0]
            ]
            
            response = client.get("/api/v1/sensors/1/latest")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "sensor_id" in data
            assert "data" in data
            assert "source" in data
            
            assert data["sensor_id"] == 1
            assert data["source"] == "database"
            
            measurement_data = data["data"]
            assert measurement_data["sensor_id"] == 1
            assert measurement_data["value"] == 23.5

class TestMeasurementsAPI:
    """Тесты для API измерений"""
    
    def test_get_all_measurements(self, client, sample_measurements):
        """Тест получения всех измерений"""
        with patch('api.measurements.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_measurements.return_value = sample_measurements
            mock_instance.get_measurements_count.return_value = 100
            
            response = client.get("/api/v1/measurements/")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "measurements" in data
            assert "count" in data
            assert "limit" in data
            assert "total_in_database" in data
            assert "filters" in data
            
            assert len(data["measurements"]) == 2
            assert data["count"] == 2
            assert data["limit"] == 10  # default limit
            assert data["total_in_database"] == 100
            assert data["filters"]["sensor_id"] is None
    
    def test_get_measurements_with_sensor_filter(self, client, sample_measurements):
        """Тест получения измерений с фильтром по датчику"""
        with patch('api.measurements.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_recent_measurements_for_sensor.return_value = [
                sample_measurements[0]
            ]
            mock_instance.get_measurements_count_by_sensor.return_value = {1: 50}
            
            response = client.get("/api/v1/measurements/?sensor_id=1&limit=20")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["measurements"]) == 1
            assert data["limit"] == 20
            assert data["filters"]["sensor_id"] == 1
            assert data["total_in_database"] == 50
    
    def test_get_measurements_latest_all_sensors(self, client, sample_measurements):
        """Тест получения последних измерений всех датчиков"""
        with patch('api.measurements.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_measurements_for_all_sensors.return_value = sample_measurements
            
            response = client.get("/api/v1/measurements/latest")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "measurements" in data
            assert "count" in data
            assert "timestamp" in data
            assert "source" in data
            
            assert len(data["measurements"]) == 2
            assert data["count"] == 2
            assert data["source"] == "database"
            
            # Проверяем, что timestamp в правильном формате
            datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
    
    def test_get_measurements_latest_empty(self, client):
        """Тест получения последних измерений при пустой базе"""
        with patch('api.measurements.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_measurements_for_all_sensors.return_value = []
            
            response = client.get("/api/v1/measurements/latest")
            
            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
            assert "нет измерений" in data["detail"].lower()
    
    def test_get_measurements_with_custom_limit(self, client, sample_measurements):
        """Тест получения измерений с кастомным лимитом"""
        with patch('api.measurements.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_last_measurements.return_value = sample_measurements[:1]
            mock_instance.get_measurements_count.return_value = 100
            
            response = client.get("/api/v1/measurements/?limit=1")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["measurements"]) == 1
            assert data["limit"] == 1
    
    def test_get_measurements_invalid_limit(self, client):
        """Тест получения измерений с некорректным лимитом"""
        response = client.get("/api/v1/measurements/?limit=0")
        assert response.status_code == 422  # Validation error
        
        response = client.get("/api/v1/measurements/?limit=101")
        assert response.status_code == 422

class TestSystemAPI:
    """Тесты для API системы"""
    
    def test_health_check_success(self, client):
        """Тест успешной проверки здоровья системы"""
        with patch('api.system.SensorDatabase') as mock_db:
            mock_instance = mock_db.return_value
            mock_instance.get_measurements_stats.return_value = {
                "total_measurements": 150,
                "active_sensors": 8,
                "last_hour": 15,
                "frequency_per_second": 0.1,
                "database_size": 10240
            }
            
            response = client.get("/api/v1/system/health")
            
            assert response.status_code == 200
            data = response.json()
            
            # Проверяем структуру HealthResponse
            assert "status" in data
            assert "service" in data
            assert "version" in data
            assert "database" in data
            assert "timestamp" in data
            
            assert data["status"] == "healthy"
            assert data["service"] == "sensor-management-service-api"
            assert data["version"] == "1.0.0"
            
            # Проверяем структуру database
            assert "measurements" in data["database"]
            assert "active_sensors" in data["database"]
            assert data["database"]["measurements"] == 150
            assert data["database"]["active_sensors"] == 8
            
            # Проверяем формат timestamp
            datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
    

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
        
        # Документация должна быть доступна
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "swagger" in response.text.lower() or "openapi" in response.text.lower()
    
    def test_openapi_schema_available(self, client):
        """Тест доступности OpenAPI схемы"""
        response = client.get("/openapi.json")
        
        assert response.status_code == 200
        data = response.json()
        
        # Проверяем базовую структуру OpenAPI схемы
        assert "openapi" in data
        assert "info" in data
        assert "paths" in data
        assert "components" in data
        
        assert data["openapi"].startswith("3.")
        assert data["info"]["title"] == "sensor-management-service API"

class TestErrorHandling:
    """Тесты обработки ошибок"""
    
    def test_404_not_found(self, client):
        """Тест обработки несуществующего endpoint"""
        response = client.get("/api/v1/nonexistent")
        
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
    
    def test_method_not_allowed(self, client):
        """Тест обработки неподдерживаемого метода HTTP"""
        response = client.post("/api/v1/sensors/")
        
        # Метод может быть не разрешен или требовать авторизации
        # Проверяем, что это не 200 OK
        assert response.status_code != 200

# Запуск тестов
if __name__ == "__main__":
    pytest.main([__file__, "-v"])