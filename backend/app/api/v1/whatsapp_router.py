"""WhatsApp Grievance Bot Router (Twilio Sandbox Webhook + Built-in Simulator).

Supports filing, confirming, tracking, and disputing grievances over WhatsApp in
English, Marathi, and Hindi — using the EXACT same 8-agent LangGraph pipeline,
policy gate, prompt-injection shield, idempotency, and AI_SYSTEM audit log.
"""

import json
import os
import re
import secrets
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password
from app.llm.gemini_client import fast_webhook_mode
from app.models import CitizenProfile, Grievance, User
from app.services.extensions import escalate_grievance_once
from app.services.platform import audit, build_draft, change_status, submit_grievance

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp Grievance Bot"])

# Pending confirmation drafts keyed by normalized phone (e.g. "+919876543210")
_PENDING_WA_DRAFTS: dict[str, dict] = {}

_CONFIRM_TOKENS = {"yes", "y", "confirm", "ok", "1", "ho", "hoy", "हो", "होय", "हाँ", "हां", "submit", "send"}
_CANCEL_TOKENS = {"no", "n", "cancel", "stop", "0", "nahi", "नाही", "नहीं", "reset"}
_HELP_TOKENS = {"hi", "hello", "hey", "namaste", "namaskar", "help", "menu", "start", "नमस्कार", "नमस्ते", "मदत"}


def _normalize_phone(raw_from: str) -> str:
    cleaned = (raw_from or "").strip().lower().replace("whatsapp:", "")
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) == 10:
        return f"+91{digits}"
    if digits:
        return f"+{digits}"
    return "+910000000000"


