"""
Local account authentication endpoints with optional Google OAuth.

Sign-in is email + password only by default. When ``GOOGLE_CLIENT_ID`` is
configured, a "Continue with Google" option appears on /login. No external
identity provider is involved in the browser session unless the user explicitly
chooses Google OAuth.
"""

from __future__ import annotations

import logging
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.auth.account_service import LocalAccountService
from app.auth.exceptions import AccountAlreadyExistsError, InvalidCredentialsError
from app.auth.guards import require_authenticated_session
from app.auth.models import AccountProfile, AccountProfileUpdate, AuthStatus
from app.auth.session_manager import SessionManagerImpl
from app.infrastructure.config.auth_config import AuthConfig
from app.infrastructure.persistence.database import get_db_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])

_auth_config = AuthConfig()
_account_service = LocalAccountService(config=_auth_config)
_session_manager = SessionManagerImpl(config=_auth_config)


def get_auth_config() -> AuthConfig:
    return _auth_config


def get_account_service() -> LocalAccountService:
    return _account_service


def get_session_manager() -> SessionManagerImpl:
    return _session_manager


class RegisterRequest(BaseModel):
    """Payload for creating a local account."""

    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    """Payload for account sign-in.

    Either ``email`` + ``password`` (local) or a Google OAuth ``code`` may be
    provided. Exactly one of these pairs must be present.
    """

    email: Optional[EmailStr] = Field(default=None, description="Email for local sign-in")
    password: Optional[str] = Field(default=None, description="Password for local sign-in")
    google_code: Optional[str] = Field(default=None, description="OAuth 2.0 authorization code from Google")


def _set_session_cookie(response: Response, session_id: str, config: AuthConfig) -> None:
    response.set_cookie(
        key="session_id",
        value=session_id,
        httponly=True,
        samesite="lax",
        secure=config.cookie_secure,
        max_age=config.session_absolute_timeout_seconds,
        path="/",
    )


def _profile(
    *,
    is_authenticated: bool,
    user_id: str,
    display_name: str,
    email: Optional[str] = None,
    provider: str,
) -> AccountProfile:
    return AccountProfile(
        is_authenticated=is_authenticated,
        user_id=user_id,
        display_name=display_name,
        email=email,
        provider=provider,
        auth_required=True,
    )


def _signed_out_profile(provider: str = "local") -> AccountProfile:
    return _profile(
        is_authenticated=False,
        user_id="",
        display_name="Guest",
        email=None,
        provider=provider,
    )


def _resolve_identity(
    request: Request,
    db,
    session_manager,
    account_service,
) -> AccountProfile:
    """Builds the identity payload for the current session."""
    session = session_manager.get_active_session(request.cookies.get("session_id"))
    if session is None:
        return _signed_out_profile(provider="local")

    account = account_service.get(db, session.user_id)
    if account is None:
        session_manager.terminate_session(session.session_id)
        return _signed_out_profile(provider="local")

    return _profile(
        is_authenticated=True,
        user_id=account.email,
        display_name=account.display_name,
        email=account.email,
        provider=session.provider,
    )


@router.post(
    "/register",
    response_model=AccountProfile,
    status_code=status.HTTP_201_CREATED,
    summary="Create a local account and start a session",
)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db_session),
    account_service: LocalAccountService = Depends(get_account_service),
    session_manager: SessionManagerImpl = Depends(get_session_manager),
) -> AccountProfile:
    if not _auth_config.registration_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account registration is disabled on this deployment.",
        )

    try:
        account = account_service.register(
            db,
            email=str(payload.email),
            password=payload.password,
            display_name=payload.display_name,
        )
    except AccountAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    session = session_manager.create_session(account.email, provider="local")
    _set_session_cookie(response, session.session_id, _auth_config)
    return _profile(
        is_authenticated=True,
        user_id=account.email,
        display_name=account.display_name,
        email=account.email,
        provider="local",
    )


