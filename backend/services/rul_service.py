"""
Statistical Remaining Useful Life (RUL) estimation.

*** THIS IS NOT A MACHINE LEARNING MODEL ***
It is a transparent statistical trend-extrapolation: for each parameter,
fit a linear trend over recent history, and calculate how many hours
until that trend crosses the parameter's critical threshold. The most
limiting (soonest) parameter determines the overall RUL estimate.

This is deliberately kept separate from ml/keras_predict.py (the real
CNN+LSTM fault classifier) so the two are never confused in the API,
the frontend, or the report: one is trained deep learning, this is
classical statistics on your own motor's actual history.
"""
from datetime import datetime, timedelta, timezone
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import asc

from database import models
from services.threshold_service import get_thresholds

MIN_POINTS = 30                 # minimum readings required to trust a trend
MIN_SPAN_HOURS = 1.0            # minimum time span the readings must cover
MIN_R2 = 0.3                    # minimum trend strength to be considered "real" degradation
LOOKBACK_HOURS = 24             # how far back to look for the trend


def _linear_trend(times_hours: np.ndarray, values: np.ndarray):
    """Fits value = slope * time + intercept. Returns (slope, r2)."""
    if len(times_hours) < 2 or np.all(times_hours == times_hours[0]):
        return 0.0, 0.0
    slope, intercept = np.polyfit(times_hours, values, 1)
    predicted = slope * times_hours + intercept
    ss_res = np.sum((values - predicted) ** 2)
    ss_tot = np.sum((values - np.mean(values)) ** 2)
    r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    return slope, r2


def compute_rul(db: Session, motor_id: str) -> dict:
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(hours=LOOKBACK_HOURS)

    rows = (
        db.query(models.SensorData)
        .filter(models.SensorData.motor_id == motor_id, models.SensorData.timestamp >= window_start)
        .order_by(asc(models.SensorData.timestamp))
        .all()
    )

    if len(rows) < MIN_POINTS:
        return {
            "rul_available": False,
            "estimated_rul_hours": None,
            "limiting_parameter": None,
            "note": (
                f"Not enough recent history to estimate a trend "
                f"({len(rows)} readings collected, {MIN_POINTS} required)."
            ),
        }

    t0 = rows[0].timestamp.replace(tzinfo=timezone.utc) if rows[0].timestamp.tzinfo is None else rows[0].timestamp
    t_last = rows[-1].timestamp.replace(tzinfo=timezone.utc) if rows[-1].timestamp.tzinfo is None else rows[-1].timestamp
    span_hours = (t_last - t0).total_seconds() / 3600.0

    if span_hours < MIN_SPAN_HOURS:
        return {
            "rul_available": False,
            "estimated_rul_hours": None,
            "limiting_parameter": None,
            "note": f"Recent history only spans {span_hours:.2f}h; need at least {MIN_SPAN_HOURS}h to trust a trend.",
        }

    times_hours = np.array([
        ((r.timestamp.replace(tzinfo=timezone.utc) if r.timestamp.tzinfo is None else r.timestamp) - t0).total_seconds() / 3600.0
        for r in rows
    ])

    thresholds = get_thresholds(db)
    candidates = []  # (hours_remaining, parameter, slope, r2)

    for param in ("temperature", "current", "vibration"):
        values = np.array([getattr(r, param) for r in rows], dtype=float)
        mask = ~np.isnan(values)
        if mask.sum() < MIN_POINTS:
            continue
        slope, r2 = _linear_trend(times_hours[mask], values[mask])

        cfg = thresholds.get(param, {})
        critical = cfg.get("critical_max")
        if critical is None or slope <= 0 or r2 < MIN_R2:
            continue  # not degrading, or trend too weak/noisy to trust

        current_value = values[mask][-1]
        if current_value >= critical:
            hours_remaining = 0.0
        else:
            hours_remaining = (critical - current_value) / slope

        candidates.append((hours_remaining, param, slope, r2))

    # RPM: degradation shows as increasing deviation from rated speed, not a simple max threshold
    rpm_cfg = thresholds.get("rpm", {})
    rated_rpm = rpm_cfg.get("rated")
    if rated_rpm:
        rpm_values = np.array([r.rpm for r in rows], dtype=float)
        mask = ~np.isnan(rpm_values)
        if mask.sum() >= MIN_POINTS:
            deviation = np.abs(rpm_values[mask] - rated_rpm)
            slope, r2 = _linear_trend(times_hours[mask], deviation)
            critical_band_pct = rpm_cfg.get("critical_band_pct", 20)
            critical_deviation = rated_rpm * critical_band_pct / 100.0
            current_deviation = deviation[-1]
            if slope > 0 and r2 >= MIN_R2 and current_deviation < critical_deviation:
                hours_remaining = (critical_deviation - current_deviation) / slope
                candidates.append((hours_remaining, "rpm", slope, r2))

    if not candidates:
        return {
            "rul_available": False,
            "estimated_rul_hours": None,
            "limiting_parameter": None,
            "note": (
                "No parameter currently shows a statistically significant worsening trend "
                f"(R² >= {MIN_R2}) over the last {LOOKBACK_HOURS}h. Motor appears stable; "
                "RUL estimate is not applicable while condition is steady."
            ),
        }

    candidates.sort(key=lambda c: c[0])  # soonest-to-fail first
    hours_remaining, limiting_param, slope, r2 = candidates[0]

    # Optional sanity cap using the motor's rated service life, if configured
    motor = db.query(models.MotorInfo).filter_by(motor_id=motor_id).first()
    capped_by_rated_life = False
    if motor and getattr(motor, "rated_life_hours", None):
        remaining_rated = max(0.0, motor.rated_life_hours - motor.total_operating_hours)
        if remaining_rated < hours_remaining:
            hours_remaining = remaining_rated
            capped_by_rated_life = True

    return {
        "rul_available": True,
        "estimated_rul_hours": round(hours_remaining, 1),
        "limiting_parameter": limiting_param,
        "trend_r2": round(r2, 3),
        "capped_by_rated_life": capped_by_rated_life,
        "note": (
            f"Statistical estimate (linear trend extrapolation, NOT machine learning). "
            f"Based on the worsening trend in '{limiting_param}' over the last {LOOKBACK_HOURS}h "
            f"of this motor's own history (trend fit R²={r2:.2f}). "
            + ("Capped by the motor's configured rated service life. " if capped_by_rated_life else "")
            + "This is a transparent extrapolation of recent behavior, not a prediction of unknown "
              "failure modes - treat as an early-warning estimate, not a guarantee."
        ),
    }