def _get_or_create_wa_citizen(db: Session, phone: str, profile_name: str = "") -> User:
    mobile_10 = re.sub(r"\D", "", phone)[-10:] or "9999900000"
    user = db.scalar(select(User).where(User.mobile == mobile_10))
    if user is None:
        safe_digits = mobile_10
        user = User(
            full_name=(profile_name.strip() or f"WhatsApp Citizen {safe_digits[-4:]}"),
            email=f"wa.{safe_digits}@example.com",
            mobile=mobile_10,
            password_hash=hash_password(secrets.token_urlsafe(12)),
            role="CITIZEN",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()
        db.add(
            CitizenProfile(
                user_id=user.id,
                district="Nanded",
                taluka="Nanded",
                village_ward="Ward 12",
                preferred_language="mr",
                consent_accepted_at=datetime.now(timezone.utc),
            )
        )
        db.flush()
    return user


def _process_whatsapp_message(
    db: Session,
    *,
    raw_from: str,
    body: str,
    profile_name: str = "",
    message_sid: str = "",
) -> dict:
    phone = _normalize_phone(raw_from)
    text = (body or "").strip()
    lower = text.lower()
    citizen = _get_or_create_wa_citizen(db, phone, profile_name)

    if not text or lower in _HELP_TOKENS:
        return {
            "reply": (
                "🙏 *Grievance360 AI — WhatsApp Helpdesk*\n\n"
                "मराठी, हिंदी किंवा English मध्ये तुमची तक्रार थेट टाइप करून पाठवा!\n"
                "उदा:\n"
                "• _Ward 12 शाळेजवळ पाण्याची पाइपलाइन ३ दिवसांपासून फुटली आहे_\n"
                "• _Streetlight not working near Main Market Road_\n\n"
                "📌 Commands:\n"
                "• *STATUS GRV-2026-001006* — तक्रारीची स्थिती पहा\n"
                "• *DISPUTE GRV-2026-001006 <कारण>* — केस पुन्हा उघडा\n"
                "• *CANCEL* — चालू मसुदा रद्द करा"
            ),
            "stage": "MENU",
            "phone": phone,
            "grievance": None,
            "draft": None,
        }

    # Cancel pending draft
    if lower in _CANCEL_TOKENS and phone in _PENDING_WA_DRAFTS:
        _PENDING_WA_DRAFTS.pop(phone, None)
        return {
            "reply": "❌ Draft रद्द केला आहे. नवीन तक्रार पाठवण्यासाठी समस्या टाइप करा.",
            "stage": "CANCELLED",
            "phone": phone,
            "grievance": None,
            "draft": None,
        }

    # STATUS <REF>
    status_match = re.search(r"status\s+(GRV-\d{4}-\d{4,8})", text, flags=re.IGNORECASE)
    if status_match:
        ref = status_match.group(1).upper()
        g = db.scalar(select(Grievance).where(Grievance.reference_number == ref))
        if g is None:
            return {
                "reply": f"⚠️ Reference *{ref}* सापडला नाही. कृपया बरोबर ID तपासा.",
                "stage": "STATUS_NOT_FOUND",
                "phone": phone,
                "grievance": None,
                "draft": None,
            }
        sla_str = g.sla_deadline.strftime("%d %b %Y, %H:%M UTC") if g.sla_deadline else "As per policy"
        return {
            "reply": (
                f"📋 *Ticket Status: {g.reference_number}*\n"
                f"• Status: *{g.status}*\n"
                f"• Priority: *{g.priority}* (L{g.escalation_level})\n"
                f"• Policy: {g.policy_status}\n"
                f"• SLA Deadline: {sla_str}\n\n"
                "समाधानी नसल्यास पाठवा:\n"
                f"_DISPUTE {g.reference_number} समस्या सुटलेली नाही_"
            ),
            "stage": "STATUS",
            "phone": phone,
            "grievance": {"reference_number": g.reference_number, "status": g.status, "priority": g.priority},
            "draft": None,
        }

    # DISPUTE <REF> <reason>
    disp_match = re.search(r"dispute\s+(GRV-\d{4}-\d{4,8})\s+(.+)", text, flags=re.IGNORECASE)
    if disp_match:
        ref = disp_match.group(1).upper()
        reason = disp_match.group(2).strip()
        g = db.scalar(select(Grievance).where(Grievance.reference_number == ref))
        if g is None:
            return {
                "reply": f"⚠️ Reference *{ref}* सापडला नाही.",
                "stage": "STATUS_NOT_FOUND",
                "phone": phone,
                "grievance": None,
                "draft": None,
            }
        esc = escalate_grievance_once(
            db,
            grievance=g,
            trigger_key=f"wa-dispute-{g.id}-{message_sid or int(datetime.now(timezone.utc).timestamp())}",
            trigger_type="CITIZEN_DISPUTE",
            reason=f"[WhatsApp] {reason}",
            next_deadline_hours=24,
        )
        db.commit()
        return {
            "reply": (
                f"🔁 *Grievance Reopened & Escalated!*\n"
                f"• Reference: *{g.reference_number}*\n"
                f"• New Level: *L{esc.get('to_level', g.escalation_level)} ({esc.get('owner_role', 'SUPERVISOR')})*\n"
                f"• Reason: {reason}\n"
                "तुमचा मूळ ID आणि संपूर्ण इतिहास सुरक्षित ठेवला आहे."
            ),
            "stage": "DISPUTED",
            "phone": phone,
            "grievance": {"reference_number": g.reference_number, "status": g.status, "escalation_level": g.escalation_level},
            "draft": None,
        }

    # Explicit Citizen Confirmation Gate (YES / HO / 1)
    if lower in _CONFIRM_TOKENS and phone in _PENDING_WA_DRAFTS:
        pending = _PENDING_WA_DRAFTS.pop(phone)
        idem = f"wa-{message_sid}" if message_sid else f"wa-{phone}-{int(datetime.now(timezone.utc).timestamp())}"
        g = submit_grievance(
            db,
            citizen=citizen,
            draft=pending["draft"],
            district=pending["district"],
            taluka=pending["taluka"],
            village_ward=pending["village_ward"],
            landmark=pending["landmark"],
            priority=pending["draft"].get("priority") or "Medium",
            idempotency_key=idem,
            affected_population="street",
        )
        audit(
            db,
            actor="AI_SYSTEM",
            actor_role="AI_SYSTEM",
            agent_name="WHATSAPP_BOT",
            action="WHATSAPP_GRIEVANCE_SUBMITTED",
            grievance_id=g.id,
            policy_rule=g.policy_status,
            explanation=f"Citizen confirmed draft via WhatsApp ({phone}).",
        )
        db.commit()
        sens_note = "\n🔒 *Sensitive Protection:* ओळख गोपनीय ठेवली आहे व मानवी पुनरावलोकन अनिवार्य आहे." if g.is_sensitive else ""
        inj_note = "\n🛡️ *Security Shield:* अनधिकृत सूचना ब्लॉक केल्या; मूळ तक्रार सुरू आहे." if g.prompt_injection_flagged else ""
        return {
            "reply": (
                f"✅ *तक्रार यशस्वीरित्या नोंदवली!*\n"
                f"• Reference ID: *{g.reference_number}*\n"
                f"• Category: {pending['draft'].get('category_name') or 'Pending'} ({pending['draft'].get('category_code') or '-'})\n"
                f"• Department: {pending['draft'].get('department_name') or 'Review Queue'}\n"
                f"• Status: *{g.status}*\n"
                f"• Sentiment: {g.sentiment} | Priority: {g.priority}"
                f"{sens_note}{inj_note}\n\n"
                f"Status पाहण्यासाठी पाठवा:\n*STATUS {g.reference_number}*"
            ),
            "stage": "SUBMITTED",
            "phone": phone,
            "grievance": {
                "id": g.id,
                "reference_number": g.reference_number,
                "status": g.status,
                "priority": g.priority,
                "sentiment": g.sentiment,
                "is_sensitive": g.is_sensitive,
                "prompt_injection_flagged": g.prompt_injection_flagged,
                "policy_status": g.policy_status,
            },
            "draft": None,
        }

    # New complaint message -> Run Draft Pipeline (Intake + Classification + RAG + Policy Gate)
    draft = build_draft(
        db,
        text=text,
        language=None,
        district="Nanded",
        taluka="Nanded",
        village_ward="Ward 12",
        landmark="",
        category_id=None,
    )
    # WhatsApp always guarantees ward fallback so citizen can confirm in 1 reply
    if not draft.get("category_id"):
        return {
            "reply": (
                "🤔 तुमची तक्रार पूर्ण समजली नाही. कृपया थोडी अधिक माहिती द्या:\n"
                "• नेमकी समस्या काय आहे? (उदा. पाणी गळती, रस्ता खड्डे, स्ट्रीट लाईट)\n"
                "• कोणता भाग / वॉर्ड / तालुका?"
            ),
            "stage": "CLARIFY",
            "phone": phone,
            "grievance": None,
            "draft": draft,
        }

    draft["ready_to_confirm"] = True
    _PENDING_WA_DRAFTS[phone] = {
        "draft": draft,
        "district": "Nanded",
        "taluka": "Nanded",
        "village_ward": "Ward 12",
        "landmark": "Submitted via WhatsApp",
    }
    sens_line = "\n⚠️ *Sensitive Case:* मानवी अधिकारी तपासणी अनिवार्य (auto-close नाही)." if draft.get("is_sensitive") else ""
    return {
        "reply": (
            f"📝 *तक्रार मसुदा तयार (Draft — अद्याप सबमिट नाही)*\n"
            f"• भाषा: *{(draft.get('detected_language') or 'en').upper()}*\n"
            f"• Category: *{draft.get('category_name')}* (`{draft.get('category_code')}`)\n"
            f"• Department: *{draft.get('department_name')}*\n"
            f"• Sentiment: {draft.get('sentiment')} | Confidence: {round(float(draft.get('confidence', 0)) * 100)}%\n"
            f"• Policy Rule: `{draft.get('policy_rule')}`"
            f"{sens_line}\n\n"
            "सबमिट करण्यासाठी *YES* (किंवा *HO* / *1*) पाठवा.\n"
            "रद्द करण्यासाठी *NO* पाठवा."
        ),
        "stage": "AWAITING_CONFIRMATION",
        "phone": phone,
        "grievance": None,
        "draft": draft,
    }


def _twiml_response(message: str) -> Response:
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{xml_escape(message)}</Message></Response>'
    return Response(content=xml.encode("utf-8"), media_type="text/xml; charset=utf-8")


class WhatsAppSimIn(BaseModel):
    phone: str = Field(default="+919876543210")
    profile_name: str = Field(default="Abhay Citizen")
    message: str = Field(min_length=1)
    message_sid: str = Field(default="")


@router.get("/info")
def whatsapp_info():
    return {
        "enabled": True,
        "webhook_path": "/api/v1/whatsapp/webhook",
        "webhook_method": "POST",
        "provider_format": "Twilio WhatsApp Sandbox (application/x-www-form-urlencoded -> TwiML XML)",
        "supported_languages": ["en", "mr", "hi"],
        "setup_steps": [
            "Expose port 8000 with ngrok: ngrok http 8000",
            "In Twilio Console -> Messaging -> Try it out -> Send a WhatsApp message -> Sandbox settings",
            "Set 'WHEN A MESSAGE COMES IN' to: https://<your-ngrok-url>/api/v1/whatsapp/webhook (POST)",
            "Send your Marathi, Hindi, or English complaint from WhatsApp!",
        ],
    }


@router.post("/webhook")
def twilio_whatsapp_webhook(
    From: str = Form(default="whatsapp:+919876543210"),
    Body: str = Form(default=""),
    ProfileName: str = Form(default=""),
    MessageSid: str = Form(default=""),
    db: Session = Depends(get_db),
):
    """Real Twilio WhatsApp Sandbox webhook — returns TwiML XML directly to user's WhatsApp (<2s SLA)."""
    tok = fast_webhook_mode.set(True)
    try:
        result = _process_whatsapp_message(
            db,
            raw_from=From,
            body=Body,
            profile_name=ProfileName,
            message_sid=MessageSid,
        )
    finally:
        fast_webhook_mode.reset(tok)
    return _twiml_response(result["reply"])


@router.post("/simulate")
def simulate_whatsapp(body: WhatsAppSimIn, db: Session = Depends(get_db)):
    """JSON endpoint powering the built-in WhatsApp interactive phone UI."""
    sid = body.message_sid or f"SIM-{secrets.token_hex(4).upper()}"
    result = _process_whatsapp_message(
        db,
        raw_from=body.phone,
        body=body.message,
        profile_name=body.profile_name,
        message_sid=sid,
    )
    twiml_preview = f'<Response><Message>{xml_escape(result["reply"])}</Message></Response>'
    return {
        **result,
        "message_sid": sid,
        "twiml_preview": twiml_preview,
    }


# ---------------------------------------------------------------------------
# Official Meta WhatsApp Cloud API Webhook (Free 1,000 conversations/month)
# ---------------------------------------------------------------------------
def _send_meta_whatsapp_reply(to_phone_digits: str, text: str) -> dict:
    token = os.getenv("META_WHATSAPP_TOKEN", "").strip()
    phone_id = os.getenv("META_PHONE_NUMBER_ID", "").strip()
    if not token or not phone_id:
        return {"sent": False, "reason": "META_WHATSAPP_TOKEN or META_PHONE_NUMBER_ID not configured in .env"}
    url = f"https://graph.facebook.com/v21.0/{phone_id}/messages"
    try:
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "messaging_product": "whatsapp",
                "to": re.sub(r"\D", "", to_phone_digits),
                "type": "text",
                "text": {"body": text[:4000]},
            },
            timeout=10.0,
        )
        return {"sent": resp.status_code in (200, 201), "status_code": resp.status_code, "response": resp.text[:300]}
    except Exception as exc:
        return {"sent": False, "error": str(exc)[:200]}


