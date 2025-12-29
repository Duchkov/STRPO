# sensor-management-service/database.py
import sqlite3
import os
from contextlib import contextmanager
from typing import List, Dict, Optional
from datetime import datetime

from models import Sensor, Measurement


class SensorDatabase:
    """Класс для работы с базой данных датчиков"""
    def __init__(self, db_path: str = None):
        self.db_path = db_path or os.getenv('DB_PATH', 'sensor_data.db')
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Таблица измерений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sensor_id INTEGER NOT NULL,
                    value REAL NOT NULL,
                    parameter_name TEXT NOT NULL,
                    unit TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица датчиков
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sensors (
                    id INTEGER PRIMARY KEY,
                    location TEXT NOT NULL,
                    room_type TEXT NOT NULL,
                    parameter TEXT NOT NULL,
                    description TEXT,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')
            
            # Индексы
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_timestamp 
                ON measurements(timestamp DESC)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sensor_id 
                ON measurements(sensor_id)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sensor_timestamp 
                ON measurements(sensor_id, timestamp DESC)
            ''')
            
            # Заполняем таблицу датчиков, если она пуста
            cursor.execute("SELECT COUNT(*) FROM sensors")
            if cursor.fetchone()[0] == 0:
                self._populate_sensors_table(cursor)
            
            conn.commit()
    
    def _populate_sensors_table(self, cursor):
        """Заполнение таблицы датчиков"""
        for sensor in SENSORS_DATABASE:
            cursor.execute('''
                INSERT INTO sensors (id, location, room_type, parameter, description, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                sensor.id,
                sensor.location,
                sensor.room_type,
                sensor.parameter,
                sensor.description,
                sensor.is_active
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
    
    def save_measurement(self, measurement: Measurement) -> int:
        """Сохранение измерения в БД, возвращает ID записи"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO measurements (sensor_id, value, parameter_name, unit, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                measurement.sensor_id,
                measurement.value,
                measurement.parameter_name,
                measurement.unit,
                measurement.timestamp.isoformat()
            ))
            conn.commit()
            return cursor.lastrowid
    
    def save_measurements_batch(self, measurements: List[Measurement]) -> List[int]:
        """Пакетное сохранение измерений"""
        ids = []
        for measurement in measurements:
            measurement_id = self.save_measurement(measurement)
            ids.append(measurement_id)
        return ids
    
    def get_last_measurements(self, limit: int = 10) -> List[Dict]:
        """Получение последних измерений"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, s.location, s.room_type, s.parameter
                FROM measurements m
                JOIN sensors s ON m.sensor_id = s.id
                ORDER BY m.timestamp DESC
                LIMIT ?
            ''', (limit,))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_last_measurements_for_all_sensors(self) -> List[Dict]:
        """Получение последних измерений для каждого датчика"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT m1.*, s.location, s.room_type, s.parameter
                FROM measurements m1
                JOIN sensors s ON m1.sensor_id = s.id
                WHERE m1.timestamp = (
                    SELECT MAX(timestamp)
                    FROM measurements m2
                    WHERE m2.sensor_id = m1.sensor_id
                )
                ORDER BY m1.sensor_id
            ''')
            
            return [dict(row) for row in cursor.fetchall()]
    
    
    def get_recent_measurements_for_sensor(self, sensor_id: int, limit: int = 5) -> List[Dict]:
        """Получение последних измерений конкретного датчика"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.*, s.location, s.room_type, s.parameter
                FROM measurements m
                JOIN sensors s ON m.sensor_id = s.id
                WHERE m.sensor_id = ?
                ORDER BY m.timestamp DESC
                LIMIT ?
            ''', (sensor_id, limit))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_measurements_count(self) -> int:
        """Получение количества измерений в БД"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM measurements")
            return cursor.fetchone()[0]
    
    def get_measurements_count_by_sensor(self) -> Dict[int, int]:
        """Получение количества измерений по датчикам"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT sensor_id, COUNT(*) as count 
                FROM measurements 
                GROUP BY sensor_id
            ''')
            
            return {row["sensor_id"]: row["count"] for row in cursor.fetchall()}
    
    def get_sensors(self) -> List[Dict]:
        """Получение списка всех датчиков"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sensors WHERE is_active = 1 ORDER BY id")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_active_sensors_count(self) -> int:
        """Получение количества активных датчиков"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM sensors WHERE is_active = 1")
            return cursor.fetchone()[0]
    
    def get_sensor_by_id(self, sensor_id: int) -> Optional[Dict]:
        """Получение информации о конкретном датчике"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM sensors WHERE id = ? AND is_active = 1
            ''', (sensor_id,))
            
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_measurements_stats(self) -> Dict:
        """Получение статистики по измерениям"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM measurements")
            total = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT sensor_id, COUNT(*) as count 
                FROM measurements 
                GROUP BY sensor_id
            ''')
            by_sensor = {row["sensor_id"]: row["count"] for row in cursor.fetchall()}

            cursor.execute('''
                SELECT COUNT(*) FROM measurements 
                WHERE timestamp > datetime('now', '-1 hour')
            ''')
            last_hour = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT COUNT(*) as count,
                       (strftime('%s', MAX(timestamp)) - strftime('%s', MIN(timestamp))) as duration
                FROM measurements
            ''')
            stats_row = cursor.fetchone()
            if stats_row and stats_row["duration"] and stats_row["duration"] > 0:
                freq_per_sec = stats_row["count"] / stats_row["duration"]
            else:
                freq_per_sec = 0
            
            return {
                "total_measurements": total,
                "by_sensor": by_sensor,
                "last_hour": last_hour,
                "frequency_per_second": round(freq_per_sec, 2),
                "active_sensors": self.get_active_sensors_count(),
                "database_size": os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            }

# База данных датчиков (для инициализации)
SENSORS_DATABASE = [
    Sensor(
        id=1,
        location="цех 11",
        room_type="производственный_цех",
        parameter="температура",
        description="Датчик температуры в производственном цехе"
    ),
    Sensor(
        id=2,
        location="склад 154",
        room_type="склад",
        parameter="влажность",
        description="Датчик влажности на складе"
    ),
    Sensor(
        id=11,
        location="склад 23",
        room_type="склад",
        parameter="влажность",
        description="Датчик влажности на складе"
    ),
    Sensor(
        id=4,
        location="зона отдыха 3",
        room_type="зона_отдыха",
        parameter="температура",
        description="Датчик температуры в зоне отдыха"
    ),
    Sensor(
        id=8,
        location="кабинет 2",
        room_type="офис",
        parameter="температура",
        description="Датчик температуры в коридоре"
    ),
    Sensor(
        id=14,
        location="кабинет 2",
        room_type="офис",
        parameter="влажность",
        description="Датчик влажности в коридоре"
    ),
    Sensor(
        id=15,
        location="кабинет 2",
        room_type="офис",
        parameter="освещенность",
        description="Датчик освещенности в кабинете"
    ),
        Sensor(
        id=12,
        location="склад 23",
        room_type="склад",
        parameter="температура",
        description="Датчик температуры на складе"
    ),
]