@router.post(
    "/login",
    response_model=AccountProfile,
    summary="Sign in with local account or Google OAuth",
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db_session),
    account_service: LocalAccountService = Depends(get_account_service),
    session_manager: SessionManagerImpl = Depends(get_session_manager),
) -> AccountProfile:
    # --- Attempt local login first (if credentials provided) ---
    if payload.email is not None and payload.password is not None:
        try:
            account = account_service.authenticate(
                db,
                email=str(payload.email),
                password=payload.password,
            )
        except InvalidCredentialsError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(exc),
            ) from exc

        session = session_manager.create_session(account.email, provider="local")
        _set_session_cookie(response, session.session_id, _auth_config)
        logger.info("Local sign-in succeeded for '%s'.", account.email)
        return _profile(
            is_authenticated=True,
            user_id=account.email,
            display_name=account.display_name,
            email=account.email,
            provider="local",
        )

    # --- Attempt Google OAuth login ---
    if payload.google_code is not None:
        if not _auth_config.google_login_enabled:
            raise HTTPException(status_code=403, detail="Google sign-in is disabled.")
        from app.auth.oauth_service import exchange_code_for_tokens, GoogleOAuthError
        from app.infrastructure.persistence.orm_models import UserAccountORM, UserPreferenceORM
        from datetime import datetime, timezone

        try:
            tokens = exchange_code_for_tokens(
                code=payload.google_code,
                client_id=_auth_config.google_client_id,
                client_secret=_auth_config.google_client_secret,
                redirect_uri=_auth_config.google_redirect_uri,
            )
        except GoogleOAuthError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Google OAuth failed: {exc}",
            ) from exc

        email = (getattr(tokens, "email", None) or "").strip().lower()
        if not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google OAuth response missing email address.",
            )

        db2 = next(get_db_session())
        try:
            account = db2.query(UserAccountORM).filter(UserAccountORM.email.ilike(email)).first()
            if account is None:
                local_part = email.split("@", 1)[0]
                parts = [t for t in local_part.replace(".", " ").replace("_", " ").replace("-", " ").split() if t]
                display_name = " ".join(t.capitalize() for t in parts)[:120] or "CareerSync User"
                account = UserAccountORM(
                    email=email,
                    display_name=display_name,
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                    updated_at=datetime.now(timezone.utc),
                )
                db2.add(account)
                pref = UserPreferenceORM(user_id=email, display_name=display_name, provider="google")
                db2.add(pref)
                db2.commit()
                logger.info("Created local account bound to Google identity: %s", email)
            else:
                pref = db2.get(UserPreferenceORM, account.email)
                if pref is None:
                    pref = UserPreferenceORM(user_id=account.email, display_name=account.display_name, provider="google")
                    db2.add(pref)
                elif pref.provider != "google":
                    pref.provider = "google"
                db2.commit()
                logger.info("Updated existing account %s to Google-linked", account.email)
        except Exception as exc:
            db2.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error during Google sign-in: {exc}",
            ) from exc
        finally:
            db2.close()

        session = session_manager.create_session(account.email, provider="google")
        _set_session_cookie(response, session.session_id, _auth_config)
        logger.info("Google OAuth sign-in succeeded for '%s'.", account.email)
        return _profile(
            is_authenticated=True,
            user_id=account.email,
            display_name=account.display_name,
            email=account.email,
            provider="google",
        )

    # No valid credentials provided
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Provide either email+password (local) or google_code (Google OAuth).",
    )


