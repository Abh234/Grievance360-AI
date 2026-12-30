"""Meta WhatsApp Cloud API + Twilio Simulator Router under /api/v1/whatsapp."""

import json
import secrets
from xml.sax.saxutils import escape as xml_escape

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.deps import get_current_user, require_roles
from app.integrations.whatsapp.client import whatsapp_client
from app.integrations.whatsapp.conversation_manager import handle_inbound_message, normalize_phone
from app.integrations.whatsapp.message_parser import ParsedInboundMessage, parse_meta_webhook
from app.integrations.whatsapp.schemas import WhatsAppSendIn, WhatsAppToggleIn
from app.integrations.whatsapp.security import mask_phone, verify_meta_signature, verify_webhook_token
from app.integrations.whatsapp.templates import render_template_text, seed_whatsapp_templates
from app.models import (
    User,
    WhatsAppContact,
    WhatsAppConversation,
    WhatsAppMessage,
    WhatsAppTemplate,
    WhatsAppWebhookEvent,
)
from app.services.platform import audit

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp Integration"])


class SimulateWhatsAppIn(BaseModel):
    phone: str = Field(default="+919876543210", min_length=6, max_length=24)
    profile_name: str = Field(default="WhatsApp Citizen", max_length=120)
    message: str = Field(min_length=1, max_length=3000)


def _process_meta_events_bg(payload: dict) -> None:
    """Background worker for Meta Cloud API inbound messages & status updates."""
    db = SessionLocal()
    try:
        seed_whatsapp_templates(db)
        inbound, statuses = parse_meta_webhook(payload)
        for msg in inbound:
            ev_key = f"msg:{msg.wa_message_id or secrets.token_hex(8)}"
            if db.scalar(select(WhatsAppWebhookEvent).where(WhatsAppWebhookEvent.event_key == ev_key)):
                continue
            try:
                res = handle_inbound_message(db, parsed=msg)
                db.add(
                    WhatsAppWebhookEvent(
                        event_key=ev_key,
                        event_type=msg.message_type,
                        status="PROCESSED",
                        raw_payload_json=json.dumps({"from": mask_phone(msg.from_wa_id), "type": msg.message_type}),
                    )
                )
                if not res.get("duplicate") and res.get("reply") and whatsapp_client.is_ready():
                    send_res = whatsapp_client.send_text(to_phone=msg.from_wa_id, body=res["reply"])
                    if res.get("outbound_message_id"):
                        out_m = db.get(WhatsAppMessage, res["outbound_message_id"])
                        if out_m:
                            out_m.wa_message_id = send_res.get("message_id")
                            out_m.delivery_status = send_res.get("status", "SENT")
                            out_m.error_detail = send_res.get("detail", "")
                db.commit()
            except Exception as exc:
                db.rollback()
                db.add(
                    WhatsAppWebhookEvent(
                        event_key=ev_key,
                        event_type=msg.message_type,
                        status="FAILED",
                        error_message=str(exc)[:300],
                        raw_payload_json=json.dumps({"from": mask_phone(msg.from_wa_id)}),
                    )
                )
                db.commit()

        for st in statuses:
            ev_key = f"st:{st.wa_message_id}:{st.status}"
            if db.scalar(select(WhatsAppWebhookEvent).where(WhatsAppWebhookEvent.event_key == ev_key)):
                continue
            if st.wa_message_id:
                m = db.scalar(select(WhatsAppMessage).where(WhatsAppMessage.wa_message_id == st.wa_message_id))
                if m:
                    m.delivery_status = st.status
                    if st.error_detail:
                        m.error_detail = st.error_detail
            db.add(
                WhatsAppWebhookEvent(
                    event_key=ev_key,
                    event_type="status",
                    status="PROCESSED",
                    raw_payload_json=json.dumps({"status": st.status}),
                )
            )
            db.commit()
    finally:
        db.close()


@router.get("/webhook")
def verify_meta_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    """Official Meta Cloud API GET webhook challenge verification."""
    if hub_mode == "subscribe" and verify_webhook_token(hub_verify_token) and hub_challenge is not None:
        return Response(content=hub_challenge, media_type="text/plain", status_code=200)
    raise HTTPException(status_code=403, detail="Invalid webhook verification token.")


