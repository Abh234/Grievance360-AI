"""Agent 4: Duplicate & Incident Clustering Agent (D = 0.60*S + 0.25*G + 0.15*T)."""

from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models import Grievance
from app.rag.vector_store import vector_store


def run_duplicate_agent(
    db: Session,
    *,
    text: str,
    category_id: str | None,
    district: str = "",
    taluka: str = "",
    village_ward: str = "",
    exclude_grievance_id: str | None = None,
) -> list[dict]:
    """
    Identify candidate related grievances using semantic similarity (S),
    geographic proximity (G), and temporal proximity (T).
    Never deletes or merges records — each citizen retains their own reference number.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    stmt = (
        select(Grievance)
        .options(selectinload(Grievance.location))
        .where(Grievance.created_at >= cutoff)
        .order_by(Grievance.created_at.desc())
        .limit(60)
    )
    candidates = db.scalars(stmt).all()
    if not candidates:
        return []

    query_vec = vector_store.embed_texts([text])[0]
    cand_texts = [c.original_text for c in candidates]
    cand_vecs = vector_store.embed_texts(cand_texts)
    sims = (cand_vecs @ query_vec).tolist()

    now = datetime.now(timezone.utc)
    taluka_l = (taluka or "").strip().lower()
    ward_l = (village_ward or "").strip().lower()
    dist_l = (district or "").strip().lower()

    results = []
    for cand, sem in zip(candidates, sims):
        if exclude_grievance_id and cand.id == exclude_grievance_id:
            continue
        if category_id and cand.category_id and cand.category_id != category_id:
            continue

        s_score = max(0.0, min(1.0, float(sem)))
        loc = cand.location
        g_score = 0.0
        if loc:
            if ward_l and ward_l == (loc.village_ward or "").strip().lower():
                g_score = 1.0
            elif taluka_l and taluka_l == (loc.taluka or "").strip().lower():
                g_score = 0.7
            elif dist_l and dist_l == (loc.district or "").strip().lower():
                g_score = 0.4

        created = cand.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        age_hours = max(0.0, (now - created).total_seconds() / 3600.0)
        t_score = max(0.0, 1.0 - (age_hours / (14 * 24)))

        combined = round(0.60 * s_score + 0.25 * g_score + 0.15 * t_score, 3)
        if combined >= settings.duplicate_threshold or (s_score >= 0.45 and g_score >= 0.7):
            results.append(
                {
                    "grievance_id": cand.id,
                    "reference_number": cand.reference_number,
                    "semantic_score": round(s_score, 3),
                    "geo_score": round(g_score, 3),
                    "temporal_score": round(t_score, 3),
                    "combined_score": combined,
                    "reason": f"Semantic={s_score:.2f}, Geo={g_score:.2f}, Temporal={t_score:.2f}",
                }
            )

    results.sort(key=lambda r: r["combined_score"], reverse=True)
    return results[:5]
