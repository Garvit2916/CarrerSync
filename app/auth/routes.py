"""
Local account authentication endpoints.

Sign-in is email + password only. No external identity provider, OAuth
callback, or provider-issued token is involved in the browser session.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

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
    """Payload for local account sign-in."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


def _set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        key="session_id",
        value=session_id,
        httponly=True,
        samesite="lax",
        secure=_auth_config.cookie_secure,
        max_age=_auth_config.session_absolute_timeout_seconds,
        path="/",
    )


def _profile(
    *,
    is_authenticated: bool,
    user_id: str,
    display_name: str,
    email: Optional[str] = None,
) -> AccountProfile:
    return AccountProfile(
        is_authenticated=is_authenticated,
        user_id=user_id,
        display_name=display_name,
        email=email,
        provider="local",
        auth_required=_auth_config.auth_required,
    )


def _signed_out_profile() -> AccountProfile:
    return _profile(
        is_authenticated=False,
        user_id="",
        display_name="Guest",
        email=None,
    )


def _resolve_identity(
    request: Request,
    db: Session,
    session_manager: SessionManagerImpl,
    account_service: LocalAccountService,
) -> AccountProfile:
    """Builds the identity payload for the current session."""
    session = session_manager.get_active_session(request.cookies.get("session_id"))
    if session is None:
        return _signed_out_profile()

    account = account_service.get(db, session.user_id)
    if account is None:
        session_manager.terminate_session(session.session_id)
        return _signed_out_profile()

    return _profile(
        is_authenticated=True,
        user_id=account.email,
        display_name=account.display_name,
        email=account.email,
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

    session = session_manager.create_session(account.email)
    _set_session_cookie(response, session.session_id)
    return _profile(
        is_authenticated=True,
        user_id=account.email,
        display_name=account.display_name,
        email=account.email,
    )


@router.post(
    "/login",
    response_model=AccountProfile,
    summary="Sign in with a local account",
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db_session),
    account_service: LocalAccountService = Depends(get_account_service),
    session_manager: SessionManagerImpl = Depends(get_session_manager),
) -> AccountProfile:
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

    session = session_manager.create_session(account.email)
    _set_session_cookie(response, session.session_id)
    logger.info("Local sign-in succeeded for '%s'.", account.email)
    return _profile(
        is_authenticated=True,
        user_id=account.email,
        display_name=account.display_name,
        email=account.email,
    )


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
