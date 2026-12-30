"""Simulated Clock service for HackFusion 4.0 Extension 07 (SLA & Escalation Demo Check)."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import SystemClockState


def _get_or_create_clock(db: Session) -> SystemClockState:
    clock = db.get(SystemClockState, 1)
    if clock is None:
        clock = SystemClockState(id=1, offset_hours=0.0, note="Real-time clock")
        db.add(clock)
        db.flush()
    return clock


def effective_now(db: Session) -> datetime:
    """Return current UTC time adjusted by the simulated clock offset (default 0h)."""
    clock = _get_or_create_clock(db)
    return datetime.now(timezone.utc) + timedelta(hours=float(clock.offset_hours or 0.0))


def get_clock_status(db: Session) -> dict:
    clock = _get_or_create_clock(db)
    real_now = datetime.now(timezone.utc)
    sim_now = real_now + timedelta(hours=float(clock.offset_hours or 0.0))
    return {
        "real_now": real_now.isoformat(),
        "effective_now": sim_now.isoformat(),
        "offset_hours": float(clock.offset_hours or 0.0),
        "is_simulated": abs(float(clock.offset_hours or 0.0)) > 0.001,
        "note": clock.note,
    }


def advance_clock(db: Session, hours: float, note: str = "Simulated clock advance for SLA demo") -> dict:
    clock = _get_or_create_clock(db)
    clock.offset_hours = round(float(clock.offset_hours or 0.0) + float(hours), 2)
    clock.note = note[:250]
    clock.updated_at = datetime.now(timezone.utc)
    db.flush()
    return get_clock_status(db)


def reset_clock(db: Session) -> dict:
    clock = _get_or_create_clock(db)
    clock.offset_hours = 0.0
    clock.note = "Real-time clock"
    clock.updated_at = datetime.now(timezone.utc)
    db.flush()
    return get_clock_status(db)
