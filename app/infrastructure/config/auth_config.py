"""
Configuration for account authentication (local + optional Google OAuth).

CareerSync web sign-in defaults to local email + password accounts. Google OAuth
is optional: set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET environment variables
to enable a "Continue with Google" button on /login. When not set, only local
accounts may sign in.
"""

import os

from pydantic import BaseModel, Field

_TRUTHY = {"1", "true", "yes", "on"}


def _env(name: str, default: str = "") -> str:
    """Returns a stripped environment value, or ``default`` when unset/blank."""
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip()


def _env_bool(name: str, default: bool) -> bool:
    """Returns a boolean environment flag (``1``/``true``/``yes``/``on``)."""
    return _env(name, "true" if default else "false").lower() in _TRUTHY


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    """Returns a positive integer environment value with a safe fallback."""
    try:
        value = int(_env(name, str(default)))
    except ValueError:
        return default
    return value if value >= minimum else default


class AuthConfig(BaseModel):
    """Runtime configuration for account authentication (local + optional Google OAuth)."""

    auth_required: bool = Field(
        default_factory=lambda: _env_bool("AUTH_REQUIRED", True),
        description="Require a valid session on protected API routes.",
    )
    registration_enabled: bool = Field(
        default_factory=lambda: _env_bool("REGISTRATION_ENABLED", True),
        description="Allow new accounts to be created from the sign-in page.",
    )
    password_min_length: int = Field(
        default_factory=lambda: _env_int("PASSWORD_MIN_LENGTH", 8),
        ge=6,
        description="Minimum accepted password length.",
    )
    session_idle_timeout_seconds: int = Field(
        default_factory=lambda: _env_int("SESSION_IDLE_TIMEOUT_SECONDS", 3600),
        ge=1,
        description="Idle timeout after which a session is rejected.",
    )
    session_absolute_timeout_seconds: int = Field(
        default_factory=lambda: _env_int("SESSION_ABSOLUTE_TIMEOUT_SECONDS", 604800),
        ge=1,
        description="Maximum lifetime of a session regardless of activity.",
    )
    cookie_secure: bool = Field(
        default_factory=lambda: _env_bool("COOKIE_SECURE", False),
        description="Set the Secure flag on the session cookie (use behind HTTPS).",
    )
    google_client_id: str = Field(
        default_factory=lambda: _env("GOOGLE_CLIENT_ID", ""),
        description="Google OAuth 2.0 client ID. When unset, 'Continue with Google' "
                    "is hidden on /login and local auth is the only option.",
    )
    google_client_secret: str = Field(
        default_factory=lambda: _env("GOOGLE_CLIENT_SECRET", ""),
        description="Google OAuth 2.0 client secret. Required when GOOGLE_CLIENT_ID is set.",
    )
    google_redirect_uri: str = Field(
        default_factory=lambda: _env("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/callback"),
        description="Google OAuth 2.0 redirect URI for the callback endpoint.",
    )
