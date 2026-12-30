"""Agent 3: RAG Agent retrieving supporting precedents via FAISS over mock_grievance_history.csv."""

from sqlalchemy.orm import Session

from app.rag.vector_store import vector_store
from app.services.security_guard import scan_for_prompt_injection


def run_rag_agent(
    db: Session,
    *,
    text: str,
    category_code: str | None = None,
    district: str | None = None,
    top_k: int = 4,
) -> list[dict]:
    """
    Retrieves top-k similar historical cases as supporting evidence only.
    Sanitizes retrieved text for prompt injection and never overrides category master policy.
    """
    cases = vector_store.search(
        db,
        text=text,
        category_code=category_code,
        district=district,
        top_k=top_k,
    )
    safe_cases: list[dict] = []
    for c in cases:
        summary = c.get("resolution_summary") or c.get("description") or ""
        scan = scan_for_prompt_injection(summary, source="rag_case")
        enriched = dict(c)
        if scan.flagged:
            enriched["prompt_injection_flagged"] = True
            enriched["prompt_injection_reason"] = scan.reason
            enriched["resolution_summary"] = scan.sanitized_text
        safe_cases.append(enriched)
    return safe_cases