@router.get("/meta-webhook")
def meta_whatsapp_verify(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    """Meta WhatsApp Cloud API webhook verification handshake."""
    expected = os.getenv("META_VERIFY_TOKEN", "grievance360-meta").strip()
    if hub_mode == "subscribe" and hub_verify_token == expected and hub_challenge is not None:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Meta webhook verification failed.")


@router.post("/meta-webhook")
async def meta_whatsapp_incoming(request: Request, db: Session = Depends(get_db)):
    """Receive official Meta WhatsApp Cloud API messages and reply directly via Graph API."""
    payload = await request.json()
    entries = payload.get("entry") or []
    handled = 0
    last_send = None
    for entry in entries:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            contacts = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in (value.get("contacts") or [])}
            for msg in value.get("messages") or []:
                if msg.get("type") != "text":
                    continue
                wa_from = msg.get("from", "")
                msg_body = (msg.get("text") or {}).get("body", "")
                msg_id = msg.get("id", "")
                tok = fast_webhook_mode.set(True)
                try:
                    result = _process_whatsapp_message(
                        db,
                        raw_from=wa_from,
                        body=msg_body,
                        profile_name=contacts.get(wa_from, ""),
                        message_sid=msg_id,
                    )
                finally:
                    fast_webhook_mode.reset(tok)
                last_send = _send_meta_whatsapp_reply(wa_from, result["reply"])
                handled += 1
    return {"status": "ok", "handled": handled, "meta_reply": last_send}
