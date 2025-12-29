# sensor-management-service/generation.py
import random
from typing import Dict, Tuple, Optional
from datetime import datetime
from enum import Enum

from database import SENSORS_DATABASE

LAST_SENSOR_VALUES: Dict[int, float] = {}

class RoomType(str, Enum):
    WAREHOUSE = "склад"
    PRODUCTION = "производственный_цех"
    OFFICE = "офис"
    REST_ZONE = "зона_отдыха"
    LABORATORY = "лаборатория"
    SERVER_ROOM = "серверная"


class ParameterType(str, Enum):
    TEMPERATURE = "температура"
    HUMIDITY = "влажность"
    PRESSURE = "давление"
    WIND_SPEED = "скорость_ветра"
    LIGHT_LEVEL = "освещенность"
    CO2_LEVEL = "уровень_CO2"
    NOISE_LEVEL = "уровень_шума"
    VOLTAGE = "напряжение"
    CURRENT = "ток"

PARAMETER_NAMES = {
    ParameterType.TEMPERATURE: "температура",
    ParameterType.HUMIDITY: "влажность",
    ParameterType.PRESSURE: "давление",
    ParameterType.WIND_SPEED: "скорость ветра",
    ParameterType.LIGHT_LEVEL: "освещенность",
    ParameterType.CO2_LEVEL: "уровень CO2",
    ParameterType.NOISE_LEVEL: "уровень шума",
    ParameterType.VOLTAGE: "напряжение",
    ParameterType.CURRENT: "ток",
}

PARAMETER_UNITS = {
    ParameterType.TEMPERATURE: "°C",
    ParameterType.HUMIDITY: "%",
    ParameterType.PRESSURE: "гПа",
    ParameterType.WIND_SPEED: "м/с",
    ParameterType.LIGHT_LEVEL: "люкс",
    ParameterType.CO2_LEVEL: "ppm",
    ParameterType.NOISE_LEVEL: "дБ",
    ParameterType.VOLTAGE: "В",
    ParameterType.CURRENT: "А",
}

PARAMETER_RANGES = {
    ParameterType.TEMPERATURE: {"min": 18.0, "max": 35.0, "fluctuation": 2.5},
    ParameterType.HUMIDITY: {"min": 40.0, "max": 70.0, "fluctuation": 4.0},
    ParameterType.PRESSURE: {"min": 980.0, "max": 1050.0, "fluctuation": 10.0},
    ParameterType.WIND_SPEED: {"min": 0.0, "max": 10.0, "fluctuation": 0.6},
    ParameterType.LIGHT_LEVEL: {"min": 100.0, "max": 800.0, "fluctuation": 50.0},
    ParameterType.CO2_LEVEL: {"min": 400.0, "max": 1200.0, "fluctuation": 90.0},
    ParameterType.NOISE_LEVEL: {"min": 30.0, "max": 70.0, "fluctuation": 9.0},
    ParameterType.VOLTAGE: {"min": 210.0, "max": 240.0, "fluctuation": 1.0},
    ParameterType.CURRENT: {"min": 0.5, "max": 15.0, "fluctuation": 0.2},
}


class DataGenerator:
    """Класс для генерации данных датчиков"""
    
    def __init__(self):
        self.init_last_values()
    
    def init_last_values(self):
        """Инициализация начальных значений для плавного изменения"""
        for sensor in SENSORS_DATABASE:
            if sensor.id not in LAST_SENSOR_VALUES:
                try:
                    param_type = ParameterType(sensor.parameter)
                    param_range = PARAMETER_RANGES.get(param_type, {"min": 0.0, "max": 100.0})
                except ValueError:
                    param_range = {"min": 0.0, "max": 100.0}
                
                LAST_SENSOR_VALUES[sensor.id] = random.uniform(
                    param_range["min"], 
                    param_range["max"]
                )
    
    def _get_parameter_info(self, parameter_str: str) -> Tuple[ParameterType, Dict]:
        """Получение информации о параметре из строки"""
        try:
            param_type = ParameterType(parameter_str)
            param_range = PARAMETER_RANGES.get(param_type, {
                "min": 0.0, 
                "max": 100.0, 
                "fluctuation": 1.0
            })
            param_name = PARAMETER_NAMES.get(param_type, parameter_str)
            param_unit = PARAMETER_UNITS.get(param_type, "ед.")
            return param_type, param_range, param_name, param_unit
        except ValueError:
            default_range = {"min": 0.0, "max": 100.0, "fluctuation": 1.0}
            return None, default_range, parameter_str, "ед."
    
    def generate_sensor_value(self, sensor_id: int) -> Tuple[float, str, str]:
        """Генерация значения для конкретного датчика с плавным изменением"""
        sensor = None
        for s in SENSORS_DATABASE:
            if s.id == sensor_id:
                sensor = s
                break
        
        if not sensor:
            raise ValueError(f"Датчик с ID {sensor_id} не найден")

        param_type, param_range, param_name, param_unit = self._get_parameter_info(sensor.parameter)
        
        last_value = LAST_SENSOR_VALUES.get(sensor_id)
        if last_value is None:
            new_value = random.uniform(param_range["min"], param_range["max"])
        else:
            fluctuation = random.uniform(-param_range["fluctuation"], param_range["fluctuation"])
            new_value = last_value + fluctuation
            
            new_value = max(param_range["min"], min(param_range["max"], new_value))
        
        LAST_SENSOR_VALUES[sensor_id] = new_value
        
        new_value = round(new_value, 2)
        
        return new_value, param_name, param_unit
    
    def generate_data_for_sensor(self, sensor_id: int) -> Dict:
        """Генерация полных данных для датчика"""
        sensor = None
        for s in SENSORS_DATABASE:
            if s.id == sensor_id:
                sensor = s
                break
        
        if not sensor:
            raise ValueError(f"Датчик с ID {sensor_id} не найден")
        
        value, param_name, unit = self.generate_sensor_value(sensor_id)
        
        return {
            "sensor_id": sensor_id,
            "location": sensor.location,
            "room_type": sensor.room_type,
            "parameter": sensor.parameter,
            "parameter_name": param_name,
            "value": value,
            "unit": unit,
            "timestamp": datetime.now(),
            "description": sensor.description,
            "is_active": sensor.is_active
        }
    
    def generate_data_for_all_sensors(self) -> list:
        """Генерация данных для всех активных датчиков"""
        all_data = []
        
        for sensor in SENSORS_DATABASE:
            if not sensor.is_active:
                continue
                
            try:
                sensor_data = self.generate_data_for_sensor(sensor.id)
                all_data.append(sensor_data)
            except Exception as e:
                print(f"Ошибка генерации данных для датчика {sensor.id}: {e}")
        
        return all_data
    
    def generate_measurement_for_sensor(self, sensor_id: int):
        """Генерация объекта Measurement для датчика"""
        from models import Measurement
        
        value, param_name, unit = self.generate_sensor_value(sensor_id)
        
        return Measurement(
            sensor_id=sensor_id,
            value=value,
            timestamp=datetime.now(),
            parameter_name=param_name,
            unit=unit
        )
    
    def generate_measurements_for_all_sensors(self) -> list:
        """Генерация объектов Measurement для всех активных датчиков"""
        from models import Measurement
        
        measurements = []
        
        for sensor in SENSORS_DATABASE:
            if not sensor.is_active:
                continue
                
            try:
                measurement = self.generate_measurement_for_sensor(sensor.id)
                measurements.append(measurement)
            except Exception as e:
                print(f"Ошибка генерации измерения для датчика {sensor.id}: {e}")
        
        return measurements