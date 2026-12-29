"""LangGraph 8-agent workflow with typed state, conditional policy routing, checkpointing, and Langfuse spans."""

import secrets
import time
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.action_agent import run_action_agent
from app.agents.classification_agent import run_classification_agent
from app.agents.duplicate_agent import run_duplicate_agent
from app.agents.intake_agent import run_intake_agent
from app.agents.policy_agent import run_policy_agent
from app.agents.predictive_agent import run_predictive_agent
from app.agents.rag_agent import run_rag_agent
from app.agents.supervisor_agent import run_supervisor_agent
from app.models import Grievance, GrievanceCategory
from app.observability.langfuse_client import tracer
from app.orchestration.state import GrievanceWorkflowState


def _build_graph(
    db: Session,
    *,
    grievance: Grievance | None = None,
    notify_fn: Any = None,
):
    """Construct a LangGraph StateGraph bound to the current request's DB session."""

    def intake_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        out = run_intake_agent(
            raw_text=state["raw_text"],
            preferred_language=state.get("preferred_language"),
            district=state.get("district", ""),
            taluka=state.get("taluka", ""),
            village_ward=state.get("village_ward", ""),
            landmark=state.get("landmark", ""),
        )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="INTAKE",
            status="COMPLETED",
            latency_ms=ms,
            token_usage=out.token_usage,
            grievance_id=state.get("grievance_id"),
            payload={
                "detected_language": out.detected_language,
                "missing_count": len(out.missing_fields),
                "model": out.model_name,
            },
        )
        return {"intake": out.model_dump(), "step_count": state.get("step_count", 0) + 1}

    def classification_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        intake = state.get("intake") or {}
        out = run_classification_agent(
            db,
            text=intake.get("translated_text") or state["raw_text"],
            requested_category_id=state.get("requested_category_id"),
            requested_priority=state.get("requested_priority", "Medium"),
        )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="CLASSIFICATION",
            status="COMPLETED",
            latency_ms=ms,
            token_usage=out.token_usage,
            grievance_id=state.get("grievance_id"),
            payload={
                "category_code": out.category_code,
                "department_code": out.department_code,
                "confidence": out.confidence,
                "model": out.model_name,
            },
        )
        return {"classification": out.model_dump(), "step_count": state.get("step_count", 0) + 1}

    def rag_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        cls = state.get("classification") or {}
        intake = state.get("intake") or {}
        cases = run_rag_agent(
            db,
            text=intake.get("translated_text") or state["raw_text"],
            category_code=cls.get("category_code"),
            district=state.get("taluka") or state.get("district"),
            top_k=4,
        )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="RAG",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload={
                "retrieved_ids": [c.get("source_id") for c in cases],
                "top_similarity": cases[0]["similarity"] if cases else 0.0,
            },
        )
        return {"rag_evidence": cases, "step_count": state.get("step_count", 0) + 1}

    def duplicate_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        cls = state.get("classification") or {}
        dups = run_duplicate_agent(
            db,
            text=state["raw_text"],
            category_id=cls.get("category_id"),
            district=state.get("district", ""),
            taluka=state.get("taluka", ""),
            village_ward=state.get("village_ward", ""),
            exclude_grievance_id=state.get("grievance_id"),
        )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="DUPLICATE",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload={
                "candidate_refs": [d["reference_number"] for d in dups],
                "top_score": dups[0]["combined_score"] if dups else 0.0,
            },
        )
        return {"duplicates": dups, "step_count": state.get("step_count", 0) + 1}

    def policy_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        cls = state.get("classification") or {}
        out = run_policy_agent(
            db,
            category_id=cls.get("category_id"),
            confidence=float(cls.get("confidence", 0.0)),
        )
        ms = int((time.perf_counter() - t0) * 1000)
        route = "HUMAN_REVIEW" if out.requires_human_review else "AUTHORIZED_ROUTING"
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="POLICY",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload={
                "policy_rule": out.policy_rule,
                "requires_human_review": out.requires_human_review,
                "is_sensitive": out.is_sensitive,
                "hide_identity": out.hide_identity,
                "route_decision": route,
            },
        )
        return {
            "policy": out.model_dump(),
            "route_decision": route,
            "step_count": state.get("step_count", 0) + 1,
        }

    def route_after_policy(state: GrievanceWorkflowState) -> str:
        if state.get("route_decision") == "HUMAN_REVIEW":
            return "human_review_gate"
        return "predictive"

    def human_review_gate_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        # Still compute SLA risk transparently while holding case for human review
        t0 = time.perf_counter()
        cls = state.get("classification") or {}
        pol = state.get("policy") or {}
        dups = state.get("duplicates") or []
        pred = run_predictive_agent(
            db,
            category_id=cls.get("category_id"),
            category_code=cls.get("category_code"),
            is_sensitive=bool(pol.get("is_sensitive")),
            duplicate_count=len(dups),
        )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="PREDICTIVE",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload={
                "risk_level": pred.risk_level,
                "sla_hours": pred.sla_hours,
                "held_for_human_review": True,
            },
        )
        return {"predictive": pred.model_dump(), "step_count": state.get("step_count", 0) + 1}

    def predictive_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        cls = state.get("classification") or {}
        pol = state.get("policy") or {}
        dups = state.get("duplicates") or []
        pred = run_predictive_agent(
            db,
            category_id=cls.get("category_id"),
            category_code=cls.get("category_code"),
            is_sensitive=bool(pol.get("is_sensitive")),
            duplicate_count=len(dups),
        )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="PREDICTIVE",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload={
                "risk_level": pred.risk_level,
                "sla_hours": pred.sla_hours,
                "recommend_escalation": pred.recommend_escalation,
            },
        )
        return {"predictive": pred.model_dump(), "step_count": state.get("step_count", 0) + 1}

    def action_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        if state.get("mode") != "submit" or grievance is None:
            res = {"final_status": "DRAFT_ONLY", "actions_taken": ["NO_RECORD_CREATED"]}
        else:
            cls = state.get("classification") or {}
            category = db.get(GrievanceCategory, cls.get("category_id"))
            if category is None:
                res = {"final_status": "SUBMITTED", "actions_taken": ["HELD_NO_CATEGORY"]}
            else:
                res = run_action_agent(
                    db,
                    grievance=grievance,
                    category=category,
                    workflow_id=state["workflow_id"],
                    classification=cls,
                    policy=state.get("policy") or {},
                    predictive=state.get("predictive") or {},
                    duplicates=state.get("duplicates") or [],
                    notify_fn=notify_fn,
                )
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="ACTION",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload=res,
        )
        return {"action_result": res, "step_count": state.get("step_count", 0) + 1}

    def supervisor_node(state: GrievanceWorkflowState) -> GrievanceWorkflowState:
        t0 = time.perf_counter()
        sup = run_supervisor_agent(state)
        ms = int((time.perf_counter() - t0) * 1000)
        tracer.record_span(
            db,
            workflow_id=state["workflow_id"],
            agent_name="SUPERVISOR",
            status="COMPLETED",
            latency_ms=ms,
            grievance_id=state.get("grievance_id"),
            payload=sup,
        )
        return {"supervisor": sup, "step_count": state.get("step_count", 0) + 1}

    builder = StateGraph(GrievanceWorkflowState)
    builder.add_node("intake", intake_node)
    builder.add_node("classification", classification_node)
    builder.add_node("rag", rag_node)
    builder.add_node("duplicate", duplicate_node)
    builder.add_node("policy", policy_node)
    builder.add_node("human_review_gate", human_review_gate_node)
    builder.add_node("predictive", predictive_node)
    builder.add_node("action", action_node)
    builder.add_node("supervisor", supervisor_node)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "classification")
    builder.add_edge("classification", "rag")
    builder.add_edge("rag", "duplicate")
    builder.add_edge("duplicate", "policy")
    builder.add_conditional_edges(
        "policy",
        route_after_policy,
        {"human_review_gate": "human_review_gate", "predictive": "predictive"},
    )
    builder.add_edge("human_review_gate", "action")
    builder.add_edge("predictive", "action")
    builder.add_edge("action", "supervisor")
    builder.add_edge("supervisor", END)

    return builder.compile(checkpointer=MemorySaver())


