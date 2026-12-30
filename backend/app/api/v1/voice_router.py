"""Voice Call AI Agent Router (Bolna.ai Custom Tool Integration).

Allows Bolna.ai (or Vapi / Retell) to submit a confirmed voice grievance in
Marathi, Hindi, or English directly into the 8-agent LangGraph pipeline,
returning a concise, voice-friendly response with the real GRV-* reference ID.
"""

import os
import re
import secrets
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password
from app.llm.gemini_client import fast_webhook_mode
from app.models import CitizenProfile, User
from app.services.platform import audit, build_draft, submit_grievance

router = APIRouter(prefix="/voice", tags=["Voice AI Agent (Bolna.ai)"])


class BolnaSubmitIn(BaseModel):
    complaint_text: str = Field(min_length=3, description="Citizen's spoken complaint summary")
    caller_phone: str = Field(default="+919999000000", description="Caller phone number")
    caller_name: str = Field(default="Voice Caller", description="Optional caller name")
    language: str = Field(default="mr", description="en, mr, or hi")
    district: str = Field(default="Nanded")
    taluka: str = Field(default="Nanded")
    village_ward: str = Field(default="Ward 12")
    landmark: str = Field(default="Reported via AI Voice Call")
    priority: str = Field(default="Medium")
    is_anonymous: bool = Field(default=False, description="True if caller wants zero-exposure anonymity")
    confirmed: bool = Field(default=True, description="Citizen explicitly confirmed the draft on call")
    call_id: str | None = Field(default=None, description="Optional Bolna call ID for idempotency")


def _get_or_create_voice_citizen(db: Session, phone: str, name: str) -> User:
    mobile_10 = re.sub(r"\D", "", phone or "")[-10:] or "9999000001"
    user = db.scalar(select(User).where(User.mobile == mobile_10))
    if user is None:
        user = User(
            full_name=(name.strip() or f"Voice Citizen {mobile_10[-4:]}"),
            email=f"voice.{mobile_10}@example.com",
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


@router.get("/info")
def voice_info():
    return {
        "enabled": True,
        "provider": "Bolna.ai (also compatible with Vapi.ai / Retell AI)",
        "endpoint": "/api/v1/voice/bolna-submit",
        "method": "POST",
        "supported_languages": ["mr", "hi", "en"],
    }


@router.post("/bolna-submit")
def bolna_submit_grievance(body: BolnaSubmitIn, db: Session = Depends(get_db)):
    """Submit a voice-confirmed grievance directly into the database & officer queue."""
    if not body.confirmed:
        return {
            "submitted": False,
            "voice_reply": "कृपया तक्रार नोंदवण्याआधी हो किंवा yes म्हणून खात्री करा.",
        }

    citizen = _get_or_create_voice_citizen(db, body.caller_phone, body.caller_name)
    idem = f"bolna-{body.call_id}" if body.call_id else f"bolna-{citizen.mobile}-{int(datetime.now(timezone.utc).timestamp())}"

    tok = fast_webhook_mode.set(True)
    try:
        draft = build_draft(
            db,
            text=body.complaint_text,
            language=body.language,
            district=body.district,
            taluka=body.taluka,
            village_ward=body.village_ward,
            landmark=body.landmark,
            category_id=None,
        )
        draft["ready_to_confirm"] = True
        g = submit_grievance(
            db,
            citizen=citizen,
            draft=draft,
            district=body.district,
            taluka=body.taluka,
            village_ward=body.village_ward,
            landmark=body.landmark,
            priority=body.priority,
            idempotency_key=idem,
            affected_population="street",
            is_anonymous=body.is_anonymous,
        )
        audit(
            db,
            actor="AI_SYSTEM",
            actor_role="AI_SYSTEM",
            agent_name="BOLNA_VOICE_AGENT",
            action="VOICE_GRIEVANCE_SUBMITTED",
            grievance_id=g.id,
            policy_rule=g.policy_status,
            explanation=f"Confirmed via Bolna.ai voice call (anonymous={body.is_anonymous}).",
        )
        db.commit()
    finally:
        fast_webhook_mode.reset(tok)

    dept = draft.get("department_name") or "संबंधित विभाग"
    spoken = (
        f"तुमची तक्रार यशस्वीरित्या नोंदवली आहे. तुमचा तक्रार क्रमांक आहे {g.reference_number}. "
        f"ती {dept} कडे पाठवली आहे."
    )
    if g.is_anonymous:
        spoken += " तुमची ओळख पूर्णपणे गोपनीय ठेवली आहे."
    if g.is_sensitive:
        spoken += " ही संवेदनशील तक्रार असल्याने मानवी अधिकारी स्वतः तिची तपासणी करतील."

    return {
        "submitted": True,
        "reference_number": g.reference_number,
        "status": g.status,
        "category_code": draft.get("category_code"),
        "department_name": draft.get("department_name"),
        "is_sensitive": g.is_sensitive,
        "is_anonymous": g.is_anonymous,
        "anonymous_tracking_code": getattr(g, "_anon_tracking_code", None),
        "voice_reply": spoken,
    }


class BolnaCallTriggerIn(BaseModel):
    phone: str = Field(default="+919511841275", description="Recipient phone number in E.164 format")
    agent_id: str | None = Field(default=None, description="Optional override Bolna agent ID")


@router.post("/bolna-call")
def trigger_bolna_outbound_call(body: BolnaCallTriggerIn):
    """Trigger a REAL outbound Marathi/Hindi/English AI voice call via Bolna.ai to the phone number."""
    from dotenv import dotenv_values
    from pathlib import Path
    env_file = Path(__file__).resolve().parents[4] / ".env"
    env_vals = dotenv_values(env_file) if env_file.exists() else {}
    api_key = (os.getenv("BOLNA_API_KEY") or env_vals.get("BOLNA_API_KEY") or "").strip()
    agent_id = (body.agent_id or os.getenv("BOLNA_AGENT_ID") or env_vals.get("BOLNA_AGENT_ID") or "42e8fc2d-fc20-4f2e-9146-24ad45d3546a").strip()

    digits = re.sub(r"\D", "", body.phone or "")
    if len(digits) == 10:
        to_phone = f"+91{digits}"
    elif digits:
        to_phone = f"+{digits}"
    else:
        raise HTTPException(status_code=400, detail="Invalid phone number.")

    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="BOLNA_API_KEY is not set in backend .env yet. Grab it from platform.bolna.ai -> Developers -> API Keys.",
        )

    try:
        resp = httpx.post(
            "https://api.bolna.ai/call",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"agent_id": agent_id, "recipient_phone_number": to_phone},
            timeout=15.0,
        )
        if resp.status_code not in (200, 201):
            raise HTTPException(
                status_code=resp.status_code,
                detail=f"Bolna API error ({resp.status_code}): {resp.text[:240]}",
            )
        data = resp.json()
        return {
            "called": True,
            "to": to_phone,
            "agent_id": agent_id,
            "execution_id": data.get("execution_id") or data.get("call_id"),
            "message": f"Calling {to_phone} via Grievance360 AI! Pick up your phone.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not reach Bolna API: {str(exc)[:180]}")
