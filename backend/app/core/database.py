from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

db_url = settings.database_url_normalized
is_sqlite = db_url.startswith("sqlite")
connect_args: dict = {"check_same_thread": False} if is_sqlite else {}
if not is_sqlite and "sslmode=" not in db_url and "localhost" not in db_url and "127.0.0.1" not in db_url:
    connect_args["sslmode"] = "require"

engine_kwargs: dict = {"connect_args": connect_args}
if not is_sqlite:
    engine_kwargs.update({"pool_pre_ping": True, "pool_recycle": 300})

engine = create_engine(db_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
