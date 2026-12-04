"""
Abstract contracts for CareerSync account sessions and email provider clients.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from app.auth.models import AuthSession, AuthStatus, UserCredentials


class CredentialStore(ABC):
    """Stores provider credentials used by optional email ingestion."""

    @abstractmethod
    def save_credentials(self, credentials: UserCredentials) -> None:
        """Saves or updates provider credentials."""
        pass

    @abstractmethod
    def get_credentials(
        self, user_id: str, provider: str = "gmail"
    ) -> Optional[UserCredentials]:
        """Retrieves provider credentials for a mailbox and provider."""
        pass

    @abstractmethod
    def update_credentials(self, credentials: UserCredentials) -> None:
        """Updates existing provider credentials."""
        pass

    @abstractmethod
    def delete_credentials(self, user_id: str, provider: str = "gmail") -> bool:
        """Deletes provider credentials from the store."""
        pass

    @abstractmethod
    def has_credentials(self, user_id: str, provider: str = "gmail") -> bool:
        """Checks whether active provider credentials exist."""
        pass


class SessionManager(ABC):
    """Manages authenticated browser sessions for local accounts."""

    @abstractmethod
    def create_session(self, user_id: str, provider: str = "local") -> AuthSession:
        """Creates a new authenticated session for an account."""
        pass

    @abstractmethod
    def get_active_session(self, session_id: Optional[str]) -> Optional[AuthSession]:
        """Retrieves an active session, or None when unknown or expired."""
        pass

    @abstractmethod
    def terminate_session(self, session_id: Optional[str]) -> bool:
        """Terminates an active session."""
        pass

    @abstractmethod
    def get_auth_status(self, session_id: Optional[str]) -> AuthStatus:
        """Returns public authentication status for a session."""
        pass


class EmailProviderClient(ABC):
    """Provider-independent email API client (Gmail, Outlook, IMAP)."""

    @abstractmethod
    def fetch_recent_messages(
        self, max_results: Optional[int] = None, query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Fetches raw message payloads from an email provider API."""
        pass

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Returns the canonical provider name."""
        pass

    @property
    @abstractmethod
    def is_authenticated(self) -> bool:
        """Returns True when the client has valid credentials."""
        pass
