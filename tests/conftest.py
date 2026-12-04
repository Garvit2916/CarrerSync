"""Shared test configuration.

The production default is ``AUTH_REQUIRED=true``: the dashboard API refuses
anonymous requests. Most legacy tests exercise the data/feature routes directly
and are not about authentication, so the guard is disabled for them here. Tests
that specifically verify the guard re-enable it with ``monkeypatch``.
"""

import pytest

from app.auth import routes as auth_routes


@pytest.fixture(autouse=True)
def _disable_auth_guard_by_default():
    """Runs every test with the session guard off, then restores the original."""
    original = auth_routes._auth_config.auth_required
    auth_routes._auth_config.auth_required = False
    try:
        yield
    finally:
        auth_routes._auth_config.auth_required = original