@router.post("/webhook")
async def receive_whatsapp_webhook(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Handles both Meta Cloud API JSON webhooks (HMAC verified) and Twilio Sandbox Form webhooks."""
    ctype = (request.headers.get("content-type") or "").lower()
    raw_body = await request.body()

    # Twilio Sandbox form webhook compatibility
    if "application/x-www-form-urlencoded" in ctype:
        form = await request.form()
        parsed = ParsedInboundMessage(
            wa_message_id=str(form.get("MessageSid") or ""),
            from_wa_id=str(form.get("From") or ""),
            profile_name=str(form.get("ProfileName") or ""),
            message_type="text",
            text=str(form.get("Body") or ""),
        )
        res = handle_inbound_message(db, parsed=parsed)
        db.commit()
        twiml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{xml_escape(res.get("reply") or "")}</Message></Response>'
        return Response(content=twiml, media_type="application/xml")

    # Official Meta Cloud API JSON webhook
    sig = request.headers.get("X-Hub-Signature-256")
    if not verify_meta_signature(raw_body, sig):
        raise HTTPException(status_code=403, detail="Invalid X-Hub-Signature-256 signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload.") from exc

    background_tasks.add_task(_process_meta_events_bg, payload)
    return {"status": "accepted"}


@router.post("/simulate")
def simulate_whatsapp(payload: SimulateWhatsAppIn, db: Session = Depends(get_db)):
    """Interactive built-in WhatsApp simulator connected to the persistent conversation manager."""
    seed_whatsapp_templates(db)
    parsed = ParsedInboundMessage(
        wa_message_id=f"sim-{secrets.token_hex(6)}",
        from_wa_id=payload.phone,
        profile_name=payload.profile_name,
        message_type="text",
        text=payload.message,
    )
    res = handle_inbound_message(db, parsed=parsed)
    db.commit()
    res["twiml_preview"] = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{xml_escape(res["reply"])}</Message></Response>'
    return res


@router.post("/send")
def send_whatsapp_message(
    payload: WhatsAppSendIn,
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    """Authorized officer/admin endpoint to send a WhatsApp update or approved template."""
    seed_whatsapp_templates(db)
    phone = normalize_phone(payload.to)
    body = payload.message.strip()
    if payload.template_name:
        tpl = db.scalar(select(WhatsAppTemplate).where(WhatsAppTemplate.name == payload.template_name))
        if tpl is None:
            raise HTTPException(status_code=404, detail="WhatsApp template not found.")
        body = render_template_text(tpl.body_template, payload.template_params)
        send_res = whatsapp_client.send_template(
            to_phone=phone,
            template_name=tpl.name,
            language_code=tpl.language,
            params=payload.template_params,
        )
    else:
        if not body:
            raise HTTPException(status_code=400, detail="Message body or template_name is required.")
        send_res = whatsapp_client.send_text(to_phone=phone, body=body)

    contact = db.scalar(select(WhatsAppContact).where(WhatsAppContact.wa_id == phone))
    if contact:
        conv = db.scalar(select(WhatsAppConversation).where(WhatsAppConversation.contact_id == contact.id))
        if conv:
            db.add(
                WhatsAppMessage(
                    conversation_id=conv.id,
                    contact_id=contact.id,
                    wa_message_id=send_res.get("message_id"),
                    direction="OUTBOUND",
                    message_type="template" if payload.template_name else "text",
                    body=body,
                    delivery_status=send_res.get("status", "SENT"),
                    error_detail=send_res.get("detail", ""),
                )
            )
    audit(
        db,
        actor=user.id,
        actor_role=user.role,
        action="WHATSAPP_OUTBOUND_SENT",
        explanation=f"Sent WhatsApp message to {mask_phone(phone)} ({send_res.get('status')}).",
        grievance_id=payload.grievance_id,
        tool_result=send_res.get("status", "SENT"),
    )
    db.commit()
    return {"to": mask_phone(phone), "delivery_status": send_res.get("status"), "detail": send_res.get("detail", ""), "body": body}


@router.get("/conversations")
def list_conversations(
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    convs = db.scalars(select(WhatsAppConversation).order_by(WhatsAppConversation.updated_at.desc()).limit(30)).all()
    items = []
    for c in convs:
        contact = db.get(WhatsAppContact, c.contact_id)
        msg_count = db.scalar(select(func.count(WhatsAppMessage.id)).where(WhatsAppMessage.conversation_id == c.id)) or 0
        items.append(
            {
                "id": c.id,
                "contact_name": contact.profile_name if contact else "Citizen",
                "phone_masked": mask_phone(contact.phone_e164 if contact else ""),
                "state": c.state,
                "language": c.language,
                "active_grievance_id": c.active_grievance_id,
                "message_count": msg_count,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
        )
    return items


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    conv = db.get(WhatsAppConversation, conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    contact = db.get(WhatsAppContact, conv.contact_id)
    msgs = db.scalars(
        select(WhatsAppMessage).where(WhatsAppMessage.conversation_id == conv.id).order_by(WhatsAppMessage.created_at.asc())
    ).all()
    return {
        "id": conv.id,
        "state": conv.state,
        "language": conv.language,
        "contact_name": contact.profile_name if contact else "Citizen",
        "phone_masked": mask_phone(contact.phone_e164 if contact else ""),
        "active_grievance_id": conv.active_grievance_id,
        "messages": [
            {
                "id": m.id,
                "direction": m.direction,
                "message_type": m.message_type,
                "body": m.body,
                "delivery_status": m.delivery_status,
                "error_detail": m.error_detail,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.get("/status")
def whatsapp_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return WhatsApp Cloud API configuration status & metrics without exposing secrets."""
    seed_whatsapp_templates(db)
    db.commit()
    total_inbound = db.scalar(select(func.count(WhatsAppMessage.id)).where(WhatsAppMessage.direction == "INBOUND")) or 0
    total_outbound = db.scalar(select(func.count(WhatsAppMessage.id)).where(WhatsAppMessage.direction == "OUTBOUND")) or 0
    failed_msgs = db.scalar(select(func.count(WhatsAppMessage.id)).where(WhatsAppMessage.delivery_status == "FAILED")) or 0
    processed_events = db.scalar(select(func.count(WhatsAppWebhookEvent.id)).where(WhatsAppWebhookEvent.status == "PROCESSED")) or 0
    failed_events = db.scalar(select(func.count(WhatsAppWebhookEvent.id)).where(WhatsAppWebhookEvent.status == "FAILED")) or 0
    wa_grievances = db.scalar(select(func.count(WhatsAppConversation.id)).where(WhatsAppConversation.active_grievance_id.is_not(None))) or 0
    templates = db.scalars(select(WhatsAppTemplate).order_by(WhatsAppTemplate.name)).all()
    errors = db.scalars(
        select(WhatsAppWebhookEvent).where(WhatsAppWebhookEvent.status == "FAILED").order_by(WhatsAppWebhookEvent.created_at.desc()).limit(10)
    ).all()

    return {
        "configured": settings.whatsapp_configured,
        "enabled": settings.whatsapp_enabled,
        "api_version": settings.whatsapp_api_version,
        "phone_number_id": settings.whatsapp_phone_number_id or "Not configured",
        "business_number": settings.whatsapp_business_number or "",
        "metrics": {
            "total_inbound": total_inbound,
            "total_outbound": total_outbound,
            "whatsapp_complaints": wa_grievances,
            "processed_events": processed_events,
            "failed_messages": failed_msgs,
            "failed_events": failed_events,
        },
        "templates": [{"name": t.name, "category": t.category, "language": t.language, "body": t.body_template} for t in templates],
        "recent_errors": [{"id": e.id, "event_type": e.event_type, "error": e.error_message, "created_at": e.created_at.isoformat()} for e in errors],
    }


@router.post("/toggle")
def toggle_whatsapp(
    payload: WhatsAppToggleIn,
    user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    settings.whatsapp_enabled = payload.enabled
    audit(
        db,
        actor=user.id,
        actor_role="ADMIN",
        action="WHATSAPP_TOGGLED",
        explanation=f"Administrator set WHATSAPP_ENABLED={payload.enabled}.",
        tool_result=str(payload.enabled),
    )
    db.commit()
    return {"enabled": settings.whatsapp_enabled, "configured": settings.whatsapp_configured}


@router.get("/connection-status")
def whatsapp_connection_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return whatsapp_status(user=user, db=db)


@router.get("/public-info")
def whatsapp_public_info():
    """Public non-sensitive WhatsApp channel info for Citizen click-to-WhatsApp link."""
    digits = "".join(ch for ch in (settings.whatsapp_business_number or "") if ch.isdigit())
    return {
        "enabled": bool(settings.whatsapp_enabled and settings.whatsapp_configured),
        "business_number": settings.whatsapp_business_number or "",
        "wa_me_url": f"https://wa.me/{digits}?text=Hi" if digits else "",
    }


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: str,
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    detail = get_conversation_detail(conversation_id=conversation_id, user=user, db=db)
    return detail["messages"]


class WhatsAppGrievanceActionIn(BaseModel):
    phone: str = Field(min_length=6, max_length=24)
    message: str = Field(default="", max_length=3000)


@router.post("/grievance/start")
def whatsapp_grievance_start(payload: WhatsAppGrievanceActionIn, db: Session = Depends(get_db)):
    parsed = ParsedInboundMessage(from_wa_id=payload.phone, text=payload.message or "1", message_type="text")
    res = handle_inbound_message(db, parsed=parsed)
    db.commit()
    return res


@router.post("/grievance/confirm")
def whatsapp_grievance_confirm(payload: WhatsAppGrievanceActionIn, db: Session = Depends(get_db)):
    parsed = ParsedInboundMessage(from_wa_id=payload.phone, text="CONFIRM", message_type="text")
    res = handle_inbound_message(db, parsed=parsed)
    db.commit()
    return res


@router.post("/grievance/cancel")
def whatsapp_grievance_cancel(payload: WhatsAppGrievanceActionIn, db: Session = Depends(get_db)):
    parsed = ParsedInboundMessage(from_wa_id=payload.phone, text="CANCEL", message_type="text")
    res = handle_inbound_message(db, parsed=parsed)
    db.commit()
    return res


@router.get("/grievance/track/{reference}")
def whatsapp_grievance_track(reference: str, phone: str = Query(...), db: Session = Depends(get_db)):
    parsed = ParsedInboundMessage(from_wa_id=phone, text=f"TRACK {reference}", message_type="text")
    res = handle_inbound_message(db, parsed=parsed)
    db.commit()
    return res


@router.post("/send-message")
def whatsapp_send_message_alias(
    payload: WhatsAppSendIn,
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    return send_whatsapp_message(payload=payload, user=user, db=db)
