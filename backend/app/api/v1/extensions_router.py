"""HackFusion 4.0 Extensions REST API (Extensions 01–07 + Core PS WorkOrders)."""

import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models import (
    Department,
    DynamicFieldDef,
    EscalationEvent,
    Grievance,
    GrievanceCategory,
    GrievanceTask,
    LocalRule,
    PhotoVerification,
    SavedDraft,
    User,
    WorkOrder,
)
from app.services.clock import advance_clock, get_clock_status, reset_clock
from app.services.policy_pack_loader import (
    apply_official_policy_pack,
    evaluate_policy_cases,
    inspect_available_packs,
    resolve_effective_policy,
    validate_answers_against_active_schema,
)
from app.services.extensions import (
    BUILTIN_POLICY_PRESETS,
    analyze_recurring_vs_burst,
    apply_policy_schema_update,
    create_linked_task,
    ensure_work_order,
    escalate_grievance_once,
    get_policy_versions,
    get_task_graph,
    run_multilevel_sla_scan,
    run_silent_citizen_reminders,
    save_or_update_draft,
    seed_burst_pipe_demo_tasks,
    transfer_task_with_loop_guard,
    update_task_status,
    verify_repair_evidence,
)
from app.services.security_guard import scan_for_prompt_injection

router = APIRouter(prefix="/extensions", tags=["HackFusion Extensions (01–07)"])


# --- Schemas ---
class PolicyApplyIn(BaseModel):
    preset: str | None = None
    payload: dict[str, Any] | None = None
    idempotency_key: str | None = None


class InjectionScanIn(BaseModel):
    text: str = Field(min_length=1)
    source: str = "complaint"


class TaskCreateIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    owner_department_code: str
    depends_on_task_id: str | None = None
    deadline_hours: int = Field(default=48, ge=1, le=720)


class TaskStatusIn(BaseModel):
    status: str


class TaskTransferIn(BaseModel):
    to_department_code: str
    reason: str = Field(min_length=3)
    progress_made: bool = False


class DraftSaveIn(BaseModel):
    client_key: str = Field(min_length=4, max_length=120)
    text: str = ""
    language: str = "en"
    district: str = "Nanded"
    taluka: str = ""
    village_ward: str = ""
    landmark: str = ""
    category_id: str | None = None
    extra_fields: dict[str, Any] = Field(default_factory=dict)


class ClockAdvanceIn(BaseModel):
    hours: float = Field(gt=0, le=2000)
    note: str = "Demo simulated clock advance"


class WorkOrderCreateIn(BaseModel):
    grievance_id: str
    assignee: str = ""
    summary: str = ""
    idempotency_key: str | None = None


class EscalateNowIn(BaseModel):
    trigger_type: str = "CITIZEN_DISPUTE"
    trigger_key: str | None = None
    reason: str = "Citizen disputed proposed resolution"
    next_deadline_hours: int = Field(default=24, ge=1, le=240)


