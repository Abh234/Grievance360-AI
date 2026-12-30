"""Agent 6: Predictive SLA & Recurrence Risk Agent."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import GrievanceCategory, HistoricalCase
from app.orchestration.state import PredictiveOutput


def run_predictive_agent(
    db: Session,
    *,
    category_id: str | None,
    category_code: str | None,
    is_sensitive: bool,
    duplicate_count: int = 0,
) -> PredictiveOutput:
    """
    Transparent SLA risk scoring combining configured SLA hours and historical durations
    from mock_grievance_history.csv. Never invents deadlines.
    """
    category = db.get(GrievanceCategory, category_id) if category_id else None
    sla_hours = category.default_sla_hours if category else 72

    avg_days = None
    hist_count = 0
    if category_code:
        avg_val = db.scalar(
            select(func.avg(HistoricalCase.resolution_days)).where(
                HistoricalCase.category_code == category_code,
                HistoricalCase.resolution_days.is_not(None),
            )
        )
        hist_count = db.scalar(
            select(func.count(HistoricalCase.id)).where(HistoricalCase.category_code == category_code)
        ) or 0
        if avg_val is not None:
            avg_days = round(float(avg_val), 2)

    sla_days = sla_hours / 24.0
    if is_sensitive or sla_hours <= 24:
        risk = "HIGH"
        recommend_esc = True
        reason = f"Strict SLA ({sla_hours}h) or sensitive flag requires immediate supervisor attention."
        next_action = "Prioritize in human review queue and notify department supervisor."
    elif duplicate_count >= 2 or (avg_days is not None and avg_days >= sla_days * 0.85):
        risk = "HIGH"
        recommend_esc = True
        reason = (
            f"Historical average ({avg_days}d across {hist_count} cases) approaches {sla_days:.1f}d SLA"
            + (f" with {duplicate_count} related complaints." if duplicate_count else ".")
        )
        next_action = "Flag pre-emptive SLA warning and cluster for coordinated field action."
    elif avg_days is not None and avg_days >= sla_days * 0.55:
        risk = "MEDIUM"
        recommend_esc = False
        reason = f"Historical average ({avg_days}d) is within moderate range of {sla_days:.1f}d SLA."
        next_action = "Track progress at 75% SLA warning threshold."
    else:
        risk = "LOW"
        recommend_esc = False
        reason = f"Configured SLA is {sla_hours}h ({sla_days:.1f}d); no immediate breach indicators."
        next_action = "Proceed with standard department SLA monitoring."

    return PredictiveOutput(
        sla_hours=sla_hours,
        historical_avg_days=avg_days,
        risk_level=risk,
        recurrence_count=duplicate_count,
        recommend_escalation=recommend_esc,
        reason=reason,
        recommended_next_action=next_action,
    )
