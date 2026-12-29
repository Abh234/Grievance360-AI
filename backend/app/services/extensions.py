"""HackFusion 4.0 Extensions Engine (01, 03, 04, 05, 06, 07) + Core PS WorkOrders & Holistic Priority."""

import hashlib
import io
import json
import math
import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Attachment,
    AuditLog,
    Department,
    Escalation,
    EscalationEvent,
    Grievance,
    GrievanceCategory,
    GrievanceTask,
    HistoricalCase,
    Notification,
    PhotoVerification,
    PolicySchemaVersion,
    SavedDraft,
    TaskTransferLog,
    User,
    WorkOrder,
)
from app.services.clock import effective_now
from app.services.security_guard import redact_sensitive_pii

# ---------------------------------------------------------------------------
# Helper: holistic priority scoring (Responsible AI Rule 02)
# ---------------------------------------------------------------------------
_POP_WEIGHTS = {
    "individual": 0.25,
    "household": 0.40,
    "street": 0.65,
    "ward": 0.85,
    "district": 1.0,
}

_URGENCY_WEIGHTS = {
    "low": 0.25,
    "medium": 0.55,
    "high": 0.85,
    "critical": 1.0,
}


def compute_holistic_priority(
    *,
    is_sensitive: bool = False,
    urgency: str = "Medium",
    affected_population: str = "street",
    severity_hint: float | None = None,
) -> tuple[float, str, float]:
    """Compute transparent priority score from severity, urgency, and affected population (NOT raw count)."""
    sev = severity_hint if severity_hint is not None else (0.95 if is_sensitive else 0.55)
    sev = max(0.0, min(1.0, float(sev)))
    urg = _URGENCY_WEIGHTS.get((urgency or "medium").strip().lower(), 0.55)
    pop = _POP_WEIGHTS.get((affected_population or "street").strip().lower(), 0.60)
    score = round(0.40 * sev + 0.35 * urg + 0.25 * pop, 3)
    if is_sensitive or score >= 0.80:
        label = "Critical" if score >= 0.90 else "High"
    elif score >= 0.50:
        label = "Medium"
    else:
        label = "Low"
    return score, label, round(sev, 3)


def _log_audit(
    db: Session,
    *,
    actor: str,
    actor_role: str,
    action: str,
    explanation: str,
    grievance_id: str | None = None,
    agent_name: str | None = None,
    policy_rule: str = "",
    tool_result: str = "",
    confidence: float | None = None,
) -> None:
    db.add(
        AuditLog(
            actor=actor,
            actor_role=actor_role,
            action=action,
            explanation=redact_sensitive_pii(explanation)[:500],
            grievance_id=grievance_id,
            agent_name=agent_name,
            policy_rule=policy_rule,
            tool_result=redact_sensitive_pii(tool_result)[:500],
            confidence=confidence,
        )
    )


def _notify_user(
    db: Session,
    *,
    user_id: str,
    title: str,
    body: str,
    template: str = "EXTENSION_UPDATE",
    grievance_id: str | None = None,
) -> None:
    for channel in ("IN_APP", "EMAIL_MOCK", "WHATSAPP_MOCK"):
        db.add(
            Notification(
                user_id=user_id,
                grievance_id=grievance_id,
                channel=channel,
                template=template,
                title=title[:180],
                body=body,
                delivery_status="SENT" if channel == "IN_APP" else "SIMULATED",
            )
        )


def ensure_work_order(
    db: Session,
    *,
    grievance: Grievance,
    department: Department | None,
    assignee: str = "",
    summary: str = "",
    policy_version: int = 1,
    idempotency_key: str,
) -> tuple[WorkOrder, bool]:
    """Create a mock department WorkOrder idempotently. Returns (work_order, created)."""
    existing = db.scalar(select(WorkOrder).where(WorkOrder.idempotency_key == idempotency_key))
    if existing is not None:
        return existing, False

    code = f"WO-{secrets.token_hex(3).upper()}"
    webhook_id = (department.mock_webhook_id if department and department.mock_webhook_id else f"MOCK-WEBHOOK-{department.code if department else 'GEN'}")
    channel = department.contact_channel if department and department.contact_channel else "Mock email + mock webhook"
    payload = {
        "work_order_code": code,
        "grievance_reference": grievance.reference_number,
        "department_code": department.code if department else "",
        "department_name": department.name if department else "",
        "mock_webhook_id": webhook_id,
        "contact_email_demo": department.contact_email if department else "",
        "policy_version": policy_version,
        "is_synthetic_demo": True,
    }
    wo = WorkOrder(
        work_order_code=code,
        grievance_id=grievance.id,
        department_id=department.id if department else grievance.department_id,
        assignee=assignee or (f"{department.name} - Duty Officer (Demo)" if department else "Duty Officer"),
        mock_webhook_id=webhook_id,
        channel=channel,
        status="OPEN",
        summary=summary or f"Work order for {grievance.reference_number}",
        policy_version=policy_version,
        idempotency_key=idempotency_key,
        payload_json=json.dumps(payload),
    )
    db.add(wo)
    db.flush()
    return wo, True