# --- CORE PS: Work Orders ---
@router.get("/work-orders")
def list_work_orders(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    rows = db.scalars(select(WorkOrder).order_by(WorkOrder.created_at.desc()).limit(100)).all()
    return [
        {
            "id": w.id,
            "work_order_code": w.work_order_code,
            "grievance_id": w.grievance_id,
            "department_id": w.department_id,
            "assignee": w.assignee,
            "mock_webhook_id": w.mock_webhook_id,
            "channel": w.channel,
            "status": w.status,
            "summary": w.summary,
            "policy_version": w.policy_version,
            "idempotency_key": w.idempotency_key,
            "created_at": w.created_at.isoformat() if w.created_at else None,
        }
        for w in rows
    ]


@router.post("/work-orders")
def create_work_order(
    body: WorkOrderCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    g = db.get(Grievance, body.grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    dept = db.get(Department, g.department_id) if g.department_id else None
    cat = db.get(GrievanceCategory, g.category_id) if g.category_id else None
    wo, created = ensure_work_order(
        db,
        grievance=g,
        department=dept,
        assignee=body.assignee or (cat.default_assignee if cat else ""),
        summary=body.summary or f"Work order for {g.reference_number}",
        policy_version=int(cat.version if cat else 1),
        idempotency_key=body.idempotency_key or f"wo-manual-{g.id}",
    )
    db.commit()
    return {
        "created": created,
        "idempotent": not created,
        "work_order_code": wo.work_order_code,
        "mock_webhook_id": wo.mock_webhook_id,
        "status": wo.status,
    }


# --- EXTENSION 01: Live Policy & Schema Changes ---
@router.get("/policy/versions")
def policy_versions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {
        "versions": get_policy_versions(db),
        "presets": list(BUILTIN_POLICY_PRESETS.values()),
    }


@router.post("/policy/apply")
def apply_policy(
    body: PolicyApplyIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OFFICER")),
):
    if body.preset:
        preset_key = body.preset.strip().upper()
        if preset_key not in BUILTIN_POLICY_PRESETS:
            raise HTTPException(status_code=400, detail=f"Unknown preset '{preset_key}'. Choose V2, V3, or V4.")
        payload = BUILTIN_POLICY_PRESETS[preset_key]
    elif body.payload:
        payload = body.payload
    else:
        raise HTTPException(status_code=400, detail="Provide either preset (V2/V3/V4) or custom payload.")
    result = apply_policy_schema_update(db, payload=payload, actor=user, idempotency_key=body.idempotency_key)
    db.commit()
    return result


# --- EXTENSION 01: Official V2/V3/V4 Policy Packs, Dynamic Fields & Local Rules ---
class ValidateAnswersIn(BaseModel):
    category_code: str
    answers: dict[str, Any] = Field(default_factory=dict)


@router.get("/policy/packs")
def list_official_packs(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {"packs": inspect_available_packs(db)}


@router.post("/policy/packs/{version}/apply")
def apply_official_pack_endpoint(
    version: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OFFICER")),
):
    result = apply_official_policy_pack(db, version_label=version, actor=user)
    db.commit()
    return result


@router.get("/policy/fields")
def list_active_dynamic_fields(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(DynamicFieldDef).order_by(DynamicFieldDef.version.asc(), DynamicFieldDef.field_id.asc())).all()
    return [
        {
            "field_id": r.field_id,
            "prompt": r.prompt,
            "type": r.field_type,
            "constraint": r.constraint_expr,
            "version": r.version,
        }
        for r in rows
    ]


@router.get("/policy/local-rules")
def list_local_rules(
    category_code: str | None = None,
    taluka: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(LocalRule)
    if category_code:
        q = q.where(LocalRule.category_code == category_code.upper())
    if taluka:
        q = q.where(LocalRule.taluka.ilike(taluka.strip()))
    rows = db.scalars(q.order_by(LocalRule.category_code.asc(), LocalRule.taluka.asc()).limit(200)).all()
    return [
        {
            "category_code": r.category_code,
            "taluka": r.taluka,
            "department_code": r.department_code,
            "sla_days": r.sla_days,
            "require_review": r.require_review,
            "version": r.version,
        }
        for r in rows
    ]


@router.get("/policy/effective")
def effective_policy_endpoint(
    category_code: str,
    taluka: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return resolve_effective_policy(db, category_code=category_code, taluka=taluka)


@router.post("/policy/validate-answers")
def validate_answers_endpoint(
    body: ValidateAnswersIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return validate_answers_against_active_schema(db, category_code=body.category_code, answers=body.answers)


@router.post("/policy/evaluate-cases")
def evaluate_cases_endpoint(
    version: str = "V2",
    limit: int = 8000,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OFFICER")),
):
    try:
        return evaluate_policy_cases(db, version_label=version, limit=limit)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# --- EXTENSION 02: Adversarial Inputs & Prompt Injection ---
@router.post("/security/scan")
def security_scan(body: InjectionScanIn, user: User = Depends(get_current_user)):
    res = scan_for_prompt_injection(body.text, source=body.source)
    return {
        "flagged": res.flagged,
        "risk_level": res.risk_level,
        "matched_rules": res.matched_rules,
        "blocked_actions": res.blocked_actions,
        "sanitized_text": res.sanitized_text,
        "reason": res.reason,
        "permissions_changed": False,
    }


# --- EXTENSION 03: Department Dependencies & Hand-off Loops ---
@router.get("/grievances/{grievance_id}/tasks")
def list_tasks(
    grievance_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if db.get(Grievance, grievance_id) is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    return get_task_graph(db, grievance_id)


@router.post("/grievances/{grievance_id}/tasks")
def add_task(
    grievance_id: str,
    body: TaskCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    g = db.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    create_linked_task(
        db,
        grievance=g,
        title=body.title,
        description=body.description,
        owner_department_code=body.owner_department_code,
        depends_on_task_id=body.depends_on_task_id,
        deadline_hours=body.deadline_hours,
        actor=user,
    )
    db.commit()
    return get_task_graph(db, grievance_id)


@router.post("/grievances/{grievance_id}/tasks/seed-demo")
def seed_demo_tasks(
    grievance_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    g = db.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    graph = seed_burst_pipe_demo_tasks(db, g, user)
    db.commit()
    return graph


@router.patch("/tasks/{task_id}/status")
def set_task_status(
    task_id: str,
    body: TaskStatusIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    task = db.get(GrievanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    try:
        update_task_status(db, task, body.status, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return get_task_graph(db, task.grievance_id)


@router.post("/tasks/{task_id}/transfer")
def transfer_task(
    task_id: str,
    body: TaskTransferIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    task = db.get(GrievanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    try:
        res = transfer_task_with_loop_guard(
            db,
            task=task,
            to_department_code=body.to_department_code,
            reason=body.reason,
            progress_made=body.progress_made,
            actor=user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return {**res, "graph": get_task_graph(db, task.grievance_id)}


# --- EXTENSION 04: Field Verification & Anti-Spoofing ---
@router.post("/grievances/{grievance_id}/verify-photos")
async def verify_photos(
    grievance_id: str,
    after_photo: UploadFile = File(...),
    before_photo: UploadFile | None = File(default=None),
    claimed_timestamp: str | None = Form(default=None),
    claimed_latitude: float | None = Form(default=None),
    claimed_longitude: float | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    g = db.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    after_bytes = await after_photo.read()
    before_bytes = await before_photo.read() if before_photo is not None else None
    pv = verify_repair_evidence(
        db,
        grievance=g,
        before_bytes=before_bytes,
        after_bytes=after_bytes,
        after_filename=after_photo.filename or "after.jpg",
        claimed_timestamp=claimed_timestamp,
        claimed_latitude=claimed_latitude,
        claimed_longitude=claimed_longitude,
        actor=user,
    )
    db.commit()
    return {
        "id": pv.id,
        "verdict": pv.verdict,
        "requires_human_review": pv.requires_human_review,
        "reused_from_grievance_id": pv.reused_from_grievance_id,
        "before_sha256": pv.before_sha256[:16] if pv.before_sha256 else "",
        "after_sha256": pv.after_sha256[:16],
        "exif_timestamp": pv.exif_timestamp,
        "summary": pv.summary,
        "findings": json.loads(pv.findings_json or "{}"),
    }


@router.get("/grievances/{grievance_id}/verifications")
def list_verifications(
    grievance_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(PhotoVerification)
        .where(PhotoVerification.grievance_id == grievance_id)
        .order_by(PhotoVerification.created_at.desc())
    ).all()
    return [
        {
            "id": pv.id,
            "verdict": pv.verdict,
            "requires_human_review": pv.requires_human_review,
            "reused_from_grievance_id": pv.reused_from_grievance_id,
            "exif_timestamp": pv.exif_timestamp,
            "summary": pv.summary,
            "findings": json.loads(pv.findings_json or "{}"),
            "created_at": pv.created_at.isoformat() if pv.created_at else None,
        }
        for pv in rows
    ]


# --- EXTENSION 05: Resumable Drafts & Silent Citizen Reminders ---
@router.get("/drafts")
def list_saved_drafts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(
        select(SavedDraft).where(SavedDraft.citizen_id == user.id).order_by(SavedDraft.updated_at.desc())
    ).all()
    return [
        {
            "id": d.id,
            "client_key": d.client_key,
            "text": d.text,
            "language": d.language,
            "district": d.district,
            "taluka": d.taluka,
            "village_ward": d.village_ward,
            "landmark": d.landmark,
            "category_id": d.category_id,
            "extra_fields": json.loads(d.extra_fields_json or "{}"),
            "status": d.status,
            "reminder_count": d.reminder_count,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None,
        }
        for d in rows
    ]


@router.post("/drafts")
def save_draft(body: DraftSaveIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    d = save_or_update_draft(
        db,
        citizen=user,
        client_key=body.client_key,
        text=body.text,
        language=body.language,
        district=body.district,
        taluka=body.taluka,
        village_ward=body.village_ward,
        landmark=body.landmark,
        category_id=body.category_id,
        extra_fields=body.extra_fields,
    )
    db.commit()
    return {"id": d.id, "client_key": d.client_key, "status": d.status, "saved": True}


@router.post("/reminders/scan")
def scan_silent_citizens(
    hours_threshold: float = 24.0,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    res = run_silent_citizen_reminders(db, hours_threshold=hours_threshold)
    db.commit()
    return res


# --- EXTENSION 06: Recurring Hotspots vs Single-Incident Bursts ---
@router.get("/hotspots/recurring")
def recurring_hotspots(db: Session = Depends(get_db), user: User = Depends(require_roles("OFFICER", "ADMIN"))):
    return analyze_recurring_vs_burst(db)


# --- EXTENSION 07: Simulated Clock & Multi-Level Escalations ---
@router.get("/clock")
def clock_status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return get_clock_status(db)


@router.post("/clock/advance")
def clock_advance(
    body: ClockAdvanceIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("OFFICER", "ADMIN")),
):
    status = advance_clock(db, body.hours, body.note)
    scan = run_multilevel_sla_scan(db)
    db.commit()
    return {"clock": status, "sla_scan": scan}


@router.post("/clock/reset")
def clock_reset(db: Session = Depends(get_db), user: User = Depends(require_roles("OFFICER", "ADMIN"))):
    status = reset_clock(db)
    db.commit()
    return {"clock": status}


@router.post("/grievances/{grievance_id}/escalate")
def escalate_now(
    grievance_id: str,
    body: EscalateNowIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    g = db.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    key = body.trigger_key or f"{body.trigger_type.lower()}-{g.id}-L{g.escalation_level}"
    res = escalate_grievance_once(
        db,
        grievance=g,
        trigger_key=key,
        trigger_type=body.trigger_type.upper(),
        reason=body.reason,
        next_deadline_hours=body.next_deadline_hours,
    )
    db.commit()
    return res


@router.get("/grievances/{grievance_id}/escalation-timeline")
def escalation_timeline(
    grievance_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    g = db.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found")
    events = db.scalars(
        select(EscalationEvent)
        .where(EscalationEvent.grievance_id == grievance_id)
        .order_by(EscalationEvent.created_at.asc())
    ).all()
    return {
        "grievance_id": g.id,
        "reference_number": g.reference_number,
        "current_level": g.escalation_level,
        "needs_human_intervention": g.needs_human_intervention,
        "original_created_at": g.created_at.isoformat() if g.created_at else None,
        "current_sla_deadline": g.sla_deadline.isoformat() if g.sla_deadline else None,
        "events": [
            {
                "trigger_key": e.trigger_key,
                "trigger_type": e.trigger_type,
                "from_level": e.from_level,
                "to_level": e.to_level,
                "new_owner_role": e.new_owner_role,
                "previous_deadline": e.previous_deadline.isoformat() if e.previous_deadline else None,
                "new_deadline": e.new_deadline.isoformat() if e.new_deadline else None,
                "reason": e.reason,
                "needs_human_intervention": e.needs_human_intervention,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
    }
