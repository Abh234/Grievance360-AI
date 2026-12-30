"""Configurable WhatsApp notification templates & 24-hour customer-service window helper."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WhatsAppConversation, WhatsAppTemplate

DEFAULT_TEMPLATES = [
    {
        "name": "grievance_registered",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Your grievance {{1}} has been registered under {{2}}. Track anytime by replying TRACK {{1}}.",
    },
    {
        "name": "department_assigned",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Grievance {{1}} has been routed to {{2}} (SLA: {{3}}).",
    },
    {
        "name": "officer_assigned",
        "category": "UTILITY",
        "language": "en",
        "body_template": "An officer from {{2}} has been assigned to grievance {{1}}.",
    },
    {
        "name": "status_updated",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Update on {{1}}: Status is now {{2}}. Remarks: {{3}}",
    },
    {
        "name": "additional_info_requested",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Additional details needed for {{1}}: {{2}}. Reply here to update your case.",
    },
    {
        "name": "investigation_started",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Field investigation has started for grievance {{1}} under {{2}}.",
    },
    {
        "name": "resolution_update",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Resolution proposed for {{1}}: {{2}}. Reply DISPUTE {{1}} <reason> if unsatisfied.",
    },
    {
        "name": "appeal_update",
        "category": "UTILITY",
        "language": "en",
        "body_template": "Appeal/Dispute update for {{1}}: {{2}}.",
    },
]


def seed_whatsapp_templates(db: Session) -> None:
    for item in DEFAULT_TEMPLATES:
        existing = db.scalar(select(WhatsAppTemplate).where(WhatsAppTemplate.name == item["name"]))
        if existing is None:
            db.add(WhatsAppTemplate(**item))
    db.flush()


def within_24h_window(conv: WhatsAppConversation | None) -> bool:
    if conv is None or conv.last_inbound_at is None:
        return False
    last = conv.last_inbound_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - last) <= timedelta(hours=24)


def render_template_text(template_body: str, params: list[str]) -> str:
    rendered = template_body
    for idx, val in enumerate(params, start=1):
        rendered = rendered.replace(f"{{{{{idx}}}}}", str(val))
    return rendered
