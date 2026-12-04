"""
Local web session lifecycle.

Sessions are opaque random identifiers stored server-side and issued to the
browser as an HttpOnly cookie. No external identity provider is involved.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional

from app.auth.interfaces import SessionManager
from app.auth.models import AuthSession, AuthStatus
from app.infrastructure.config.auth_config import AuthConfig

logger = logging.getLogger(__name__)


def _as_utc(value: datetime) -> datetime:
    """Normalizes a datetime to timezone-aware UTC for safe arithmetic."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class SessionManagerImpl(SessionManager):
    """In-memory manager for authenticated local-account browser sessions."""

    def __init__(self, config: Optional[AuthConfig] = None) -> None:
        self.config = config or AuthConfig()
        self._sessions: Dict[str, AuthSession] = {}

    def create_session(self, user_id: str, provider: str = "local") -> AuthSession:
        """Creates a new authenticated session for a local account."""
        session_id = f"sess_{uuid.uuid4().hex}"
        now_utc = datetime.now(timezone.utc)
        session = AuthSession(
            session_id=session_id,
            user_id=user_id,
            provider=provider,
            is_authenticated=True,
            created_at=now_utc,
            last_accessed_at=now_utc,
        )
        self._sessions[session_id] = session
        logger.info("Created session for local account '%s'.", user_id)
        return session

    def get_active_session(self, session_id: Optional[str]) -> Optional[AuthSession]:
        """Returns the active session, evicting idle or absolute-expired sessions."""
        if not session_id or session_id not in self._sessions:
            return None

        session = self._sessions[session_id]
        if not session.is_authenticated:
            return None

        now_utc = datetime.now(timezone.utc)
        idle_limit = self.config.session_idle_timeout_seconds
        absolute_limit = self.config.session_absolute_timeout_seconds
        idle_seconds = (now_utc - _as_utc(session.last_accessed_at)).total_seconds()
        lifetime_seconds = (now_utc - _as_utc(session.created_at)).total_seconds()

        if (
            0 < idle_limit <= idle_seconds
            or 0 < absolute_limit <= lifetime_seconds
        ):
            self._sessions.pop(session_id, None)
            logger.info("Evicted expired session for '%s'.", session.user_id)
            return None

        session.last_accessed_at = now_utc
        return session

    def terminate_session(self, session_id: Optional[str]) -> bool:
        """Terminates a session. Returns True when a live session was removed."""
        if not session_id or session_id not in self._sessions:
            return False
        session = self._sessions.pop(session_id)
        session.is_authenticated = False
        logger.info("Terminated session for local account '%s'.", session.user_id)
        return True

    def get_auth_status(self, session_id: Optional[str]) -> AuthStatus:
        """Returns the public authentication status for a session cookie."""
        session = self.get_active_session(session_id)
        if session is None:
            return AuthStatus(is_authenticated=False)
        return AuthStatus(
            is_authenticated=True,
            user_id=session.user_id,
            provider=session.provider,
        )
