from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import Base

_engine = None
SessionLocal: sessionmaker | None = None


def init_db(database_url: str) -> None:
    global _engine, SessionLocal
    if database_url.startswith("sqlite:///./"):
        db_path = Path(database_url.replace("sqlite:///./", ""))
        db_path.parent.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    _engine = create_engine(database_url, future=True, connect_args=connect_args)
    SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(_engine)


def get_session_factory() -> sessionmaker:
    if SessionLocal is None:
        raise RuntimeError("Database not initialized")
    return SessionLocal
