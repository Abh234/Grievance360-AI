"""Persistent state-based WhatsApp Conversation Manager connected to the 8-agent LangGraph backend."""

import hashlib
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.integrations.whatsapp.media_handler import process_whatsapp_media
from app.integrations.whatsapp.message_parser import ParsedInboundMessage
from app.models import (
    CitizenProfile,
    Grievance,
    User,
    WhatsAppContact,
    WhatsAppConversation,
    WhatsAppMessage,
)
from app.services.extensions import escalate_grievance_once
from app.services.platform import audit, build_draft, change_status, submit_grievance

CONFIRM_TOKENS = {"yes", "y", "confirm", "ok", "ho", "hoy", "हो", "होय", "हाँ", "हां", "submit", "1"}
EDIT_TOKENS = {"edit", "2", "बदला", "सुधार", "संपादित"}
CANCEL_TOKENS = {"no", "n", "cancel", "end", "stop", "nahi", "नाही", "नहीं", "reset"}
WELCOME_TOKENS = {"hi", "hello", "hey", "namaste", "namaskar", "start", "language", "नमस्कार", "नमस्ते"}
MENU_TOKENS = {"help", "menu", "मदत"}
LANG_MAP = {
    "mr": "mr", "marathi": "mr", "मराठी": "mr", "1": "mr",
    "hi": "hi", "hindi": "hi", "हिंदी": "hi", "2": "hi",
    "en": "en", "english": "en", "3": "en",
}

WELCOME_PROMPT = (
    "Welcome to Grievance360 AI.\n\n"
    "Please select your preferred language:\n\n"
    "1. मराठी\n"
    "2. हिंदी\n"
    "3. English"
)


def normalize_phone(raw: str) -> str:
    cleaned = (raw or "").strip().lower().replace("whatsapp:", "")
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) == 10:
        return f"+91{digits}"
    if digits:
        return f"+{digits}"
    return "+910000000000"


def _menu_text(lang: str) -> str:
    if lang == "mr":
        return (
            "🙏 *Grievance360 AI — मुख्य मेनू (मराठी)*\n\n"
            "1. नवीन तक्रार नोंदवा\n"
            "2. तक्रार मागोवा घ्या (TRACK GRV-...)\n"
            "3. तक्रार इतिहास पहा\n"
            "4. तक्रार पुरावा / फोटो अपलोड करा\n"
            "5. अधिकारी सहाय्याशी संपर्क साधा\n"
            "6. भाषा बदला\n\n"
            "1–6 टाइप करा किंवा तुमची तक्रार थेट पाठवा. मदतीसाठी *HELP* टाइप करा."
        )
    if lang == "hi":
        return (
            "🙏 *Grievance360 AI — मुख्य मेनू (हिंदी)*\n\n"
            "1. नई शिकायत दर्ज करें\n"
            "2. मौजूदा शिकायत ट्रैक करें (TRACK GRV-...)\n"
            "3. शिकायत इतिहास देखें\n"
            "4. शिकायत साक्ष्य / फ़ोटो अपलोड करें\n"
            "5. अधिकारी सहायता से संपर्क करें\n"
            "6. भाषा बदलें\n\n"
            "1–6 टाइप करें या सीधे अपनी शिकायत लिखें। मदद के लिए *HELP* टाइप करें।"
        )
    return (
        "🙏 *Grievance360 AI — Main Menu*\n\n"
        "1. Register New Complaint\n"
        "2. Track Existing Complaint\n"
        "3. View Complaint History\n"
        "4. Upload Complaint Evidence\n"
        "5. Contact Officer Support\n"
        "6. Change Language\n\n"
        "Reply *1–6* or describe your complaint directly. Type *HELP* or *CANCEL* anytime."
    )


def get_or_create_contact_and_user(db: Session, phone: str, profile_name: str = "") -> tuple[WhatsAppContact, User]:
    wa_id = normalize_phone(phone)
    mobile_10 = re.sub(r"\D", "", wa_id)[-10:] or "9999900000"

    user = db.scalar(select(User).where(User.mobile == mobile_10))
    if user is None:
        user = User(
            full_name=(profile_name.strip() or f"WhatsApp Citizen {mobile_10[-4:]}"),
            email=f"wa.{mobile_10}@example.com",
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
                preferred_language="en",
                consent_accepted_at=datetime.now(timezone.utc),
            )
        )
        db.flush()

    contact = db.scalar(select(WhatsAppContact).where(WhatsAppContact.wa_id == wa_id))
    if contact is None:
        contact = WhatsAppContact(
            wa_id=wa_id,
            phone_e164=wa_id,
            profile_name=profile_name.strip() or user.full_name,
            preferred_language="en",
            user_id=user.id,
            is_verified=True,
        )
        db.add(contact)
        db.flush()
    elif profile_name and not contact.profile_name:
        contact.profile_name = profile_name.strip()

    return contact, user


