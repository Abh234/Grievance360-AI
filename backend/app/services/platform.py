import json
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AgentTrace,
    AiDecision,
    Assignment,
    AuditLog,
    Department,
    Dispute,
    Escalation,
    Grievance,
    GrievanceCategory,
    GrievanceLocation,
    GrievanceTask,
    Notification,
    Officer,
    StatusHistory,
    User,
)
from app.orchestration.graph import run_draft_pipeline, run_submission_pipeline
from app.services.extensions import compute_holistic_priority
from app.services.rag import retrieve_similar_cases
from app.services.security_guard import scan_for_prompt_injection

OPEN_STATUSES = {
    "SUBMITTED",
    "AI_ANALYSIS",
    "AWAITING_REVIEW",
    "ASSIGNED",
    "UNDER_INVESTIGATION",
    "ACTION_IN_PROGRESS",
    "RESOLUTION_PROPOSED",
    "DISPUTED",
    "REOPENED",
    "ESCALATED",
}
PROGRESS_STATUSES = {"UNDER_INVESTIGATION", "ACTION_IN_PROGRESS", "ASSIGNED", "AI_ANALYSIS"}
ALLOWED_TRANSITIONS = {
    "SUBMITTED": {"AI_ANALYSIS", "AWAITING_REVIEW", "ASSIGNED", "ESCALATED"},
    "AI_ANALYSIS": {"AWAITING_REVIEW", "ASSIGNED", "ESCALATED"},
    "AWAITING_REVIEW": {"ASSIGNED", "ESCALATED", "UNDER_INVESTIGATION", "ACTION_IN_PROGRESS", "RESOLUTION_PROPOSED"},
    "ASSIGNED": {"UNDER_INVESTIGATION", "ACTION_IN_PROGRESS", "RESOLUTION_PROPOSED", "RESOLVED", "ESCALATED", "AWAITING_REVIEW"},
    "UNDER_INVESTIGATION": {"ACTION_IN_PROGRESS", "RESOLUTION_PROPOSED", "RESOLVED", "ESCALATED"},
    "ACTION_IN_PROGRESS": {"RESOLUTION_PROPOSED", "RESOLVED", "ESCALATED", "UNDER_INVESTIGATION"},
    "RESOLUTION_PROPOSED": {"RESOLVED", "DISPUTED", "REOPENED", "ACTION_IN_PROGRESS", "UNDER_INVESTIGATION"},
    "RESOLVED": {"DISPUTED", "REOPENED", "UNDER_INVESTIGATION", "ACTION_IN_PROGRESS", "ESCALATED"},
    "DISPUTED": {"REOPENED", "ESCALATED", "UNDER_INVESTIGATION"},
    "REOPENED": {"UNDER_INVESTIGATION", "ACTION_IN_PROGRESS", "RESOLUTION_PROPOSED", "ESCALATED", "ASSIGNED"},
    "ESCALATED": {"UNDER_INVESTIGATION", "ASSIGNED", "ACTION_IN_PROGRESS", "RESOLUTION_PROPOSED"},
}

