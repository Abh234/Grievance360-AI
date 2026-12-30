from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect as sa_inspect, text

from app.api.v1.router import router
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.services.seed import seed_database

import app.models  # noqa: F401


def _ensure_grievance_columns() -> None:
    """Safely add new columns to existing SQLite/Postgres tables without dropping data."""
    inspector = sa_inspect(engine)
    tables = set(inspector.get_table_names())
    bool_default = "0" if settings.database_url_normalized.startswith("sqlite") else "FALSE"
    stmts: list[str] = []
    if "grievances" in tables:
        cols = {c["name"] for c in inspector.get_columns("grievances")}
        if "submission_channel" not in cols:
            stmts.append("ALTER TABLE grievances ADD COLUMN submission_channel VARCHAR(24) DEFAULT 'WEB_PORTAL'")
        if "whatsapp_conversation_id" not in cols:
            stmts.append("ALTER TABLE grievances ADD COLUMN whatsapp_conversation_id VARCHAR(36)")
        if "duration_text" not in cols:
            stmts.append("ALTER TABLE grievances ADD COLUMN duration_text VARCHAR(120) DEFAULT ''")
        if "is_anonymous" not in cols:
            stmts.append(f"ALTER TABLE grievances ADD COLUMN is_anonymous BOOLEAN DEFAULT {bool_default}")
        if "verified_genuine_anon" not in cols:
            stmts.append(f"ALTER TABLE grievances ADD COLUMN verified_genuine_anon BOOLEAN DEFAULT {bool_default}")
        if "anon_token_hash" not in cols:
            stmts.append("ALTER TABLE grievances ADD COLUMN anon_token_hash VARCHAR(64)")
    if "grievance_locations" in tables:
        loc_cols = {c["name"] for c in inspector.get_columns("grievance_locations")}
        if "latitude" not in loc_cols:
            stmts.append("ALTER TABLE grievance_locations ADD COLUMN latitude FLOAT")
        if "longitude" not in loc_cols:
            stmts.append("ALTER TABLE grievance_locations ADD COLUMN longitude FLOAT")
    if stmts:
        with engine.begin() as conn:
            for stmt in stmts:
                conn.execute(text(stmt))


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_grievance_columns()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Grievance360 AI",
    version="0.2.0",
    description="Independent prototype API for multilingual grievance redressal. Not an official government service.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api/v1")
