# user-interface-service/services.py
import httpx
import logging
from typing import Optional, Dict, List
from datetime import datetime

logger = logging.getLogger(__name__)

# Конфигурация (будет установлена при инициализации)
VALIDATION_SERVICE_URL = None
SENSOR_SERVICE_URL = None

def setup_services(validation_url: str, sensor_url: str):
    """Настройка сервисов с URL из конфигурации"""
    global VALIDATION_SERVICE_URL, SENSOR_SERVICE_URL
    VALIDATION_SERVICE_URL = validation_url
    SENSOR_SERVICE_URL = sensor_url
    logger.info(f"Сервисы настроены: валидация={validation_url}, датчики={sensor_url}")

async def fetch_latest_measurements(limit: int = 20) -> List[Dict]:
    """Получение последних измерений из сервиса валидации"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{VALIDATION_SERVICE_URL}/measurements/latest"
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("measurements", [])
            else:
                logger.error(f"Ошибка получения данных: {response.status_code}")
                return []
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return []

async def fetch_measurements(limit: int = 10, location: str = None) -> Dict:
    """Получение измерений с фильтрацией"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            params = {"limit": limit}
            if location:
                params["location"] = location
            
            response = await client.get(
                f"{VALIDATION_SERVICE_URL}/measurements/",
                params=params
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка получения данных: {response.status_code}")
                return {"measurements": []}
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return {"measurements": []}

async def fetch_statistics() -> Dict:
    """Получение статистики"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{VALIDATION_SERVICE_URL}/system/health")
            if response.status_code == 200:
                return response.json()
            return {}
        except:
            return {}

async def fetch_all_rules(active_only: bool = True) -> Dict:
    """Получение всех правил валидации"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            params = {"active_only": "true" if active_only else "false"}
            response = await client.get(
                f"{VALIDATION_SERVICE_URL}/rules/",
                params=params
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка получения правил: {response.status_code}")
                return {"rules": []}
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return {"rules": []}

async def fetch_rule_by_id(rule_id: int) -> Optional[Dict]:
    """Получение конкретного правила"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{VALIDATION_SERVICE_URL}/rules/{rule_id}"
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка получения правила: {response.status_code}")
                return None
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return None

async def update_rule(rule_id: int, rule_data: dict) -> Dict:
    """Обновление правила"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.put(
                f"{VALIDATION_SERVICE_URL}/rules/{rule_id}",
                json=rule_data
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка обновления правила: {response.status_code}")
                return {"error": response.text}
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return {"error": str(e)}

async def create_rule(rule_data: dict) -> Dict:
    """Создание нового правила"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.post(
                f"{VALIDATION_SERVICE_URL}/rules/",
                json=rule_data
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка создания правила: {response.status_code}")
                return {"error": response.text}
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return {"error": str(e)}

async def delete_rule(rule_id: int) -> Dict:
    """Удаление (деактивация) правила"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.delete(
                f"{VALIDATION_SERVICE_URL}/rules/{rule_id}"
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка удаления правила: {response.status_code}")
                return {"error": response.text}
                
        except httpx.RequestError as e:
            logger.error(f"Сервис валидации недоступен: {str(e)}")
            return {"error": str(e)}

async def fetch_sensors(active_only: bool = True) -> Dict:
    """Получение списка датчиков из Sensor Management Service"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            params = {"active_only": "true" if active_only else "false"}
            response = await client.get(
                f"{SENSOR_SERVICE_URL}/sensors/",
                params=params
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка получения датчиков: {response.status_code}")
                return {"sensors": []}
                
        except httpx.RequestError as e:
            logger.error(f"Сервис датчиков недоступен: {str(e)}")
            return {"sensors": []}

async def fetch_sensor_by_id(sensor_id: int) -> Optional[Dict]:
    """Получение конкретного датчика"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(
                f"{SENSOR_SERVICE_URL}/sensors/{sensor_id}"
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Ошибка получения датчика: {response.status_code}")
                return None
                
        except httpx.RequestError as e:
            logger.error(f"Сервис датчиков недоступен: {str(e)}")
            return None
