import json
import logging
import secrets
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AgentTrace

logger = logging.getLogger("grievance360.observability")

_PII_KEYS = {"mobile", "phone", "email", "password", "otp", "citizen_name", "citizen_mobile", "token"}


def redact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Ensure judge-accessible traces never expose citizen PII or secrets."""
    out: dict[str, Any] = {}
    for k, v in (payload or {}).items():
        if k.lower() in _PII_KEYS:
            out[k] = "[REDACTED]"
        elif isinstance(v, dict):
            out[k] = redact_payload(v)
        elif isinstance(v, str) and len(v) > 220:
            out[k] = v[:220] + "..."
        else:
            out[k] = v
    return out


class ObservabilityTracer:
    """Captures redacted agent spans in DB and forwards to Langfuse when keys are configured."""

    def __init__(self) -> None:
        self._lf = None
        if settings.langfuse_enabled:
            try:
                from langfuse import Langfuse  # type: ignore

                self._lf = Langfuse(
                    public_key=settings.langfuse_public_key.strip(),
                    secret_key=settings.langfuse_secret_key.strip(),
                    host=settings.langfuse_host.strip(),
                )
            except Exception as exc:
                logger.warning("Langfuse init skipped: %s", exc)
                self._lf = None

    def record_span(
        self,
        db: Session,
        *,
        workflow_id: str,
        agent_name: str,
        status: str,
        latency_ms: int,
        token_usage: int = 0,
        grievance_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> str:
        trace_id = secrets.token_hex(6)
        safe_payload = redact_payload(payload or {})
        db.add(
            AgentTrace(
                workflow_id=workflow_id,
                trace_id=trace_id,
                grievance_id=grievance_id,
                agent_name=agent_name,
                status=status,
                latency_ms=max(0, int(latency_ms)),
                token_usage=max(0, int(token_usage)),
                redacted_payload_json=json.dumps(safe_payload, ensure_ascii=False),
            )
        )
        if self._lf is not None:
            try:
                if hasattr(self._lf, "start_as_current_observation"):
                    # Langfuse Python SDK v3/v4/v5 (OpenTelemetry-based)
                    with self._lf.start_as_current_observation(
                        name=f"grievance360:{agent_name}",
                        as_type="span",
                        input={"workflow_id": workflow_id, "grievance_id": grievance_id},
                        metadata={**safe_payload, "workflow_id": workflow_id, "grievance_id": grievance_id},
                    ) as obs:
                        obs.update(
                            output={"status": status, "latency_ms": latency_ms, "token_usage": token_usage}
                        )
                    # Do NOT block webhook responses with synchronous flush(); SDK batches in background
                elif hasattr(self._lf, "trace"):
                    # Legacy Langfuse SDK v2 fallback
                    trace = self._lf.trace(
                        id=workflow_id,
                        name="grievance360_workflow",
                        metadata={"grievance_id": grievance_id},
                    )
                    trace.span(
                        name=agent_name,
                        metadata=safe_payload,
                        output={"status": status, "latency_ms": latency_ms, "token_usage": token_usage},
                    )
            except Exception as exc:
                logger.warning("Langfuse span forward failed: %s", exc)
        return trace_id


tracer = ObservabilityTracer()
