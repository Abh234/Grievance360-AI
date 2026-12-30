import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    mobile: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    otp_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    otp_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    citizen_profile: Mapped["CitizenProfile | None"] = relationship(back_populates="user", uselist=False)
    officer: Mapped["Officer | None"] = relationship(back_populates="user", uselist=False)


class CitizenProfile(Base):
    __tablename__ = "citizen_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    district: Mapped[str] = mapped_column(String(120), default="")
    taluka: Mapped[str] = mapped_column(String(120), default="")
    village_ward: Mapped[str] = mapped_column(String(120), default="")
    preferred_language: Mapped[str] = mapped_column(String(8), default="en")
    consent_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user: Mapped[User] = relationship(back_populates="citizen_profile")


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    jurisdiction_scope: Mapped[str] = mapped_column(String(180), default="Demo district")
    contact_email: Mapped[str] = mapped_column(String(255), default="")
    source_ref: Mapped[str] = mapped_column(String(80), default="demo-seed")
    mock_webhook_id: Mapped[str] = mapped_column(String(80), default="")
    contact_channel: Mapped[str] = mapped_column(String(120), default="Mock email + mock webhook")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Officer(Base):
    __tablename__ = "officers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    designation: Mapped[str] = mapped_column(String(120), default="Review Officer")
    district: Mapped[str] = mapped_column(String(120), default="")
    taluka: Mapped[str] = mapped_column(String(120), default="")
    is_reviewer: Mapped[bool] = mapped_column(Boolean, default=True)
    user: Mapped[User] = relationship(back_populates="officer")
    department: Mapped[Department | None] = relationship()


