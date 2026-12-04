"""
Domain models for CareerSync local accounts and web sessions.

The browser sign-in flow is account-only (email + password). The token models
below are retained solely for the optional Gmail ingestion client, which
consumes an already-issued token file; they are not used for web login.
"""

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field


class OAuthToken(BaseModel):
    """Provider token payload consumed by the Gmail API client."""

    access_token: str = Field(..., description="Access token supplied by a token file")
    refresh_token: Optional[str] = Field(default=None, description="Optional refresh token")
    token_type: str = Field(default="Bearer", description="Token type")
    expires_at: Optional[datetime] = Field(default=None, description="UTC expiry timestamp")
    scope: Optional[str] = Field(default=None, description="Space-separated granted scopes")
    id_token: Optional[str] = Field(default=None, description="Optional identity token")
    client_id: Optional[str] = Field(default=None, description="Client ID used for token refresh")
    client_secret: Optional[str] = Field(default=None, description="Client secret used for token refresh")
    token_uri: Optional[str] = Field(default=None, description="Token endpoint used for refresh")

    def is_expired(self, buffer_seconds: int = 60) -> bool:
        """Returns True when the token is expired or expires within the buffer."""
        if not self.expires_at:
            return False
        now_utc = datetime.now(timezone.utc)
        expires_at_utc = (
            self.expires_at
            if self.expires_at.tzinfo
            else self.expires_at.replace(tzinfo=timezone.utc)
        )
        return (expires_at_utc.timestamp() - now_utc.timestamp()) <= buffer_seconds


class UserCredentials(BaseModel):
    """Generic credentials for an external email provider client."""

    user_id: str = Field(..., description="Account email or provider mailbox address")
    provider: str = Field(default="gmail", description="Email provider key")
    tokens: OAuthToken = Field(..., description="Provider token payload")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Credential creation timestamp",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Last update timestamp",
    )


class AuthSession(BaseModel):
    """An active browser session created by local sign-in."""

    session_id: str = Field(..., description="Opaque session cookie value")
    user_id: str = Field(..., description="Authenticated account email")
    provider: str = Field(default="local", description="Authentication provider key")
    is_authenticated: bool = Field(default=True, description="Session authentication state")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuthStatus(BaseModel):
    """Public authentication status for the current browser session."""

    is_authenticated: bool = Field(..., description="Whether the session is valid")
    user_id: Optional[str] = Field(default=None, description="Authenticated account email")
    provider: Optional[str] = Field(default=None, description="Authentication provider key")


class AccountProfile(BaseModel):
    """Identity payload consumed by the dashboard account panel."""

    is_authenticated: bool
    user_id: str
    display_name: str
    email: Optional[str] = None
    provider: str = "local"
    auth_required: bool = Field(
        default=True,
        description="Whether protected API routes require a valid session.",
    )


class AccountProfileUpdate(BaseModel):
    """Editable account fields. Identity (email/user_id) is intentionally absent."""

    display_name: str = Field(..., min_length=1, max_length=120)
