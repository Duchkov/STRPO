# user-interface-service/main.py
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi import Form
from datetime import datetime
import logging
from contextlib import asynccontextmanager
from typing import Optional

import services

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

VALIDATION_SERVICE_URL = "http://data-validation-service:8001/api/v1"
SENSOR_SERVICE_URL = "http://sensor-management-service:8000/api/v1"

templates = Jinja2Templates(directory="templates")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Контекст жизненного цикла приложения"""
    logger.info("🚀 Запуск User Interface Service...")
    
    services.setup_services(VALIDATION_SERVICE_URL, SENSOR_SERVICE_URL)
    
    yield
    logger.info("🛑 Остановка User Interface Service...")

app = FastAPI(
    title="Sensor Data User Interface",
    description="Пользовательский интерфейс для просмотра данных",
    version="1.0.0",
    lifespan=lifespan
)

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Главная страница с последними измерениями"""
    try:
        measurements = await services.fetch_latest_measurements(limit=20)
        stats = await services.fetch_statistics()
        
        grouped_measurements = {}
        for m in measurements:
            key = f"{m.get('location')}"
            if key not in grouped_measurements:
                grouped_measurements[key] = []
            grouped_measurements[key].append(m)
        
        return templates.TemplateResponse(
            "index.html", 
            {
                "request": request,
                "title": "Мониторинг датчиков - Панель управления",
                "measurements": measurements,
                "grouped_measurements": grouped_measurements,
                "stats": stats.get("stats", {}),
                "unique_locations_monitored": stats.get("unique_locations_monitored", 0),
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "measurements_count": len(measurements)
            }
        )
    except Exception as e:
        logger.error(f"Ошибка загрузки главной страницы: {str(e)}")
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": str(e),
                "title": "Ошибка загрузки данных"
            }
        )

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Расширенная панель мониторинга"""
    measurements = await services.fetch_latest_measurements(limit=50)
    stats = await services.fetch_statistics()
    
    valid_count = sum(1 for m in measurements if m.get("validation_passed") is True)
    invalid_count = sum(1 for m in measurements if m.get("validation_passed") is False)
    
    params_by_type = {}
    for m in measurements:
        param = m.get("parameter_name", "Неизвестно")
        if param not in params_by_type:
            params_by_type[param] = []
        params_by_type[param].append(m)
    
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "title": "Расширенная панель мониторинга",
            "measurements": measurements,
            "stats": stats.get("stats", {}),
            "valid_count": valid_count,
            "invalid_count": invalid_count,
            "params_by_type": params_by_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.get("/measurements", response_class=HTMLResponse)
async def measurements_page(
    request: Request,
    location: str = None,
    limit: int = 20
):
    """Страница всех измерений с фильтрацией"""
    data = await services.fetch_measurements(limit=limit, location=location)
    measurements = data.get("measurements", [])
    total = data.get("total", 0)
    
    return templates.TemplateResponse(
        "measurements.html",
        {
            "request": request,
            "title": f"Измерения {'в ' + location if location else ''}",
            "measurements": measurements,
            "total_count": total,
            "current_location": location,
            "limit": limit,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.get("/health", response_class=HTMLResponse)
async def health_page(request: Request):
    """Страница состояния системы"""
    stats = {}
    
    services_status = {
        "user_interface": {
            "name": "User Interface Service",
            "status": "healthy", 
            "port": 8002,
            "url": "http://localhost:8002"
        },
        "data_validation": {
            "name": "Data Validation Service",
            "status": "checking", 
            "port": 8001,
            "url": "http://localhost:8001"
        },
        "sensor_management": {
            "name": "Sensor Management Service", 
            "status": "checking", 
            "port": 8000,
            "url": "http://localhost:8000"
        }
    }
    
    healthy_count = 1  
    total_count = 3
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=3) as client:
            try:
                resp = await client.get("http://data-validation-service:8001/api/v1/system/health")
                if resp.status_code == 200:
                    services_status["data_validation"]["status"] = "healthy"
                    healthy_count += 1
                    try:
                        stats_data = resp.json()
                        stats = stats_data.get("stats", {})
                    except:
                        stats = {}
                else:
                    services_status["data_validation"]["status"] = "unhealthy"
            except Exception as e:
                services_status["data_validation"]["status"] = "unhealthy"
                logger.warning(f"Data Validation Service недоступен: {str(e)}")
            
            try:
                resp = await client.get("http://sensor-management-service:8000/api/v1/system/health")
                if resp.status_code == 200:
                    services_status["sensor_management"]["status"] = "healthy"
                    healthy_count += 1
                else:
                    services_status["sensor_management"]["status"] = "unhealthy"
            except Exception as e:
                services_status["sensor_management"]["status"] = "unhealthy"
                logger.warning(f"Sensor Management Service недоступен: {str(e)}")
                
    except Exception as e:
        logger.error(f"Ошибка проверки сервисов: {str(e)}")
    
    if healthy_count == total_count:
        system_status = "healthy"
        status_color = "success"
        status_icon = "bi-check-circle"
    elif healthy_count >= 1:
        system_status = "degraded"
        status_color = "warning"
        status_icon = "bi-exclamation-triangle"
    else:
        system_status = "unhealthy"
        status_color = "danger"
        status_icon = "bi-x-circle"
    
    return templates.TemplateResponse(
        "health.html",
        {
            "request": request,
            "title": "Состояние системы",
            "services_status": services_status,
            "stats": stats,
            "system_status": system_status,
            "status_color": status_color,
            "status_icon": status_icon,
            "healthy_count": healthy_count,
            "total_count": total_count,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.get("/rules", response_class=HTMLResponse)
async def rules_list_page(
    request: Request,
    active_only: bool = True
):
    """Страница списка правил валидации"""
    rules_data = await services.fetch_all_rules(active_only)
    rules = rules_data.get("rules", [])
    
    rules_by_param = {}
    for rule in rules:
        param_type = rule.get("parameter_type", "Неизвестно")
        if param_type not in rules_by_param:
            rules_by_param[param_type] = []
        rules_by_param[param_type].append(rule)
    
    return templates.TemplateResponse(
        "rules/list.html",
        {
            "request": request,
            "title": "Правила валидации",
            "rules": rules,
            "rules_by_param": rules_by_param,
            "active_only": active_only,
            "rules_count": len(rules),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.get("/rules/create", response_class=HTMLResponse)
async def create_rule_page(request: Request):
    """Страница создания нового правила"""
    parameter_types = [
        "температура", "влажность", "давление", "скорость_ветра",
        "освещенность", "уровень_CO2", "уровень_шума", "напряжение", "ток"
    ]
    
    room_types = [
        "офис", "производственный_цех", "склад", "зона_отдыха",
        "лаборатория", "серверная"
    ]
    
    severities = [
        ("warning", "Предупреждение"),
        ("error", "Ошибка"),
        ("critical", "Критическое")
    ]
    
    return templates.TemplateResponse(
        "rules/create.html",
        {
            "request": request,
            "title": "Создание нового правила",
            "parameter_types": parameter_types,
            "room_types": room_types,
            "severities": severities,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.post("/rules/create")
async def create_rule_submit(
    request: Request,
    name: str = Form(...),
    description: str = Form(...),
    parameter_type: str = Form(...),
    room_type: str = Form(...),
    min_value: float = Form(...),
    max_value: float = Form(...),
    severity: str = Form("warning"),
    is_active: bool = Form(True)
):
    """Обработка создания нового правила"""
    rule_data = {
        "name": name,
        "description": description,
        "parameter_type": parameter_type,
        "room_type": room_type,
        "min_value": min_value,
        "max_value": max_value,
        "severity": severity,
        "is_active": is_active
    }
    
    result = await services.create_rule(rule_data)
    
    if "error" not in result:
        return RedirectResponse(
            url="/rules?success=Правило успешно создано",
            status_code=303
        )
    else:
        parameter_types = ["температура", "влажность", "давление", "скорость_ветра", "освещенность"]
        room_types = ["офис", "производственный_цех", "склад", "зона_отдыха"]
        severities = [("warning", "Предупреждение"), ("error", "Ошибка"), ("critical", "Критическое")]
        
        return templates.TemplateResponse(
            "rules/create.html",
            {
                "request": request,
                "title": "Создание нового правила",
                "parameter_types": parameter_types,
                "room_types": room_types,
                "severities": severities,
                "error": result["error"],
                "form_data": rule_data,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        )

@app.get("/rules/{rule_id}", response_class=HTMLResponse)
async def rule_detail_page(
    request: Request,
    rule_id: int
):
    """Страница просмотра деталей правила"""
    rule = await services.fetch_rule_by_id(rule_id)
    
    if not rule:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "title": "Правило не найдено",
                "error": f"Правило с ID {rule_id} не найдено"
            }
        )
    
    return templates.TemplateResponse(
        "rules/detail.html",
        {
            "request": request,
            "title": f"Правило: {rule.get('name', 'Без названия')}",
            "rule": rule,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.get("/rules/{rule_id}/edit", response_class=HTMLResponse)
async def edit_rule_page(
    request: Request,
    rule_id: int
):
    """Страница редактирования правила"""
    rule = await services.fetch_rule_by_id(rule_id)
    
    if not rule:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "title": "Правило не найдено",
                "error": f"Правило с ID {rule_id} не найдено"
            }
        )
    
    parameter_types = [
        "температура", "влажность", "давление", "скорость_ветра",
        "освещенность", "уровень_CO2", "уровень_шума", "напряжение", "ток"
    ]
    
    room_types = [
        "офис", "производственный_цех", "склад", "зона_отдыха",
        "лаборатория", "серверная"
    ]
    
    severities = [
        ("warning", "Предупреждение"),
        ("error", "Ошибка"),
        ("critical", "Критическое")
    ]
    
    return templates.TemplateResponse(
        "rules/edit.html",
        {
            "request": request,
            "title": f"Редактирование: {rule.get('name', 'Правило')}",
            "rule": rule,
            "parameter_types": parameter_types,
            "room_types": room_types,
            "severities": severities,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.post("/rules/{rule_id}/edit")
async def edit_rule_submit(
    request: Request,
    rule_id: int,
    name: str = Form(...),
    description: str = Form(...),
    parameter_type: str = Form(...),
    room_type: str = Form(...),
    min_value: float = Form(...),
    max_value: float = Form(...),
    severity: str = Form("warning"),
    is_active: bool = Form(True)
):
    """Обработка редактирования правила"""
    rule_data = {
        "name": name,
        "description": description,
        "parameter_type": parameter_type,
        "room_type": room_type,
        "min_value": min_value,
        "max_value": max_value,
        "severity": severity,
        "is_active": is_active
    }
    
    result = await services.update_rule(rule_id, rule_data)
    
    if "error" not in result:
        return RedirectResponse(
            url=f"/rules?success=Правило {rule_id} успешно обновлено",
            status_code=303
        )
    else:
        parameter_types = ["температура", "влажность", "давление", "скорость_ветра", "освещенность"]
        room_types = ["офис", "производственный_цех", "склад", "зона_отдыха"]
        severities = [("warning", "Предупреждение"), ("error", "Ошибка"), ("critical", "Критическое")]
        
        rule_data["id"] = rule_id
        
        return templates.TemplateResponse(
            "rules/edit.html",
            {
                "request": request,
                "title": f"Редактирование: {name}",
                "rule": rule_data,
                "parameter_types": parameter_types,
                "room_types": room_types,
                "severities": severities,
                "error": result["error"],
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        )

@app.post("/rules/{rule_id}/delete")
async def delete_rule_submit(
    request: Request,
    rule_id: int
):
    """Обработка удаления правила"""
    result = await services.delete_rule(rule_id)
    
    if "error" not in result:
        return RedirectResponse(
            url="/rules?success=Правило успешно деактивировано",
            status_code=303
        )
    else:
        rule = await services.fetch_rule_by_id(rule_id)
        
        return templates.TemplateResponse(
            "rules/detail.html",
            {
                "request": request,
                "title": f"Правило: {rule.get('name', 'Без названия') if rule else 'Неизвестно'}",
                "rule": rule,
                "error": result["error"],
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        )

@app.get("/sensors", response_class=HTMLResponse)
async def sensors_list_page(
    request: Request,
    active_only: bool = True
):
    """Страница списка датчиков"""
    sensors_data = await services.fetch_sensors(active_only)
    sensors = sensors_data.get("sensors", [])
    
    sensors_by_location = {}
    for sensor in sensors:
        location = sensor.get("location", "Неизвестно")
        if location not in sensors_by_location:
            sensors_by_location[location] = []
        sensors_by_location[location].append(sensor)
    
    return templates.TemplateResponse(
        "sensors/list.html",
        {
            "request": request,
            "title": "Датчики системы",
            "sensors": sensors,
            "sensors_by_location": sensors_by_location,
            "active_only": active_only,
            "sensors_count": len(sensors),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )

@app.get("/sensors/{sensor_id}", response_class=HTMLResponse)
async def sensor_detail_page(
    request: Request,
    sensor_id: int
):
    """Страница деталей датчика"""
    sensor = await services.fetch_sensor_by_id(sensor_id)
    
    if not sensor:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "title": "Датчик не найден",
                "error": f"Датчик с ID {sensor_id} не найдено"
            }
        )    
    
    return templates.TemplateResponse(
        "sensors/detail.html",
        {
            "request": request,
            "title": f"Датчик: {sensor.get('location', 'Неизвестно')}",
            "sensor": sensor,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )
  


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="info")