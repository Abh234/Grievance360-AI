from sqlalchemy.orm import Session

from app.rag.vector_store import vector_store


def retrieve_similar_cases(
    db: Session,
    *,
    text: str,
    category_code: str | None = None,
    district: str | None = None,
    top_k: int = 4,
) -> list[dict]:
    """
    FAISS vector similarity retrieval over historical_cases (mock_grievance_history.csv).
    Returns supporting evidence only — never overrides category policy.
    """
    return vector_store.search(
        db,
        text=text,
        category_code=category_code,
        district=district,
        top_k=top_k,
    )