def run_draft_pipeline(
    db: Session,
    *,
    text: str,
    language: str | None = None,
    district: str = "",
    taluka: str = "",
    village_ward: str = "",
    landmark: str = "",
    category_id: str | None = None,
) -> GrievanceWorkflowState:
    """Execute the LangGraph pipeline in read-only draft mode (never creates a Grievance row)."""
    workflow_id = f"wf-{secrets.token_hex(6)}"
    graph = _build_graph(db)
    initial: GrievanceWorkflowState = {
        "workflow_id": workflow_id,
        "mode": "draft",
        "raw_text": text,
        "preferred_language": language,
        "district": district,
        "taluka": taluka,
        "village_ward": village_ward,
        "landmark": landmark,
        "requested_category_id": category_id,
        "requested_priority": "Medium",
        "step_count": 0,
        "errors": [],
    }
    return graph.invoke(initial, config={"configurable": {"thread_id": workflow_id}})


def run_submission_pipeline(
    db: Session,
    *,
    grievance: Grievance,
    notify_fn: Any,
    text: str,
    language: str | None = None,
    district: str = "",
    taluka: str = "",
    village_ward: str = "",
    landmark: str = "",
    category_id: str | None = None,
    priority: str = "Medium",
) -> GrievanceWorkflowState:
    """Execute the full 8-agent LangGraph workflow after explicit citizen confirmation."""
    workflow_id = f"wf-{secrets.token_hex(6)}"
    graph = _build_graph(db, grievance=grievance, notify_fn=notify_fn)
    initial: GrievanceWorkflowState = {
        "workflow_id": workflow_id,
        "mode": "submit",
        "raw_text": text,
        "preferred_language": language,
        "district": district,
        "taluka": taluka,
        "village_ward": village_ward,
        "landmark": landmark,
        "requested_category_id": category_id,
        "requested_priority": priority,
        "citizen_id": grievance.citizen_id,
        "grievance_id": grievance.id,
        "step_count": 0,
        "errors": [],
    }
    return graph.invoke(initial, config={"configurable": {"thread_id": workflow_id}})
