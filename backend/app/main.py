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
    """Safely add/align columns on existing SQLite/Postgres tables without dropping data."""
    inspector = sa_inspect(engine)
    tables = set(inspector.get_table_names())
    is_sqlite = settings.database_url_normalized.startswith("sqlite")
    bool_default = "0" if is_sqlite else "FALSE"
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
    if "whatsapp_contacts" in tables:
        wc_cols = {c["name"] for c in inspector.get_columns("whatsapp_contacts")}
        if "phone_e164" not in wc_cols:
            stmts.append("ALTER TABLE whatsapp_contacts ADD COLUMN phone_e164 VARCHAR(24) DEFAULT ''")
        if "profile_name" not in wc_cols:
            stmts.append("ALTER TABLE whatsapp_contacts ADD COLUMN profile_name VARCHAR(120) DEFAULT ''")
        if not is_sqlite and "phone_number" in wc_cols:
            stmts.append("ALTER TABLE whatsapp_contacts ALTER COLUMN phone_number SET DEFAULT ''")
        if not is_sqlite and "display_name" in wc_cols:
            stmts.append("ALTER TABLE whatsapp_contacts ALTER COLUMN display_name SET DEFAULT ''")
    if "whatsapp_messages" in tables:
        wm_cols = {c["name"] for c in inspector.get_columns("whatsapp_messages")}
        if "body" not in wm_cols:
            stmts.append("ALTER TABLE whatsapp_messages ADD COLUMN body TEXT DEFAULT ''")
        if not is_sqlite and "body_text" in wm_cols:
            stmts.append("ALTER TABLE whatsapp_messages ALTER COLUMN body_text SET DEFAULT ''")
        if not is_sqlite and "payload_json" in wm_cols:
            stmts.append("ALTER TABLE whatsapp_messages ALTER COLUMN payload_json SET DEFAULT '{}'")
    if "whatsapp_webhook_events" in tables:
        we_cols = {c["name"] for c in inspector.get_columns("whatsapp_webhook_events")}
        if "event_key" not in we_cols:
            stmts.append("ALTER TABLE whatsapp_webhook_events ADD COLUMN event_key VARCHAR(140)")
        if "error_message" not in we_cols:
            stmts.append("ALTER TABLE whatsapp_webhook_events ADD COLUMN error_message TEXT DEFAULT ''")
        if "raw_payload_json" not in we_cols:
            stmts.append("ALTER TABLE whatsapp_webhook_events ADD COLUMN raw_payload_json TEXT DEFAULT '{}'")
        if not is_sqlite and "event_id" in we_cols:
            stmts.append("ALTER TABLE whatsapp_webhook_events ALTER COLUMN event_id DROP NOT NULL")
        if not is_sqlite and "error_detail" in we_cols:
            stmts.append("ALTER TABLE whatsapp_webhook_events ALTER COLUMN error_detail SET DEFAULT ''")
    if "whatsapp_templates" in tables:
        wt_cols = {c["name"] for c in inspector.get_columns("whatsapp_templates")}
        if "body_template" not in wt_cols:
            stmts.append("ALTER TABLE whatsapp_templates ADD COLUMN body_template TEXT DEFAULT ''")
        if not is_sqlite and "body_text" in wt_cols:
            stmts.append("ALTER TABLE whatsapp_templates ALTER COLUMN body_text SET DEFAULT ''")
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