class GrievanceCategory(Base):
    __tablename__ = "grievance_categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180))
    subcategory: Mapped[str] = mapped_column(String(180), default="")
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    hide_identity: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_resolution_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    default_assignee: Mapped[str] = mapped_column(String(180), default="")
    default_sla_hours: Mapped[int] = mapped_column(Integer, default=72)
    required_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    evidence_mode: Mapped[str] = mapped_column(String(40), default="officer_note")
    escalation_hours_expr: Mapped[str] = mapped_column(String(40), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_row_json: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    department: Mapped[Department | None] = relationship()


class Grievance(Base):
    __tablename__ = "grievances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    reference_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("grievance_categories.id"), nullable=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    assigned_officer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    original_text: Mapped[str] = mapped_column(Text)
    original_language: Mapped[str] = mapped_column(String(8), default="en")
    translated_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), index=True, default="SUBMITTED")
    priority: Mapped[str] = mapped_column(String(20), default="Medium")
    sentiment: Mapped[str] = mapped_column(String(30), default="Concerned")
    holistic_priority_score: Mapped[float] = mapped_column(Float, default=0.5)
    affected_population: Mapped[str] = mapped_column(String(40), default="individual")
    severity_score: Mapped[float] = mapped_column(Float, default=0.5)
    extra_fields_json: Mapped[str] = mapped_column(Text, default="{}")
    missing_dynamic_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0)
    needs_human_intervention: Mapped[bool] = mapped_column(Boolean, default=False)
    prompt_injection_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    prompt_injection_reason: Mapped[str] = mapped_column(Text, default="")
    last_citizen_reply_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    citizen_reminder_count: Mapped[int] = mapped_column(Integer, default=0)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    hide_identity: Mapped[bool] = mapped_column(Boolean, default=False)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_genuine_anon: Mapped[bool] = mapped_column(Boolean, default=False)
    anon_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    policy_status: Mapped[str] = mapped_column(String(40), default="PENDING")
    ai_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    human_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    sla_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_risk_level: Mapped[str] = mapped_column(String(20), default="LOW")
    submission_channel: Mapped[str] = mapped_column(String(24), default="WEB_PORTAL", index=True)
    whatsapp_conversation_id: Mapped[str | None] = mapped_column(ForeignKey("whatsapp_conversations.id"), nullable=True, index=True)
    duration_text: Mapped[str] = mapped_column(String(120), default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    citizen: Mapped[User] = relationship(foreign_keys=[citizen_id])
    category: Mapped[GrievanceCategory | None] = relationship()
    department: Mapped[Department | None] = relationship()
    location: Mapped["GrievanceLocation | None"] = relationship(back_populates="grievance", uselist=False)
    history: Mapped[list["StatusHistory"]] = relationship(back_populates="grievance")


class GrievanceLocation(Base):
    __tablename__ = "grievance_locations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), unique=True)
    district: Mapped[str] = mapped_column(String(120), default="")
    taluka: Mapped[str] = mapped_column(String(120), default="")
    village_ward: Mapped[str] = mapped_column(String(120), default="")
    address_landmark: Mapped[str] = mapped_column(String(255), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    grievance: Mapped[Grievance] = relationship(back_populates="location")


class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_key: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(40), default="evidence")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (UniqueConstraint("idempotency_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    officer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    assigned_by: Mapped[str] = mapped_column(String(36))
    idempotency_key: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StatusHistory(Base):
    __tablename__ = "status_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[str] = mapped_column(String(64))
    actor_role: Mapped[str] = mapped_column(String(20))
    remarks: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    grievance: Mapped[Grievance] = relationship(back_populates="history")


class HistoricalCase(Base):
    __tablename__ = "historical_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    category_code: Mapped[str] = mapped_column(String(60), default="")
    department_code: Mapped[str] = mapped_column(String(40), default="")
    district: Mapped[str] = mapped_column(String(120), default="")
    resolution_summary: Mapped[str] = mapped_column(Text, default="")
    resolution_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class IncidentGroup(Base):
    __tablename__ = "incident_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    incident_code: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(255))
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="CANDIDATE")
    confidence: Mapped[float] = mapped_column(Float, default=0)
    reviewed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class IncidentGrievance(Base):
    __tablename__ = "incident_grievances"
    __table_args__ = (UniqueConstraint("incident_id", "grievance_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    incident_id: Mapped[str] = mapped_column(ForeignKey("incident_groups.id"), index=True)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    semantic_score: Mapped[float] = mapped_column(Float, default=0)
    geo_score: Mapped[float] = mapped_column(Float, default=0)
    temporal_score: Mapped[float] = mapped_column(Float, default=0)
    combined_score: Mapped[float] = mapped_column(Float, default=0)


class SlaRule(Base):
    __tablename__ = "sla_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    category_id: Mapped[str | None] = mapped_column(ForeignKey("grievance_categories.id"), nullable=True)
    duration_hours: Mapped[int] = mapped_column(Integer)
    warning_threshold_pct: Mapped[int] = mapped_column(Integer, default=75)
    escalation_level_1_hours: Mapped[int] = mapped_column(Integer, default=24)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    label: Mapped[str] = mapped_column(String(180), default="")


class Escalation(Base):
    __tablename__ = "escalations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    level: Mapped[int] = mapped_column(Integer, default=1)
    reason: Mapped[str] = mapped_column(Text)
    recommended_by: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(30), default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AiDecision(Base):
    __tablename__ = "ai_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str | None] = mapped_column(ForeignKey("grievances.id"), nullable=True)
    workflow_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_name: Mapped[str] = mapped_column(String(40))
    model_name: Mapped[str] = mapped_column(String(80), default="rule-based-intake-v1")
    recommendation_json: Mapped[str] = mapped_column(Text, default="{}")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="")
    policy_rule: Mapped[str] = mapped_column(String(120), default="")
    outcome: Mapped[str] = mapped_column(String(40), default="RECORDED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor: Mapped[str] = mapped_column(String(64), index=True)
    actor_role: Mapped[str] = mapped_column(String(20))
    agent_name: Mapped[str | None] = mapped_column(String(40), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    grievance_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80))
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="")
    policy_rule: Mapped[str] = mapped_column(String(120), default="")
    tool_result: Mapped[str] = mapped_column(Text, default="")
    workflow_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    grievance_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    channel: Mapped[str] = mapped_column(String(30))
    template: Mapped[str] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(180))
    body: Mapped[str] = mapped_column(Text)
    delivery_status: Mapped[str] = mapped_column(String(20), default="SENT")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    rating: Mapped[int] = mapped_column(Integer)
    satisfied: Mapped[bool] = mapped_column(Boolean, default=True)
    comments: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Dispute(Base):
    __tablename__ = "disputes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    evidence_note: Mapped[str] = mapped_column(Text, default="")
    reopened_from_status: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30), default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AgentTrace(Base):
    __tablename__ = "agent_traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workflow_id: Mapped[str] = mapped_column(String(64), index=True)
    trace_id: Mapped[str] = mapped_column(String(64))
    grievance_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    agent_name: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30), default="COMPLETED")
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    token_usage: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    redacted_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PolicyConfig(Base):
    __tablename__ = "policy_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    key: Mapped[str] = mapped_column(String(80), unique=True)
    label: Mapped[str] = mapped_column(String(180))
    value: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by: Mapped[str | None] = mapped_column(String(36), nullable=True)


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(180))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# --- Core PS + HackFusion 4.0 Extensions (01–07) Models ---


