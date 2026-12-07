"""
Per-account Gmail OAuth token storage.

Tokens are written to ``credentials/gmail_tokens/`` (already git-ignored) as
``<sha256(email)>.json``. Only a hash of the account email is used in the file
name, so the credentials directory never leaks the mailbox identity in a path.

The store refreshes expired access tokens using the saved refresh token and the
OAuth client credentials. Nothing here logs token material.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any, Dict, Optional

import httpx

from app.auth.models import OAuthToken, UserCredentials

logger = logging.getLogger(__name__)

_token_lock = Lock()
_TOKEN_URI = "https://oauth2.googleapis.com/token"


class GmailAuthError(Exception):
    """Raised when a stored Gmail token cannot be used or refreshed."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _parse_datetime(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class GmailTokenStore:
    """File-backed token store keyed by the authenticated account email."""

    def __init__(self, directory: Optional[str] = None) -> None:
        default_dir = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "..", "..", "credentials", "gmail_tokens",
            )
        )
        self.directory = os.path.abspath(directory or os.getenv("GMAIL_TOKEN_DIR") or default_dir)

    # ------------------------------------------------------------------
    # Paths
    # ------------------------------------------------------------------
    def _path(self, user_id: str) -> str:
        digest = hashlib.sha256((user_id or "").strip().lower().encode("utf-8")).hexdigest()
        return os.path.join(self.directory, f"{digest}.json")

    def _ensure_directory(self) -> None:
        os.makedirs(self.directory, exist_ok=True)
        try:  # Best-effort owner-only permissions (POSIX); harmless on Windows.
            os.chmod(self.directory, 0o700)
        except OSError:
            pass

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def save(
        self,
        user_id: str,
        *,
        access_token: str,
        refresh_token: Optional[str],
        expires_at: Optional[datetime],
        scope: Optional[str],
        client_id: str,
        client_secret: str,
        email: Optional[str] = None,
    ) -> None:
        """Atomically writes the token payload for ``user_id``."""
        payload: Dict[str, Any] = {
            "token": access_token,
            "refresh_token": refresh_token,
            "token_uri": _TOKEN_URI,
            "expiry": _iso(expires_at),
            "scopes": (scope or "").split() if scope else [],
            "client_id": client_id,
            "client_secret": client_secret,
            "account": user_id,
            "email": email or user_id,
            "saved_at": _iso(_utc_now()),
        }
        with _token_lock:
            self._write_raw(user_id, payload)
        logger.info("Stored Gmail OAuth token for account '%s'.", user_id)

    def _read_raw(self, user_id: str) -> Optional[Dict[str, Any]]:
        path = self._path(user_id)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else None
        except (OSError, ValueError) as exc:
            logger.warning("Ignoring unreadable Gmail token file for '%s': %s", user_id, exc)
            return None

    def _write_raw(self, user_id: str, data: Dict[str, Any]) -> None:
        self._ensure_directory()
        path = self._path(user_id)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.directory,
                prefix=".tmp-", suffix=".json", delete=False,
            ) as handle:
                temporary_path = handle.name
                json.dump(data, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, path)
        finally:
            if temporary_path and os.path.exists(temporary_path):
                os.unlink(temporary_path)

    # ------------------------------------------------------------------
    # Read / refresh
    # ------------------------------------------------------------------
    def load_credentials(self, user_id: str) -> Optional[UserCredentials]:
        data = self._read_raw(user_id)
        if not data:
            return None
        access_token = data.get("token")
        if not access_token:
            return None

        expires_at = _parse_datetime(data.get("expiry"))
        token = OAuthToken(
            access_token=access_token,
            refresh_token=data.get("refresh_token"),
            token_type=data.get("token_type", "Bearer"),
            expires_at=expires_at,
            scope=" ".join(data.get("scopes") or []) or data.get("scope"),
            client_id=data.get("client_id"),
            client_secret=data.get("client_secret"),
            token_uri=data.get("token_uri") or _TOKEN_URI,
        )

        if token.is_expired():
            if not token.refresh_token:
                raise GmailAuthError("Gmail access expired. Reconnect Gmail to grant access again.")
            token = self._refresh(user_id, data, token)

        return UserCredentials(
            user_id=user_id,
            provider="gmail",
            tokens=token,
        )

    def _refresh(
        self, user_id: str, data: Dict[str, Any], token: OAuthToken
    ) -> OAuthToken:
        client_id = data.get("client_id") or os.getenv("GOOGLE_CLIENT_ID", "")
        client_secret = data.get("client_secret") or os.getenv("GOOGLE_CLIENT_SECRET", "")
        if not client_id or not client_secret:
            raise GmailAuthError(
                "Gmail access expired and no OAuth client credentials are configured. "
                "Reconnect Gmail from the Email Sync page."
            )
        try:
            response = httpx.post(
                token.token_uri or _TOKEN_URI,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": token.refresh_token,
                    "grant_type": "refresh_token",
                },
                timeout=30.0,
            )
        except httpx.HTTPError as exc:
            raise GmailAuthError(f"Could not refresh Gmail access token: {exc}") from exc

        if not response.is_success:
            raise GmailAuthError(
                f"Gmail token refresh failed (HTTP {response.status_code}). "
                "Reconnect Gmail to grant access again."
            )

        try:
            body = response.json()
            new_access = body.get("access_token")
            new_expiry = _utc_now() + timedelta(seconds=int(body.get("expires_in", 3600)))
        except (AttributeError, TypeError, ValueError, OverflowError) as exc:
            raise GmailAuthError("Google returned an invalid Gmail token response.") from exc
        if not new_access:
            raise GmailAuthError("Gmail token refresh response did not include an access token.")

        refreshed = token.model_copy(
            update={"access_token": new_access, "expires_at": new_expiry}
        )
        with _token_lock:
            current = self._read_raw(user_id)
            if not current or current.get("saved_at") != data.get("saved_at"):
                raise GmailAuthError("The Gmail connection changed during refresh. Retry the sync.")
            if current.get("token") == data.get("token"):
                current["token"] = new_access
                current["expiry"] = _iso(new_expiry)
                self._write_raw(user_id, current)
        logger.info("Refreshed Gmail access token for '%s'.", user_id)
        return refreshed

    # ------------------------------------------------------------------
    # Status / lifecycle
    # ------------------------------------------------------------------
    def status(self, user_id: str) -> Dict[str, Any]:
        data = self._read_raw(user_id)
        if not data:
            return {"connected": False}
        return {
            "connected": bool(data.get("token") or data.get("refresh_token")),
            "email": data.get("email") or data.get("account"),
            "scopes": data.get("scopes") or [],
            "saved_at": data.get("saved_at"),
            "last_sync_at": data.get("last_sync_at"),
            "has_refresh_token": bool(data.get("refresh_token")),
        }

    def mark_synced(self, user_id: str, *, emails_scanned: int = 0, updates: int = 0) -> None:
        with _token_lock:
            data = self._read_raw(user_id)
            if not data:
                return
            data["last_sync_at"] = _iso(_utc_now())
            data["last_sync_emails"] = int(emails_scanned)
            data["last_sync_updates"] = int(updates)
            self._write_raw(user_id, data)

    def delete(self, user_id: str) -> bool:
        with _token_lock:
            try:
                os.remove(self._path(user_id))
                return True
            except FileNotFoundError:
                return False
