"""Tests for Gmail OAuth connection, token storage, and email-driven status sync."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import app as app_module
from app.api import gmail_router
from app.auth.models import AuthSession
from app.demo.seed_data import demo_structured_emails
from app.infrastructure.config.auth_config import AuthConfig
from app.infrastructure.persistence.database import Base
from app.integration import gmail_sync as gmail_sync_module
from app.integration.gmail_token_store import GmailTokenStore

ACCOUNT = "candidate@example.com"


def _fake_config(*, configured: bool) -> AuthConfig:
    config = AuthConfig()
    config.google_client_id = "test-client-id.apps.googleusercontent.com" if configured else ""
    config.google_client_secret = "test-client-secret" if configured else ""
    config.google_redirect_uri = "http://localhost:8000/auth/callback"
    return config


@pytest.fixture
def gmail_client(tmp_path):
    """Test client with an isolated DB, token dir, config, and signed-in session."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)
    session = TestSession()

    store = GmailTokenStore(directory=str(tmp_path / "tokens"))
    config = _fake_config(configured=True)

    def override_get_db():
        yield session

    def override_session():
        return AuthSession(session_id="test-session", user_id=ACCOUNT)

    app_module.app.dependency_overrides[gmail_router.get_db_session] = override_get_db
    app_module.app.dependency_overrides[gmail_router.require_authenticated_session] = override_session
    app_module.app.dependency_overrides[gmail_router.get_auth_config] = lambda: config
    app_module.app.dependency_overrides[gmail_router.get_token_store] = lambda: store

    client = TestClient(app_module.app)
    try:
        yield client, store, config, session
    finally:
        for dependency in (
            gmail_router.get_db_session,
            gmail_router.require_authenticated_session,
            gmail_router.get_auth_config,
            gmail_router.get_token_store,
        ):
            app_module.app.dependency_overrides.pop(dependency, None)
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _save_token(store: GmailTokenStore, *, expires_in: int = 3600) -> None:
    store.save(
        ACCOUNT,
        access_token="access-token",
        refresh_token="refresh-token",
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in),
        scope="openid email https://www.googleapis.com/auth/gmail.readonly",
        client_id="test-client-id",
        client_secret="test-client-secret",
        email=ACCOUNT,
    )


def test_status_reports_not_connected(gmail_client):
    client, _, _, _ = gmail_client
    body = client.get("/gmail/status").json()
    assert body["connected"] is False
    assert body["configured"] is True
    assert body["account"] == ACCOUNT


def test_authorize_requires_configuration(gmail_client):
    client, _, config, _ = gmail_client
    config.google_client_id = ""
    config.google_client_secret = ""

    response = client.get("/gmail/authorize")

    assert response.status_code == 503
    assert "GOOGLE_CLIENT_ID" in response.json()["detail"]


def test_authorize_builds_offline_gmail_consent_url(gmail_client):
    client, _, _, _ = gmail_client

    body = client.get("/gmail/authorize").json()

    url = body["authorize_url"]
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "gmail.readonly" in url
    assert "access_type=offline" in url
    assert "prompt=consent" in url
    assert "state=" in url


def test_token_store_roundtrip_and_delete(tmp_path):
    store = GmailTokenStore(directory=str(tmp_path / "tokens"))
    _save_token(store)

    status = store.status(ACCOUNT)
    assert status["connected"] is True
    assert status["email"] == ACCOUNT
    assert status["has_refresh_token"] is True

    credentials = store.load_credentials(ACCOUNT)
    assert credentials is not None
    assert credentials.tokens.access_token == "access-token"
    assert credentials.tokens.refresh_token == "refresh-token"

    store.mark_synced(ACCOUNT, emails_scanned=4, updates=2)
    assert store.status(ACCOUNT)["last_sync_at"] is not None

    assert store.delete(ACCOUNT) is True
    assert store.status(ACCOUNT)["connected"] is False
    assert store.delete(ACCOUNT) is False


def test_sync_without_connection_returns_conflict(gmail_client):
    client, _, _, _ = gmail_client
    response = client.post("/gmail/sync")
    assert response.status_code == 409
    assert "not connected" in response.json()["detail"].lower()


def test_live_sync_fetches_email_and_updates_application_states(gmail_client, monkeypatch):
    client, store, _, _ = gmail_client
    _save_token(store)

    # Mock only the network boundary: the real parsing, state machine and
    # persistence path still runs.
    monkeypatch.setattr(
        gmail_sync_module,
        "fetch_important_emails",
        lambda credentials, max_results=25: demo_structured_emails(),
    )

    response = client.post("/gmail/sync?max_results=10")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "gmail"
    assert body["emails_scanned"] == 9
    assert body["errors"] == 0
    assert body["updated_applications"] + body["created_applications"] >= 9
    assert {app["current_state"] for app in body["applications"]} >= {
        "INTERVIEW",
        "ASSESSMENT",
        "OFFER_SELECTED",
        "REJECTED",
    }
    # The stored token records when the sync ran.
    assert store.status(ACCOUNT)["last_sync_at"] is not None