def get_or_create_conversation(db: Session, contact: WhatsAppContact) -> WhatsAppConversation:
    now = datetime.now(timezone.utc)
    conv = db.scalar(
        select(WhatsAppConversation)
        .where(WhatsAppConversation.contact_id == contact.id)
        .order_by(WhatsAppConversation.updated_at.desc())
    )
    if conv is not None and conv.expires_at is not None:
        exp = conv.expires_at if conv.expires_at.tzinfo else conv.expires_at.replace(tzinfo=timezone.utc)
        if exp < now and conv.state not in {"MAIN_MENU", "START"}:
            conv.state = "MAIN_MENU"
            conv.draft_json = "{}"
    if conv is None:
        conv = WhatsAppConversation(
            contact_id=contact.id,
            state="START",
            language=contact.preferred_language or "en",
            draft_json="{}",
            last_inbound_at=now,
            expires_at=now + timedelta(hours=24),
        )
        db.add(conv)
        db.flush()
    else:
        conv.last_inbound_at = now
        conv.expires_at = now + timedelta(hours=24)
    return conv


def _format_grievance_status(g: Grievance) -> str:
    return (
        f"📋 *{g.reference_number}*\n"
        f"• Category: {g.category.name if g.category else 'Pending'}\n"
        f"• Department: {g.department.name if g.department else 'Pending Review'}\n"
        f"• Status: *{g.status}*\n"
        f"• SLA Risk: {g.sla_risk_level}\n"
        f"• Next Step: {'Under mandatory human review.' if g.status == 'AWAITING_REVIEW' else 'Department officer is processing your grievance.'}"
    )