# ---------------------------------------------------------------------------
# EXTENSION 01: Live Policy & Schema Changes (V1 -> V2 -> V3 -> V4)
# ---------------------------------------------------------------------------
BUILTIN_POLICY_PRESETS: dict[str, dict[str, Any]] = {
    "V2": {
        "version_number": 2,
        "version_label": "V2",
        "description": "Transfer pothole category (C001) to Road Inspection Unit, tighten SLA from 5d to 4d, and require nearest_landmark.",
        "category_updates": [
            {
                "category_code": "C001",
                "new_department_code": "D021",
                "new_department_name": "Road Inspection Unit",
                "new_sla_days": 4,
                "add_required_fields": ["nearest_landmark"],
                "default_assignee": "Road Inspection Unit - Duty Officer (Demo)",
            }
        ],
    },
    "V3": {
        "version_number": 3,
        "version_label": "V3",
        "description": "Tighten Water Pipeline Leakage (C003) SLA to 2d and require estimated_affected_households.",
        "category_updates": [
            {
                "category_code": "C003",
                "new_sla_days": 2,
                "add_required_fields": ["estimated_affected_households"],
            }
        ],
    },
    "V4": {
        "version_number": 4,
        "version_label": "V4",
        "description": "Enforce strict human-review-only policy on Road Inspection (C001) and add road_width_class required field.",
        "category_updates": [
            {
                "category_code": "C001",
                "auto_resolution_allowed": False,
                "add_required_fields": ["road_width_class"],
            }
        ],
    },
}


def get_policy_versions(db: Session) -> list[dict]:
    rows = db.scalars(select(PolicySchemaVersion).order_by(PolicySchemaVersion.version_number.asc())).all()
    if not rows:
        return [
            {
                "version_number": 1,
                "version_label": "V1",
                "status": "APPLIED",
                "description": "Baseline official HackFusion 4.0 synthetic policy & schema (from CSVs).",
                "affected_grievances_count": 0,
                "error_message": "",
                "applied_by": "SYSTEM_SEED",
                "applied_at": datetime.now(timezone.utc).isoformat(),
                "payload": {},
            }
        ]
    return [
        {
            "version_number": r.version_number,
            "version_label": r.version_label,
            "status": r.status,
            "description": r.description,
            "affected_grievances_count": r.affected_grievances_count,
            "error_message": r.error_message,
            "applied_by": r.applied_by,
            "applied_at": r.applied_at.isoformat() if r.applied_at else None,
            "payload": json.loads(r.payload_json or "{}"),
        }
        for r in rows
    ]


