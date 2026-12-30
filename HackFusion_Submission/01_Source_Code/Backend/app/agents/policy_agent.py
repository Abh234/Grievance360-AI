"""Agent 5: Deterministic Policy Gatekeeper using grievance_category_master.csv + PolicyConfig."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import GrievanceCategory, PolicyConfig
from app.orchestration.state import PolicyOutput


def run_policy_agent(
    db: Session,
    *,
    category_id: str | None,
    confidence: float,
) -> PolicyOutput:
    """
    Deterministic safety & policy gatekeeper.
    LLM output must never override mandatory policy flags.
    """
    threshold = settings.confidence_threshold
    cfg = db.scalar(select(PolicyConfig).where(PolicyConfig.key == "confidence_threshold"))
    if cfg:
        try:
            threshold = float(cfg.value)
        except ValueError:
            pass

    category = db.get(GrievanceCategory, category_id) if category_id else None
    if category is None:
        return PolicyOutput(
            is_sensitive=False,
            hide_identity=False,
            auto_resolution_allowed=False,
            requires_human_review=True,
            policy_rule="UNCLASSIFIED_HUMAN_REVIEW",
            policy_status="HUMAN_REVIEW_REQUIRED",
            allowed_actions=["HOLD_FOR_REVIEW", "NOTIFY_SUPERVISOR"],
            restricted_actions=["AUTO_CLOSE", "AUTO_REJECT", "LEGAL_LIABILITY_DECISION"],
            reason="No verified master category selected; human reviewer must confirm routing.",
        )

    sensitive = bool(category.is_sensitive)
    hide_id = bool(category.hide_identity)
    auto_allowed = bool(getattr(category, "auto_resolution_allowed", True))
    low_conf = confidence < threshold

    if sensitive or hide_id:
        return PolicyOutput(
            is_sensitive=sensitive,
            hide_identity=hide_id,
            auto_resolution_allowed=False,
            requires_human_review=True,
            policy_rule="SENSITIVE_NEVER_AUTO_CLOSE",
            policy_status="HUMAN_REVIEW_REQUIRED",
            allowed_actions=["HOLD_FOR_REVIEW", "MASK_IDENTITY", "NOTIFY_REVIEWER"],
            restricted_actions=["AUTO_CLOSE", "AUTO_REJECT", "LEGAL_LIABILITY_DECISION", "PUBLIC_IDENTITY_DISPLAY"],
            reason=f"Master category {category.code} has sensitive={sensitive}, identity_hiding={hide_id}. Mandatory human review; never auto-closed.",
        )

    if not auto_allowed:
        return PolicyOutput(
            is_sensitive=False,
            hide_identity=False,
            auto_resolution_allowed=False,
            requires_human_review=True,
            policy_rule="CATEGORY_MASTER_HUMAN_REVIEW_ONLY",
            policy_status="HUMAN_REVIEW_REQUIRED",
            allowed_actions=["HOLD_FOR_REVIEW", "ASSIGN_DEPARTMENT", "NOTIFY_REVIEWER"],
            restricted_actions=["AUTO_CLOSE", "AUTO_REJECT", "LEGAL_LIABILITY_DECISION"],
            reason=f"Master category {category.code} has auto_resolution_allowed=False in Category Master. Held for human review.",
        )

    if low_conf:
        return PolicyOutput(
            is_sensitive=False,
            hide_identity=False,
            auto_resolution_allowed=False,
            requires_human_review=True,
            policy_rule="LOW_CONFIDENCE_REVIEW",
            policy_status="HUMAN_REVIEW_REQUIRED",
            allowed_actions=["HOLD_FOR_REVIEW", "REQUEST_CLARIFICATION"],
            restricted_actions=["AUTO_CLOSE", "AUTO_REJECT", "LEGAL_LIABILITY_DECISION"],
            reason=f"Classification confidence {confidence:.2f} is below threshold {threshold:.2f}; routed to human review.",
        )

    return PolicyOutput(
        is_sensitive=False,
        hide_identity=False,
        auto_resolution_allowed=True,
        requires_human_review=False,
        policy_rule="ROUTINE_ROUTING_ALLOWED",
        policy_status="ROUTED",
        allowed_actions=["ASSIGN_DEPARTMENT", "ASSIGN_OFFICER", "SEND_NOTIFICATION", "DISPATCH_WEBHOOK"],
        restricted_actions=["AUTO_REJECT", "LEGAL_LIABILITY_DECISION"],
        reason=f"Routine category {category.code} cleared policy gate with confidence {confidence:.2f}.",
    )