MARATHI_HINTS = ("आहे", "नाही", "पाणी", "रस्ता", "तक्रार", "कृपया")
HINDI_HINTS = ("है", "नहीं", "पानी", "सड़क", "शिकायत", "कृपया")
CATEGORY_KEYWORDS = [
    ("C017", ("women safety", "harassment", "eve teasing", "stalking", "महिला सुरक्षा", "छळ", "छेड़छाड़")),
    ("C018", ("child safety", "child protection", "child labour", "minor", "बाल संरक्षण", "मुलांची सुरक्षा")),
    ("C026", ("threat", "public safety", "violence", "attack", "assault", "धमकी", "सुरक्षा धोका", "खतरा")),
    ("C010", ("exposed wire", "electrical hazard", "live wire", "shock", "short circuit", "खुली तार", "वीज धोका")),
    ("C030", ("confidential medical", "medical privacy", "hiv", "mental health", "गोपनीय आरोग्य")),
    ("C003", ("pipeline", "pipe leak", "tap leak", "water leak", "पाणी गळती", "नल लीक", "पाइपलाइन")),
    ("C005", ("water quality", "dirty water", "contaminated water", "smelly water", "अस्वच्छ पाणी", "गंदा पानी")),
    ("C004", ("irregular water", "no water", "water supply", "water shortage", "पाणीपुरवठा", "पाणी येत नाही", "पानी नहीं")),
    ("C001", ("pothole", "damaged road", "broken road", "road repair", "खड्डे", "रस्ता खराब", "सड़क खराब")),
    ("C002", ("footpath", "sidewalk", "pavement", "पदपथ", "फुटपाथ")),
    ("C008", ("blocked drain", "drainage", "sewer", "waterlogging", "नाली बंद", "गटार", "नाला")),
    ("C006", ("garbage", "waste collection", "trash", "dustbin", "कचरा उचल", "कचरा")),
    ("C007", ("open dumping", "litter", "illegal dumping", "उघड्यावर कचरा")),
    ("C009", ("streetlight", "street light", "lamp post", "power outage", "electricity", "light", "वीज", "बिजली", "स्ट्रीट लाइट")),
    ("C012", ("unsafe public sanitation", "dirty toilet", "public toilet", "अस्वच्छ शौचालय")),
    ("C011", ("hospital", "health centre", "clinic", "medicine", "doctor", "आरोग्य", "अस्पताल")),
    ("C013", ("certificate", "income certificate", "caste certificate", "record delay", "दाखला", "प्रमाणपत्र")),
    ("C014", ("land record", "7/12", "satbara", "mutation", "सातबारा", "जमीन नोंद", "खसरा")),
    ("C015", ("gram panchayat", "panchayat", "sarpanch", "ग्रामपंचायत", "पंचायत")),
    ("C016", ("park", "garden", "playground", "public space", "उद्यान", "बगीचा")),
    ("C019", ("welfare scheme", "pension", "scholarship", "subsidy", "निवृत्ती", "पेंशन", "योजना")),
    ("C020", ("school", "teacher", "classroom", "education", "शाळा", "विद्यालय", "स्कूल")),
    ("C021", ("bus stop", "bus", "transport", "auto", "बस", "वाहतूक", "परिवहन")),
    ("C022", ("agricultural", "farming", "crop", "seed", "fertilizer", "शेती", "पीक", "कृषि")),
    ("C023", ("irrigation", "canal", "dam", "पाटबंधारे", "कालवा", "सिंचाई", "नहर")),
    ("C024", ("veterinary", "cattle", "livestock", "animal", "पशुवैद्यकीय", "जनावर", "पशु")),
    ("C025", ("ration", "pds", "fair price shop", "रेशन", "राशन")),
    ("C027", ("flood", "storm", "cyclone", "landslide", "पूर", "वादळ", "बाढ़", "तूफान")),
    ("C028", ("wrong department", "misrouted", "चुकीचा विभाग")),
    ("C029", ("repeated", "unresolved", "reopen", "पुन्हा पुन्हा", "सुटले नाही")),
]


def audit(
    db: Session,
    *,
    actor: str,
    actor_role: str,
    action: str,
    explanation: str = "",
    grievance_id: str | None = None,
    agent_name: str | None = None,
    model_name: str | None = None,
    confidence: float | None = None,
    policy_rule: str = "",
    tool_result: str = "",
    workflow_id: str | None = None,
) -> None:
    db.add(
        AuditLog(
            actor=actor,
            actor_role=actor_role,
            action=action,
            explanation=explanation[:500],
            grievance_id=grievance_id,
            agent_name=agent_name,
            model_name=model_name,
            confidence=confidence,
            policy_rule=policy_rule,
            tool_result=tool_result[:500],
            workflow_id=workflow_id,
        )
    )


def notify(
    db: Session,
    *,
    user_id: str,
    template: str,
    title: str,
    body: str,
    grievance_id: str | None = None,
) -> None:
    from app.core.config import settings

    for channel in ("IN_APP", "EMAIL_MOCK", "WHATSAPP_MOCK"):
        status = "SENT" if channel == "IN_APP" else "SIMULATED"
        if channel == "EMAIL_MOCK" and settings.smtp_host.strip():
            recipient = db.get(User, user_id)
            if recipient and recipient.email:
                try:
                    import smtplib
                    from email.message import EmailMessage

                    msg = EmailMessage()
                    msg["Subject"] = title
                    msg["From"] = settings.smtp_from
                    msg["To"] = recipient.email
                    msg.set_content(body)
                    with smtplib.SMTP(settings.smtp_host.strip(), settings.smtp_port, timeout=3) as srv:
                        if settings.smtp_user.strip():
                            srv.starttls()
                            srv.login(settings.smtp_user.strip(), settings.smtp_password)
                        srv.send_message(msg)
                    status = "DELIVERED_SMTP"
                except Exception:
                    status = "SIMULATED"
        if channel == "WHATSAPP_MOCK" and settings.whatsapp_enabled and settings.whatsapp_configured:
            from app.integrations.whatsapp.client import whatsapp_client
            from app.integrations.whatsapp.templates import within_24h_window
            from app.models import WhatsAppContact, WhatsAppConversation

            wa_contact = db.scalar(select(WhatsAppContact).where(WhatsAppContact.user_id == user_id))
            if wa_contact:
                wa_conv = db.scalar(select(WhatsAppConversation).where(WhatsAppConversation.contact_id == wa_contact.id))
                if within_24h_window(wa_conv):
                    res = whatsapp_client.send_text(to_phone=wa_contact.phone_e164, body=f"{title}\n{body}")
                else:
                    res = whatsapp_client.send_template(
                        to_phone=wa_contact.phone_e164,
                        template_name="status_updated",
                        params=[title, template, body[:120]],
                    )
                if res.get("status") == "SENT":
                    status = "ACCEPTED_BY_META"
        db.add(
            Notification(
                user_id=user_id,
                grievance_id=grievance_id,
                channel=channel,
                template=template,
                title=title,
                body=body,
                delivery_status=status,
            )
        )


