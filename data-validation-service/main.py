# data-validation-service/main.py
import asyncio
import httpx
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import RedirectResponse
from typing import List, Optional, Dict
import logging


from models import ReceivedMeasurementData, ValidationRule
from database import ConsumerDatabase

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


GENERATOR_URL = "http://sensor-management-service:8000/api/v1"

consumer_db = ConsumerDatabase()

consumer_task = None

async def fetch_latest_for_all_sensors() -> dict:
    """Запрашивает последние измерения для всех датчиков"""
    start_time = datetime.now()
    
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.get(f"{GENERATOR_URL}/measurements/latest")
            
            if response.status_code == 200:
                data = response.json()
                
                if "measurements" in data and data["measurements"]:
                    measurements_data = data["measurements"]
                    received_measurements = []
                    
                    for measurement in measurements_data:
                        received_data = ReceivedMeasurementData(
                            location=measurement.get("location"),
                            room_type=measurement.get("room_type"),
                            parameter_name=measurement.get("parameter_name"),
                            value=measurement.get("value"),
                            unit=measurement.get("unit"),
                            timestamp=measurement.get("timestamp"),
                            received_at=datetime.now(),
                            source=GENERATOR_URL
                        )
                        received_measurements.append(received_data)
                    
                    saved_ids, unique_locations_count, valid_count, invalid_count = \
                        consumer_db.save_multiple_measurements_with_validation(received_measurements)
            
                    
                    end_time = datetime.now()
                    processing_time = (end_time - start_time).total_seconds() * 1000
                    
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    
                    log_message = f"[{timestamp}] Получено {len(received_measurements)} измерений " \
                                 f"из {unique_locations_count} местоположений. " \
                                 f"Валидных: {valid_count}, невалидных: {invalid_count}"
                    
                    if invalid_count > 0:
                        logger.warning(log_message + f" за {processing_time:.2f} мс")
                    else:
                        logger.info(log_message + f" за {processing_time:.2f} мс")
                    
                    return {
                        "success": True, 
                        "locations_count": unique_locations_count,
                        "measurements_count": len(received_measurements),
                        "valid_count": valid_count,
                        "invalid_count": invalid_count,
                        "processing_time_ms": processing_time,
                        "ids": saved_ids
                    }
                
                return {"success": False, "error": "Пустые данные"}
            
            error_msg = f"HTTP ошибка: {response.status_code}"
            return {"success": False, "error": error_msg}
                
        except httpx.RequestError as e:
            error_msg = f"Ошибка соединения: {e}"
            return {"success": False, "error": error_msg}
        

async def all_sensors_consumer():
    """Запрашивает последние измерения для всех датчиков каждые 5 секунд"""
    while True:
        result = await fetch_latest_for_all_sensors()
        if result.get("success"):
            logger.debug(f"Успешно получены данные из {result.get('locations_count')} местоположений")
        else:
            logger.error(f"Ошибка получения данных: {result.get('error')}")
        
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global consumer_task
    
    logger.info("🚀 Запуск data-validation-service...")
    logger.info(f"🔗 Генератор: {GENERATOR_URL}")
    
    rules = consumer_db.get_validation_rules()
    logger.info(f"📋 Загружено правил валидации: {len(rules)}")
    
    consumer_task = asyncio.create_task(all_sensors_consumer())
    yield
    
    logger.info("🛑 Остановка потребителя данных...")
    if consumer_task:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Measurement Data Consumer API",
    description="Примененяет бизнес-правила к данным",
    version="1.0.0",
    lifespan=lifespan
)

from api.router import api_router
app.include_router(api_router)

@app.get("/")
async def root():
    """Перенаправление на документацию"""
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)