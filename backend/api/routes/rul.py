from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database.connection import get_db
from services.rul_service import compute_rul
from schemas.rul import RULOut
from config.settings import settings

router = APIRouter(prefix="/api/rul", tags=["rul"])


@router.get("", response_model=RULOut)
def get_rul(db: Session = Depends(get_db)):
    result = compute_rul(db, settings.motor_id)
    return RULOut(**result)