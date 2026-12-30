"""Agent 7: Authorized & Idempotent Action Agent."""

import json
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AiDecision,
    Assignment,
    AuditLog,
    Department,
    Escalation,
    Grievance,
    GrievanceCategory,
    IncidentGrievance,
    IncidentGroup,
    Officer,
)
from app.services.extensions import ensure_work_order


def run_action_agent(
    db: Session,
    *,
    grievance: Grievance,
    category: GrievanceCategory,
    workflow_id: str,
    classification: dict,
    policy: dict,
    predictive: dict,
    duplicates: list[dict],
    notify_fn,
) -> dict:
    """
    Executes permission-checked, idempotent backend mutations:
    - Assigns eligible officer when policy allows
    - Links candidate duplicate incident groups without merging/deleting
    - Creates pre-emptive Escalation when Predictive Agent recommends
    - Dispatches simulated notifications & mock webhook payload
    - Records AiDecision & AuditLog with actor='AI_SYSTEM'
    """
    actions_taken: list[str] = []
    requires_review = bool(policy.get("requires_human_review", True))
    status = "AWAITING_REVIEW" if requires_review else "ASSIGNED"

    officer = None
    if not requires_review and category.department_id:
        officer = db.scalar(select(Officer).where(Officer.department_id == category.department_id))
        if officer is None:
            status = "SUBMITTED"

    grievance.status = status
    grievance.policy_status = policy.get("policy_status", "HUMAN_REVIEW_REQUIRED" if requires_review else "ROUTED")
    grievance.sla_risk_level = predictive.get("risk_level", "LOW")

    if officer and status == "ASSIGNED":
        idem_key = f"auto-{grievance.id}"
        existing_assign = db.scalar(select(Assignment).where(Assignment.idempotency_key == idem_key))
        if existing_assign is None:
            grievance.assigned_officer_id = officer.user_id
            db.add(
                Assignment(
                    grievance_id=grievance.id,
                    department_id=category.department_id,
                    officer_id=officer.user_id,
                    assigned_by="AI_SYSTEM",
                    idempotency_key=idem_key,
                )
            )
            actions_taken.append(f"ASSIGNED_OFFICER:{officer.user_id}")
            notify_fn(
                db,
                user_id=officer.user_id,
                grievance_id=grievance.id,
                template="COMPLAINT_ASSIGNED",
                title=f"New grievance {grievance.reference_number} assigned",
                body=f"Routed to {classification.get('department_name') or 'Department'} ({category.code}).",
            )
            actions_taken.append("NOTIFICATION_OFFICER_SENT")

    # Link candidate duplicate incident group while preserving every individual grievance ID
    if duplicates:
        top_cand = duplicates[0]
        existing_link = db.scalar(
            select(IncidentGrievance).where(IncidentGrievance.grievance_id == top_cand["grievance_id"])
        )
        if existing_link:
            group = db.get(IncidentGroup, existing_link.incident_id)
        else:
            group = IncidentGroup(
                incident_code=f"INC-{secrets.token_hex(3).upper()}",
                title=f"{category.name} cluster ({grievance.location.village_ward if grievance.location else 'District'})",
                department_id=category.department_id,
                status="CANDIDATE",
                confidence=top_cand["combined_score"],
            )
            db.add(group)
            db.flush()
            db.add(
                IncidentGrievance(
                    incident_id=group.id,
                    grievance_id=top_cand["grievance_id"],
                    semantic_score=top_cand["semantic_score"],
                    geo_score=top_cand["geo_score"],
                    temporal_score=top_cand["temporal_score"],
                    combined_score=top_cand["combined_score"],
                )
            )
        if group and not db.scalar(
            select(IncidentGrievance).where(
                IncidentGrievance.incident_id == group.id,
                IncidentGrievance.grievance_id == grievance.id,
            )
        ):
            db.add(
                IncidentGrievance(
                    incident_id=group.id,
                    grievance_id=grievance.id,
                    semantic_score=top_cand["semantic_score"],
                    geo_score=top_cand["geo_score"],
                    temporal_score=top_cand["temporal_score"],
                    combined_score=top_cand["combined_score"],
                )
            )
            actions_taken.append(f"LINKED_INCIDENT_CANDIDATE:{group.incident_code}")

    # Pre-emptive escalation alert when Predictive Agent flags high risk
    if predictive.get("recommend_escalation"):
        db.add(
            Escalation(
                grievance_id=grievance.id,
                level=1,
                reason=predictive.get("reason", "High SLA risk"),
                recommended_by="AI_SYSTEM:PREDICTIVE",
                status="OPEN",
            )
        )
        actions_taken.append("PREEMPTIVE_ESCALATION_CREATED")

    # Mock work order & webhook dispatch (idempotent per grievance + policy version)
    dept = db.get(Department, category.department_id) if category.department_id else None
    wo, wo_created = ensure_work_order(
        db,
        grievance=grievance,
        department=dept,
        assignee=getattr(category, "default_assignee", ""),
        summary=f"Routed {grievance.reference_number} ({category.code}) under policy V{getattr(category, 'version', 1)}",
        policy_version=int(getattr(category, "version", 1) or 1),
        idempotency_key=f"wo-{grievance.id}-V{getattr(category, 'version', 1)}",
    )
    webhook_ref = wo.mock_webhook_id or f"MOCK-WEBHOOK-{classification.get('department_code') or 'DEPT'}"
    actions_taken.append(f"WORK_ORDER:{wo.work_order_code}:{'CREATED' if wo_created else 'EXISTING'}")
    actions_taken.append(f"MOCK_WEBHOOK_DISPATCHED:{webhook_ref}")

    from app.core.config import settings

    if settings.webhook_target_url.strip():
        try:
            import httpx

            resp = httpx.post(
                settings.webhook_target_url.strip(),
                json={
                    "webhook_id": webhook_ref,
                    "reference_number": grievance.reference_number,
                    "category_code": category.code,
                    "department": dept.name if dept else None,
                    "status": status,
                    "work_order_code": wo.work_order_code,
                    "workflow_id": workflow_id,
                },
                timeout=3.0,
            )
            actions_taken.append(f"REAL_WEBHOOK_STATUS:{resp.status_code}")
        except Exception:
            actions_taken.append("REAL_WEBHOOK_FAILED_FALLBACK_TO_MOCK")

    policy_rule = policy.get("policy_rule", "ROUTINE_ROUTING_ALLOWED")
    explanation = policy.get("reason") or classification.get("explanation") or ""
    confidence = float(classification.get("confidence", 0.5))

    db.add(
        AiDecision(
            grievance_id=grievance.id,
            workflow_id=workflow_id,
            agent_name="ACTION",
            model_name=classification.get("model_name", "deterministic-fallback"),
            recommendation_json=json.dumps({"category": category.code, "status": status, "actions": actions_taken}),
            confidence=confidence,
            explanation=explanation,
            policy_rule=policy_rule,
            outcome=status,
        )
    )
    db.add(
        AuditLog(
            actor="AI_SYSTEM",
            actor_role="AI_SYSTEM",
            action="GRIEVANCE_ROUTED" if status == "ASSIGNED" else "GRIEVANCE_HELD_FOR_REVIEW",
            explanation=explanation[:500],
            grievance_id=grievance.id,
            agent_name="ACTION",
            model_name=classification.get("model_name", "deterministic-fallback"),
            confidence=confidence,
            policy_rule=policy_rule,
            tool_result=", ".join(actions_taken)[:500],
            workflow_id=workflow_id,
        )
    )

    return {
        "final_status": status,
        "actions_taken": actions_taken,
        "webhook_dispatched": webhook_ref,
        "assigned_officer_id": grievance.assigned_officer_id,
    }