@router.get(
    "/callback",
    summary="Google OAuth callback receiver",
)
def oauth_callback(
    request: Request,
    response: Response,
    session_manager: SessionManagerImpl = Depends(get_session_manager),
):
    """Receive Google OAuth callback and redirect to login/dashboard."""
    if not _auth_config.google_login_enabled:
        raise HTTPException(status_code=403, detail="Google sign-in is disabled.")
    from urllib.parse import parse_qs, urlparse
    from fastapi.responses import RedirectResponse
    from datetime import datetime, timezone
    from app.infrastructure.persistence.orm_models import UserAccountORM, UserPreferenceORM
    from app.auth.oauth_service import exchange_code_for_tokens, GoogleOAuthError

    query = urlparse(str(request.url)).query
    params = parse_qs(query)
    code = params.get("code", [None])[0]
    if not code:
        return RedirectResponse(url="/", status_code=302)
    try:
        tokens = exchange_code_for_tokens(
            code=code,
            client_id=_auth_config.google_client_id,
            client_secret=_auth_config.google_client_secret,
            redirect_uri=_auth_config.google_redirect_uri,
        )
    except GoogleOAuthError:
        return RedirectResponse(url="/login?oauth_error=1", status_code=302)
    email = (getattr(tokens, "email", None) or "").strip().lower()
    if not email:
        return RedirectResponse(url="/login?oauth_error=missing_email", status_code=302)
    db = next(get_db_session())
    try:
        account = db.query(UserAccountORM).filter(UserAccountORM.email.ilike(email)).first()
        if account is None:
            local_part = email.split("@", 1)[0]
            parts = [t for t in local_part.replace(".", " ").replace("_", " ").replace("-", " ").split() if t]
            display_name = " ".join(t.capitalize() for t in parts)[:120] or "CareerSync User"
            account = UserAccountORM(email=email, display_name=display_name, is_active=True, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
            db.add(account)
            db.add(UserPreferenceORM(user_id=email, display_name=display_name, provider="google"))
            db.commit()
        else:
            pref = db.get(UserPreferenceORM, account.email)
            if pref is None:
                db.add(UserPreferenceORM(user_id=account.email, display_name=account.display_name, provider="google"))
            elif pref.provider != "google":
                pref.provider = "google"
            db.commit()
    except Exception:
        db.rollback()
        return RedirectResponse(url="/login?oauth_error=db", status_code=302)
    finally:
        db.close()
    session = session_manager.create_session(account.email, provider="google")
    redirect = RedirectResponse(url="/dashboard", status_code=302)
    _set_session_cookie(redirect, session.session_id, _auth_config)
    logger.info("Google OAuth callback sign-in succeeded for '%s'.", account.email)
    return redirect


@router.post("/logout", summary="Terminate the current session")
def logout(
    request: Request,
    response: Response,
    session_manager: SessionManagerImpl = Depends(get_session_manager),
) -> dict:
    session_manager.terminate_session(request.cookies.get("session_id"))
    response.delete_cookie("session_id", path="/")
    return {"message": "Successfully logged out."}


@router.get(
    "/status",
    response_model=AuthStatus,
    summary="Check authentication status",
)
def auth_status(
    request: Request,
    session_manager: SessionManagerImpl = Depends(get_session_manager),
) -> AuthStatus:
    return session_manager.get_auth_status(request.cookies.get("session_id"))


@router.get(
    "/me",
    response_model=AccountProfile,
    summary="Current account identity",
)
def read_me(
    request: Request,
    db: Session = Depends(get_db_session),
    session_manager: SessionManagerImpl = Depends(get_session_manager),
    account_service: LocalAccountService = Depends(get_account_service),
) -> AccountProfile:
    return _resolve_identity(request, db, session_manager, account_service)


@router.patch(
    "/me",
    response_model=AccountProfile,
    summary="Update the editable display name",
)
def update_me(
    payload: AccountProfileUpdate,
    request: Request,
    db: Session = Depends(get_db_session),
    session_manager: SessionManagerImpl = Depends(get_session_manager),
    account_service: LocalAccountService = Depends(get_account_service),
    session=Depends(require_authenticated_session),
) -> AccountProfile:
    if not payload.display_name.strip():
        raise HTTPException(
            status_code=422,
            detail="Display name must not be blank.",
        )
    try:
        account_service.update_display_name(db, session.user_id, payload.display_name)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    return _resolve_identity(request, db, session_manager, account_service)