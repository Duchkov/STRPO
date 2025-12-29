# sensor-management-service/main.py
import asyncio
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from typing import List, Optional, Dict
import logging

from api.router import api_router

from models import SensorData, Measurement
from database import SensorDatabase, SENSORS_DATABASE
from generation import DataGenerator
from fastapi.responses import RedirectResponse

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

db = SensorDatabase()

data_generator = DataGenerator()
generator_task = None

def generate_data_for_all_sensors() -> List[SensorData]:
    """Генерирует данные для всех датчиков"""
    all_sensors_data = []
    
    for sensor in SENSORS_DATABASE:
        if not sensor.is_active:
            continue
            
        try:
            sensor_data_dict = data_generator.generate_data_for_sensor(sensor.id)
        
            sensor_data = SensorData(
                location=sensor_data_dict["location"],
                room_type=sensor_data_dict["room_type"],
                parameter_name=sensor_data_dict["parameter_name"],
                value=sensor_data_dict["value"],
                unit=sensor_data_dict["unit"],
                sensor_id=sensor.id,
                timestamp=sensor_data_dict["timestamp"]
            )
            
            all_sensors_data.append(sensor_data)
            
        except Exception as e:
            logger.error(f"Ошибка генерации данных для датчика {sensor.id}: {e}")
    
    return all_sensors_data


def save_measurements_to_db(sensors_data: List[SensorData]) -> List[int]:
    """Сохранение измерений всех датчиков в БД"""
    measurements = []
    
    for sensor_data in sensors_data:
        if sensor_data.sensor_id:
            measurement = Measurement(
                sensor_id=sensor_data.sensor_id,
                value=sensor_data.value,
                timestamp=sensor_data.timestamp or datetime.now(),
                parameter_name=sensor_data.parameter_name,
                unit=sensor_data.unit
            )
            measurements.append(measurement)
    
    if measurements:
        return db.save_measurements_batch(measurements)
    return []


async def all_sensors_generator():
    """Генерирует данные для всех датчиков каждую секунду"""
    while True:
        start_time = datetime.now()
        
        all_sensors_data = generate_data_for_all_sensors()
        
        saved_ids = save_measurements_to_db(all_sensors_data)
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        logger.info(f"[{timestamp}] Сгенерировано данных для {len(all_sensors_data)} датчиков. "
                   f"Сохранено записей: {len(saved_ids)}")
        
        end_time = datetime.now()
        processing_time = (end_time - start_time).total_seconds() * 1000
        if processing_time > 100:  # Если обработка заняла больше 100 мс
            logger.warning(f"Длительная обработка: {processing_time:.2f} мс")
        
        await asyncio.sleep(3)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global generator_task
    
    active_sensors = sum(1 for sensor in SENSORS_DATABASE if sensor.is_active)
    logger.info("🚀 Запуск sensor-management-service...")
    logger.info(f"📈 Активных датчиков: {active_sensors}")
    
    generator_task = asyncio.create_task(all_sensors_generator())
    yield
    
    logger.info("🛑 Остановка генератора данных...")
    generator_task.cancel()
    try:
        await generator_task
    except asyncio.CancelledError:
        pass

app = FastAPI(
    title="sensor-management-service API",
    description="Приём, первичная обработка и хранение показаний датчиков",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(api_router)

@app.get("/", tags=["system"])
async def root():
    """Перенаправление на документацию"""
    return RedirectResponse(url="/docs")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)