"""Agent 3: RAG Agent retrieving supporting precedents via FAISS over mock_grievance_history.csv."""

from sqlalchemy.orm import Session

from app.rag.vector_store import vector_store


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
    Never overrides category master policy.
    """
    return vector_store.search(
        db,
        text=text,
        category_code=category_code,
        district=district,
        top_k=top_k,
    )
