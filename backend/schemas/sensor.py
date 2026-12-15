from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field


class SensorReadingIn(BaseModel):
    motor_id: str = Field(default="MOTOR-001")
    temperature: Optional[float] = Field(default=None, description="Motor housing/surface temperature in Celsius")
    current: Optional[float] = Field(default=None, description="RMS current in amperes")
    vibration: Optional[float] = Field(default=None, description="Legacy vibration field; retained for old senders")
    vibration_x: Optional[float] = Field(default=None, description="ADXL345 X-axis acceleration RMS in m/s^2")
    vibration_y: Optional[float] = Field(default=None, description="ADXL345 Y-axis acceleration RMS in m/s^2")
    vibration_z: Optional[float] = Field(default=None, description="ADXL345 Z-axis acceleration RMS in m/s^2")
    rpm: Optional[float] = Field(default=None, description="RPM; optional until Hall sensor is validated")
    source: Literal["real", "demo"] = "real"
    timestamp: Optional[datetime] = None


class SensorReadingOut(BaseModel):
    id: int
    motor_id: str
    timestamp: datetime
    temperature: Optional[float]
    current: Optional[float]
    vibration: Optional[float]
    vibration_x: Optional[float]
    vibration_y: Optional[float]
    vibration_z: Optional[float]
    rpm: Optional[float]
    source: str

    class Config:
        from_attributes = True


class ParameterSummary(BaseModel):
    parameter: str
    unit: str
    value: Optional[float]
    status: Literal["NORMAL", "WARNING", "CRITICAL", "NO_DATA"]
    trend: Literal["up", "down", "flat", "unknown"]
    min_value: Optional[float]
    max_value: Optional[float]
    last_updated: Optional[datetime]
    connected: bool


class LatestSensorsResponse(BaseModel):
    motor_id: str
    demo_mode: bool
    parameters: list[ParameterSummary]
