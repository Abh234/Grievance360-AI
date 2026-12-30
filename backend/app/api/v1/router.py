import csv
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.security import create_access_token, hash_password, verify_password
from app.models import (
    AgentTrace,
    AiDecision,
    Assignment,
    Attachment,
    AuditLog,
    CitizenProfile,
    ContactMessage,
    Department,
    Dispute,
    Escalation,
    Feedback,
    Grievance,
    GrievanceCategory,
    HistoricalCase,
    IncidentGrievance,
    IncidentGroup,
    Notification,
    Officer,
    PolicyConfig,
    SlaRule,
    StatusHistory,
    User,
    WhatsAppConversation,
)
from app.schemas.dto import (
    AssignIn,
    CategoryIn,
    ContactIn,
    DepartmentIn,
    DisputeIn,
    DraftIn,
    FeedbackIn,
    IncidentReviewIn,
    LoginIn,
    OfficerCreateIn,
    OtpIn,
    PolicyUpdate,
    ProfileUpdate,
    RegisterIn,
    ReviewIn,
    SlaIn,
    StatusIn,
    SubmitIn,
    TrackIn,
    UserUpdate,
)
from app.services.dataset_importer import EXPECTED_HEADERS, import_hackfusion_datasets
from app.services.rag import retrieve_similar_cases
from app.services.platform import (
    OPEN_STATUSES,
    PROGRESS_STATUSES,
    audit,
    build_draft,
    can_view,
    change_status,
    mask_citizen,
    notify,
    sla_risk,
    submit_grievance,
)

router = APIRouter()
OFFICIAL_FILES = ("department_directory.csv", "grievance_category_master.csv", "mock_grievance_history.csv")


def user_payload(user: User, db: Session) -> dict:
    profile = db.scalar(select(CitizenProfile).where(CitizenProfile.user_id == user.id))
    officer = db.scalar(select(Officer).where(Officer.user_id == user.id))
    department = db.get(Department, officer.department_id) if officer and officer.department_id else None
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "mobile": user.mobile,
        "role": user.role,
        "is_verified": user.is_verified,
        "preferred_language": profile.preferred_language if profile else "en",
        "district": profile.district if profile else (officer.district if officer else ""),
        "taluka": profile.taluka if profile else (officer.taluka if officer else ""),
        "village_ward": profile.village_ward if profile else "",
        "designation": officer.designation if officer else None,
        "department_id": department.id if department else None,
        "department_name": department.name if department else None,
    }


