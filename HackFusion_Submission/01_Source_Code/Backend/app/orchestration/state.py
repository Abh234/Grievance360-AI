"""Typed state and Pydantic output schemas for the 8-agent LangGraph workflow."""

from typing import Any, TypedDict

from pydantic import BaseModel, Field


class IntakeOutput(BaseModel):
    original_text: str
    normalized_text: str
    detected_language: str = "en"
    translated_text: str = ""
    extracted_location: str = ""
    missing_fields: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    summary: str = ""
    used_llm: bool = False
    model_name: str = "deterministic-fallback"
    token_usage: int = 0


class ClassificationOutput(BaseModel):
    category_id: str | None = None
    category_code: str | None = None
    category_name: str | None = None
    subcategory: str | None = None
    department_id: str | None = None
    department_code: str | None = None
    department_name: str | None = None
    priority: str = "Medium"
    sentiment: str = "Neutral"
    confidence: float = 0.5
    explanation: str = ""
    used_llm: bool = False
    model_name: str = "deterministic-fallback"
    token_usage: int = 0


class PolicyOutput(BaseModel):
    is_sensitive: bool = False
    hide_identity: bool = False
    auto_resolution_allowed: bool = True
    requires_human_review: bool = False
    policy_rule: str = "ROUTINE_ROUTING_ALLOWED"
    policy_status: str = "ROUTED"
    allowed_actions: list[str] = Field(default_factory=list)
    restricted_actions: list[str] = Field(default_factory=list)
    reason: str = ""


class PredictiveOutput(BaseModel):
    sla_hours: int = 72
    historical_avg_days: float | None = None
    risk_level: str = "LOW"
    recurrence_count: int = 0
    recommend_escalation: bool = False
    reason: str = ""
    recommended_next_action: str = "Monitor within configured department SLA."


class DuplicateCandidate(BaseModel):
    grievance_id: str
    reference_number: str
    semantic_score: float
    geo_score: float
    temporal_score: float
    combined_score: float
    reason: str


class GrievanceWorkflowState(TypedDict, total=False):
    workflow_id: str
    mode: str  # "draft" | "submit"
    # Inputs
    raw_text: str
    preferred_language: str | None
    district: str
    taluka: str
    village_ward: str
    landmark: str
    requested_category_id: str | None
    requested_priority: str
    citizen_id: str | None
    grievance_id: str | None
    # Agent outputs
    intake: dict[str, Any]
    classification: dict[str, Any]
    rag_evidence: list[dict[str, Any]]
    duplicates: list[dict[str, Any]]
    policy: dict[str, Any]
    predictive: dict[str, Any]
    action_result: dict[str, Any]
    supervisor: dict[str, Any]
    # Control
    route_decision: str  # "HUMAN_REVIEW" | "AUTHORIZED_ROUTING"
    step_count: int
    errors: list[str]
