"""Tests for local account authentication and the optional session guard.

The web app signs users in with an email + password stored in the CareerSync
database. No external OAuth/identity provider participates in browser login.

Coverage targets:
  - password hashing uses a per-account salt and verifies correctly;
  - registration/login/logout issue and revoke HttpOnly server sessions;
  - duplicate or disallowed registrations are rejected;
  - the identity (email/user_id) is not user-writable, only the display name;
  - protected routes reject anonymous requests while ``AUTH_REQUIRED`` is on;
  - public landing/login/health routes stay reachable;
  - idle and absolute session expiry evict the session.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import app as app_module
from app.api import features_router as features_module
from app.auth import routes as auth_routes
from app.auth.account_service import LocalAccountService
from app.auth.session_manager import SessionManagerImpl
from app.infrastructure.config.auth_config import AuthConfig
from app.infrastructure.persistence import database as database_module
from app.infrastructure.persistence.database import Base

EMAIL = "atiksh.ghildiyal@example.com"
PASSWORD = "correct horse battery"


@pytest.fixture(autouse=True)
def isolated_database():
    """Throwaway in-memory database; never touches the real careersync.db."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    test_session = sessionmaker(bind=test_engine)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    app_module.app.dependency_overrides[app_module.get_db] = override_get_db
    app_module.app.dependency_overrides[features_module.get_db] = override_get_db
    app_module.app.dependency_overrides[database_module.get_db_session] = override_get_db

    auth_routes._session_manager._sessions.clear()
    try:
        yield
    finally:
        app_module.app.dependency_overrides.clear()
        auth_routes._session_manager._sessions.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture
def client():
    return TestClient(app_module.app)


def _register(client, email=EMAIL, password=PASSWORD, display_name=None):
    payload = {"email": email, "password": password}
    if display_name is not None:
        payload["display_name"] = display_name
    return client.post("/auth/register", json=payload)