def add_history(db: Session, grievance: Grievance, to_status: str, actor_id: str, actor_role: str, remarks: str) -> None:
    db.add(
        StatusHistory(
            grievance_id=grievance.id,
            from_status=grievance.status if grievance.status != to_status else None,
            to_status=to_status,
            actor_id=actor_id,
            actor_role=actor_role,
            remarks=remarks,
        )
    )


def next_reference(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"GRV-{year}-"
    count = db.scalar(select(func.count()).select_from(Grievance).where(Grievance.reference_number.like(f"{prefix}%"))) or 0
    return f"{prefix}{count + 1001:06d}"


def detect_language(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        if any(token in text for token in MARATHI_HINTS) and not any(token in text for token in ("है", "नहीं", "सड़क")):
            return "mr"
        if any(token in text for token in HINDI_HINTS):
            return "hi"
        return "mr"
    return "en"


def classify_text(text: str) -> tuple[str, float, str]:
    lowered = text.lower()
    for code, words in CATEGORY_KEYWORDS:
        if any(word in lowered or word in text for word in words):
            return code, 0.86, f"Matched complaint text to official category {code} from grievance_category_master.csv."
    return "", 0.42, "No confident category match. A human reviewer should confirm the category."


def build_draft(db: Session, *, text: str, language: str | None, district: str, taluka: str, village_ward: str, landmark: str, category_id: str | None) -> dict:
    state = run_draft_pipeline(
        db,
        text=text,
        language=language,
        district=district,
        taluka=taluka,
        village_ward=village_ward,
        landmark=landmark,
        category_id=category_id,
    )
    intake = state.get("intake") or {}
    cls = state.get("classification") or {}
    pol = state.get("policy") or {}
    pred = state.get("predictive") or {}
    missing = list(intake.get("missing_fields") or [])
    if not cls.get("category_id"):
        if "Complaint category" not in missing:
            missing.append("Complaint category")
    sensitive = bool(pol.get("is_sensitive"))
    hide_identity = bool(pol.get("hide_identity"))
    detected = intake.get("detected_language") or language or "en"
    return {
        "workflow_id": state.get("workflow_id"),
        "original_text": intake.get("original_text") or text.strip(),
        "original_language": detected,
        "detected_language": detected,
        "translated_text": intake.get("translated_text") or text.strip(),
        "summary": intake.get("summary") or "",
        "category_id": cls.get("category_id"),
        "category_name": cls.get("category_name"),
        "category_code": cls.get("category_code"),
        "subcategory": cls.get("subcategory"),
        "department_id": cls.get("department_id"),
        "department_name": cls.get("department_name"),
        "is_sensitive": sensitive,
        "hide_identity": hide_identity,
        "confidence": float(cls.get("confidence") or 0.0),
        "explanation": cls.get("explanation") or "",
        "policy_rule": pol.get("policy_rule") or "ROUTINE_ROUTING_ALLOWED",
        "missing_information": missing,
        "missing_fields": missing,
        "clarification_questions": intake.get("clarification_questions") or [],
        "similar_cases": state.get("rag_evidence") or [],
        "duplicates": state.get("duplicates") or [],
        "sla_risk": pred,
        "sentiment": cls.get("sentiment") or "Concerned",
        "priority": "High" if sensitive else (cls.get("urgency") or "Medium"),
        "ready_to_confirm": len(missing) == 0,
        "notice": "This is a draft only. Nothing is submitted until you confirm.",
    }


def submit_grievance(
    db: Session,
    *,
    citizen: User,
    draft: dict,
    district: str,
    taluka: str,
    village_ward: str,
    landmark: str,
    priority: str,
    idempotency_key: str | None = None,
    affected_population: str = "street",
    extra_fields: dict | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    is_anonymous: bool = False,
    submission_channel: str = "WEB_PORTAL",
    whatsapp_conversation_id: str | None = None,
    duration_text: str = "",
) -> Grievance:
    # Extension 05: offline retry idempotency — same key returns the existing grievance!
    if idempotency_key:
        existing = db.scalar(select(Grievance).where(Grievance.idempotency_key == idempotency_key))
        if existing is not None:
            return existing

    if not draft["ready_to_confirm"]:
        raise ValueError("Complete the missing information before confirmation.")
    category = db.get(GrievanceCategory, draft["category_id"]) if draft["category_id"] else None
    if category is None:
        raise ValueError("Select a category before confirmation.")
    sensitive = bool(category.is_sensitive or category.hide_identity)
    confidence = float(draft["confidence"])

    # Extension 02: Scan complaint text for adversarial / prompt-injection attempts
    inj = scan_for_prompt_injection(draft["original_text"], source="complaint")

    # Core PS Responsible AI Rule 02: holistic priority score
    h_score, h_label, sev_score = compute_holistic_priority(
        is_sensitive=sensitive,
        urgency=priority,
        affected_population=affected_population,
    )
    now = datetime.now(timezone.utc)
    req_dyn = json.loads(category.required_fields_json or "[]")
    ext_data = extra_fields or {}
    missing_dyn = [f for f in req_dyn if not str(ext_data.get(f, "")).strip()]

    import hashlib
    anon_plain_token = None
    anon_hash = None
    if is_anonymous:
        anon_plain_token = f"ANON-{secrets.token_hex(4).upper()}"
        anon_hash = hashlib.sha256(anon_plain_token.encode("utf-8")).hexdigest()

    grievance = Grievance(
        reference_number=next_reference(db),
        citizen_id=citizen.id,
        category_id=category.id,
        department_id=category.department_id,
        assigned_officer_id=None,
        original_text=inj.sanitized_text or draft["original_text"],
        original_language=draft["original_language"],
        translated_text=draft["translated_text"],
        status="SUBMITTED",
        priority="High" if sensitive else h_label,
        sentiment=draft.get("sentiment") or ("Urgent" if sensitive else "Concerned"),
        holistic_priority_score=h_score,
        affected_population=affected_population,
        severity_score=sev_score,
        extra_fields_json=json.dumps(ext_data),
        missing_dynamic_fields_json=json.dumps(missing_dyn),
        idempotency_key=idempotency_key,
        prompt_injection_flagged=inj.flagged,
        prompt_injection_reason=inj.reason,
        is_sensitive=bool(category.is_sensitive),
        hide_identity=bool(category.hide_identity or is_anonymous),
        is_anonymous=bool(is_anonymous),
        verified_genuine_anon=bool(is_anonymous and citizen.is_verified),
        anon_token_hash=anon_hash,
        policy_status="PENDING",
        ai_confidence=confidence,
        sla_deadline=now + timedelta(hours=category.default_sla_hours),
        sla_risk_level="HIGH" if sensitive else "LOW",
        submission_channel=submission_channel,
        whatsapp_conversation_id=whatsapp_conversation_id,
        duration_text=duration_text,
    )
    db.add(grievance)
    db.flush()
    if anon_plain_token:
        grievance._anon_tracking_code = anon_plain_token  # transient, returned once to submitter only

    if inj.flagged:
        audit(
            db,
            actor="AI_SYSTEM",
            actor_role="AI_SYSTEM",
            agent_name="SECURITY_GUARD",
            action="PROMPT_INJECTION_BLOCKED",
            grievance_id=grievance.id,
            policy_rule="UNTRUSTED_INPUT_ISOLATION",
            explanation=f"{inj.reason} Genuine complaint preserved; blocked actions: {', '.join(inj.blocked_actions)}.",
            tool_result=f"risk={inj.risk_level}, rules={','.join(inj.matched_rules)}",
        )
    db.add(
        GrievanceLocation(
            grievance_id=grievance.id,
            district=district,
            taluka=taluka,
            village_ward=village_ward,
            address_landmark=landmark,
            latitude=latitude,
            longitude=longitude,
        )
    )
    db.flush()

    run_submission_pipeline(
        db,
        grievance=grievance,
        notify_fn=notify,
        text=draft["original_text"],
        language=draft["original_language"],
        district=district,
        taluka=taluka,
        village_ward=village_ward,
        landmark=landmark,
        category_id=category.id,
        priority=priority,
    )

    db.add(
        StatusHistory(
            grievance_id=grievance.id,
            from_status=None,
            to_status=grievance.status,
            actor_id=citizen.id,
            actor_role="CITIZEN",
            remarks="Citizen confirmed the draft and submitted the grievance.",
        )
    )
    notify(
        db,
        user_id=citizen.id,
        grievance_id=grievance.id,
        template="COMPLAINT_SUBMITTED",
        title=f"Complaint {grievance.reference_number} submitted",
        body=f"Your grievance is {grievance.status.replace('_', ' ').lower()}. Keep this reference to track it.",
    )
    return grievance


def mask_citizen(grievance: Grievance, viewer: User) -> tuple[str, str | None]:
    # TRUE ZERO-EXPOSURE ANONYMITY: hidden from EVERYONE — even SUPER ADMIN & OFFICERS!
    if getattr(grievance, "is_anonymous", False):
        if viewer.id == grievance.citizen_id:
            return "You (Anonymous — Hidden from Admin & Officers)", None
        badge = "Anonymous Citizen (Verified Genuine)" if getattr(grievance, "verified_genuine_anon", False) else "Anonymous Citizen"
        return badge, None
    if grievance.hide_identity and viewer.role != "ADMIN" and viewer.id != grievance.citizen_id:
        return "Protected identity", None
    return grievance.citizen.full_name, grievance.citizen.mobile


def can_view(grievance: Grievance, viewer: User, db: Session) -> bool:
    if viewer.role == "ADMIN":
        return True
    if viewer.role == "CITIZEN":
        return grievance.citizen_id == viewer.id
    if viewer.role == "OFFICER":
        officer = db.scalar(select(Officer).where(Officer.user_id == viewer.id))
        if officer is None:
            return False
        return grievance.department_id == officer.department_id or grievance.assigned_officer_id == viewer.id or grievance.status == "AWAITING_REVIEW"
    return False


def change_status(db: Session, grievance: Grievance, to_status: str, actor: User, remarks: str) -> None:
    if grievance.is_sensitive and to_status == "RESOLVED" and not grievance.human_reviewed:
        raise ValueError("Sensitive grievances cannot be closed before human review.")
    if to_status == "RESOLVED" and actor.role == "AI_SYSTEM":
        raise ValueError("AI cannot close a grievance.")
    if to_status == "RESOLVED":
        incomplete_tasks = db.scalars(
            select(GrievanceTask).where(
                GrievanceTask.grievance_id == grievance.id,
                GrievanceTask.is_required == True,  # noqa: E712
                GrievanceTask.status != "COMPLETED",
            )
        ).all()
        if incomplete_tasks:
            codes = ", ".join(t.task_code for t in incomplete_tasks)
            raise ValueError(f"Cannot resolve grievance while required linked tasks are incomplete: {codes}.")
    allowed = ALLOWED_TRANSITIONS.get(grievance.status, set())
    if to_status not in allowed:
        raise ValueError(f"Cannot move from {grievance.status} to {to_status}.")
    add_history(db, grievance, to_status, actor.id, actor.role, remarks)
    grievance.status = to_status
    grievance.updated_at = datetime.now(timezone.utc)
    if to_status == "ESCALATED":
        db.add(Escalation(grievance_id=grievance.id, level=1, reason=remarks or "Escalated by reviewer", recommended_by=actor.id, status="OPEN"))
        grievance.sla_risk_level = "HIGH"
    notify(
        db,
        user_id=grievance.citizen_id,
        grievance_id=grievance.id,
        template="STATUS_UPDATED" if to_status != "ESCALATED" else "ESCALATION",
        title=f"{grievance.reference_number} is now {to_status.replace('_', ' ').title()}",
        body=remarks or "The department updated your grievance.",
    )


def sla_risk(grievance: Grievance) -> str:
    if grievance.status == "RESOLVED":
        return "NONE"
    if grievance.sla_deadline is None:
        return grievance.sla_risk_level
    now = datetime.now(timezone.utc)
    deadline = grievance.sla_deadline
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    remaining = (deadline - now).total_seconds()
    if remaining < 0:
        return "BREACHED"
    if remaining < 24 * 3600:
        return "HIGH"
    if remaining < 72 * 3600:
        return "MEDIUM"
    return "LOW"


def department_name(db: Session, department_id: str | None) -> str | None:
    if not department_id:
        return None
    department = db.get(Department, department_id)
    return department.name if department else None
