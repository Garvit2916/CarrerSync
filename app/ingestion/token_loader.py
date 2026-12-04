"""
Load a pre-issued Gmail token file for the optional ingestion CLI.

CareerSync no longer opens a browser OAuth consent screen. The CLI consumes a
token JSON file that the operator has already provisioned locally (for example
with Google's standard OAuth tooling); without that file, ingestion is skipped
with a clear error while the web dashboard remains fully usable.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import List, Optional

from app.auth.models import OAuthToken, UserCredentials


def _parse_expiry(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    value = raw.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def load_gmail_credentials(
    token_file: str,
    *,
    user_id: Optional[str] = None,
    scopes: Optional[List[str]] = None,
) -> UserCredentials:
    """Reads a Google authorized-user token file and wraps it for GmailClient."""
    if not os.path.exists(token_file):
        raise FileNotFoundError(
            f"Gmail token file not found at '{token_file}'. Provision a token file "
            "or start the web app with the API only (uvicorn app.api.app:app)."
        )

    with open(token_file, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    access_token = payload.get("token") or payload.get("access_token")
    if not access_token:
        raise ValueError(
            f"Token file '{token_file}' does not contain an access token."
        )

    token_scopes = payload.get("scopes") or scopes or []
    account = (
        user_id
        or payload.get("account")
        or payload.get("email")
        or os.getenv("GMAIL_ACCOUNT_EMAIL")
        or "gmail-user"
    )

    return UserCredentials(
        user_id=account,
        provider="gmail",
        tokens=OAuthToken(
            access_token=access_token,
            refresh_token=payload.get("refresh_token"),
            token_type=payload.get("token_type", "Bearer"),
            expires_at=_parse_expiry(payload.get("expiry")),
            scope=" ".join(token_scopes) if token_scopes else None,
            client_id=payload.get("client_id"),
            client_secret=payload.get("client_secret"),
            token_uri=payload.get("token_uri"),
        ),
    )