def test_demo_sync_seeds_diverse_pipeline_without_credentials(gmail_client):
    client, store, _, _ = gmail_client

    response = client.post("/gmail/demo-sync")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "demo"
    assert body["seeded_applications"]["created"] == len(body["applications"])
    assert body["emails_scanned"] == 9
    states = {app["current_state"] for app in body["applications"]}
    assert len(states) >= 4
    assert "OFFER_SELECTED" in states
    assert "REJECTED" in states
    # Demo sync never touches the user's stored token.
    assert store.status(ACCOUNT)["connected"] is False


def test_repeat_demo_sync_is_idempotent(gmail_client):
    client, _, _, _ = gmail_client
    first = client.post("/gmail/demo-sync").json()
    first_states = {app["id"]: app["current_state"] for app in first["applications"]}

    second = client.post("/gmail/demo-sync").json()

    assert second["emails_scanned"] == first["emails_scanned"]
    assert second["duplicates_skipped"] == first["emails_scanned"]
    assert second["updated_applications"] == 0
    assert second["created_applications"] == 0
    assert {app["id"]: app["current_state"] for app in second["applications"]} == first_states


def test_disconnect_removes_token(gmail_client):
    client, store, _, _ = gmail_client
    _save_token(store)

    response = client.post("/gmail/disconnect")

    assert response.status_code == 200
    assert response.json()["token_removed"] is True
    assert store.status(ACCOUNT)["connected"] is False


def test_gmail_query_targets_career_mail_not_promotions():
    """The live query must not pull marketing mail via a bare 'offer'/'applied'."""
    query = gmail_sync_module.IMPORTANT_GMAIL_QUERY

    assert "-category:promotions" in query
    assert "-in:spam" in query and "-in:trash" in query
    assert '"job offer"' in query
    assert '"offer letter"' in query
    assert "applied" not in query
    assert "OR offer " not in query


def test_callback_requires_single_use_state_from_same_session(gmail_client, monkeypatch):
    from app.auth.oauth_service import GoogleTokenResponse

    client, store, _, _ = gmail_client
    exchanges = []

    def exchange(**kwargs):
        exchanges.append(kwargs)
        return GoogleTokenResponse(
            access_token="test-token",
            expires_in=3600,
            email="mailbox@example.com",
            scope=gmail_router.GMAIL_SCOPES[-1],
        )

    monkeypatch.setattr(gmail_router, "exchange_code_for_tokens", exchange)
    state = client.get("/gmail/authorize").json()["state"]
    for invalid in ("", "unrelated-state"):
        response = client.get(
            "/gmail/callback", params={"code": "test-code", "state": invalid},
            follow_redirects=False,
        )
        assert response.headers["location"] == "/dashboard?gmail=invalid_state"
    assert not exchanges

    params = {"code": "test-code", "state": state}
    assert client.get("/gmail/callback", params=params, follow_redirects=False).headers[
        "location"
    ] == "/dashboard?gmail=connected"
    assert store.status(ACCOUNT)["email"] == "mailbox@example.com"
    assert exchanges[0]["verifier"]
    assert client.get("/gmail/callback", params=params, follow_redirects=False).headers[
        "location"
    ] == "/dashboard?gmail=invalid_state"
    assert len(exchanges) == 1


def test_dashboard_gmail_data_is_isolated_by_account(tmp_path, monkeypatch):
    from app.auth import routes as auth_routes

    monkeypatch.setenv("CAREERSYNC_WORKSPACE_DIR", str(tmp_path))
    monkeypatch.delenv("CAREERSYNC_WORKSPACE_OWNER", raising=False)
    monkeypatch.setattr(auth_routes.get_auth_config(), "auth_required", True)
    manager = auth_routes.get_session_manager()
    first = manager.create_session("workspace-first@example.com")
    second = manager.create_session("workspace-second@example.com")
    try:
        client = TestClient(app_module.app)
        assert client.post("/gmail/demo-sync").status_code == 401
        client.cookies.set("session_id", first.session_id)
        demo = client.post("/gmail/demo-sync")
        assert demo.status_code == 200
        applications = client.get("/applications").json()
        assert applications
        application_id = applications[0]["id"]
        assert client.post("/api/resume/upload", data={"raw_text": "Python and Docker"}).status_code == 200

        client.cookies.set("session_id", second.session_id)
        assert client.get("/applications").json() == []
        assert client.get(f"/applications/{application_id}").status_code == 404
        assert client.get(f"/api/applications/{application_id}/compatibility").status_code == 404
    finally:
        manager.terminate_session(first.session_id)
        manager.terminate_session(second.session_id)
