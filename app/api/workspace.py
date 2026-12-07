"""Database dependency for the dashboard and its integrations."""

import hashlib
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import Depends, HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from app.auth.guards import resolve_session
from app.auth.models import AuthSession
from app.infrastructure.persistence.database import Base, DEFAULT_DB_PATH, get_db_session, _set_sqlite_pragma

_engine_lock = Lock()


@lru_cache(maxsize=32)
def _workspace_engine(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _set_sqlite_pragma)
    Base.metadata.create_all(bind=engine)
    return engine


def get_workspace_db(session: AuthSession | None = Depends(resolve_session)):
    """Use the shared CLI database only for local demo mode or its designated owner."""
    owner = os.getenv("CAREERSYNC_WORKSPACE_OWNER", "").strip().lower()
    if (session is None and not owner) or (session is not None and session.user_id.lower() == owner):
        yield from get_db_session()
        return

    if session is None:
        raise HTTPException(status_code=401, detail="Sign in to access this workspace.")

    directory = Path(os.getenv("CAREERSYNC_WORKSPACE_DIR") or Path(DEFAULT_DB_PATH).parent / "credentials" / "workspaces")
    digest = hashlib.sha256(session.user_id.lower().encode("utf-8")).hexdigest()
    with _engine_lock:
        engine = _workspace_engine(directory.resolve() / f"{digest}.db")
    with Session(engine, autoflush=False) as db:
        yield db
