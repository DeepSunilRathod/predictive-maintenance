from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc
from database.connection import get_db
from database import models
from schemas.sensor import SensorReadingIn, SensorReadingOut, LatestSensorsResponse, ParameterSummary
from services.threshold_service import get_thresholds, evaluate_status, build_alert_if_needed, has_recent_active_alert
from services.connection_manager import manager
from services.demo_generator import demo_generator
from services.system_settings import get_demo_mode
from config.settings import settings
from services.reading_buffer import reading_buffer

router = APIRouter(prefix="/api/sensors", tags=["sensors"])
PARAM_UNITS = {
    "temperature": "°C", "current": "A", "vibration_x": "m/s² RMS",
    "vibration_y": "m/s² RMS", "vibration_z": "m/s² RMS", "rpm": "RPM",
}
STALE_AFTER_SECONDS = 15


@router.post("/data", status_code=201)
async def post_sensor_data(reading: SensorReadingIn, db: Session = Depends(get_db),
                           x_device_api_key: Optional[str] = Header(default=None)):
    if settings.api_key and x_device_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Device-Api-Key header.")
    if reading.source == "real" and demo_generator.is_running():
        demo_generator.stop()

    row = models.SensorData(
        motor_id=reading.motor_id, temperature=reading.temperature, current=reading.current,
        vibration=reading.vibration, vibration_x=reading.vibration_x,
        vibration_y=reading.vibration_y, vibration_z=reading.vibration_z,
        rpm=reading.rpm, source=reading.source,
        timestamp=reading.timestamp or datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    thresholds = get_thresholds(db)
    values = {
        "temperature": reading.temperature, "current": reading.current,
        "vibration": reading.vibration, "vibration_x": reading.vibration_x,
        "vibration_y": reading.vibration_y, "vibration_z": reading.vibration_z,
        "rpm": reading.rpm,
    }
    # Only genuine, complete Tullu vectors enter the future model sequence.
    # RPM is excluded until the Hall sensor has been independently validated.
    features = {k: values[k] for k in ("temperature", "current", "vibration_x", "vibration_y", "vibration_z")}
    if reading.source == "real" and all(v is not None for v in features.values()):
        reading_buffer.add(reading.motor_id, features)

    new_alerts = []
    for param, value in values.items():
        if value is None or param not in thresholds:
            continue
        status = evaluate_status(param, value, thresholds)
        alert_data = build_alert_if_needed(param, value, status, thresholds)
        if alert_data and not has_recent_active_alert(db, reading.motor_id, param, status):
            alert = models.Alert(motor_id=reading.motor_id, **alert_data)
            db.add(alert)
            db.commit()
            db.refresh(alert)
            new_alerts.append({"id": alert.id, "parameter": alert.parameter,
                               "severity": alert.severity, "message": alert.message,
                               "timestamp": alert.timestamp.isoformat() if alert.timestamp else None})

    await manager.broadcast({
        "type": "sensor_update", "demo_mode": reading.source == "demo",
        "motor_id": reading.motor_id,
        "timestamp": row.timestamp.isoformat() if row.timestamp else datetime.now(timezone.utc).isoformat(),
        "data": values, "new_alerts": new_alerts,
    })
    return {"status": "ok", "id": row.id}


@router.get("/latest", response_model=LatestSensorsResponse)
def get_latest(db: Session = Depends(get_db)):
    latest_row = (db.query(models.SensorData)
                  .filter(models.SensorData.motor_id == settings.motor_id)
                  .order_by(desc(models.SensorData.timestamp)).first())
    demo_mode = get_demo_mode(db)
    if not latest_row:
        params = [ParameterSummary(parameter=p, unit=u, value=None, status="NO_DATA",
                                   trend="unknown", min_value=None, max_value=None,
                                   last_updated=None, connected=False)
                  for p, u in PARAM_UNITS.items()]
        return LatestSensorsResponse(motor_id=settings.motor_id, demo_mode=demo_mode, parameters=params)

    is_stale = ((datetime.now(timezone.utc) - latest_row.timestamp.replace(tzinfo=timezone.utc))
                > timedelta(seconds=STALE_AFTER_SECONDS)) if latest_row.timestamp else True
    thresholds = get_thresholds(db)
    start = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = (db.query(models.SensorData)
              .filter(models.SensorData.motor_id == settings.motor_id, models.SensorData.timestamp >= start)
              .order_by(asc(models.SensorData.timestamp)).all())
    params = []
    for p, unit in PARAM_UNITS.items():
        value = getattr(latest_row, p)
        connected = value is not None and not is_stale
        status = evaluate_status(p, value, thresholds) if connected and p in thresholds else "NO_DATA"
        series = [getattr(r, p) for r in recent if getattr(r, p) is not None]
        trend = "unknown"
        if len(series) >= 2:
            delta = series[-1] - series[-2]
            trend = "up" if delta > 0.01 else "down" if delta < -0.01 else "flat"
        params.append(ParameterSummary(parameter=p, unit=unit, value=value if connected else None,
                                       status=status, trend=trend,
                                       min_value=min(series) if series else None,
                                       max_value=max(series) if series else None,
                                       last_updated=latest_row.timestamp, connected=connected))
    return LatestSensorsResponse(motor_id=settings.motor_id, demo_mode=demo_mode, parameters=params)


@router.get("/history", response_model=list[SensorReadingOut])
def get_history(range: str = "1h", parameter: Optional[str] = None, db: Session = Depends(get_db)):
    ranges = {"1m": 1, "5m": 5, "30m": 30, "1h": 60, "24h": 1440}
    start = datetime.now(timezone.utc) - timedelta(minutes=ranges.get(range, 60))
    query = (db.query(models.SensorData)
             .filter(models.SensorData.motor_id == settings.motor_id, models.SensorData.timestamp >= start)
             .order_by(asc(models.SensorData.timestamp)))
    allowed = ("temperature", "current", "vibration", "vibration_x", "vibration_y", "vibration_z", "rpm")
    if parameter and parameter in allowed:
        query = query.filter(getattr(models.SensorData, parameter).isnot(None))
    return query.all()
