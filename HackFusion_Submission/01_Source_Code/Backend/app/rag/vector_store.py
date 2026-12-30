import hashlib
import json
import logging
import re
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import HistoricalCase

logger = logging.getLogger("grievance360.rag")

EMBED_DIM = 384


def _hashed_embedding(text: str, dim: int = EMBED_DIM) -> np.ndarray:
    """
    Deterministic 384-dim L2-normalized feature-hashed embedding over word + char n-grams.
    Used when SentenceTransformer weights are not cached locally, guaranteeing 100% offline FAISS search.
    """
    vec = np.zeros(dim, dtype=np.float32)
    cleaned = (text or "").lower().strip()
    words = re.findall(r"[a-zA-Z0-9\u0900-\u097F]+", cleaned)
    tokens = list(words)
    for w in words:
        if len(w) >= 4:
            for i in range(len(w) - 2):
                tokens.append(w[i : i + 3])
    for tok in tokens:
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec


class FaissCaseVectorStore:
    """Manages FAISS IndexFlatIP embeddings for historical grievance precedents."""

    def __init__(self) -> None:
        self._index = None
        self._case_ids: list[str] = []
        self._case_meta: dict[str, dict] = {}
        self._st_model = None
        self._st_checked = False

    def _get_st_model(self):
        if self._st_checked:
            return self._st_model
        self._st_checked = True
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._st_model = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
            logger.info("Loaded local SentenceTransformer all-MiniLM-L6-v2")
        except Exception:
            self._st_model = None
        return self._st_model

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        st = self._get_st_model()
        if st is not None:
            arr = st.encode(texts, normalize_embeddings=True)
            return np.asarray(arr, dtype=np.float32)
        return np.vstack([_hashed_embedding(t) for t in texts]).astype(np.float32)

    def build_or_refresh(self, db: Session, force: bool = False) -> int:
        rows = db.scalars(select(HistoricalCase).order_by(HistoricalCase.source_id.asc())).all()
        if not rows:
            return 0
        if not force and self._index is not None and len(self._case_ids) == len(rows):
            return len(self._case_ids)

        texts = [f"{r.title}. {r.description}. Location: {r.district}" for r in rows]
        vectors = self.embed_texts(texts)

        try:
            import faiss  # type: ignore

            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
            self._index = index
            self._persist_index(faiss, index, [r.source_id for r in rows])
        except Exception as exc:
            logger.warning("FAISS unavailable (%s); using numpy dot-product fallback", exc)
            self._index = vectors

        self._case_ids = [r.source_id for r in rows]
        self._case_meta = {
            r.source_id: {
                "source_id": r.source_id,
                "category_code": r.category_code,
                "department_code": r.department_code,
                "location": r.district,
                "summary": r.description,
                "resolution_summary": r.resolution_summary or "Pending / no historical closure recorded.",
                "resolution_days": r.resolution_days,
            }
            for r in rows
        }
        return len(self._case_ids)

    def _persist_index(self, faiss_mod, index, ids: list[str]) -> None:
        try:
            out_dir = Path(settings.processed_data_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            faiss_mod.write_index(index, str(out_dir / "historical_faiss.index"))
            (out_dir / "historical_ids.json").write_text(json.dumps(ids), encoding="utf-8")
        except Exception as exc:
            logger.debug("Could not persist FAISS index: %s", exc)

    def search(
        self,
        db: Session,
        *,
        text: str,
        category_code: str | None = None,
        district: str | None = None,
        top_k: int = 4,
    ) -> list[dict]:
        count = self.build_or_refresh(db)
        if count == 0 or self._index is None:
            return []

        q_vec = self.embed_texts([text])
        fetch_k = min(max(top_k * 5, 20), count)

        if hasattr(self._index, "search"):
            scores, indices = self._index.search(q_vec, fetch_k)
            candidates = [
                (float(scores[0][i]), self._case_ids[int(indices[0][i])])
                for i in range(len(indices[0]))
                if int(indices[0][i]) >= 0
            ]
        else:
            sims = (self._index @ q_vec[0]).tolist()
            top_idx = sorted(range(len(sims)), key=lambda i: sims[i], reverse=True)[:fetch_k]
            candidates = [(float(sims[i]), self._case_ids[i]) for i in top_idx]

        loc_lower = (district or "").strip().lower()
        reranked = []
        for sim, sid in candidates:
            meta = self._case_meta.get(sid)
            if not meta:
                continue
            boosted = max(0.0, sim)
            if category_code and meta["category_code"] == category_code:
                boosted += 0.20
            if loc_lower and loc_lower in (meta["location"] or "").lower():
                boosted += 0.10
            reranked.append((min(0.99, round(boosted, 3)), meta))

        reranked.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                **meta,
                "reference_number": meta["source_id"],
                "similarity": score,
                "is_supporting_evidence_only": True,
            }
            for score, meta in reranked[:top_k]
        ]


vector_store = FaissCaseVectorStore()
