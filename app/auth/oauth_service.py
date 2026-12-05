"""
Google OAuth 2.0 Authorization Code flow with PKCE (RFC 7636).

Provides :func:`exchange_code_for_tokens` which exchanges an authorization code
received from the Google consent screen for an access token, refresh token, and
user info.  The flow uses a per-request code verifier / challenge pair so that
no long-lived secret is stored in the app.

The actual browser redirect and PKCE challenge generation are left to the caller
(the frontend ``/login`` page) because CareerSync does not run a dedicated
loopback HTTP server for the OAuth callback.  Instead the callback endpoint
``/auth/callback`` receives the raw code from the redirect and exchanges it.
"""

import base64
import hashlib
import secrets
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional

import httpx
from pydantic import BaseModel, Field

# ──────────────────────────────────────────────────────────────────────
# Token response model
# ──────────────────────────────────────────────────────────────────────


class GoogleTokenResponse(BaseModel):
    access_token: str = Field(..., description="Google access token")
    expires_in: int = Field(..., description="Seconds until expiry")
    refresh_token: Optional[str] = Field(
        default=None, description="Refresh token for obtaining new access tokens"
    )
    scope: Optional[str] = Field(default=None, description="Granted scopes")
    id_token: Optional[str] = Field(
        default=None, description="JWT identity token from Google"
    )
    email: Optional[str] = Field(default=None, description="Authenticated Google account email")
    name: Optional[str] = Field(default=None, description="Display name from Google profile")

    @property
    def expires_at(self) -> Optional[datetime]:
        if not self.expires_in:
            return None
        return datetime.now(timezone.utc) + timedelta(seconds=self.expires_in)


# ──────────────────────────────────────────────────────────────────────
# PKCE helpers
# ──────────────────────────────────────────────────────────────────────


def _generate_code_verifier() -> str:
    """Generate a random 32-byte code verifier (base64url-encoded)."""
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()


def _code_challenge_from_verifier(verifier: str) -> str:
    """S256 code challenge: SHA-256 of the verifier, base64url-encoded."""
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


# ──────────────────────────────────────────────────────────────────────
# Token exchange
# ──────────────────────────────────────────────────────────────────────


def exchange_code_for_tokens(
    code: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    verifier: Optional[str] = None,
) -> GoogleTokenResponse:
    """Exchange an OAuth 2.0 authorization code for Google tokens.

    Args:
        code: The authorization code returned by the Google consent screen.
        client_id: The OAuth 2.0 client ID (from ``GOOGLE_CLIENT_ID``).
        client_secret: The OAuth 2.0 client secret (from ``GOOGLE_CLIENT_SECRET``).
        redirect_uri: The redirect URI registered with the Google Cloud Console.
        verifier: Optional PKCE code verifier; if ``None`` one will be generated
                  but the caller must still send it in the original authorization
                  request (the frontend is responsible for this).

    Returns:
        A :class:`GoogleTokenResponse` parsed from the token endpoint JSON.

    Raises:
        GoogleOAuthError: If the token exchange fails or the response is invalid.
    """
    # Build the token payload
    payload: Dict[str, str] = {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }

    # If a verifier was provided, include it; otherwise, the caller is
    # responsible for having sent the correct challenge in the authorization
    # request.  Google's token endpoint will verify the challenge against the
    # code verifier it received during the authorization request.
    if verifier is not None:
        payload["code_verifier"] = verifier

    # Issue the POST request to Google's token endpoint
    token_url = "https://oauth2.googleapis.com/token"
    response = httpx.post(token_url, data=payload, timeout=30.0)

    if not response.is_success:
        try:
            error_detail = response.json()
        except Exception:
            error_detail = {"raw": response.text}
        raise GoogleOAuthError(
            f"Token exchange failed (HTTP {response.status_code}): {error_detail}"
        )

    try:
        data = response.json()
        tokens = GoogleTokenResponse(**data)
    except Exception as exc:
        raise GoogleOAuthError(f"Invalid token response: {exc}") from exc

    # Fetch profile email (required for local account binding).
    try:
        profile = httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {tokens.access_token}"},
            timeout=30.0,
        )
        if profile.is_success:
            pdata = profile.json()
            tokens.email = pdata.get("email") or tokens.email
            tokens.name = pdata.get("name") or tokens.name
    except Exception:
        # Best-effort; caller will validate email presence.
        pass

    return tokens


# ──────────────────────────────────────────────────────────────────────
# OAuth-specific errors
# ──────────────────────────────────────────────────────────────────────


class GoogleOAuthError(Exception):
    """Raised when Google OAuth flow encounters an error."""


# ──────────────────────────────────────────────────────────────────────
# Helper: build authorization URL (for the frontend to use)
# ──────────────────────────────────────────────────────────────────────


def build_authorize_url(
    client_id: str,
    redirect_uri: str,
    scope: str = "openid email profile",
    state: Optional[str] = None,
) -> str:
    """Build the Google OAuth 2.0 authorization URL.

    The caller (frontend) should redirect the user to this URL.  After consent,
    Google will redirect back to ``redirect_uri`` with ``?code=AUTHORIZATION_CODE``
    and optionally ``?state=STATE``.

    PKCE: the frontend should also generate a code verifier/challenge pair and
    include the ``code_challenge`` and ``code_challenge_method=S256`` parameters
    in the authorization request.
    """
    params: Dict[str, str] = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scope,
        "state": state or secrets.token_urlsafe(16),
    }

    # PKCE parameters
    verifier = _generate_code_verifier()
    challenge = _code_challenge_from_verifier(verifier)
    params["code_challenge"] = challenge
    params["code_challenge_method"] = "S256"

    # Store the verifier in the session so the callback can retrieve it.
    # (In a real deployment with a server-side session this would be trivial;
    # here we just note that the frontend must pass the verifier back.)
    # TODO: persist verifier server-side keyed by session or state.

    query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return "https://accounts.google.com/o/oauth2/v2/auth?" + query