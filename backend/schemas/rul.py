from typing import Optional
from pydantic import BaseModel


class RULOut(BaseModel):
    rul_available: bool
    estimated_rul_hours: Optional[float]
    limiting_parameter: Optional[str]
    trend_r2: Optional[float] = None
    capped_by_rated_life: Optional[bool] = None
    note: str