def grievance_payload(grievance: Grievance, viewer: User, db: Session, detailed: bool = False) -> dict:
    name, mobile = mask_citizen(grievance, viewer)
    history = []
    if detailed:
        rows = db.scalars(select(StatusHistory).where(StatusHistory.grievance_id == grievance.id).order_by(StatusHistory.created_at.asc())).all()
        history = [
            {
                "id": row.id,
                "from_status": row.from_status,
                "to_status": row.to_status,
                "actor_role": row.actor_role,
                "remarks": row.remarks,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    attachments = []
    if detailed:
        a_rows = db.scalars(select(Attachment).where(Attachment.grievance_id == grievance.id).order_by(Attachment.created_at.desc())).all()
        attachments = [
            {
                "id": a.id,
                "filename": a.filename,
                "content_type": a.content_type,
                "size_bytes": a.size_bytes,
                "kind": a.kind,
                "created_at": a.created_at.isoformat(),
            }
            for a in a_rows
        ]
    ai_decisions = []
    similar_cases = []
    if detailed and viewer.role in {"OFFICER", "ADMIN"}:
        d_rows = db.scalars(select(AiDecision).where(AiDecision.grievance_id == grievance.id).order_by(AiDecision.created_at.desc())).all()
        ai_decisions = [
            {
                "id": d.id,
                "workflow_id": d.workflow_id,
                "agent_name": d.agent_name,
                "model_name": d.model_name,
                "confidence": d.confidence,
                "explanation": d.explanation,
                "policy_rule": d.policy_rule,
                "outcome": d.outcome,
                "created_at": d.created_at.isoformat(),
            }
            for d in d_rows
        ]
        similar_cases = retrieve_similar_cases(
            db,
            text=grievance.translated_text or grievance.original_text,
            category_code=grievance.category.code if grievance.category else None,
            district=grievance.location.district if grievance.location else None,
            top_k=3,
        )
    wa_conv = db.scalar(select(WhatsAppConversation).where(WhatsAppConversation.active_grievance_id == grievance.id))
    channel = getattr(grievance, "submission_channel", None) or ("WHATSAPP" if wa_conv is not None else "WEB_PORTAL")
    conv_id = getattr(grievance, "whatsapp_conversation_id", None) or (wa_conv.id if wa_conv else None)
    return {
        "id": grievance.id,
        "submission_channel": channel,
        "whatsapp_origin": channel == "WHATSAPP" or wa_conv is not None,
        "whatsapp_conversation_id": conv_id,
        "duration_text": getattr(grievance, "duration_text", ""),
        "reference_number": grievance.reference_number,
        "status": grievance.status,
        "priority": grievance.priority,
        "sentiment": getattr(grievance, "sentiment", "Concerned"),
        "holistic_priority_score": getattr(grievance, "holistic_priority_score", 0.5),
        "affected_population": getattr(grievance, "affected_population", "street"),
        "escalation_level": getattr(grievance, "escalation_level", 0),
        "needs_human_intervention": getattr(grievance, "needs_human_intervention", False),
        "prompt_injection_flagged": getattr(grievance, "prompt_injection_flagged", False),
        "prompt_injection_reason": getattr(grievance, "prompt_injection_reason", ""),
        "missing_dynamic_fields": json.loads(getattr(grievance, "missing_dynamic_fields_json", "[]") or "[]"),
        "extra_fields": json.loads(getattr(grievance, "extra_fields_json", "{}") or "{}"),
        "original_text": grievance.original_text,
        "original_language": grievance.original_language,
        "translated_text": grievance.translated_text,
        "category_name": grievance.category.name if grievance.category else None,
        "category_code": grievance.category.code if grievance.category else None,
        "department_name": grievance.department.name if grievance.department else None,
        "department_id": grievance.department_id,
        "citizen_name": name,
        "citizen_mobile": mobile,
        "is_sensitive": grievance.is_sensitive,
        "hide_identity": grievance.hide_identity,
        "is_anonymous": bool(getattr(grievance, "is_anonymous", False)),
        "verified_genuine_anon": bool(getattr(grievance, "verified_genuine_anon", False)),
        "policy_status": grievance.policy_status,
        "ai_confidence": grievance.ai_confidence,
        "human_reviewed": grievance.human_reviewed,
        "sla_deadline": grievance.sla_deadline.isoformat() if grievance.sla_deadline else None,
        "sla_risk_level": sla_risk(grievance),
        "is_demo": grievance.is_demo,
        "district": grievance.location.district if grievance.location else "",
        "taluka": grievance.location.taluka if grievance.location else "",
        "village_ward": grievance.location.village_ward if grievance.location else "",
        "landmark": grievance.location.address_landmark if grievance.location else "",
        "latitude": grievance.location.latitude if grievance.location else None,
        "longitude": grievance.location.longitude if grievance.location else None,
        "created_at": grievance.created_at.isoformat(),
        "updated_at": grievance.updated_at.isoformat() if grievance.updated_at else None,
        "timeline": history,
        "attachments": attachments,
        "ai_decisions": ai_decisions,
        "similar_cases": similar_cases,
    }


def scoped_grievances(db: Session, user: User):
    query = select(Grievance).options(selectinload(Grievance.category), selectinload(Grievance.department), selectinload(Grievance.location), selectinload(Grievance.citizen))
    if user.role == "CITIZEN":
        query = query.where(Grievance.citizen_id == user.id)
    elif user.role == "OFFICER":
        officer = db.scalar(select(Officer).where(Officer.user_id == user.id))
        if officer is None:
            query = query.where(Grievance.id == "__none__")
        else:
            query = query.where(or_(Grievance.department_id == officer.department_id, Grievance.assigned_officer_id == user.id, Grievance.status == "AWAITING_REVIEW"))
    return query


@router.get("/health")
def health():
    raw = Path(settings.raw_data_dir)
    missing = [name for name in OFFICIAL_FILES if not (raw / name).exists()]
    return {
        "status": "ok",
        "service": settings.app_name,
        "prototype": True,
        "ai_mode": "gemini-langgraph" if settings.llm_enabled else "langgraph-deterministic-fallback",
        "langgraph": "enabled",
        "langfuse": "enabled" if settings.langfuse_enabled else "local-redacted-traces",
        "faiss_vector_store": True,
        "database": "sqlite" if settings.database_url_normalized.startswith("sqlite") else "postgresql",
        "missing_datasets": missing,
    }


@router.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    from sqlalchemy import text as sa_text

    try:
        db.execute(sa_text("SELECT 1"))
        return {
            "status": "ok",
            "database": "sqlite" if settings.database_url_normalized.startswith("sqlite") else "postgresql",
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unreachable: {type(exc).__name__}")


@router.post("/ai/transcribe")
async def ai_transcribe(
    file: UploadFile = File(...),
    language: str = Query(default="en"),
    user: User = Depends(require_roles("CITIZEN", "OFFICER", "ADMIN")),
):
    """Server-side multimodal audio transcription via Gemini for browsers without Web Speech API."""
    from app.llm.gemini_client import gemini_client

    allowed_audio = {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4"}
    raw_name = Path(file.filename or "voice.webm").name
    ext = Path(raw_name).suffix.lower()
    if ext not in allowed_audio:
        raise HTTPException(status_code=400, detail=f"Unsupported audio format '{ext}'. Use WEBM, WAV, MP3, OGG, or M4A.")
    content = await file.read()
    if len(content) == 0 or len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Audio file must be between 1 byte and 10 MB.")
    mime = file.content_type or ("audio/wav" if ext == ".wav" else "audio/mpeg" if ext == ".mp3" else "audio/webm")
    text, model_used, err = gemini_client.transcribe_audio(
        audio_bytes=content,
        mime_type=mime,
        language_hint=language,
    )
    return {
        "transcript": text or "",
        "language": language,
        "model_used": model_used,
        "status": "OK" if text else "UNAVAILABLE",
        "detail": err,
    }


@router.post("/ai/analyze")
def ai_analyze(payload: DraftIn, user: User = Depends(require_roles("CITIZEN", "OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    result = build_draft(
        db,
        text=payload.text,
        language=payload.language,
        district=payload.district,
        taluka=payload.taluka,
        village_ward=payload.village_ward,
        landmark=payload.landmark,
        category_id=payload.category_id,
    )
    audit(
        db,
        actor="AI_SYSTEM",
        actor_role="AI_SYSTEM",
        action="AI_WORKFLOW_ANALYZED",
        explanation=result["explanation"],
        agent_name="SUPERVISOR",
        model_name=settings.gemini_model if settings.llm_enabled else "langgraph-deterministic-fallback",
        confidence=result["confidence"],
        policy_rule=result["policy_rule"],
        tool_result="DRAFT_ANALYZED",
        workflow_id=result.get("workflow_id"),
    )
    db.commit()
    return result


@router.post("/ai/clarify")
def ai_clarify(payload: DraftIn, user: User = Depends(require_roles("CITIZEN", "OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    result = build_draft(
        db,
        text=payload.text,
        language=payload.language,
        district=payload.district,
        taluka=payload.taluka,
        village_ward=payload.village_ward,
        landmark=payload.landmark,
        category_id=payload.category_id,
    )
    db.commit()
    return {
        "workflow_id": result.get("workflow_id"),
        "detected_language": result["detected_language"],
        "missing_fields": result["missing_fields"],
        "clarification_questions": result["clarification_questions"],
        "ready_to_confirm": result["ready_to_confirm"],
    }


class AiChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=3000)
    language: str = "en"
    district: str = ""
    village_ward: str = ""
    history: list[dict] = Field(default_factory=list)


@router.post("/ai/chat")
def ai_chat(payload: AiChatIn, user: User = Depends(require_roles("CITIZEN", "OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    """Conversational Grievance360 AI Assistant grounded in live departments, SLAs, user grievances, and RAG precedents."""
    from app.llm.gemini_client import gemini_client, sanitize_untrusted_text

    msg = sanitize_untrusted_text(payload.message)
    lowered = msg.lower()

    depts = db.scalars(select(Department).where(Department.is_active.is_(True)).order_by(Department.code)).all()
    cats = db.scalars(select(GrievanceCategory).where(GrievanceCategory.is_active.is_(True)).order_by(GrievanceCategory.code)).all()
    my_grievances = db.scalars(
        scoped_grievances(db, user).order_by(Grievance.created_at.desc()).limit(5)
    ).all()

    matched_depts = [
        d for d in depts
        if any(tok in d.name.lower() or tok in d.code.lower() for tok in lowered.split() if len(tok) > 2)
    ][:4]
    matched_cats = [
        c for c in cats
        if any(tok in c.name.lower() or tok in c.subcategory.lower() or tok in c.code.lower() for tok in lowered.split() if len(tok) > 2)
    ][:5]

    complaint_signals = (
        "leak", "leaking", "broken", "pothole", "garbage", "outage", "no water", "bribe",
        "harass", "dirty", "blocked", "damaged", "not working", "problem", "issue", "complaint",
        "पाणी", "गळती", "खड्डे", "कचरा", "तक्रार", "समस्या", "शिकायत", "बिजली", "सड़क",
    )
    is_inquiry = (
        "?" in msg
        or any(w in lowered for w in ("what is", "how to", "how do", "sla", "status", "track", "department", "help", "info", "list", "explain", "tell me", "my complaint", "check my"))
        or (len(msg.split()) <= 4 and not any(sig in lowered for sig in complaint_signals))
    ) and not (len(msg.split()) >= 7 and any(sig in lowered for sig in complaint_signals))

    if is_inquiry:
        dept_summary = "\n".join(
            f"- {d.code} {d.name} ({d.contact_email}): {d.description}" for d in (matched_depts or depts)
        )
        cat_summary = "\n".join(
            f"- {c.code} {c.name} / {c.subcategory} (SLA: {c.default_sla_hours}h, Sensitive: {c.is_sensitive})"
            for c in (matched_cats or cats)
        )
        my_summary = "\n".join(
            f"- {g.reference_number}: {g.status} | {g.category.name if g.category else 'General'} | Dept: {g.department.name if g.department else 'Pending'}"
            for g in my_grievances
        ) or "No grievances filed yet."
        rag_hits = retrieve_similar_cases(db, text=msg, district=payload.district or None, top_k=3)
        rag_summary = "\n".join(
            f"- {r['source_id']} ({r['category_code']}): {r['resolution_summary']}" for r in rag_hits
        )

        lang_label = {"mr": "Marathi (मराठी)", "hi": "Hindi (हिंदी)"}.get(payload.language, "English")
        sys_prompt = (
            "You are the official Grievance360 AI Assistant for citizens, officers, and administrators. "
            f"Reply clearly and helpfully in {lang_label}. Answer ONLY using the grounded portal facts below—never invent departments, SLAs, or complaint statuses. "
            "If the user wants to file a complaint, invite them to describe the issue and location (district/ward) so you can prepare a structured draft for their confirmation."
        )
        user_prompt = (
            f"User Message: {msg}\n\n"
            f"Relevant Departments:\n{dept_summary}\n\n"
            f"Relevant Categories & SLAs:\n{cat_summary}\n\n"
            f"User's Recent Grievances:\n{my_summary}\n\n"
            f"Historical Precedents (Evidence Only):\n{rag_summary}"
        )
        llm_reply, model_used, _ = gemini_client.generate_chat_reply(
            system_instruction=sys_prompt,
            user_content=user_prompt,
        )
        if not llm_reply:
            if any(w in lowered for w in ("status", "track", "my complaint", "grievance")) and my_grievances:
                lines = [f"• {g.reference_number} — {g.status} ({g.department.name if g.department else 'Pending Dept'})" for g in my_grievances]
                llm_reply = "Here are your recent grievances:\n" + "\n".join(lines)
            elif matched_depts or matched_cats:
                d_lines = [f"• {d.code} {d.name} ({d.contact_email}) — {d.description}" for d in matched_depts]
                c_lines = [f"• {c.code} {c.subcategory}: SLA {c.default_sla_hours} hours" + (" [Sensitive / Human Review]" if c.is_sensitive else "") for c in matched_cats[:4]]
                llm_reply = "Here is the official portal information:\n" + "\n".join(d_lines + c_lines) + "\n\nTo file a grievance under this department, describe what happened and your ward/location."
            else:
                llm_reply = (
                    "I can help you check complaint status, look up SLA timelines across 20 departments & 30 categories, "
                    "or draft a new grievance in English, Marathi, or Hindi. Ask a question or describe your issue with location details."
                )

        return {
            "mode": "chat",
            "reply": llm_reply,
            "model_used": model_used,
            "matched_departments": [{"code": d.code, "name": d.name, "contact_email": d.contact_email} for d in matched_depts],
            "matched_categories": [{"code": c.code, "subcategory": c.subcategory, "sla_hours": c.default_sla_hours, "is_sensitive": c.is_sensitive} for c in matched_cats],
            "draft": None,
        }

    draft_result = build_draft(
        db,
        text=msg,
        language=payload.language,
        district=payload.district,
        village_ward=payload.village_ward,
        taluka="",
        landmark="",
        category_id=None,
    )
    db.commit()
    summary_reply = (
        f"I analyzed your grievance using the 8-agent LangGraph workflow and prepared a structured draft "
        f"under {draft_result['category_name'] or 'Human Review'} ({draft_result['department_name'] or 'Pending Assignment'}). "
        f"Please review the details below and tick the confirmation box to submit."
    )
    if draft_result["missing_fields"]:
        summary_reply = (
            f"I started a draft, but please provide: {', '.join(draft_result['missing_fields'])}. "
            + (" ".join(draft_result.get("clarification_questions") or []))
        )
    return {
        "mode": "draft",
        "reply": summary_reply,
        "model_used": settings.gemini_model if settings.llm_enabled else "langgraph-deterministic-fallback",
        "matched_departments": [],
        "matched_categories": [],
        "draft": draft_result,
    }


@router.get("/ai/workflows/{workflow_id}")
def ai_workflow_detail(workflow_id: str, user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    traces = db.scalars(select(AgentTrace).where(AgentTrace.workflow_id == workflow_id).order_by(AgentTrace.created_at.asc())).all()
    decisions = db.scalars(select(AiDecision).where(AiDecision.workflow_id == workflow_id)).all()
    if not traces and not decisions:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return {
        "workflow_id": workflow_id,
        "agents_executed": [t.agent_name for t in traces],
        "decisions": [
            {
                "agent_name": d.agent_name,
                "model_name": d.model_name,
                "confidence": d.confidence,
                "policy_rule": d.policy_rule,
                "outcome": d.outcome,
                "explanation": d.explanation,
            }
            for d in decisions
        ],
        "traces": [
            {
                "id": t.id,
                "trace_id": t.trace_id,
                "agent_name": t.agent_name,
                "status": t.status,
                "latency_ms": t.latency_ms,
                "token_usage": t.token_usage,
                "redacted_payload_json": t.redacted_payload_json,
                "created_at": t.created_at.isoformat(),
            }
            for t in traces
        ],
    }


@router.get("/ai/workflows/{workflow_id}/traces")
def ai_workflow_traces(workflow_id: str, user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AgentTrace).where(AgentTrace.workflow_id == workflow_id).order_by(AgentTrace.created_at.asc())).all()
    return [
        {
            "id": row.id,
            "workflow_id": row.workflow_id,
            "trace_id": row.trace_id,
            "agent_name": row.agent_name,
            "status": row.status,
            "latency_ms": row.latency_ms,
            "token_usage": row.token_usage,
            "redacted_payload_json": row.redacted_payload_json,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if not payload.consent:
        raise HTTPException(status_code=400, detail="Consent is required before registration.")
    if db.scalar(select(User).where(or_(User.email == payload.email.lower(), User.mobile == payload.mobile))):
        raise HTTPException(status_code=409, detail="An account with this email or mobile already exists.")
    otp = f"{secrets.randbelow(900000) + 100000}"
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        mobile=payload.mobile.strip(),
        password_hash=hash_password(payload.password),
        role="CITIZEN",
        is_verified=False,
        otp_hash=hash_password(otp),
        otp_expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db.add(user)
    db.flush()
    db.add(
        CitizenProfile(
            user_id=user.id,
            district=payload.district,
            taluka=payload.taluka,
            village_ward=payload.village_ward,
            preferred_language=payload.preferred_language,
            consent_accepted_at=datetime.now(timezone.utc),
        )
    )
    audit(db, actor=user.id, actor_role="CITIZEN", action="CITIZEN_REGISTERED", explanation="Citizen account created. OTP issued.")
    db.commit()
    response = {"message": "Account created. Enter the OTP to verify it.", "email": user.email}
    if settings.demo_mode:
        response["demo_otp"] = otp
    return response


@router.post("/auth/verify-otp")
def verify_otp(payload: OtpIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.otp_hash:
        raise HTTPException(status_code=400, detail="No OTP is waiting for this email.")
    expires = user.otp_expires_at
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires and expires < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="The OTP has expired. Register again to receive a new one.")
    if not verify_password(payload.otp, user.otp_hash):
        raise HTTPException(status_code=400, detail="The OTP does not match.")
    user.is_verified = True
    user.otp_hash = None
    user.otp_expires_at = None
    audit(db, actor=user.id, actor_role=user.role, action="OTP_VERIFIED", explanation="Account verified.")
    db.commit()
    return {"message": "Account verified. You can sign in."}


@router.post("/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is disabled.")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Verify the OTP before signing in.")
    if payload.portal == "staff" and user.role == "CITIZEN":
        raise HTTPException(status_code=403, detail="Citizen accounts use the citizen sign-in.")
    if payload.portal == "citizen" and user.role != "CITIZEN":
        raise HTTPException(status_code=403, detail="Officer and admin accounts use the staff sign-in.")
    audit(db, actor=user.id, actor_role=user.role, action="LOGIN", explanation=f"Signed in through the {payload.portal} portal.")
    db.commit()
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer", "user": user_payload(user, db)}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_payload(user, db)


@router.patch("/auth/me")
def update_me(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.full_name:
        user.full_name = payload.full_name.strip()
    profile = db.scalar(select(CitizenProfile).where(CitizenProfile.user_id == user.id))
    if profile is None and user.role == "CITIZEN":
        profile = CitizenProfile(user_id=user.id)
        db.add(profile)
    if profile:
        for field in ("district", "taluka", "village_ward", "preferred_language"):
            value = getattr(payload, field)
            if value is not None:
                setattr(profile, field, value)
    audit(db, actor=user.id, actor_role=user.role, action="PROFILE_UPDATED", explanation="Profile fields updated.")
    db.commit()
    return user_payload(user, db)


@router.post("/public/contact", status_code=201)
def contact(payload: ContactIn, db: Session = Depends(get_db)):
    db.add(ContactMessage(full_name=payload.full_name, email=payload.email.lower(), subject=payload.subject, message=payload.message))
    db.commit()
    return {"message": "Message received. This prototype stores it for the demo inbox only."}


@router.post("/public/track")
def public_track(payload: TrackIn, db: Session = Depends(get_db)):
    grievance = db.scalar(
        select(Grievance)
        .options(selectinload(Grievance.category), selectinload(Grievance.citizen), selectinload(Grievance.department), selectinload(Grievance.location))
        .where(Grievance.reference_number == payload.reference_number.strip().upper())
    )
    if grievance is None or grievance.citizen.mobile != payload.mobile.strip():
        raise HTTPException(status_code=404, detail="No grievance matches that reference and mobile number.")
    history = db.scalars(select(StatusHistory).where(StatusHistory.grievance_id == grievance.id).order_by(StatusHistory.created_at.asc())).all()
    return {
        "reference_number": grievance.reference_number,
        "status": grievance.status,
        "category_name": grievance.category.name if grievance.category else None,
        "department_name": grievance.department.name if grievance.department else None,
        "sla_risk_level": sla_risk(grievance),
        "created_at": grievance.created_at.isoformat(),
        "timeline": [{"to_status": row.to_status, "remarks": row.remarks, "created_at": row.created_at.isoformat()} for row in history],
    }


@router.get("/public/services")
def public_services(db: Session = Depends(get_db)):
    """Public directory of active departments and grievance categories with configured SLAs."""
    depts = db.scalars(select(Department).where(Department.is_active.is_(True)).order_by(Department.code)).all()
    cats = db.scalars(select(GrievanceCategory).where(GrievanceCategory.is_active.is_(True)).order_by(GrievanceCategory.code)).all()
    cats_by_dept: dict[str, list[dict]] = {}
    for c in cats:
        key = c.department_id or ""
        cats_by_dept.setdefault(key, []).append(
            {
                "id": c.id,
                "code": c.code,
                "name": c.name,
                "subcategory": c.subcategory,
                "default_sla_hours": c.default_sla_hours,
                "is_sensitive": c.is_sensitive,
                "hide_identity": c.hide_identity,
            }
        )
    return {
        "total_departments": len(depts),
        "total_categories": len(cats),
        "departments": [
            {
                "id": d.id,
                "code": d.code,
                "name": d.name,
                "description": d.description,
                "contact_email": d.contact_email,
                "jurisdiction_scope": d.jurisdiction_scope,
                "categories": cats_by_dept.get(d.id, []),
            }
            for d in depts
        ],
    }


@router.get("/categories")
def categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(GrievanceCategory).where(GrievanceCategory.is_active.is_(True)).order_by(GrievanceCategory.name)).all()
    return [
        {
            "id": row.id,
            "code": row.code,
            "name": row.name,
            "subcategory": row.subcategory,
            "department_id": row.department_id,
            "department_name": row.department.name if row.department else None,
            "is_sensitive": row.is_sensitive,
            "hide_identity": row.hide_identity,
            "default_sla_hours": row.default_sla_hours,
            "is_demo": row.is_demo,
        }
        for row in rows
    ]


@router.get("/departments")
def departments(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(Department).where(Department.is_active.is_(True)).order_by(Department.name)).all()
    return [{"id": row.id, "code": row.code, "name": row.name, "description": row.description, "is_demo": row.is_demo, "contact_email": row.contact_email, "jurisdiction_scope": row.jurisdiction_scope} for row in rows]


@router.post("/grievances/draft")
def draft(payload: DraftIn, user: User = Depends(require_roles("CITIZEN", "ADMIN")), db: Session = Depends(get_db)):
    result = build_draft(db, text=payload.text, language=payload.language, district=payload.district, taluka=payload.taluka, village_ward=payload.village_ward, landmark=payload.landmark, category_id=payload.category_id)
    audit(db, actor="AI_SYSTEM", actor_role="AI_SYSTEM", action="DRAFT_GENERATED", explanation=result["explanation"], agent_name="INTAKE", model_name="rule-based-intake-v1", confidence=result["confidence"], policy_rule=result["policy_rule"], tool_result="NO_RECORD_CREATED")
    db.commit()
    return result


@router.post("/grievances", status_code=201)
def create_grievance(payload: SubmitIn, user: User = Depends(require_roles("CITIZEN")), db: Session = Depends(get_db)):
    if not payload.confirmed:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required before a grievance is created.")
    draft_result = build_draft(db, text=payload.text, language=payload.language, district=payload.district, taluka=payload.taluka, village_ward=payload.village_ward, landmark=payload.landmark, category_id=payload.category_id)
    if payload.translated_text and payload.translated_text.strip():
        draft_result["translated_text"] = payload.translated_text.strip()
    try:
        grievance = submit_grievance(
            db,
            citizen=user,
            draft=draft_result,
            district=payload.district,
            taluka=payload.taluka,
            village_ward=payload.village_ward,
            landmark=payload.landmark,
            priority=payload.priority,
            idempotency_key=payload.idempotency_key,
            affected_population=payload.affected_population,
            extra_fields=payload.extra_fields,
            latitude=payload.latitude,
            longitude=payload.longitude,
            is_anonymous=payload.is_anonymous,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    anon_code = getattr(grievance, "_anon_tracking_code", None)
    db.commit()
    db.refresh(grievance)
    grievance = db.scalar(select(Grievance).options(selectinload(Grievance.category), selectinload(Grievance.department), selectinload(Grievance.location), selectinload(Grievance.citizen)).where(Grievance.id == grievance.id))
    out = grievance_payload(grievance, user, db, detailed=True)
    if anon_code:
        out["anonymous_tracking_code"] = anon_code
    return out


@router.get("/grievances")
def list_grievances(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    status_filter: str | None = Query(None, alias="status"),
    submission_channel: str | None = Query(None),
    q: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = scoped_grievances(db, user).order_by(Grievance.created_at.desc())
    if status_filter:
        query = query.where(Grievance.status == status_filter)
    if submission_channel:
        query = query.where(Grievance.submission_channel == submission_channel.strip().upper())
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(Grievance.reference_number.ilike(like), Grievance.original_text.ilike(like)))
    rows_all = db.scalars(query).all()
    total = len(rows_all)
    start = (page - 1) * page_size
    rows = rows_all[start : start + page_size]
    return {"items": [grievance_payload(row, user, db) for row in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/grievances/history")
def list_historical_cases(
    q: str | None = Query(None),
    category_code: str | None = Query(None),
    department_code: str | None = Query(None),
    limit: int = Query(25, ge=1, le=200),
    user: User = Depends(require_roles("OFFICER", "ADMIN", "CITIZEN")),
    db: Session = Depends(get_db),
):
    from app.services.rag import retrieve_similar_cases

    if q and q.strip():
        results = retrieve_similar_cases(db, text=q.strip(), category_code=category_code, top_k=limit)
        return {"mode": "rag_similarity", "total": len(results), "items": results}

    stmt = select(HistoricalCase)
    if category_code:
        stmt = stmt.where(HistoricalCase.category_code == category_code)
    if department_code:
        stmt = stmt.where(HistoricalCase.department_code == department_code)
    total = db.scalar(select(func.count()).select_from(HistoricalCase)) or 0
    rows = db.scalars(stmt.order_by(HistoricalCase.source_id.asc()).limit(limit)).all()
    return {
        "mode": "catalog",
        "total": total,
        "items": [
            {
                "source_id": row.source_id,
                "title": row.title,
                "summary": row.description,
                "category_code": row.category_code,
                "department_code": row.department_code,
                "location": row.district,
                "resolution_summary": row.resolution_summary,
                "resolution_days": row.resolution_days,
                "is_demo": row.is_demo,
            }
            for row in rows
        ],
    }


@router.get("/grievances/track/{reference}")
def track(reference: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grievance = db.scalar(
        select(Grievance)
        .options(selectinload(Grievance.category), selectinload(Grievance.department), selectinload(Grievance.location), selectinload(Grievance.citizen))
        .where(Grievance.reference_number == reference.strip().upper())
    )
    if grievance is None or not can_view(grievance, user, db):
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return grievance_payload(grievance, user, db, detailed=True)


@router.get("/grievances/{grievance_id}")
def grievance_detail(grievance_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grievance = db.scalar(
        select(Grievance)
        .options(selectinload(Grievance.category), selectinload(Grievance.department), selectinload(Grievance.location), selectinload(Grievance.citizen))
        .where(Grievance.id == grievance_id)
    )
    if grievance is None or not can_view(grievance, user, db):
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return grievance_payload(grievance, user, db, detailed=True)


@router.patch("/grievances/{grievance_id}/status")
def update_status(grievance_id: str, payload: StatusIn, user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    grievance = _load_for_staff(grievance_id, user, db)
    try:
        change_status(db, grievance, payload.to_status, user, payload.remarks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit(db, actor=user.id, actor_role=user.role, action="STATUS_UPDATED", explanation=payload.remarks or payload.to_status, grievance_id=grievance.id, tool_result=payload.to_status)
    db.commit()
    return grievance_payload(_reload(grievance.id, db), user, db, detailed=True)


@router.post("/grievances/{grievance_id}/review")
def review(grievance_id: str, payload: ReviewIn, user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    grievance = _load_for_staff(grievance_id, user, db)
    if payload.decision not in {"approve_routing", "correct", "escalate"}:
        raise HTTPException(status_code=400, detail="Review decision must be approve_routing, correct, or escalate.")
    if payload.category_id:
        category = db.get(GrievanceCategory, payload.category_id)
        if category is None:
            raise HTTPException(status_code=404, detail="Category not found.")
        grievance.category_id = category.id
        grievance.department_id = payload.department_id or category.department_id
        grievance.is_sensitive = category.is_sensitive
        grievance.hide_identity = category.hide_identity
    elif payload.department_id:
        grievance.department_id = payload.department_id
    grievance.human_reviewed = True
    target = "ESCALATED" if payload.decision == "escalate" else "ASSIGNED"
    if grievance.status != target:
        try:
            change_status(db, grievance, target, user, payload.remarks or "Human reviewer corrected the recommendation.")
        except ValueError:
            grievance.status = target
            db.add(StatusHistory(grievance_id=grievance.id, from_status=None, to_status=target, actor_id=user.id, actor_role=user.role, remarks=payload.remarks or "Human review applied."))
    grievance.policy_status = "HUMAN_APPROVED" if payload.decision != "escalate" else "ESCALATED_BY_HUMAN"
    audit(db, actor=user.id, actor_role=user.role, action="HUMAN_REVIEW", explanation=payload.remarks or payload.decision, grievance_id=grievance.id, policy_rule="HUMAN_OVERRIDE", tool_result=payload.decision)
    db.commit()
    return grievance_payload(_reload(grievance.id, db), user, db, detailed=True)


@router.post("/grievances/{grievance_id}/assign")
def assign(grievance_id: str, payload: AssignIn, user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    grievance = _load_for_staff(grievance_id, user, db)
    existing = db.scalar(select(Assignment).where(Assignment.idempotency_key == payload.idempotency_key))
    if existing:
        return {"message": "Assignment already recorded.", "assignment_id": existing.id}
    officer = db.scalar(select(Officer).where(Officer.user_id == payload.officer_id))
    if officer is None:
        raise HTTPException(status_code=404, detail="Officer not found.")
    grievance.assigned_officer_id = officer.user_id
    grievance.department_id = officer.department_id or grievance.department_id
    db.add(Assignment(grievance_id=grievance.id, department_id=grievance.department_id, officer_id=officer.user_id, assigned_by=user.id, idempotency_key=payload.idempotency_key))
    if grievance.status in {"SUBMITTED", "AWAITING_REVIEW", "AI_ANALYSIS"}:
        change_status(db, grievance, "ASSIGNED", user, "Assigned by a reviewer.")
    notify(db, user_id=officer.user_id, grievance_id=grievance.id, template="COMPLAINT_ASSIGNED", title=f"{grievance.reference_number} assigned", body="A reviewer assigned this grievance to you.")
    audit(db, actor=user.id, actor_role=user.role, action="GRIEVANCE_ASSIGNED", explanation="Officer assignment recorded.", grievance_id=grievance.id, tool_result=payload.idempotency_key)
    db.commit()
    return grievance_payload(_reload(grievance.id, db), user, db, detailed=True)


@router.post("/grievances/{grievance_id}/feedback")
def feedback(grievance_id: str, payload: FeedbackIn, user: User = Depends(require_roles("CITIZEN")), db: Session = Depends(get_db)):
    grievance = _load_owned(grievance_id, user, db)
    db.add(Feedback(grievance_id=grievance.id, citizen_id=user.id, rating=payload.rating, satisfied=payload.satisfied, comments=payload.comments))
    if payload.satisfied and grievance.status == "RESOLUTION_PROPOSED":
        change_status(db, grievance, "RESOLVED", user, "Citizen confirmed the resolution.")
    elif not payload.satisfied and grievance.status in {"RESOLUTION_PROPOSED", "RESOLVED"}:
        _open_dispute(db, grievance, user, payload.comments or "Citizen is not satisfied with the resolution.")
    notify(db, user_id=user.id, grievance_id=grievance.id, template="RESOLUTION_PROPOSED" if not payload.satisfied else "STATUS_UPDATED", title="Feedback recorded", body="Your feedback was saved with the grievance.")
    audit(db, actor=user.id, actor_role="CITIZEN", action="FEEDBACK_RECORDED", explanation=f"Rating {payload.rating}", grievance_id=grievance.id)
    db.commit()
    return {"message": "Feedback recorded."}


@router.post("/grievances/{grievance_id}/dispute", status_code=201)
def dispute(grievance_id: str, payload: DisputeIn, user: User = Depends(require_roles("CITIZEN")), db: Session = Depends(get_db)):
    grievance = _load_owned(grievance_id, user, db)
    if grievance.status not in {"RESOLVED", "RESOLUTION_PROPOSED", "ACTION_IN_PROGRESS"}:
        raise HTTPException(status_code=400, detail="This grievance cannot be disputed from its current status.")
    _open_dispute(db, grievance, user, payload.reason, payload.evidence_note)
    db.commit()
    return grievance_payload(_reload(grievance.id, db), user, db, detailed=True)


@router.get("/notifications")
def notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc())).all()
    return [
        {"id": row.id, "channel": row.channel, "template": row.template, "title": row.title, "body": row.body, "delivery_status": row.delivery_status, "is_read": row.is_read, "created_at": row.created_at.isoformat(), "grievance_id": row.grievance_id}
        for row in rows
    ]


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(Notification, notification_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found.")
    row.is_read = True
    db.commit()
    return {"message": "Marked as read."}


@router.get("/analytics/overview")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(scoped_grievances(db, user)).all()
    total = len(rows)
    resolved = sum(1 for row in rows if row.status == "RESOLVED")
    pending = sum(1 for row in rows if row.status in {"SUBMITTED", "AWAITING_REVIEW", "AI_ANALYSIS"})
    in_progress = sum(1 for row in rows if row.status in PROGRESS_STATUSES or row.status in {"REOPENED", "ESCALATED", "DISPUTED", "RESOLUTION_PROPOSED"})
    by_category: dict[str, int] = {}
    by_department: dict[str, int] = {}
    by_priority: dict[str, int] = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    trend: dict[str, dict[str, int]] = {}
    alerts = []
    for row in rows:
        label = row.category.name if row.category else "Uncategorised"
        by_category[label] = by_category.get(label, 0) + 1
        dept_label = row.department.name if row.department else "Unassigned"
        by_department[dept_label] = by_department.get(dept_label, 0) + 1
        prio_key = (row.priority or "Medium").capitalize()
        by_priority[prio_key] = by_priority.get(prio_key, 0) + 1
        day = row.created_at.date().isoformat()
        trend.setdefault(day, {"submitted": 0, "resolved": 0})
        trend[day]["submitted"] += 1
        if row.status == "RESOLVED":
            trend[day]["resolved"] += 1
        risk = sla_risk(row)
        if risk in {"HIGH", "BREACHED"} and row.status != "RESOLVED":
            alerts.append({"id": row.id, "reference_number": row.reference_number, "risk": risk, "status": row.status, "category_name": label})
    service = round((resolved / total) * 100, 1) if total else 0
    officers_count = db.scalar(select(func.count(User.id)).where(User.role == "OFFICER")) or 0
    citizens_count = db.scalar(select(func.count(User.id)).where(User.role == "CITIZEN")) or 0
    departments_count = db.scalar(select(func.count(Department.id)).where(Department.is_active.is_(True))) or 0
    return {
        "total": total,
        "pending": pending,
        "in_progress": in_progress,
        "resolved": resolved,
        "service_level_pct": service,
        "officers_count": officers_count,
        "citizens_count": citizens_count,
        "departments_count": departments_count,
        "by_category": [{"name": name, "count": count} for name, count in sorted(by_category.items(), key=lambda item: item[1], reverse=True)],
        "by_department": [{"name": name, "count": count} for name, count in sorted(by_department.items(), key=lambda item: item[1], reverse=True)],
        "by_priority": [{"name": name, "count": count} for name, count in by_priority.items()],
        "trend": [{"date": day, **values} for day, values in sorted(trend.items())],
        "sla_alerts": alerts[:8],
        "recent": [grievance_payload(row, user, db) for row in sorted(rows, key=lambda item: item.created_at, reverse=True)[:8]],
    }


@router.get("/incidents")
def incidents(user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    groups = db.scalars(select(IncidentGroup).order_by(IncidentGroup.created_at.desc())).all()
    result = []
    for group in groups:
        links = db.scalars(select(IncidentGrievance).where(IncidentGrievance.incident_id == group.id)).all()
        grievances = []
        for link in links:
            grievance = db.get(Grievance, link.grievance_id)
            if grievance:
                grievances.append({"id": grievance.id, "reference_number": grievance.reference_number, "status": grievance.status, "combined_score": link.combined_score})
        department = db.get(Department, group.department_id) if group.department_id else None
        result.append({"id": group.id, "incident_code": group.incident_code, "title": group.title, "status": group.status, "confidence": group.confidence, "department_name": department.name if department else None, "grievances": grievances})
    return result


@router.post("/incidents/{incident_id}/review")
def review_incident(incident_id: str, payload: IncidentReviewIn, user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    if payload.status not in {"CONFIRMED", "SEPARATED", "FALSE_POSITIVE", "CANDIDATE"}:
        raise HTTPException(status_code=400, detail="Unsupported incident status.")
    group = db.get(IncidentGroup, incident_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    group.status = payload.status
    group.reviewed_by = user.id
    audit(db, actor=user.id, actor_role=user.role, action="INCIDENT_REVIEWED", explanation=payload.remarks or payload.status, tool_result=payload.status)
    db.commit()
    return {"message": "Incident review saved.", "status": group.status}


@router.post("/ai/sla-scan")
def ai_sla_scan(user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    """Proactively scan open grievances for SLA breach risk and raise pre-emptive escalations."""
    open_rows = db.scalars(scoped_grievances(db, user).where(Grievance.status.in_(OPEN_STATUSES))).all()
    newly_escalated = 0
    reminders_sent = 0
    total_high_risk = 0
    for g in open_rows:
        risk = sla_risk(g)
        g.sla_risk_level = risk
        if risk in {"HIGH", "MEDIUM"}:
            target_officer_id = g.assigned_officer_id
            if not target_officer_id and g.department_id:
                dept_off = db.scalar(select(Officer).where(Officer.department_id == g.department_id))
                target_officer_id = dept_off.user_id if dept_off else None
            if target_officer_id:
                notify(
                    db,
                    user_id=target_officer_id,
                    grievance_id=g.id,
                    template="SLA_WARNING",
                    title=f"SLA Reminder: {g.reference_number}",
                    body=f"Grievance {g.reference_number} is flagged as {risk} SLA risk. Please review and update action.",
                )
                reminders_sent += 1
        if risk == "HIGH":
            total_high_risk += 1
            existing = db.scalar(
                select(Escalation).where(
                    Escalation.grievance_id == g.id,
                    Escalation.status == "OPEN",
                )
            )
            if existing is None:
                db.add(
                    Escalation(
                        grievance_id=g.id,
                        level="L1_PREEMPTIVE",
                        reason="Proactive Predictive Agent scan flagged high SLA breach risk.",
                        recommended_by="AI_SYSTEM",
                        status="OPEN",
                    )
                )
                newly_escalated += 1
                audit(
                    db,
                    actor="AI_SYSTEM",
                    actor_role="AI_SYSTEM",
                    action="PREEMPTIVE_SLA_ESCALATION",
                    explanation=f"Proactive SLA scan flagged {g.reference_number} for pre-emptive escalation.",
                    grievance_id=g.id,
                    agent_name="PREDICTIVE",
                    policy_rule="SLA_RISK_THRESHOLD",
                    tool_result="ESCALATION_OPENED",
                )
    db.commit()
    return {
        "scanned": len(open_rows),
        "total_high_risk": total_high_risk,
        "newly_escalated": newly_escalated,
        "reminders_sent": reminders_sent,
    }


@router.get("/analytics/hotspots")
def analytics_hotspots(user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    """Chronic recurrence and bottleneck insights across mock_grievance_history.csv and live grievances."""
    hist_rows = db.scalars(select(HistoricalCase)).all()
    live_rows = db.scalars(scoped_grievances(db, user)).all()
    cat_by_code = {c.code: c.name for c in db.scalars(select(GrievanceCategory)).all()}
    dept_by_code = {d.code: d.name for d in db.scalars(select(Department)).all()}

    cat_stats: dict[str, dict] = {}
    dist_stats: dict[str, dict] = {}
    dept_stats: dict[str, dict] = {}

    for h in hist_rows:
        c_code = h.category_code or ""
        c_key = cat_by_code.get(c_code) or c_code or "General"
        c_entry = cat_stats.setdefault(c_key, {"category": c_key, "code": c_code, "historical": 0, "live": 0, "total_days": 0.0})
        c_entry["historical"] += 1
        c_entry["total_days"] += float(h.resolution_days or 0.0)

        d_key = h.district or "Unspecified"
        d_entry = dist_stats.setdefault(d_key, {"district": d_key, "historical": 0, "live": 0, "open_live": 0})
        d_entry["historical"] += 1

        dep_key = dept_by_code.get(h.department_code or "") or h.department_code or "General"
        dep_entry = dept_stats.setdefault(dep_key, {"department": dep_key, "historical": 0, "open_live": 0, "total_days": 0.0})
        dep_entry["historical"] += 1
        dep_entry["total_days"] += float(h.resolution_days or 0.0)

    for g in live_rows:
        c_key = g.category.name if g.category else "General"
        c_code = g.category.code if g.category else ""
        c_entry = cat_stats.setdefault(c_key, {"category": c_key, "code": c_code, "historical": 0, "live": 0, "total_days": 0.0})
        c_entry["live"] += 1

        d_key = (g.location.district if g.location and g.location.district else "Unspecified")
        d_entry = dist_stats.setdefault(d_key, {"district": d_key, "historical": 0, "live": 0, "open_live": 0})
        d_entry["live"] += 1
        if g.status in OPEN_STATUSES:
            d_entry["open_live"] += 1

        dep_key = g.department.name if g.department else "Pending Assignment"
        dep_entry = dept_stats.setdefault(dep_key, {"department": dep_key, "historical": 0, "open_live": 0, "total_days": 0.0})
        if g.status in OPEN_STATUSES:
            dep_entry["open_live"] += 1

    chronic_categories = sorted(
        [
            {
                "category": v["category"],
                "code": v["code"],
                "historical_count": v["historical"],
                "live_count": v["live"],
                "avg_resolution_days": round(v["total_days"] / v["historical"], 1) if v["historical"] else 0.0,
            }
            for v in cat_stats.values()
        ],
        key=lambda x: (x["live_count"], x["historical_count"]),
        reverse=True,
    )[:6]

    hotspot_districts = sorted(
        [
            {
                "district": v["district"],
                "historical_count": v["historical"],
                "live_count": v["live"],
                "open_live": v["open_live"],
            }
            for v in dist_stats.values()
        ],
        key=lambda x: (x["open_live"], x["live_count"], x["historical_count"]),
        reverse=True,
    )[:6]

    bottleneck_departments = sorted(
        [
            {
                "department": v["department"],
                "open_live": v["open_live"],
                "historical_count": v["historical"],
                "avg_resolution_days": round(v["total_days"] / v["historical"], 1) if v["historical"] else 0.0,
            }
            for v in dept_stats.values()
        ],
        key=lambda x: (x["open_live"], x["avg_resolution_days"]),
        reverse=True,
    )[:6]

    return {
        "chronic_categories": chronic_categories,
        "hotspot_districts": hotspot_districts,
        "bottleneck_departments": bottleneck_departments,
    }


@router.post("/grievances/{grievance_id}/attachments", status_code=201)
async def upload_grievance_attachment(
    grievance_id: str,
    file: UploadFile = File(...),
    kind: str = Query(default="evidence"),
    user: User = Depends(require_roles("CITIZEN", "OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    grievance = db.get(Grievance, grievance_id)
    if grievance is None or not can_view(grievance, user, db):
        raise HTTPException(status_code=404, detail="Grievance not found.")
    allowed_exts = {".png", ".jpg", ".jpeg", ".webp", ".pdf", ".txt"}
    raw_name = Path(file.filename or "evidence.bin").name
    ext = Path(raw_name).suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: PNG, JPG, WEBP, PDF, TXT.")
    content = await file.read()
    if len(content) == 0 or len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Attachment must be between 1 byte and 5 MB.")
    upload_root = Path(settings.upload_dir)
    upload_root.mkdir(parents=True, exist_ok=True)
    storage_key = f"{secrets.token_hex(16)}{ext}"
    (upload_root / storage_key).write_bytes(content)
    att = Attachment(
        grievance_id=grievance.id,
        filename=raw_name[:200],
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        storage_key=storage_key,
        kind="resolution_proof" if user.role in {"OFFICER", "ADMIN"} and kind == "resolution_proof" else "evidence",
    )
    db.add(att)
    audit(
        db,
        actor=user.id,
        actor_role=user.role,
        action="ATTACHMENT_UPLOADED",
        explanation=f"Uploaded {att.kind} attachment ({raw_name}, {len(content)} bytes).",
        grievance_id=grievance.id,
        tool_result=att.kind,
    )
    db.commit()
    db.refresh(att)
    return {
        "id": att.id,
        "filename": att.filename,
        "content_type": att.content_type,
        "size_bytes": att.size_bytes,
        "kind": att.kind,
        "created_at": att.created_at.isoformat(),
    }


@router.get("/grievances/{grievance_id}/attachments/{attachment_id}")
def download_grievance_attachment(
    grievance_id: str,
    attachment_id: str,
    user: User = Depends(require_roles("CITIZEN", "OFFICER", "ADMIN")),
    db: Session = Depends(get_db),
):
    grievance = db.get(Grievance, grievance_id)
    if grievance is None or not can_view(grievance, user, db):
        raise HTTPException(status_code=404, detail="Grievance not found.")
    att = db.get(Attachment, attachment_id)
    if att is None or att.grievance_id != grievance.id:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    file_path = Path(settings.upload_dir) / att.storage_key
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Attachment file missing on server.")
    return FileResponse(path=file_path, media_type=att.content_type, filename=att.filename)


@router.get("/admin/webhooks")
def admin_webhooks(user: User = Depends(require_roles("ADMIN", "OFFICER")), db: Session = Depends(get_db)):
    """Return simulated external webhook dispatches (n8n/Zapier style) recorded by Action/Predictive agents."""
    rows = db.scalars(
        select(AuditLog)
        .where(
            or_(
                AuditLog.agent_name == "ACTION",
                AuditLog.action.in_(["PREEMPTIVE_SLA_ESCALATION", "GRIEVANCE_ROUTED"]),
            )
        )
        .order_by(AuditLog.created_at.desc())
        .limit(40)
    ).all()
    events = []
    for r in rows:
        g = db.get(Grievance, r.grievance_id) if r.grievance_id else None
        dept = db.get(Department, g.department_id) if g and g.department_id else None
        events.append(
            {
                "id": r.id,
                "webhook_id": f"MOCK-WEBHOOK-{dept.code if dept else 'DEPT'}",
                "event_type": r.action,
                "reference_number": g.reference_number if g else "—",
                "department": dept.name if dept else "Pending",
                "status": "DISPATCHED (SIMULATED)",
                "payload": {
                    "workflow_id": r.workflow_id,
                    "policy_rule": r.policy_rule,
                    "tool_result": r.tool_result,
                },
                "created_at": r.created_at.isoformat(),
            }
        )
    return events


@router.get("/escalations")
def escalations(user: User = Depends(require_roles("OFFICER", "ADMIN")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Escalation).order_by(Escalation.created_at.desc())).all()
    items = []
    for row in rows:
        grievance = db.get(Grievance, row.grievance_id)
        if grievance is None or not can_view(grievance, user, db):
            continue
        items.append({"id": row.id, "level": row.level, "reason": row.reason, "status": row.status, "reference_number": grievance.reference_number, "grievance_id": grievance.id, "created_at": row.created_at.isoformat()})
    return items


@router.get("/admin/users")
def admin_users(user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).order_by(User.created_at.desc())).all()
    result = []
    for row in rows:
        officer = db.scalar(select(Officer).where(Officer.user_id == row.id))
        dept = db.get(Department, officer.department_id) if officer and officer.department_id else None
        result.append({
            "id": row.id,
            "full_name": row.full_name,
            "email": row.email,
            "mobile": row.mobile,
            "role": row.role,
            "is_active": row.is_active,
            "is_verified": row.is_verified,
            "department_id": dept.id if dept else None,
            "department_name": dept.name if dept else None,
            "designation": officer.designation if officer else None,
            "district": officer.district if officer else None,
        })
    return result


@router.post("/admin/officers", status_code=status.HTTP_201_CREATED)
def admin_create_officer(payload: OfficerCreateIn, actor: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(or_(User.email == payload.email.lower(), User.mobile == payload.mobile.strip()))):
        raise HTTPException(status_code=409, detail="An account with this email or mobile already exists.")
    dept = db.get(Department, payload.department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found.")
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        mobile=payload.mobile.strip(),
        password_hash=hash_password(payload.password),
        role="OFFICER",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    db.add(
        Officer(
            user_id=user.id,
            department_id=dept.id,
            designation=payload.designation.strip() or "Department Officer",
            district=payload.district.strip(),
            taluka=payload.taluka.strip(),
            is_reviewer=payload.is_reviewer,
        )
    )
    audit(db, actor=actor.id, actor_role="ADMIN", action="OFFICER_CREATED", explanation=f"Added officer {user.email} to {dept.name}")
    db.commit()
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role, "department_name": dept.name}


@router.patch("/admin/users/{user_id}")
def admin_update_user(user_id: str, payload: UserUpdate, actor: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if payload.role and payload.role not in {"CITIZEN", "OFFICER", "ADMIN"}:
        raise HTTPException(status_code=400, detail="Unknown role.")
    if payload.role == "ADMIN" and target.role != "ADMIN":
        raise HTTPException(status_code=400, detail="Policy violation: this platform allows strictly one Administrator account.")
    if target.role == "ADMIN" and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Cannot disable the sole Administrator account.")
    if payload.is_active is not None:
        target.is_active = payload.is_active
    if payload.role:
        target.role = payload.role
    audit(db, actor=actor.id, actor_role="ADMIN", action="USER_UPDATED", explanation=f"Updated account {target.email}")
    db.commit()
    return {"message": "User updated."}


@router.post("/admin/departments", status_code=201)
def create_department(payload: DepartmentIn, user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    if db.scalar(select(Department).where(Department.code == payload.code.upper())):
        raise HTTPException(status_code=409, detail="Department code already exists.")
    row = Department(code=payload.code.upper(), name=payload.name, description=payload.description, jurisdiction_scope=payload.jurisdiction_scope, contact_email=payload.contact_email, source_ref="admin-created", is_demo=True)
    db.add(row)
    audit(db, actor=user.id, actor_role="ADMIN", action="DEPARTMENT_CREATED", explanation=row.code)
    db.commit()
    return {"id": row.id, "code": row.code, "name": row.name}


@router.post("/admin/categories", status_code=201)
def create_category(payload: CategoryIn, user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = GrievanceCategory(code=payload.code.upper(), name=payload.name, subcategory=payload.subcategory, department_id=payload.department_id, is_sensitive=payload.is_sensitive, hide_identity=payload.hide_identity, default_sla_hours=payload.default_sla_hours, source_row_json=json.dumps({"source": "admin-created"}), is_demo=True)
    db.add(row)
    audit(db, actor=user.id, actor_role="ADMIN", action="CATEGORY_CREATED", explanation=row.code)
    db.commit()
    return {"id": row.id, "code": row.code}


@router.get("/admin/policies")
def policies(user: User = Depends(require_roles("ADMIN", "OFFICER")), db: Session = Depends(get_db)):
    rows = db.scalars(select(PolicyConfig).order_by(PolicyConfig.key)).all()
    return [{"id": row.id, "key": row.key, "label": row.label, "value": row.value, "description": row.description, "locked": row.locked, "version": row.version} for row in rows]


@router.patch("/admin/policies/{key}")
def update_policy(key: str, payload: PolicyUpdate, user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = db.scalar(select(PolicyConfig).where(PolicyConfig.key == key))
    if row is None:
        raise HTTPException(status_code=404, detail="Policy not found.")
    if row.locked:
        raise HTTPException(status_code=400, detail="This safety policy is locked.")
    row.value = payload.value
    row.version += 1
    row.updated_by = user.id
    audit(db, actor=user.id, actor_role="ADMIN", action="POLICY_UPDATED", explanation=f"{key}={payload.value}", policy_rule=key)
    db.commit()
    return {"message": "Policy updated.", "version": row.version}


@router.get("/admin/sla-rules")
def sla_rules(user: User = Depends(require_roles("ADMIN", "OFFICER")), db: Session = Depends(get_db)):
    rows = db.scalars(select(SlaRule)).all()
    result = []
    for row in rows:
        department = db.get(Department, row.department_id) if row.department_id else None
        category = db.get(GrievanceCategory, row.category_id) if row.category_id else None
        result.append({"id": row.id, "label": row.label, "duration_hours": row.duration_hours, "warning_threshold_pct": row.warning_threshold_pct, "escalation_level_1_hours": row.escalation_level_1_hours, "department_name": department.name if department else None, "category_name": category.name if category else None, "is_demo": row.is_demo})
    return result


@router.post("/admin/sla-rules", status_code=201)
def create_sla(payload: SlaIn, user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = SlaRule(label=payload.label, department_id=payload.department_id, category_id=payload.category_id, duration_hours=payload.duration_hours, warning_threshold_pct=payload.warning_threshold_pct, is_demo=True)
    db.add(row)
    audit(db, actor=user.id, actor_role="ADMIN", action="SLA_CREATED", explanation=payload.label)
    db.commit()
    return {"id": row.id}


@router.get("/admin/audit-logs")
def audit_logs(user: User = Depends(require_roles("ADMIN", "OFFICER")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200)).all()
    return [
        {"id": row.id, "actor": "AI system" if row.actor == "AI_SYSTEM" else row.actor_role, "actor_role": row.actor_role, "agent_name": row.agent_name, "model_name": row.model_name, "grievance_id": row.grievance_id, "action": row.action, "confidence": row.confidence, "explanation": row.explanation, "policy_rule": row.policy_rule, "tool_result": row.tool_result, "workflow_id": row.workflow_id, "created_at": row.created_at.isoformat()}
        for row in rows
    ]


@router.get("/admin/agent-traces")
def traces(user: User = Depends(require_roles("ADMIN", "OFFICER")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AgentTrace).order_by(AgentTrace.created_at.desc()).limit(100)).all()
    agents = [
        {"name": "INTAKE", "state": "active", "mode": "Rule-based multilingual draft"},
        {"name": "CLASSIFICATION", "state": "standby", "mode": "Keyword routing until LangGraph phase"},
        {"name": "RAG", "state": "blocked", "mode": "Waiting for official history CSV"},
        {"name": "DUPLICATE", "state": "standby", "mode": "Demo incident group only"},
        {"name": "POLICY", "state": "active", "mode": "Sensitive cases held for review"},
        {"name": "PREDICTIVE", "state": "standby", "mode": "Deadline risk from configured SLA hours"},
        {"name": "ACTION", "state": "active", "mode": "Authorized status and assignment APIs"},
        {"name": "SUPERVISOR", "state": "standby", "mode": "LangGraph checkpointing is not enabled yet"},
    ]
    return {"agents": agents, "traces": [{"id": row.id, "workflow_id": row.workflow_id, "agent_name": row.agent_name, "status": row.status, "latency_ms": row.latency_ms, "token_usage": row.token_usage, "error_message": row.error_message, "redacted_payload_json": row.redacted_payload_json, "created_at": row.created_at.isoformat()} for row in rows]}


@router.get("/admin/datasets/status")
def dataset_status(user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    return _dataset_report()


@router.post("/admin/datasets/upload")
async def upload_dataset(file: UploadFile = File(...), user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    if file.filename not in OFFICIAL_FILES:
        raise HTTPException(status_code=400, detail=f"Upload one of: {', '.join(OFFICIAL_FILES)}")
    raw = Path(settings.raw_data_dir)
    raw.mkdir(parents=True, exist_ok=True)
    destination = raw / file.filename
    content = await file.read()
    destination.write_bytes(content)
    audit(db, actor=user.id, actor_role="ADMIN", action="DATASET_STORED", explanation=f"Stored unmodified file {file.filename}", tool_result="NOT_IMPORTED")
    db.commit()
    return {"message": "File stored unmodified. Click Import to load validated rows into the database.", "report": _inspect_csv(destination)}


@router.post("/admin/datasets/import")
def import_datasets(user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    raw = Path(settings.raw_data_dir)
    result = import_hackfusion_datasets(db, raw, user.id)
    return {"message": "Dataset import completed.", **result}


def _dataset_report() -> dict:
    raw = Path(settings.raw_data_dir)
    files = []
    for name in OFFICIAL_FILES:
        path = raw / name
        expected = EXPECTED_HEADERS.get(name, [])
        if path.exists():
            info = _inspect_csv(path)
            files.append({"name": name, "present": True, "expected_headers": expected, **info})
        else:
            files.append({"name": name, "present": False, "headers": [], "expected_headers": expected, "row_count": 0, "message": "Upload the official HackFusion CSV file below."})
    return {"files": files, "import_policy": "Files are stored unmodified in data/raw/ and imported strictly in relational order: Departments → Categories & SLAs → Historical Cases."}


def _inspect_csv(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)
    missing = {header: sum(1 for row in rows if not (row.get(header) or "").strip()) for header in headers}
    return {"headers": headers, "row_count": len(rows), "missing_counts": missing, "sample": rows[:3]}


def _load_for_staff(grievance_id: str, user: User, db: Session) -> Grievance:
    grievance = _reload(grievance_id, db)
    if grievance is None or not can_view(grievance, user, db):
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return grievance


def _load_owned(grievance_id: str, user: User, db: Session) -> Grievance:
    grievance = _reload(grievance_id, db)
    if grievance is None or grievance.citizen_id != user.id:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return grievance


def _reload(grievance_id: str, db: Session) -> Grievance | None:
    return db.scalar(select(Grievance).options(selectinload(Grievance.category), selectinload(Grievance.department), selectinload(Grievance.location), selectinload(Grievance.citizen)).where(Grievance.id == grievance_id))


def _open_dispute(db: Session, grievance: Grievance, user: User, reason: str, evidence: str = "") -> None:
    previous = grievance.status
    db.add(Dispute(grievance_id=grievance.id, citizen_id=user.id, reason=reason, evidence_note=evidence, reopened_from_status=previous, status="OPEN"))
    if previous != "REOPENED":
        try:
            change_status(db, grievance, "REOPENED", user, reason)
        except ValueError:
            change_status(db, grievance, "DISPUTED", user, reason)
            change_status(db, grievance, "REOPENED", user, "Dispute automatically reopened the grievance.")
    grievance.sla_risk_level = "HIGH"
    # Extension 07: idempotently escalate one level on citizen dispute
    from app.services.extensions import escalate_grievance_once
    dispute_count = db.query(Dispute).filter(Dispute.grievance_id == grievance.id).count()
    escalate_grievance_once(
        db,
        grievance=grievance,
        trigger_key=f"dispute-{grievance.id}-{dispute_count}",
        trigger_type="CITIZEN_DISPUTE",
        reason=reason,
        next_deadline_hours=24,
    )
    notify(db, user_id=user.id, grievance_id=grievance.id, template="COMPLAINT_REOPENED", title=f"{grievance.reference_number} reopened", body="Your dispute reopened and escalated this grievance.")
    audit(db, actor=user.id, actor_role="CITIZEN", action="DISPUTE_REOPENED", explanation=reason[:240], grievance_id=grievance.id, policy_rule="DISPUTE_AUTO_REOPEN")


# Mount HackFusion 4.0 Extensions (01–07) & WorkOrders router
from app.api.v1.extensions_router import router as extensions_router  # noqa: E402
from app.integrations.whatsapp.webhook import router as whatsapp_router  # noqa: E402
from app.api.v1.voice_router import router as voice_router  # noqa: E402
router.include_router(extensions_router)
router.include_router(whatsapp_router)
router.include_router(voice_router)