def apply_policy_schema_update(
    db: Session,
    *,
    payload: dict[str, Any],
    actor: User,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Apply a live policy/schema update in strict order (V2 -> V3 -> V4) without restart.

    - Rejects invalid updates while keeping previous rules active.
    - Re-applying an identical update is idempotent (never creates a second work order).
    - Migrates open grievances keeping same ID & history, recalculating deadline from original submission.
    """
    version_num = int(payload.get("version_number") or 0)
    version_label = str(payload.get("version_label") or f"V{version_num}").strip().upper()
    idem = idempotency_key or f"policy-{version_label}"

    # Check idempotency: already applied?
    existing_ver = db.scalar(
        select(PolicySchemaVersion).where(PolicySchemaVersion.version_number == version_num, PolicySchemaVersion.status == "APPLIED")
    )
    if existing_ver is not None:
        return {
            "status": "ALREADY_APPLIED",
            "idempotent": True,
            "version_label": existing_ver.version_label,
            "version_number": existing_ver.version_number,
            "affected_grievances_count": existing_ver.affected_grievances_count,
            "message": f"{existing_ver.version_label} is already active. No duplicate work order or rule change applied.",
        }

    # Check strict ordering (current highest applied version + 1)
    max_applied = db.scalar(
        select(func.max(PolicySchemaVersion.version_number)).where(PolicySchemaVersion.status == "APPLIED")
    )
    current_version = max_applied if max_applied is not None else 1
    expected_next = current_version + 1

    updates = payload.get("category_updates") or []
    errors: list[str] = []
    if version_num <= 1:
        errors.append("Version number must be >= 2 (V1 is baseline).")
    elif version_num != expected_next:
        errors.append(f"Out-of-order update: active version is V{current_version}, expected V{expected_next}, got {version_label}.")
    if not isinstance(updates, list) or not updates:
        errors.append("category_updates must be a non-empty list.")
    else:
        for idx, upd in enumerate(updates):
            if not upd.get("category_code"):
                errors.append(f"Update #{idx + 1}: missing category_code.")
            if "new_sla_days" in upd:
                try:
                    days = int(upd["new_sla_days"])
                    if days < 1 or days > 90:
                        errors.append(f"Update #{idx + 1}: new_sla_days must be between 1 and 90 (got {days}).")
                except Exception:
                    errors.append(f"Update #{idx + 1}: new_sla_days must be a valid integer.")

    if errors:
        err_msg = " ".join(errors)
        _log_audit(
            db,
            actor=actor.id,
            actor_role=actor.role,
            action="POLICY_SCHEMA_UPDATE_REJECTED",
            explanation=f"Rejected {version_label}: {err_msg} Previous rules (V{current_version}) remain active.",
            policy_rule="LIVE_POLICY_STRICT_ORDER_AND_VALIDATION",
        )
        return {
            "status": "REJECTED",
            "idempotent": False,
            "version_label": version_label,
            "active_version": f"V{current_version}",
            "error": err_msg,
            "message": f"Update {version_label} rejected. Previous rules (V{current_version}) remain active.",
        }

    # Ensure baseline V1 record exists for audit trail
    if db.scalar(select(PolicySchemaVersion).where(PolicySchemaVersion.version_number == 1)) is None:
        db.add(
            PolicySchemaVersion(
                version_number=1,
                version_label="V1",
                status="APPLIED",
                description="Baseline official HackFusion 4.0 CSV policy & schema.",
                payload_json="{}",
                applied_by="SYSTEM_SEED",
                idempotency_key="policy-V1",
            )
        )
        db.flush()

    affected_grievances: list[str] = []
    work_orders_created = 0

    open_statuses = {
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

    for upd in updates:
        code = str(upd["category_code"]).strip().upper()
        cat = db.scalar(select(GrievanceCategory).where(GrievanceCategory.code == code))
        if cat is None:
            continue

        # Department transfer (create department live if new_department_code is specified)
        if upd.get("new_department_code"):
            dept_code = str(upd["new_department_code"]).strip().upper()
            dept = db.scalar(select(Department).where(Department.code == dept_code))
            if dept is None:
                dept = Department(
                    code=dept_code,
                    name=str(upd.get("new_department_name") or dept_code),
                    description=f"Live-created department from policy update {version_label}",
                    jurisdiction_scope="District-wide",
                    contact_email=f"demo-{dept_code.lower()}@example.invalid",
                    mock_webhook_id=f"MOCK-WEBHOOK-{dept_code}",
                    contact_channel="Mock email + mock webhook",
                    source_ref=f"live-policy-{version_label}",
                    is_demo=True,
                    is_active=True,
                )
                db.add(dept)
                db.flush()
            cat.department_id = dept.id
        else:
            dept = db.get(Department, cat.department_id) if cat.department_id else None

        if "new_sla_days" in upd:
            cat.default_sla_hours = int(upd["new_sla_days"]) * 24

        if "auto_resolution_allowed" in upd:
            # Safety rule: sensitive/identity_hiding categories can NEVER enable auto_resolution
            if not (cat.is_sensitive or cat.hide_identity):
                cat.auto_resolution_allowed = bool(upd["auto_resolution_allowed"])

        if upd.get("default_assignee"):
            cat.default_assignee = str(upd["default_assignee"])

        # Schema change: merge added required fields
        req_fields = json.loads(cat.required_fields_json or "[]")
        added_fields: list[str] = []
        for f in upd.get("add_required_fields") or []:
            fname = str(f).strip()
            if fname and fname not in req_fields:
                req_fields.append(fname)
                added_fields.append(fname)
        cat.required_fields_json = json.dumps(req_fields)
        cat.version = version_num

        # Migrate open grievances of this category WITHOUT changing ID or history!
        open_cases = db.scalars(
            select(Grievance).where(Grievance.category_id == cat.id, Grievance.status.in_(open_statuses))
        ).all()
        for g in open_cases:
            created_at = g.created_at
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            if dept:
                g.department_id = dept.id
            # Recalculate deadline from ORIGINAL submission timestamp
            g.sla_deadline = created_at + timedelta(hours=cat.default_sla_hours)

            # Determine ONLY missing dynamic fields (citizen does NOT start over)
            extra = json.loads(g.extra_fields_json or "{}")
            missing_dyn = [f for f in req_fields if not str(extra.get(f, "")).strip()]
            g.missing_dynamic_fields_json = json.dumps(missing_dyn)

            # Idempotent work-order per (grievance, version)
            wo, created = ensure_work_order(
                db,
                grievance=g,
                department=dept,
                assignee=cat.default_assignee,
                summary=f"[{version_label}] Re-routed to {dept.name if dept else 'Dept'} | SLA {cat.default_sla_hours // 24}d from original date",
                policy_version=version_num,
                idempotency_key=f"wo-{g.id}-{version_label}",
            )
            if created:
                work_orders_created += 1

            _log_audit(
                db,
                actor="AI_SYSTEM",
                actor_role="AI_SYSTEM",
                agent_name="POLICY_MIGRATION",
                action="LIVE_POLICY_CASE_MIGRATED",
                grievance_id=g.id,
                policy_rule=f"LIVE_POLICY_{version_label}",
                explanation=(
                    f"Migrated {g.reference_number} to {version_label}: dept={dept.name if dept else 'same'}, "
                    f"SLA={cat.default_sla_hours // 24}d from original submission, missing_fields={missing_dyn}."
                ),
                tool_result=f"work_order={wo.work_order_code}, created={created}",
            )
            affected_grievances.append(g.reference_number)

    rec = PolicySchemaVersion(
        version_number=version_num,
        version_label=version_label,
        status="APPLIED",
        description=str(payload.get("description") or f"Applied live policy update {version_label}"),
        payload_json=json.dumps(payload),
        affected_grievances_count=len(set(affected_grievances)),
        applied_by=actor.id,
        idempotency_key=idem,
    )
    db.add(rec)
    db.flush()

    _log_audit(
        db,
        actor=actor.id,
        actor_role=actor.role,
        action="POLICY_SCHEMA_UPDATE_APPLIED",
        explanation=f"Applied {version_label} live without restart. Migrated {len(set(affected_grievances))} open cases; {work_orders_created} new work orders.",
        policy_rule=f"LIVE_POLICY_{version_label}",
    )

    return {
        "status": "APPLIED",
        "idempotent": False,
        "version_label": version_label,
        "version_number": version_num,
        "affected_grievances": sorted(set(affected_grievances)),
        "affected_grievances_count": len(set(affected_grievances)),
        "work_orders_created": work_orders_created,
        "message": f"{version_label} applied live! {len(set(affected_grievances))} open case(s) updated with original IDs preserved.",
    }


# ---------------------------------------------------------------------------
# EXTENSION 03: Department Dependencies & Hand-off Loops
# ---------------------------------------------------------------------------
def _serialize_task(db: Session, task: GrievanceTask, all_by_id: dict[str, GrievanceTask]) -> dict[str, Any]:
    dep = all_by_id.get(task.depends_on_task_id) if task.depends_on_task_id else None
    dept = db.get(Department, task.owner_department_id) if task.owner_department_id else None
    blocked = dep is not None and dep.status != "COMPLETED"
    logs = db.scalars(
        select(TaskTransferLog).where(TaskTransferLog.task_id == task.id).order_by(TaskTransferLog.created_at.asc())
    ).all()
    return {
        "id": task.id,
        "task_code": task.task_code,
        "grievance_id": task.grievance_id,
        "title": task.title,
        "description": task.description,
        "owner_department_id": task.owner_department_id,
        "owner_department_name": dept.name if dept else task.owner_name,
        "owner_department_code": dept.code if dept else "",
        "depends_on_task_id": task.depends_on_task_id,
        "depends_on_task_code": dep.task_code if dep else None,
        "status": task.status,
        "can_start_now": (not blocked) and task.status != "COMPLETED",
        "blocked_reason": f"Waiting on {dep.task_code} ({dep.title}) to complete" if blocked else "",
        "is_required": task.is_required,
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "transfer_count": task.transfer_count,
        "loop_detected": task.loop_detected,
        "escalated_to": task.escalated_to,
        "transfer_history": [
            {
                "from_department": l.from_department_name,
                "to_department": l.to_department_name,
                "reason": l.reason,
                "progress_made": l.progress_made,
                "blocked_as_loop": l.blocked_as_loop,
                "actor": l.actor,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
    }


def get_task_graph(db: Session, grievance_id: str) -> dict[str, Any]:
    tasks = db.scalars(
        select(GrievanceTask).where(GrievanceTask.grievance_id == grievance_id).order_by(GrievanceTask.created_at.asc())
    ).all()
    by_id = {t.id: t for t in tasks}
    serialized = [_serialize_task(db, t, by_id) for t in tasks]
    all_done = all(t.status == "COMPLETED" for t in tasks if t.is_required) if tasks else True
    return {
        "grievance_id": grievance_id,
        "total_tasks": len(tasks),
        "ready_to_start_count": sum(1 for s in serialized if s["can_start_now"]),
        "blocked_count": sum(1 for s in serialized if s["blocked_reason"]),
        "loop_alerts_count": sum(1 for s in serialized if s["loop_detected"]),
        "can_close_grievance": all_done,
        "tasks": serialized,
    }


def create_linked_task(
    db: Session,
    *,
    grievance: Grievance,
    title: str,
    description: str = "",
    owner_department_code: str,
    depends_on_task_id: str | None = None,
    deadline_hours: int = 48,
    actor: User,
) -> GrievanceTask:
    dept = db.scalar(select(Department).where(Department.code == owner_department_code.upper()))
    task = GrievanceTask(
        task_code=f"TSK-{secrets.token_hex(2).upper()}",
        grievance_id=grievance.id,
        title=title[:200],
        description=description,
        owner_department_id=dept.id if dept else None,
        owner_name=dept.name if dept else owner_department_code,
        depends_on_task_id=depends_on_task_id,
        status="BLOCKED" if depends_on_task_id else "READY",
        is_required=True,
        deadline=effective_now(db) + timedelta(hours=max(1, deadline_hours)),
    )
    db.add(task)
    db.flush()
    _log_audit(
        db,
        actor=actor.id,
        actor_role=actor.role,
        action="LINKED_TASK_CREATED",
        grievance_id=grievance.id,
        explanation=f"Created task {task.task_code} ({task.title}) owned by {task.owner_name}.",
    )
    return task


def seed_burst_pipe_demo_tasks(db: Session, grievance: Grievance, actor: User) -> dict[str, Any]:
    """Create the canonical HackFusion Ext 03 dependency graph (Water + Electricity parallel; Road blocked)."""
    existing = db.scalars(select(GrievanceTask).where(GrievanceTask.grievance_id == grievance.id)).all()
    if existing:
        return get_task_graph(db, grievance.id)
    water = create_linked_task(
        db,
        grievance=grievance,
        title="Repair burst water pipeline",
        description="Isolate leak and replace damaged pipe section.",
        owner_department_code="D002",
        deadline_hours=24,
        actor=actor,
    )
    create_linked_task(
        db,
        grievance=grievance,
        title="Inspect adjacent streetlight & wiring",
        description="Runs in parallel with Water Supply pipe repair.",
        owner_department_code="D004",
        deadline_hours=36,
        actor=actor,
    )
    create_linked_task(
        db,
        grievance=grievance,
        title="Resurface damaged road patch",
        description="Blocked until water pipe repair is completed.",
        owner_department_code="D001",
        depends_on_task_id=water.id,
        deadline_hours=72,
        actor=actor,
    )
    return get_task_graph(db, grievance.id)


def update_task_status(db: Session, task: GrievanceTask, new_status: str, actor: User) -> GrievanceTask:
    if task.depends_on_task_id and new_status in {"IN_PROGRESS", "COMPLETED"}:
        dep = db.get(GrievanceTask, task.depends_on_task_id)
        if dep and dep.status != "COMPLETED":
            raise ValueError(f"Task {task.task_code} is blocked until prerequisite {dep.task_code} is COMPLETED.")
    task.status = new_status.upper()
    task.updated_at = effective_now(db)
    # Unlock dependent tasks when completed
    if task.status == "COMPLETED":
        children = db.scalars(select(GrievanceTask).where(GrievanceTask.depends_on_task_id == task.id)).all()
        for child in children:
            if child.status == "BLOCKED":
                child.status = "READY"
    _log_audit(
        db,
        actor=actor.id,
        actor_role=actor.role,
        action="TASK_STATUS_UPDATED",
        grievance_id=task.grievance_id,
        explanation=f"Task {task.task_code} moved to {task.status}.",
    )
    return task


def transfer_task_with_loop_guard(
    db: Session,
    *,
    task: GrievanceTask,
    to_department_code: str,
    reason: str,
    progress_made: bool,
    actor: User,
) -> dict[str, Any]:
    """Transfer a task between departments and stop A -> B -> A ping-pong loops without progress."""
    to_dept = db.scalar(select(Department).where(Department.code == to_department_code.upper()))
    if to_dept is None:
        raise ValueError(f"Unknown target department code: {to_department_code}")

    from_dept = db.get(Department, task.owner_department_id) if task.owner_department_id else None
    from_id = from_dept.id if from_dept else None
    from_name = from_dept.name if from_dept else task.owner_name

    # Check if transferring back to a department that already held it without progress (A -> B -> A loop)
    prior_logs = db.scalars(
        select(TaskTransferLog).where(TaskTransferLog.task_id == task.id).order_by(TaskTransferLog.created_at.asc())
    ).all()
    visited_without_progress = {
        log.from_department_id for log in prior_logs if not log.progress_made and log.from_department_id
    }
    loop_hit = (not progress_made) and (to_dept.id in visited_without_progress)

    if loop_hit:
        task.loop_detected = True
        task.status = "LOOP_ESCALATED"
        task.escalated_to = "Senior District Officer (Demo)"
        db.add(
            TaskTransferLog(
                task_id=task.id,
                from_department_id=from_id,
                to_department_id=to_dept.id,
                from_department_name=from_name,
                to_department_name=to_dept.name,
                reason=reason,
                progress_made=False,
                blocked_as_loop=True,
                actor=actor.id,
            )
        )
        db.add(
            Escalation(
                grievance_id=task.grievance_id,
                level=2,
                reason=f"Hand-off loop stopped on {task.task_code} ({from_name} -> {to_dept.name}) with no progress. Senior officer assigned.",
                recommended_by="AI_SYSTEM:LOOP_GUARD",
                status="OPEN",
            )
        )
        _log_audit(
            db,
            actor="AI_SYSTEM",
            actor_role="AI_SYSTEM",
            agent_name="LOOP_GUARD",
            action="HANDOFF_LOOP_BLOCKED",
            grievance_id=task.grievance_id,
            policy_rule="NO_PING_PONG_TRANSFERS",
            explanation=f"Blocked A->B->A loop on {task.task_code}; escalated responsibility to Senior District Officer.",
        )
        return {
            "transferred": False,
            "loop_detected": True,
            "escalated_to": task.escalated_to,
            "message": f"Hand-off loop detected on {task.task_code}. Transfers stopped and escalated to {task.escalated_to}.",
        }

    task.owner_department_id = to_dept.id
    task.owner_name = to_dept.name
    task.transfer_count += 1
    db.add(
        TaskTransferLog(
            task_id=task.id,
            from_department_id=from_id,
            to_department_id=to_dept.id,
            from_department_name=from_name,
            to_department_name=to_dept.name,
            reason=reason,
            progress_made=progress_made,
            blocked_as_loop=False,
            actor=actor.id,
        )
    )
    db.flush()
    _log_audit(
        db,
        actor=actor.id,
        actor_role=actor.role,
        action="TASK_TRANSFERRED",
        grievance_id=task.grievance_id,
        explanation=f"Task {task.task_code} transferred {from_name} -> {to_dept.name}: {reason}",
    )
    return {
        "transferred": True,
        "loop_detected": False,
        "new_owner": to_dept.name,
        "message": f"Task {task.task_code} transferred to {to_dept.name}.",
    }


# ---------------------------------------------------------------------------
# EXTENSION 04: Field Verification & Anti-Spoofing (SHA-256 + dHash + EXIF)
# ---------------------------------------------------------------------------
def _compute_dhash_hex(image_bytes: bytes) -> str:
    """Compute 64-bit perceptual difference hash (dHash) using Pillow when available."""
    try:
        from PIL import Image  # type: ignore

        img = Image.open(io.BytesIO(image_bytes)).convert("L").resize((9, 8))
        pixels = list(img.getdata())
        bits = 0
        for row in range(8):
            for col in range(8):
                left = pixels[row * 9 + col]
                right = pixels[row * 9 + col + 1]
                bits = (bits << 1) | (1 if left > right else 0)
        return f"{bits:016x}"
    except Exception:
        return ""


def _hamming_distance(hex1: str, hex2: str) -> int | None:
    if not hex1 or not hex2 or len(hex1) != len(hex2):
        return None
    try:
        return bin(int(hex1, 16) ^ int(hex2, 16)).count("1")
    except Exception:
        return None


def _extract_exif_meta(image_bytes: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {"timestamp": None, "latitude": None, "longitude": None}
    try:
        from PIL import ExifTags, Image  # type: ignore

        img = Image.open(io.BytesIO(image_bytes))
        exif = img.getexif()
        if not exif:
            return out
        for tag_id, value in exif.items():
            tag = ExifTags.TAGS.get(tag_id, tag_id)
            if tag in ("DateTimeOriginal", "DateTime"):
                out["timestamp"] = str(value)
    except Exception:
        pass
    return out


def verify_repair_evidence(
    db: Session,
    *,
    grievance: Grievance,
    before_bytes: bytes | None,
    after_bytes: bytes,
    after_filename: str = "after.jpg",
    claimed_timestamp: str | None = None,
    claimed_latitude: float | None = None,
    claimed_longitude: float | None = None,
    actor: User,
) -> PhotoVerification:
    """Compare before/after photos, SHA-256, perceptual dHash, and metadata.

    Missing timestamp/EXIF = UNCERTAIN (ask for more evidence), NEVER proof of cheating.
    AI alone never confirms a repair happened; suspicious/uncertain goes to human review.
    """
    before_sha = hashlib.sha256(before_bytes).hexdigest() if before_bytes else ""
    after_sha = hashlib.sha256(after_bytes).hexdigest()
    before_dhash = _compute_dhash_hex(before_bytes) if before_bytes else ""
    after_dhash = _compute_dhash_hex(after_bytes)
    exif = _extract_exif_meta(after_bytes)
    exif_ts = claimed_timestamp or exif.get("timestamp")
    exif_lat = claimed_latitude if claimed_latitude is not None else exif.get("latitude")
    exif_lon = claimed_longitude if claimed_longitude is not None else exif.get("longitude")

    matched: list[str] = []
    suspicious: list[str] = []
    uncertain: list[str] = []
    reused_from: str | None = None

    # 1. Check exact reuse across prior verifications
    prior = db.scalars(
        select(PhotoVerification).where(PhotoVerification.after_sha256 == after_sha)
    ).all()
    if any(p.grievance_id != grievance.id for p in prior):
        other = next(p for p in prior if p.grievance_id != grievance.id)
        reused_from = other.grievance_id
        suspicious.append(f"Exact image SHA-256 matches photo already submitted for another grievance ({other.grievance_id[:8]}...).")
    elif prior:
        suspicious.append("This exact after-photo was already uploaded earlier on this grievance.")

    # 2. Before vs After comparison
    if before_sha and before_sha == after_sha:
        suspicious.append("After-photo is byte-for-byte identical to the before-photo.")
    elif before_dhash and after_dhash:
        dist = _hamming_distance(before_dhash, after_dhash)
        if dist is not None and dist <= 4:
            suspicious.append(f"After-photo looks nearly identical to before-photo (perceptual distance {dist}/64).")
        elif dist is not None:
            matched.append(f"Visual scene changed between before and after photos (perceptual distance {dist}/64).")
    else:
        uncertain.append("No before-photo or perceptual hash comparison available; upload a clear before-photo for comparison.")

    # 3. Check near-duplicate perceptual hash against OTHER grievances (cropped/re-encoded reuse)
    if after_dhash and not reused_from:
        others = db.scalars(
            select(PhotoVerification).where(
                PhotoVerification.grievance_id != grievance.id,
                PhotoVerification.after_dhash != "",
            )
        ).all()
        for o in others:
            dist = _hamming_distance(after_dhash, o.after_dhash)
            if dist is not None and dist <= 5:
                reused_from = o.grievance_id
                suspicious.append(f"Possible reused/re-encoded photo from another grievance (dHash distance {dist}/64).")
                break

    # 4. Timestamp & location metadata
    if not exif_ts:
        uncertain.append("Missing photo timestamp (EXIF). Request additional evidence — missing metadata alone does not prove fraud.")
    else:
        matched.append(f"Timestamp metadata present: {exif_ts}.")

    if exif_lat is not None and exif_lon is not None and grievance.location and grievance.location.latitude is not None:
        dlat = abs(exif_lat - grievance.location.latitude)
        dlon = abs(exif_lon - grievance.location.longitude)
        approx_km = math.sqrt((dlat * 111) ** 2 + (dlon * 105) ** 2)
        if approx_km > 2.0:
            suspicious.append(f"Photo GPS is ~{approx_km:.1f} km away from reported complaint location.")
        else:
            matched.append(f"Photo GPS aligns within ~{approx_km:.2f} km of complaint location.")
    else:
        uncertain.append("GPS coordinates not available on photo or complaint; location match requires human verification.")

    if suspicious:
        verdict = "SUSPICIOUS"
        requires_human = True
        summary = f"Flagged SUSPICIOUS ({len(suspicious)} issue(s)). Routed to human reviewer; AI alone cannot accept or reject."
    elif uncertain:
        verdict = "UNCERTAIN"
        requires_human = True
        summary = f"Marked UNCERTAIN ({len(uncertain)} missing check(s)). Request clearer evidence or human verification."
    else:
        verdict = "PLAUSIBLE_MATCH"
        requires_human = True  # Per Extension 04: AI alone cannot prove a repair happened
        summary = "Evidence appears plausible and consistent. Still requires officer/citizen confirmation to close."

    pv = PhotoVerification(
        grievance_id=grievance.id,
        before_sha256=before_sha,
        after_sha256=after_sha,
        before_dhash=before_dhash,
        after_dhash=after_dhash,
        exif_timestamp=exif_ts,
        exif_latitude=exif_lat,
        exif_longitude=exif_lon,
        verdict=verdict,
        requires_human_review=requires_human,
        reused_from_grievance_id=reused_from,
        findings_json=json.dumps({"matched": matched, "suspicious": suspicious, "uncertain": uncertain, "filename": after_filename}),
        summary=summary,
    )
    db.add(pv)
    db.flush()
    _log_audit(
        db,
        actor="AI_SYSTEM",
        actor_role="AI_SYSTEM",
        agent_name="EVIDENCE_VERIFIER",
        action="PHOTO_VERIFICATION_COMPLETED",
        grievance_id=grievance.id,
        policy_rule="AI_CANNOT_PROVE_REPAIR_ALONE",
        explanation=summary,
        tool_result=f"verdict={verdict}, human_review={requires_human}",
    )
    return pv


# ---------------------------------------------------------------------------
# EXTENSION 05: Silent Citizens & Poor Connectivity
# ---------------------------------------------------------------------------
def save_or_update_draft(
    db: Session,
    *,
    citizen: User,
    client_key: str,
    text: str,
    language: str = "en",
    district: str = "Nanded",
    taluka: str = "",
    village_ward: str = "",
    landmark: str = "",
    category_id: str | None = None,
    extra_fields: dict[str, Any] | None = None,
) -> SavedDraft:
    draft = db.scalar(select(SavedDraft).where(SavedDraft.client_key == client_key))
    if draft is None:
        draft = SavedDraft(
            citizen_id=citizen.id,
            client_key=client_key,
            text=text,
            language=language,
            district=district,
            taluka=taluka,
            village_ward=village_ward,
            landmark=landmark,
            category_id=category_id,
            extra_fields_json=json.dumps(extra_fields or {}),
            status="DRAFT",
        )
        db.add(draft)
    else:
        draft.text = text
        draft.language = language
        draft.district = district
        draft.taluka = taluka
        draft.village_ward = village_ward
        draft.landmark = landmark
        draft.category_id = category_id
        draft.extra_fields_json = json.dumps(extra_fields or {})
        draft.updated_at = effective_now(db)
    db.flush()
    return draft


def run_silent_citizen_reminders(db: Session, *, hours_threshold: float = 24.0) -> dict[str, Any]:
    """Send reminders for unanswered drafts & resolution proposals. Silence NEVER closes a case."""
    now = effective_now(db)
    cutoff = now - timedelta(hours=hours_threshold)
    reminded_drafts: list[str] = []
    reminded_cases: list[str] = []

    drafts = db.scalars(select(SavedDraft).where(SavedDraft.status == "DRAFT")).all()
    for d in drafts:
        updated = d.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if updated <= cutoff:
            d.reminder_count += 1
            d.last_reminded_at = now
            _notify_user(
                db,
                user_id=d.citizen_id,
                title="Resume your unfinished grievance draft",
                body="Your saved report is waiting. Please complete and confirm whenever you are back online.",
                template="DRAFT_REMINDER",
            )
            reminded_drafts.append(d.client_key)

    cases = db.scalars(
        select(Grievance).where(Grievance.status.in_(["RESOLUTION_PROPOSED", "AWAITING_REVIEW"]))
    ).all()
    for g in cases:
        updated = g.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if updated <= cutoff:
            g.citizen_reminder_count += 1
            if g.is_sensitive or g.priority in ("High", "Critical"):
                g.needs_human_intervention = True
            _notify_user(
                db,
                user_id=g.citizen_id,
                grievance_id=g.id,
                title=f"Reply needed for {g.reference_number}",
                body="We have not closed your grievance. Silence never counts as agreement — please confirm or dispute.",
                template="SILENT_CITIZEN_REMINDER",
            )
            _log_audit(
                db,
                actor="AI_SYSTEM",
                actor_role="AI_SYSTEM",
                agent_name="CITIZEN_OUTREACH",
                action="SILENT_CITIZEN_REMINDER_SENT",
                grievance_id=g.id,
                policy_rule="SILENCE_NEVER_CLOSES_CASE",
                explanation=f"Sent reminder #{g.citizen_reminder_count}. Case kept open; silence never counts as closure.",
            )
            reminded_cases.append(g.reference_number)

    return {
        "reminded_drafts_count": len(reminded_drafts),
        "reminded_drafts": reminded_drafts,
        "reminded_cases_count": len(reminded_cases),
        "reminded_cases": reminded_cases,
        "policy_note": "Silence never counts as agreement that a problem is fixed.",
    }


# ---------------------------------------------------------------------------
# EXTENSION 06: Recurring Hotspots vs Single-Incident Bursts + Root Causes
# ---------------------------------------------------------------------------
def analyze_recurring_vs_burst(db: Session) -> dict[str, Any]:
    """Separate multiple reports of ONE incident (burst) from recurring failures across months."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    # Historical cases
    hist = db.scalars(select(HistoricalCase).limit(800)).all()
    for h in hist:
        loc = (h.district or "Nanded").strip()
        cat = (h.category_code or "GEN").strip()
        groups[(cat, loc)].append(
            {
                "id": h.source_id,
                "date": "",
                "source": "history",
                "summary": (h.title or h.description)[:90],
                "location": loc,
            }
        )

    # Live grievances (with real dates for temporal separation!)
    live = db.scalars(
        select(Grievance).options(selectinload(Grievance.location), selectinload(Grievance.category))
    ).all()
    live_by_key: dict[tuple[str, str], list[Grievance]] = defaultdict(list)
    for g in live:
        loc = (g.location.village_ward or g.location.taluka or g.location.district if g.location else "Nanded").strip()
        cat = (g.category.code if g.category else "GEN").strip()
        live_by_key[(cat, loc)].append(g)

    patterns: list[dict[str, Any]] = []
    for (cat, loc), items in live_by_key.items():
        if len(items) < 2:
            continue
        sorted_items = sorted(items, key=lambda x: x.created_at)
        dates = [
            (x.created_at.replace(tzinfo=timezone.utc) if x.created_at.tzinfo is None else x.created_at)
            for x in sorted_items
        ]
        span_days = (dates[-1] - dates[0]).total_seconds() / 86400.0
        distinct_months = {(d.year, d.month) for d in dates}

        if len(distinct_months) >= 2 or span_days >= 14.0:
            pattern_type = "RECURRING_ROOT_CAUSE"
            hypothesis = f"Repeated {cat} failures in {loc} across {len(distinct_months)} month(s) ({span_days:.0f} days apart) suggest an underlying systemic defect (e.g., damaged pipe/sub-base)."
            recommendation = f"Schedule a preventive engineering inspection in {loc} before issuing another temporary patch."
            uncertainty = "Correlation from complaint timestamps and locations only; physical field inspection required to confirm root cause."
        else:
            pattern_type = "SINGLE_INCIDENT_BURST"
            hypothesis = f"{len(items)} reports arrived within {span_days:.1f} day(s) in {loc} — likely multiple citizens reporting the same active incident."
            recommendation = "Coordinate as one incident cluster while keeping every citizen's individual GRV-* reference intact."
            uncertainty = "Short time window strongly favors one event, but officer review confirms whether sites are distinct."

        patterns.append(
            {
                "category_code": cat,
                "location": loc,
                "pattern_type": pattern_type,
                "case_count": len(items),
                "span_days": round(span_days, 1),
                "distinct_months": len(distinct_months),
                "cited_cases": [
                    {"reference_number": x.reference_number, "date": d.date().isoformat(), "status": x.status}
                    for x, d in zip(sorted_items, dates)
                ],
                "root_cause_hypothesis": hypothesis,
                "recommended_action": recommendation,
                "uncertainty_note": uncertainty,
            }
        )

    # Also summarize top historical chronic clusters (clearly labeled synthetic history)
    chronic_history = sorted(
        [
            {
                "category_code": cat,
                "location": loc,
                "historical_count": len(items),
                "sample_ids": [i["id"] for i in items[:3]],
            }
            for (cat, loc), items in groups.items()
            if len(items) >= 8
        ],
        key=lambda x: x["historical_count"],
        reverse=True,
    )[:6]

    return {
        "live_patterns": sorted(patterns, key=lambda x: (x["pattern_type"] != "RECURRING_ROOT_CAUSE", -x["case_count"])),
        "chronic_historical_hotspots": chronic_history,
        "methodology": "Bursts (<14 days, same month) are grouped as single incidents; failures spanning >=14 days or >=2 months indicate possible recurring root causes.",
    }


# ---------------------------------------------------------------------------
# EXTENSION 07: Multi-Level Reopening & Escalating Missed Deadlines
# ---------------------------------------------------------------------------
ESCALATION_ROLES = {
    0: "DUTY_OFFICER",
    1: "SUPERVISOR",
    2: "SENIOR_OFFICER",
    3: "HUMAN_INTERVENTION",
}


def escalate_grievance_once(
    db: Session,
    *,
    grievance: Grievance,
    trigger_key: str,
    trigger_type: str,
    reason: str,
    next_deadline_hours: int = 24,
) -> dict[str, Any]:
    """Advance a grievance ONE escalation level idempotently (Duty -> Supervisor -> Senior -> Human Intervention)."""
    existing = db.scalar(select(EscalationEvent).where(EscalationEvent.trigger_key == trigger_key))
    if existing is not None:
        return {
            "processed": False,
            "idempotent": True,
            "level": existing.to_level,
            "owner_role": existing.new_owner_role,
            "message": f"Trigger '{trigger_key}' was already processed once.",
        }

    now = effective_now(db)
    from_level = int(grievance.escalation_level or 0)
    to_level = min(3, from_level + 1)
    new_owner = ESCALATION_ROLES[to_level]
    needs_intervention = to_level >= 3
    prev_deadline = grievance.sla_deadline
    new_deadline = now + timedelta(hours=max(1, next_deadline_hours))

    grievance.escalation_level = to_level
    grievance.sla_deadline = new_deadline
    grievance.sla_risk_level = "HIGH"
    grievance.needs_human_intervention = needs_intervention
    grievance.status = "ESCALATED" if trigger_type == "SLA_MISSED" else "REOPENED"
    grievance.updated_at = now

    evt = EscalationEvent(
        grievance_id=grievance.id,
        trigger_key=trigger_key,
        trigger_type=trigger_type,
        from_level=from_level,
        to_level=to_level,
        new_owner_role=new_owner,
        previous_deadline=prev_deadline,
        new_deadline=new_deadline,
        reason=reason,
        needs_human_intervention=needs_intervention,
    )
    db.add(evt)
    db.flush()
    db.add(
        Escalation(
            grievance_id=grievance.id,
            level=to_level,
            reason=f"[{new_owner}] {reason}",
            recommended_by=f"AI_SYSTEM:{trigger_type}",
            status="OPEN",
        )
    )
    _notify_user(
        db,
        user_id=grievance.citizen_id,
        grievance_id=grievance.id,
        title=f"{grievance.reference_number} escalated to {new_owner.replace('_', ' ').title()}",
        body=f"{reason}. New review deadline set while preserving original submission history.",
        template="ESCALATION_LEVEL_UP",
    )
    _log_audit(
        db,
        actor="AI_SYSTEM",
        actor_role="AI_SYSTEM",
        agent_name="ESCALATION_ENGINE",
        action="ESCALATION_LEVEL_ADVANCED",
        grievance_id=grievance.id,
        policy_rule=trigger_type,
        explanation=(
            f"Escalated {grievance.reference_number} L{from_level} -> L{to_level} ({new_owner}). "
            f"Original age preserved; human_intervention={needs_intervention}."
        ),
        tool_result=f"trigger_key={trigger_key}, new_deadline={new_deadline.isoformat()}",
    )
    return {
        "processed": True,
        "idempotent": False,
        "from_level": from_level,
        "to_level": to_level,
        "owner_role": new_owner,
        "needs_human_intervention": needs_intervention,
        "previous_deadline": prev_deadline.isoformat() if prev_deadline else None,
        "new_deadline": new_deadline.isoformat(),
        "trigger_key": trigger_key,
    }


def run_multilevel_sla_scan(db: Session) -> dict[str, Any]:
    """Scan open grievances using effective_now(db) (simulated clock aware) and escalate missed SLAs once per level."""
    now = effective_now(db)
    open_cases = db.scalars(
        select(Grievance).where(
            Grievance.status.notin_(["RESOLVED", "CLOSED"]),
            Grievance.sla_deadline.is_not(None),
        )
    ).all()
    escalated: list[dict[str, Any]] = []
    for g in open_cases:
        deadline = g.sla_deadline
        if deadline is None:
            continue
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        if now > deadline:
            cur_lvl = int(g.escalation_level or 0)
            trigger_key = f"sla-miss-{g.id}-L{cur_lvl}-{deadline.strftime('%Y%m%d%H%M')}"
            res = escalate_grievance_once(
                db,
                grievance=g,
                trigger_key=trigger_key,
                trigger_type="SLA_MISSED",
                reason=f"Missed L{cur_lvl} ({ESCALATION_ROLES[cur_lvl]}) deadline at {deadline.strftime('%Y-%m-%d %H:%M UTC')}.",
                next_deadline_hours=24,
            )
            if res["processed"]:
                escalated.append({"reference_number": g.reference_number, **res})
    return {
        "effective_now": now.isoformat(),
        "escalated_count": len(escalated),
        "escalated": escalated,
    }
