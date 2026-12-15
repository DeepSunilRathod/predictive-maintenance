from datetime import datetime, timezone
from fastapi import APIRouter
from schemas.predict import PredictOut
from services.reading_buffer import reading_buffer
from config.settings import settings

router = APIRouter(prefix="/api/predict", tags=["predict"])


@router.post("", response_model=PredictOut)
def run_prediction():
    """
    Do not run the legacy three-phase CNN-LSTM on Tullu telemetry.
    The Tullu model must be trained with the five-channel single-phase
    feature schema before live inference is enabled.
    """
    fill = reading_buffer.fill_ratio(settings.motor_id)
    return PredictOut(
        model_available=False,
        status="TULLU_MODEL_NOT_TRAINED",
        failure_probability=None,
        predicted_condition=None,
        confidence=None,
        remaining_useful_life_hours=None,
        note=(
            "Live Tullu inference is disabled: the available legacy model expects "
            "different three-phase-derived features (RPM, vibration, torque, power, current). "
            "Tullu telemetry uses temperature, current and ADXL345 X/Y/Z acceleration RMS. "
            f"Complete real-data sequence buffer: {fill * 100:.0f}%. "
            "Train and validate the Tullu-specific 1D-CNN + LSTM before enabling predictions."
        ),
        prediction_timestamp=datetime.now(timezone.utc),
    )
