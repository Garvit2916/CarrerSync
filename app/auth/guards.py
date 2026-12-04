"""
Optional session enforcement for the CareerSync HTTP API.

Behaviour is controlled by ``AUTH_REQUIRED`` (default ``true``). Protected API
routes require a valid local-account ``session_id`` cookie; the public
landing/login/health endpoints remain reachable without a session.
"""

import logging
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.models import AuthSession
from app.infrastructure.config.auth_config import AuthConfig

logger = logging.getLogger(__name__)


def get_runtime_auth_config() -> AuthConfig:
    """
    Returns the live auth configuration.

    Imported lazily to avoid a circular import: ``app.auth.routes`` imports this
    module to attach the guard to its own endpoints.
    """
    from app.auth.routes import get_auth_config

    return get_auth_config()


def get_runtime_session_manager():
    """Returns the live session manager (lazy import, see above)."""
    from app.auth.routes import get_session_manager

    return get_session_manager()


def resolve_session(
    request: Request,
    config: AuthConfig = Depends(get_runtime_auth_config),
    session_manager=Depends(get_runtime_session_manager),
):
    """
    Returns the active session for the request, or ``None``.

    Expired sessions are already evicted by the session manager.
    """
    return session_manager.get_active_session(request.cookies.get("session_id"))


def require_session(
    request: Request,
    config: AuthConfig = Depends(get_runtime_auth_config),
    session_manager=Depends(get_runtime_session_manager),
) -> None:
    """
    Rejects the request with 401 when authentication is required and absent.

    This is a coarse "is there a live session" gate and is not a substitute for
    per-resource ownership checks.
    """
    if not config.auth_required:
        return

    if session_manager.get_active_session(request.cookies.get("session_id")) is None:
        logger.info("Rejected unauthenticated request to a protected route.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in at /login.",
            headers={"WWW-Authenticate": "Cookie"},
        )


def require_authenticated_session(
    session: Optional[AuthSession] = Depends(resolve_session),
    config: AuthConfig = Depends(get_runtime_auth_config),
) -> AuthSession:
    """
    Always requires a live session, regardless of ``AUTH_REQUIRED``.

    Use this only for endpoints that are meaningless without a real account
    (for example editing an authenticated identity).
    """
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in at /login to manage your account identity.",
            headers={"WWW-Authenticate": "Cookie"},
        )
    return session