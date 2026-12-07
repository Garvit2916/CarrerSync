"""
Gmail connection and synchronisation endpoints.

The flow is intentionally server-side:

    GET  /gmail/authorize   -> returns the Google consent URL
    GET  /gmail/callback    -> exchanges the code, stores tokens, redirects back
    GET  /gmail/status      -> connection state for the current account
    POST /gmail/sync        -> fetch career mail and derive application states
    POST /gmail/disconnect  -> delete the stored token

Tokens are written by :class:`GmailTokenStore` under the git-ignored
``credentials/`` directory; nothing is returned to the browser except
non-sensitive connection metadata.
"""

from __future__ import annotations

import logging
import os
import secrets
from threading import Lock
from time import monotonic
from typing import Any, Dict, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth.guards import require_authenticated_session
from app.auth.models import AuthSession
from app.auth.oauth_service import (
    _code_challenge_from_verifier,
    _generate_code_verifier,
    exchange_code_for_tokens,
)
from app.infrastructure.config.auth_config import AuthConfig
from app.api.workspace import get_workspace_db
from app.integration.gmail_sync import (
    GmailNotConnectedError,
    GmailSyncError,
    list_application_states,
    sync_demo,
    sync_gmail,
)
from app.integration.gmail_token_store import GmailAuthError, GmailTokenStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gmail", tags=["Gmail Integration"])

_pending_authorizations: dict[str, tuple[str, str, float, bool]] = {}
_authorization_lock = Lock()

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"

# Read-only is all the sync needs. ``openid email`` lets the callback learn which
# mailbox was authorised so tokens can be keyed by the signed-in account.
GMAIL_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/gmail.readonly",
]


CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"


def get_calendar_token_store() -> GmailTokenStore:
    return GmailTokenStore(directory=os.path.join(GmailTokenStore().directory, "calendar"))


def get_auth_config() -> AuthConfig:
    """Live auth configuration (Google client id/secret + redirect URI)."""
    from app.auth.routes import get_auth_config as _get_auth_config

    return _get_auth_config()


def get_db_session(session: AuthSession = Depends(require_authenticated_session)):
    yield from get_workspace_db(session)


def get_token_store() -> GmailTokenStore:
    return GmailTokenStore()


def _gmail_redirect_uri(config: AuthConfig) -> str:
    """
    Redirect URI registered for the Gmail connect flow.

    ``GMAIL_REDIRECT_URI`` wins so the Gmail callback can differ from the login
    callback. Otherwise it is derived from the configured auth redirect URI's
    origin, which keeps local development zero-configuration.
    """
    explicit = os.getenv("GMAIL_REDIRECT_URI", "").strip()
    if explicit:
        return explicit
    base = config.google_redirect_uri or "http://localhost:8000/auth/callback"
    if "/auth/callback" in base:
        return base.replace("/auth/callback", "/gmail/callback")
    return base.rstrip("/") + "/gmail/callback"


def _is_configured(config: AuthConfig) -> bool:
    return bool(config.google_client_id and config.google_client_secret)


def _require_configured(config: AuthConfig) -> None:
    if not _is_configured(config):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Gmail is not configured on this server. Set GOOGLE_CLIENT_ID and "
                "GOOGLE_CLIENT_SECRET (a Google Cloud OAuth client with the Gmail "
                "read-only API enabled) and restart the server."
            ),
        )


@router.get("/status", summary="Gmail connection status for the current account")
def gmail_status(
    session: AuthSession = Depends(require_authenticated_session),
    config: AuthConfig = Depends(get_auth_config),
    store: GmailTokenStore = Depends(get_token_store),
) -> Dict[str, Any]:
    info = store.status(session.user_id)
    info["configured"] = _is_configured(config)
    info["account"] = session.user_id
    info["redirect_uri"] = _gmail_redirect_uri(config)
    info["scopes"] = list(info.get("scopes") or []) or GMAIL_SCOPES
    return info


@router.get("/authorize", summary="Build the Google consent URL for Gmail access")
def gmail_authorize(
    session: AuthSession = Depends(require_authenticated_session),
    config: AuthConfig = Depends(get_auth_config),
) -> Dict[str, str]:
    return _authorize(session, config)


@router.get("/calendar/authorize", include_in_schema=False)
def calendar_authorize(
    session: AuthSession = Depends(require_authenticated_session),
    config: AuthConfig = Depends(get_auth_config),
) -> RedirectResponse:
    authorization = _authorize(session, config, calendar=True)
    return RedirectResponse(authorization["authorize_url"], status_code=302)


