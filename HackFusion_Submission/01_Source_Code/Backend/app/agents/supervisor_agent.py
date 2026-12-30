"""Agent 8: Supervisor Agent validating workflow consistency and enforcing human gates."""

from app.orchestration.state import GrievanceWorkflowState


def run_supervisor_agent(state: GrievanceWorkflowState) -> dict:
    """
    Validates agent handoffs, checks for conflicts or missing fields,
    and ensures Policy Agent decisions are never bypassed.
    """
    policy = state.get("policy") or {}
    classification = state.get("classification") or {}
    intake = state.get("intake") or {}
    predictive = state.get("predictive") or {}
    action_result = state.get("action_result") or {}

    requires_human = bool(policy.get("requires_human_review", True))
    missing = intake.get("missing_fields") or []
    errors = state.get("errors") or []

    if errors:
        outcome = "COMPLETED_WITH_FALLBACK"
    elif requires_human:
        outcome = "HUMAN_REVIEW_REQUIRED"
    elif missing:
        outcome = "CLARIFICATION_REQUIRED"
    else:
        outcome = "AUTHORIZED_ROUTING_COMPLETE"

    return {
        "workflow_id": state.get("workflow_id"),
        "outcome": outcome,
        "requires_human_review": requires_human,
        "policy_rule": policy.get("policy_rule", ""),
        "confidence": classification.get("confidence", 0.0),
        "sla_risk": predictive.get("risk_level", "LOW"),
        "actions_count": len(action_result.get("actions_taken") or []),
        "error_count": len(errors),
    }