def _login(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


# --------------------------------------------------------------------------
# Password hashing
# --------------------------------------------------------------------------


def test_password_hash_is_salted_and_verifies():
    first = LocalAccountService.hash_password(PASSWORD)
    second = LocalAccountService.hash_password(PASSWORD)

    assert first != second
    assert first.startswith("pbkdf2_sha256$")
    assert PASSWORD not in first
    assert LocalAccountService.verify_password(PASSWORD, first) is True
    assert LocalAccountService.verify_password("wrong password", first) is False


def test_malformed_hash_is_rejected_without_raising():
    assert LocalAccountService.verify_password(PASSWORD, "not-a-hash") is False


# --------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------


def test_register_creates_account_and_authenticated_session(client):
    response = _register(client, display_name="Atiksh Ghildiyal")

    assert response.status_code == 201
    body = response.json()
    assert body["is_authenticated"] is True
    assert body["user_id"] == EMAIL
    assert body["email"] == EMAIL
    assert body["display_name"] == "Atiksh Ghildiyal"
    assert body["provider"] == "local"
    assert client.cookies.get("session_id")


def test_register_normalizes_email_to_lowercase(client):
    response = _register(client, email="Atiksh.Ghildiyal@Example.COM")
    assert response.status_code == 201
    assert response.json()["email"] == EMAIL.lower()


def test_duplicate_registration_is_rejected(client):
    assert _register(client).status_code == 201
    duplicate = _register(client)
    assert duplicate.status_code == 409


def test_registration_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(auth_routes._auth_config, "registration_enabled", False)
    assert _register(client).status_code == 403


def test_weak_password_is_rejected(client):
    # Too short for the request schema.
    assert _register(client, password="short").status_code == 422
    # Long enough for the schema but below the configured minimum (8).
    assert _register(client, password="sixchr").status_code == 400


def test_invalid_email_is_rejected(client):
    assert _register(client, email="not-an-email").status_code == 422


# --------------------------------------------------------------------------
# Login / logout
# --------------------------------------------------------------------------


def test_login_with_valid_credentials_creates_session(client):
    _register(client)
    client.post("/auth/logout")

    response = _login(client)
    assert response.status_code == 200
    assert response.json()["is_authenticated"] is True
    assert client.get("/auth/me").json()["email"] == EMAIL


def test_login_with_wrong_password_is_rejected(client):
    _register(client)
    client.post("/auth/logout")
    assert _login(client, password="wrong password").status_code == 401


def test_login_with_unknown_account_is_rejected(client):
    assert _login(client, email="nobody@example.com").status_code == 401


def test_session_cookie_is_httponly_and_lax(client):
    response = _register(client)
    set_cookie = response.headers.get("set-cookie", "")

    assert "session_id=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "samesite=lax" in set_cookie.lower()


def test_logout_invalidates_session(client, monkeypatch):
    monkeypatch.setattr(auth_routes._auth_config, "auth_required", True)
    _register(client)
    assert client.get("/applications").status_code == 200

    assert client.post("/auth/logout").status_code == 200
    assert client.get("/applications").status_code == 401
    assert client.get("/auth/me").json()["is_authenticated"] is False


# --------------------------------------------------------------------------
# Identity and editable display name
# --------------------------------------------------------------------------


def test_signed_out_profile_reports_no_identity(client):
    profile = client.get("/auth/me").json()
    assert profile["is_authenticated"] is False
    assert profile["email"] is None
    assert profile["provider"] == "local"


def test_display_name_is_editable(client):
    _register(client)
    response = client.patch("/auth/me", json={"display_name": "Atiksh G"})

    assert response.status_code == 200
    assert response.json()["display_name"] == "Atiksh G"
    assert client.get("/auth/me").json()["display_name"] == "Atiksh G"


def test_display_name_rejects_blank(client):
    _register(client)
    assert client.patch("/auth/me", json={"display_name": "   "}).status_code == 422


def test_display_name_rejects_overlong_value(client):
    _register(client)
    assert client.patch("/auth/me", json={"display_name": "x" * 200}).status_code == 422


def test_identity_is_not_writable(client):
    _register(client)
    response = client.patch(
        "/auth/me",
        json={"display_name": "Name", "email": "attacker@evil.test", "user_id": "attacker"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


def test_updating_identity_requires_a_session(client):
    assert client.patch("/auth/me", json={"display_name": "Name"}).status_code == 401


# --------------------------------------------------------------------------
# Optional guard
# --------------------------------------------------------------------------


def test_protected_routes_reject_anonymous_when_auth_required(client, monkeypatch):
    monkeypatch.setattr(auth_routes._auth_config, "auth_required", True)
    assert client.get("/applications").status_code == 401
    assert client.get("/reviews").status_code == 401
    assert client.get("/opportunities").status_code == 401
    assert client.get("/calendar/proposals").status_code == 401
    assert client.get("/api/apply-links?companies=Google").status_code == 401


def test_public_routes_stay_open_when_auth_required(client, monkeypatch):
    monkeypatch.setattr(auth_routes._auth_config, "auth_required", True)
    assert client.get("/health").status_code == 200
    assert client.get("/auth/me").status_code == 200
    assert client.get("/auth/status").status_code == 200


def test_authenticated_session_passes_when_auth_required(client, monkeypatch):
    monkeypatch.setattr(auth_routes._auth_config, "auth_required", True)
    _register(client)
    assert client.get("/applications").status_code == 200


# --------------------------------------------------------------------------
# Session lifecycle
# --------------------------------------------------------------------------


def test_idle_session_expires(monkeypatch):
    config = AuthConfig(session_idle_timeout_seconds=1, session_absolute_timeout_seconds=3600)
    manager = SessionManagerImpl(config=config)
    session = manager.create_session(EMAIL)
    assert manager.get_active_session(session.session_id) is not None

    manager._sessions[session.session_id].last_accessed_at = (
        datetime.now(timezone.utc) - timedelta(seconds=120)
    )

    assert manager.get_active_session(session.session_id) is None
    assert session.session_id not in manager._sessions


def test_session_absolute_lifetime_is_enforced(monkeypatch):
    config = AuthConfig(session_idle_timeout_seconds=3600, session_absolute_timeout_seconds=1)
    manager = SessionManagerImpl(config=config)
    session = manager.create_session(EMAIL)

    manager._sessions[session.session_id].created_at = (
        datetime.now(timezone.utc) - timedelta(days=2)
    )

    assert manager.get_active_session(session.session_id) is None


# --------------------------------------------------------------------------
# Configuration is env-backed
# --------------------------------------------------------------------------


def test_auth_config_reads_environment(monkeypatch):
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    monkeypatch.setenv("REGISTRATION_ENABLED", "false")
    monkeypatch.setenv("PASSWORD_MIN_LENGTH", "12")

    config = AuthConfig()
    assert config.auth_required is True
    assert config.registration_enabled is False
    assert config.password_min_length == 12


def test_auth_config_defaults_are_secure(monkeypatch):
    for key in (
        "AUTH_REQUIRED",
        "REGISTRATION_ENABLED",
        "PASSWORD_MIN_LENGTH",
        "COOKIE_SECURE",
    ):
        monkeypatch.delenv(key, raising=False)

    config = AuthConfig()
    assert config.auth_required is True
    assert config.registration_enabled is True
    assert config.password_min_length == 8
    assert config.cookie_secure is False