class WorkOrder(Base):
    __tablename__ = "work_orders"
    __table_args__ = (UniqueConstraint("idempotency_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    work_order_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    assignee: Mapped[str] = mapped_column(String(180), default="")
    mock_webhook_id: Mapped[str] = mapped_column(String(80), default="")
    channel: Mapped[str] = mapped_column(String(80), default="Mock email + mock webhook")
    status: Mapped[str] = mapped_column(String(30), default="OPEN")
    summary: Mapped[str] = mapped_column(Text, default="")
    policy_version: Mapped[int] = mapped_column(Integer, default=1)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PolicySchemaVersion(Base):
    __tablename__ = "policy_schema_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    version_number: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    version_label: Mapped[str] = mapped_column(String(20), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="APPLIED")
    description: Mapped[str] = mapped_column(Text, default="")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    affected_grievances_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    applied_by: Mapped[str] = mapped_column(String(64), default="ADMIN")
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GrievanceTask(Base):
    __tablename__ = "grievance_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    owner_department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    owner_name: Mapped[str] = mapped_column(String(160), default="")
    depends_on_task_id: Mapped[str | None] = mapped_column(ForeignKey("grievance_tasks.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING")
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    transfer_count: Mapped[int] = mapped_column(Integer, default=0)
    loop_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    escalated_to: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class TaskTransferLog(Base):
    __tablename__ = "task_transfer_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("grievance_tasks.id"), index=True)
    from_department_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    to_department_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    from_department_name: Mapped[str] = mapped_column(String(160), default="")
    to_department_name: Mapped[str] = mapped_column(String(160), default="")
    reason: Mapped[str] = mapped_column(Text, default="")
    progress_made: Mapped[bool] = mapped_column(Boolean, default=False)
    blocked_as_loop: Mapped[bool] = mapped_column(Boolean, default=False)
    actor: Mapped[str] = mapped_column(String(64), default="OFFICER")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PhotoVerification(Base):
    __tablename__ = "photo_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    before_attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True)
    after_attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True)
    before_sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    after_sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    before_dhash: Mapped[str] = mapped_column(String(32), default="")
    after_dhash: Mapped[str] = mapped_column(String(32), default="")
    exif_timestamp: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exif_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    exif_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    verdict: Mapped[str] = mapped_column(String(30), default="UNCERTAIN")
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=True)
    reused_from_grievance_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    findings_json: Mapped[str] = mapped_column(Text, default="{}")
    summary: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedDraft(Base):
    __tablename__ = "saved_drafts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    client_key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    text: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(8), default="en")
    district: Mapped[str] = mapped_column(String(120), default="Nanded")
    taluka: Mapped[str] = mapped_column(String(120), default="")
    village_ward: Mapped[str] = mapped_column(String(120), default="")
    landmark: Mapped[str] = mapped_column(String(255), default="")
    category_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    extra_fields_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(30), default="DRAFT")
    reminder_count: Mapped[int] = mapped_column(Integer, default=0)
    last_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemClockState(Base):
    __tablename__ = "system_clock_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    offset_hours: Mapped[float] = mapped_column(Float, default=0.0)
    note: Mapped[str] = mapped_column(String(255), default="Real-time clock")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class EscalationEvent(Base):
    __tablename__ = "escalation_events"
    __table_args__ = (UniqueConstraint("trigger_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"), index=True)
    trigger_key: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    trigger_type: Mapped[str] = mapped_column(String(40))
    from_level: Mapped[int] = mapped_column(Integer, default=0)
    to_level: Mapped[int] = mapped_column(Integer, default=1)
    new_owner_role: Mapped[str] = mapped_column(String(60), default="SUPERVISOR")
    previous_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    new_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    needs_human_intervention: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DynamicFieldDef(Base):
    __tablename__ = "dynamic_field_defs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    field_id: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    prompt: Mapped[str] = mapped_column(String(255))
    field_type: Mapped[str] = mapped_column(String(30), default="text")
    constraint_expr: Mapped[str] = mapped_column(String(255), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LocalRule(Base):
    __tablename__ = "local_rules"
    __table_args__ = (UniqueConstraint("category_code", "taluka"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    category_code: Mapped[str] = mapped_column(String(40), index=True)
    taluka: Mapped[str] = mapped_column(String(120), index=True)
    department_code: Mapped[str] = mapped_column(String(40), default="")
    sla_days: Mapped[int] = mapped_column(Integer, default=3)
    require_review: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WhatsAppContact(Base):
    __tablename__ = "whatsapp_contacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    wa_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    phone_e164: Mapped[str] = mapped_column(String(24), index=True)
    profile_name: Mapped[str] = mapped_column(String(120), default="")
    preferred_language: Mapped[str] = mapped_column(String(10), default="en")
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WhatsAppConversation(Base):
    __tablename__ = "whatsapp_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    contact_id: Mapped[str] = mapped_column(ForeignKey("whatsapp_contacts.id"), index=True)
    state: Mapped[str] = mapped_column(String(40), default="START", index=True)
    language: Mapped[str] = mapped_column(String(10), default="en")
    draft_json: Mapped[str] = mapped_column(Text, default="{}")
    active_grievance_id: Mapped[str | None] = mapped_column(ForeignKey("grievances.id"), nullable=True, index=True)
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WhatsAppMessage(Base):
    __tablename__ = "whatsapp_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("whatsapp_conversations.id"), index=True)
    contact_id: Mapped[str] = mapped_column(ForeignKey("whatsapp_contacts.id"), index=True)
    wa_message_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    direction: Mapped[str] = mapped_column(String(16), default="INBOUND")
    message_type: Mapped[str] = mapped_column(String(24), default="text")
    body: Mapped[str] = mapped_column(Text, default="")
    delivery_status: Mapped[str] = mapped_column(String(24), default="RECEIVED")
    error_detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class WhatsAppWebhookEvent(Base):
    __tablename__ = "whatsapp_webhook_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    event_key: Mapped[str] = mapped_column(String(140), unique=True, index=True)
    event_type: Mapped[str] = mapped_column(String(40), default="message")
    status: Mapped[str] = mapped_column(String(24), default="PROCESSED")
    error_message: Mapped[str] = mapped_column(Text, default="")
    raw_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class WhatsAppMedia(Base):
    __tablename__ = "whatsapp_media"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    grievance_id: Mapped[str | None] = mapped_column(ForeignKey("grievances.id"), nullable=True, index=True)
    message_id: Mapped[str | None] = mapped_column(ForeignKey("whatsapp_messages.id"), nullable=True)
    meta_media_id: Mapped[str] = mapped_column(String(120), index=True)
    filename: Mapped[str] = mapped_column(String(255), default="media.bin")
    mime_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_key: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WhatsAppTemplate(Base):
    __tablename__ = "whatsapp_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(40), default="UTILITY")
    language: Mapped[str] = mapped_column(String(10), default="en")
    body_template: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