def _authorize(session: AuthSession, config: AuthConfig, *, calendar: bool = False) -> Dict[str, str]:
    _require_configured(config)
    state = secrets.token_urlsafe(24)
    verifier = _generate_code_verifier()
    now = monotonic()
    with _authorization_lock:
        for session_id, (_, _, expires, _) in list(_pending_authorizations.items()):
            if expires <= now:
                del _pending_authorizations[session_id]
        _pending_authorizations[session.session_id] = (state, verifier, now + 600, calendar)
    params = {
        "client_id": config.google_client_id,
        "redirect_uri": _gmail_redirect_uri(config),
        "response_type": "code",
        "scope": " ".join([*GMAIL_SCOPES[:2], CALENDAR_SCOPE] if calendar else GMAIL_SCOPES),
        # ``offline`` + ``consent`` guarantee a refresh token on reconnects.
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge": _code_challenge_from_verifier(verifier),
        "code_challenge_method": "S256",
        "state": state,
        "login_hint": session.user_id,
    }
    return {
        "authorize_url": f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}",
        "state": state,
    }


@router.get("/callback", summary="Google OAuth callback for the Gmail connect flow")
def gmail_callback(
    state: Optional[str] = None,
    code: Optional[str] = None,
    error: Optional[str] = None,
    session: AuthSession = Depends(require_authenticated_session),
    config: AuthConfig = Depends(get_auth_config),
    store: GmailTokenStore = Depends(get_token_store),
) -> RedirectResponse:
    calendar = False

    def _fail(reason: str) -> RedirectResponse:
        return RedirectResponse(url=f"/dashboard?{'calendar' if calendar else 'gmail'}={reason}", status_code=302)

    with _authorization_lock:
        pending = _pending_authorizations.get(session.session_id)
        if (
            pending is None
            or pending[2] <= monotonic()
            or not state
            or not secrets.compare_digest(state.encode(), pending[0].encode())
        ):
            return _fail("invalid_state")
        del _pending_authorizations[session.session_id]

    calendar = pending[3]
    if error:
        return _fail("denied")
    if not code:
        return _fail("missing_code")
    if not _is_configured(config):
        return _fail("not_configured")

    try:
        tokens = exchange_code_for_tokens(
            code=code,
            client_id=config.google_client_id,
            client_secret=config.google_client_secret,
            redirect_uri=_gmail_redirect_uri(config),
            verifier=pending[1],
        )
    except Exception:  # Provider failures return a safe browser redirect.
        logger.warning("Gmail OAuth token exchange failed.")
        return _fail("exchange_failed")

    email = (getattr(tokens, "email", None) or "").strip().lower()
    required_scope = CALENDAR_SCOPE if calendar else GMAIL_SCOPES[-1]
    if not email or required_scope not in (tokens.scope or "").split():
        return _fail("permission_missing")
    if calendar:
        store = get_calendar_token_store()
    try:
        store.save(
            session.user_id,
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            expires_at=tokens.expires_at,
            scope=tokens.scope,
            client_id=config.google_client_id,
            client_secret=config.google_client_secret,
            email=email,
        )
    except OSError as exc:
        logger.exception("Could not persist Gmail tokens: %s", exc)
        return _fail("storage_error")

    logger.info("Gmail connected for account '%s'.", session.user_id)
    return _fail("connected")


@router.post("/sync", summary="Fetch important Gmail and update application states")
def gmail_sync(
    max_results: int = 25,
    session: AuthSession = Depends(require_authenticated_session),
    config: AuthConfig = Depends(get_auth_config),
    db: Session = Depends(get_db_session),
    store: GmailTokenStore = Depends(get_token_store),
) -> Dict[str, Any]:
    _require_configured(config)
    if not 1 <= max_results <= 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="max_results must be between 1 and 100.",
        )
    try:
        summary = sync_gmail(db, session.user_id, store=store, max_results=max_results)
    except GmailNotConnectedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except GmailAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except GmailSyncError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    summary["applications"] = list_application_states(db)
    return summary


@router.post("/demo-sync", summary="Run the curated demo mail through the sync engine")
def gmail_demo_sync(
    db: Session = Depends(get_db_session),
) -> Dict[str, Any]:
    """Offline alternative to ``/gmail/sync`` used to review status derivation.

    The curated demo emails are synthetic and marked pre-redacted, so no
    Presidio pass is needed for them.
    """
    summary = sync_demo(db)
    summary["applications"] = list_application_states(db)
    return summary


@router.post("/disconnect", summary="Delete the stored Gmail token")
def gmail_disconnect(
    session: AuthSession = Depends(require_authenticated_session),
    store: GmailTokenStore = Depends(get_token_store),
) -> Dict[str, Any]:
    try:
        removed = store.delete(session.user_id)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Could not remove the stored Gmail credentials.") from exc
    return {"disconnected": True, "token_removed": removed}