def handle_inbound_message(
    db: Session,
    *,
    parsed: ParsedInboundMessage,
    raw_media_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Process one parsed WhatsApp message through the persistent state machine and 8-agent backend."""
    contact, citizen = get_or_create_contact_and_user(db, parsed.from_wa_id, parsed.profile_name)
    conv = get_or_create_conversation(db, contact)

    # Record inbound message (idempotent on wa_message_id)
    if parsed.wa_message_id:
        existing_msg = db.scalar(select(WhatsAppMessage).where(WhatsAppMessage.wa_message_id == parsed.wa_message_id))
        if existing_msg is not None:
            return {"duplicate": True, "reply": "", "stage": conv.state, "contact": contact, "conversation": conv}

    in_msg = WhatsAppMessage(
        conversation_id=conv.id,
        contact_id=contact.id,
        wa_message_id=parsed.wa_message_id or None,
        direction="INBOUND",
        message_type=parsed.message_type,
        body=parsed.text or parsed.location_name or f"[{parsed.message_type}]",
        delivery_status="RECEIVED",
    )
    db.add(in_msg)
    db.flush()

    text = (parsed.text or "").strip()
    lower = text.lower()
    lang = contact.preferred_language or conv.language or "en"
    draft_data: dict[str, Any] = json.loads(conv.draft_json or "{}") if conv.draft_json else {}

    def _finish(reply: str, *, stage: str | None = None, grievance: Grievance | None = None, extra: dict | None = None) -> dict[str, Any]:
        if stage:
            conv.state = stage
        out_msg = WhatsAppMessage(
            conversation_id=conv.id,
            contact_id=contact.id,
            direction="OUTBOUND",
            message_type="text",
            body=reply,
            delivery_status="SENT",
        )
        db.add(out_msg)
        db.flush()
        res: dict[str, Any] = {
            "duplicate": False,
            "reply": reply,
            "stage": conv.state,
            "contact_id": contact.id,
            "conversation_id": conv.id,
            "outbound_message_id": out_msg.id,
        }
        if grievance:
            res["grievance"] = {
                "id": grievance.id,
                "reference_number": grievance.reference_number,
                "status": grievance.status,
                "department_name": grievance.department.name if grievance.department else None,
            }
        if extra:
            res.update(extra)
        return res

    # Handle Audio transcription -> feed into text
    if parsed.message_type == "audio" and parsed.media_id:
        media_res = process_whatsapp_media(
            db,
            meta_media_id=parsed.media_id,
            message_id=in_msg.id,
            filename=parsed.filename,
            mime_type=parsed.mime_type,
            is_audio=True,
            language_hint=lang,
            raw_bytes_override=raw_media_bytes,
        )
        if not media_res.get("ok"):
            return _finish(f"⚠️ Audio error: {media_res.get('error')}")
        if not media_res.get("transcript"):
            return _finish("🎙️ Audio received, but transcription was unavailable. Please type your complaint briefly.")
        text = media_res["transcript"].strip()
        lower = text.lower()

    # Handle Image / Document attachment
    if parsed.message_type in {"image", "document"} and parsed.media_id:
        target_gid = conv.active_grievance_id
        if not target_gid:
            latest = db.scalar(select(Grievance).where(Grievance.citizen_id == citizen.id).order_by(Grievance.created_at.desc()))
            target_gid = latest.id if latest else None
        media_res = process_whatsapp_media(
            db,
            meta_media_id=parsed.media_id,
            message_id=in_msg.id,
            grievance_id=target_gid,
            filename=parsed.filename,
            mime_type=parsed.mime_type,
            is_audio=False,
            raw_bytes_override=raw_media_bytes,
        )
        if not media_res.get("ok"):
            return _finish(f"⚠️ Evidence upload rejected: {media_res.get('error')}")
        if target_gid and not text:
            return _finish(
                f"📎 Evidence *{media_res['filename']}* saved securely and linked to your grievance.",
                stage="MAIN_MENU",
            )
        if not text:
            draft_data["evidence_note"] = f"Attached {media_res['filename']}"
            conv.draft_json = json.dumps(draft_data)
            return _finish(
                f"📎 File *{media_res['filename']}* stored. Now describe your complaint or confirm your pending draft.",
            )

    # Handle Location message when collecting location or drafting
    if parsed.message_type == "location":
        loc_str = parsed.location_name or f"Lat {parsed.latitude}, Lng {parsed.longitude}"
        if conv.state == "LOCATION_COLLECTION" or draft_data.get("original_text"):
            draft_data["village_ward"] = loc_str[:120]
            conv.draft_json = json.dumps(draft_data)
            return _finish(f"📍 Location saved: *{loc_str}*. Reply *YES* to confirm submission or add more details.")
        return _finish(f"📍 Location noted: *{loc_str}*. Please describe the grievance at this location.")

    # Cancel / Reset commands
    if lower in CANCEL_TOKENS or parsed.interactive_id == "cancel" or (conv.state == "CITIZEN_CONFIRMATION" and lower == "3"):
        conv.draft_json = "{}"
        return _finish("❎ Cancelled. Your pending draft was cleared.\n\n" + _menu_text(lang), stage="MAIN_MENU")

    # Welcome / Language Selection
    if lower in WELCOME_TOKENS or (conv.state == "START" and not text):
        return _finish(WELCOME_PROMPT, stage="LANGUAGE_SELECTION")

    # Help / Main Menu
    if not text or lower in MENU_TOKENS or parsed.interactive_id == "main_menu":
        return _finish(_menu_text(lang), stage="MAIN_MENU")

    # Language selection state or Change Language (option 6)
    if (conv.state != "CITIZEN_CONFIRMATION" and (lower == "6" or lower.startswith("change language"))) or parsed.interactive_id == "change_language":
        return _finish(WELCOME_PROMPT, stage="LANGUAGE_SELECTION")
    if conv.state == "LANGUAGE_SELECTION" and lower in LANG_MAP:
        new_lang = LANG_MAP[lower]
        contact.preferred_language = new_lang
        conv.language = new_lang
        profile = db.scalar(select(CitizenProfile).where(CitizenProfile.user_id == citizen.id))
        if profile:
            profile.preferred_language = new_lang
        return _finish(_menu_text(new_lang), stage="MAIN_MENU")

    # Explicit Confirmation Gate (only create Grievance after 1 / CONFIRM / YES)
    if conv.state == "CITIZEN_CONFIRMATION":
        if lower in EDIT_TOKENS:
            return _finish(
                "✏️ Please type the updated complaint description (including location and duration) or *CANCEL*.",
                stage="COMPLAINT_DESCRIPTION",
            )
        if lower in CONFIRM_TOKENS and draft_data.get("ready_to_confirm"):
            idem_hash = hashlib.sha256(json.dumps(draft_data, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]
            idem_key = f"wa-confirm:{conv.id}:{idem_hash}"
            try:
                g = submit_grievance(
                    db,
                    citizen=citizen,
                    draft=draft_data,
                    district=draft_data.get("district") or "Nanded",
                    taluka=draft_data.get("taluka") or "Nanded",
                    village_ward=draft_data.get("village_ward") or "Ward 12",
                    landmark=draft_data.get("landmark") or "Via WhatsApp",
                    priority=draft_data.get("priority") or "Medium",
                    idempotency_key=idem_key,
                    submission_channel="WHATSAPP",
                    whatsapp_conversation_id=conv.id,
                    duration_text=draft_data.get("duration_text") or "",
                )
                conv.active_grievance_id = g.id
                conv.draft_json = "{}"
                audit(
                    db,
                    actor="AI_SYSTEM",
                    actor_role="AI_SYSTEM",
                    action="WHATSAPP_GRIEVANCE_SUBMITTED",
                    explanation=f"Citizen confirmed WhatsApp summary for {g.reference_number}.",
                    grievance_id=g.id,
                    agent_name="ACTION",
                    policy_rule=g.policy_status,
                    tool_result=g.status,
                )
                db.commit()
            except Exception:
                db.rollback()
                return _finish(
                    "⚠️ Your complaint could not be registered due to a temporary database error. "
                    "It has NOT been submitted yet. Please reply *1* (CONFIRM) to retry safely.",
                    stage="CITIZEN_CONFIRMATION",
                )
            return _finish(
                "Your complaint has been successfully registered.\n\n"
                f"Grievance ID: *{g.reference_number}*\n"
                f"Category: {g.category.name if g.category else 'General Grievance'}\n"
                "Status: Submitted\n\n"
                "You can track your complaint using this grievance ID.",
                stage="MAIN_MENU",
                grievance=g,
            )

    # Menu Options 1..5 (when in MAIN_MENU or START)
    if lower in {"1", "new complaint"} or parsed.interactive_id == "register_complaint":
        conv.draft_json = "{}"
        return _finish(
            "Please describe your complaint, including the *exact location/locality* and *how long* the issue has been occurring.\n"
            "(e.g. _Irregular water supply in Ward 12 near Gandhi Chowk for 4 days._)\n\n"
            "You can also send a photo, document, or voice note. Type *CANCEL* anytime.",
            stage="COMPLAINT_DESCRIPTION",
        )
    if lower == "2" or parsed.interactive_id == "track_complaint":
        return _finish("🔍 Reply with *TRACK GRV-2026-XXXXXX* (e.g. `TRACK GRV-2026-001001`).", stage="TRACKING_INPUT")
    if lower == "3" or lower in {"status", "my complaints"} or parsed.interactive_id == "my_complaints":
        mine = db.scalars(select(Grievance).where(Grievance.citizen_id == citizen.id).order_by(Grievance.created_at.desc()).limit(5)).all()
        if not mine:
            return _finish("You have not filed any grievances from this account yet.", stage="MAIN_MENU")
        summary = "\n\n".join(_format_grievance_status(g) for g in mine)
        return _finish(f"📑 *Your Complaint History:*\n\n{summary}", stage="MAIN_MENU")
    if lower == "4" or parsed.interactive_id == "upload_evidence":
        return _finish("📎 Send an image, video, or PDF document now to attach it to your latest grievance.", stage="EVIDENCE_UPLOAD")
    if lower in {"5", "human support"} or "talk to officer" in lower or "human" in lower or parsed.interactive_id == "talk_officer":
        latest = db.scalar(select(Grievance).where(Grievance.citizen_id == citizen.id).order_by(Grievance.created_at.desc()))
        if latest:
            latest.status = "AWAITING_REVIEW"
            latest.policy_status = "HUMAN_REVIEW_REQUIRED"
            audit(db, actor=citizen.id, actor_role="CITIZEN", action="WHATSAPP_OFFICER_REQUESTED", explanation="Citizen requested human officer review via WhatsApp.", grievance_id=latest.id)
        return _finish("👤 Human officer support requested. An authorized department officer will review your case.", stage="MAIN_MENU")

    # TRACK <REFERENCE> with strict ownership verification
    track_match = re.match(r"^(?:track|status)\s+(grv-\d{4}-\d+)$", lower)
    if track_match:
        ref = track_match.group(1).upper()
        g = db.scalar(select(Grievance).where(Grievance.reference_number == ref))
        if g is None or g.citizen_id != citizen.id:
            return _finish(
                f"❌ No accessible grievance found for *{ref}* under your verified WhatsApp number.",
                stage="MAIN_MENU",
            )
        return _finish(_format_grievance_status(g), stage="MAIN_MENU", grievance=g)

    # DISPUTE <REFERENCE> <REASON>
    dispute_match = re.match(r"^(?:dispute|reopen)\s+(grv-\d{4}-\d+)\s+(.+)$", text, flags=re.IGNORECASE)
    if dispute_match:
        ref = dispute_match.group(1).upper()
        reason = dispute_match.group(2).strip()
        g = db.scalar(select(Grievance).where(Grievance.reference_number == ref))
        if g is None or g.citizen_id != citizen.id:
            return _finish(f"❌ Grievance *{ref}* not found under your account.", stage="MAIN_MENU")
        if g.status in {"RESOLVED", "RESOLUTION_PROPOSED", "ACTION_IN_PROGRESS"}:
            change_status(db, g, "REOPENED", citizen, f"Citizen disputed via WhatsApp: {reason}")
            escalate_grievance_once(db, grievance=g, trigger_key=f"wa-dispute:{g.id}:{g.updated_at}", trigger_type="DISPUTE", reason=reason)
            return _finish(f"🔄 *{ref}* has been reopened and escalated for review.", stage="MAIN_MENU", grievance=g)
        return _finish(f"ℹ️ *{ref}* is currently *{g.status}* and already active.", stage="MAIN_MENU", grievance=g)

    # Natural-language complaint / Location / Duration collection -> run 8-agent LangGraph draft pipeline
    profile = db.scalar(select(CitizenProfile).where(CitizenProfile.user_id == citizen.id))
    district = profile.district if profile and profile.district else "Nanded"
    default_ward = profile.village_ward if profile and profile.village_ward else "Ward 12"

    if conv.state == "LOCATION_COLLECTION":
        draft_data["village_ward"] = text[:120]
    elif conv.state == "DURATION_COLLECTION":
        draft_data["duration_text"] = text[:120]
    else:
        draft_data["raw_description"] = text
        loc_match = re.search(r"(?:ward\s*\d+|near\s+[^,.\n]+|at\s+[^,.\n]+|in\s+[A-Z][^,.\n]+)", text, flags=re.IGNORECASE)
        if loc_match and not draft_data.get("village_ward"):
            draft_data["village_ward"] = loc_match.group(0)[:120]
        dur_match = re.search(r"(\d+\s*(?:day|days|week|weeks|month|months|hour|hours|दिवस|दिन|आठवडे|महिने))", text, flags=re.IGNORECASE)
        if dur_match and not draft_data.get("duration_text"):
            draft_data["duration_text"] = dur_match.group(1)

    ward = draft_data.get("village_ward") or default_ward
    duration_str = draft_data.get("duration_text") or "Not specified"
    combined_desc = draft_data.get("raw_description") or text

    draft = build_draft(
        db,
        text=combined_desc,
        language=None,
        district=district,
        taluka=district,
        village_ward=ward,
        landmark="Submitted via WhatsApp",
        category_id=None,
    )
    draft["district"] = district
    draft["taluka"] = district
    draft["village_ward"] = ward
    draft["landmark"] = "Submitted via WhatsApp"
    draft["raw_description"] = combined_desc
    draft["duration_text"] = duration_str
    conv.draft_json = json.dumps(draft, default=str)

    if not draft.get("ready_to_confirm"):
        missing = ", ".join(draft.get("missing_fields") or ["more details"])
        return _finish(
            f"📝 I started your draft, but please provide: *{missing}*.\nReply with the missing details or *CANCEL*.",
            stage="COMPLAINT_DESCRIPTION",
            extra={"draft": draft},
        )

    sensitive_note = "\n⚠️ *Sensitive / Identity-Protected:* Held for mandatory human review." if draft.get("is_sensitive") else ""
    reply = (
        "Please verify your complaint:\n\n"
        f"Category: {draft.get('category_name') or 'Human Review'}\n"
        f"Description: {combined_desc}\n"
        f"Location: {ward}, {district}\n"
        f"Duration: {duration_str}"
        f"{sensitive_note}\n\n"
        "Reply:\n\n"
        "1. CONFIRM\n"
        "2. EDIT\n"
        "3. CANCEL"
    )
    return _finish(reply, stage="CITIZEN_CONFIRMATION", extra={"draft": draft})
