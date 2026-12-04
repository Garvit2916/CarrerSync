"""
Local account persistence and password verification.

Passwords are salted with a per-account random salt and derived with
PBKDF2-HMAC-SHA256. Plaintext passwords are never stored or logged.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.auth.exceptions import AccountAlreadyExistsError, InvalidCredentialsError
from app.infrastructure.config.auth_config import AuthConfig
from app.infrastructure.persistence.orm_models import UserAccountORM, UserPreferenceORM

logger = logging.getLogger(__name__)

_PBKDF2_ALGORITHM = "pbkdf2_sha256"
_PBKDF2_ITERATIONS = 210_000
_SALT_BYTES = 16
_DERIVED_KEY_BYTES = 32


@dataclass(frozen=True)
class LocalAccount:
    """Identity data returned by the local account service."""

    email: str
    display_name: str
    is_active: bool = True


class LocalAccountService:
    """Creates and authenticates local accounts in the application database."""

    def __init__(self, config: Optional[AuthConfig] = None) -> None:
        self.config = config or AuthConfig()

    @staticmethod
    def normalize_email(email: str) -> str:
        return (email or "").strip().casefold()

    @staticmethod
    def hash_password(password: str) -> str:
        salt = secrets.token_bytes(_SALT_BYTES)
        derived = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS, dklen=_DERIVED_KEY_BYTES
        )
        return f"{_PBKDF2_ALGORITHM}${_PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        try:
            algorithm, iterations_text, salt_hex, expected_hex = stored_hash.split("$", 3)
            if algorithm != _PBKDF2_ALGORITHM:
                return False
            derived = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iterations_text),
                dklen=_DERIVED_KEY_BYTES,
            )
            return hmac.compare_digest(derived.hex(), expected_hex)
        except (ValueError, TypeError):
            return False

    def register(
        self,
        db: Session,
        email: str,
        password: str,
        display_name: Optional[str] = None,
    ) -> LocalAccount:
        normalized = self.normalize_email(email)
        if not normalized:
            raise InvalidCredentialsError("A valid email address is required.")

        if len(password) < self.config.password_min_length:
            raise InvalidCredentialsError(
                f"Password must be at least {self.config.password_min_length} characters."
            )

        if db.query(UserAccountORM).filter(UserAccountORM.email == normalized).first():
            raise AccountAlreadyExistsError("An account with this email already exists.")

        name = (display_name or "").strip() or self._default_display_name(normalized)
        account = UserAccountORM(
            email=normalized,
            display_name=name[:120],
            password_hash=self.hash_password(password),
            is_active=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        preference = UserPreferenceORM(user_id=normalized, display_name=name[:120])
        db.add(account)
        db.add(preference)
        db.commit()

        logger.info("Created local account for '%s'.", normalized)
        return LocalAccount(email=normalized, display_name=account.display_name)

    def authenticate(self, db: Session, email: str, password: str) -> LocalAccount:
        normalized = self.normalize_email(email)
        account = db.get(UserAccountORM, normalized)
        # Run a dummy verification when the account is absent to keep timing
        # roughly constant and avoid trivial account enumeration by latency.
        stored_hash = account.password_hash if account else self.hash_password("dummy-password")
        valid_password = self.verify_password(password, stored_hash)

        if account is None or not valid_password or not account.is_active:
            raise InvalidCredentialsError("Incorrect email or password.")

        return LocalAccount(
            email=account.email,
            display_name=account.display_name,
            is_active=account.is_active,
        )

    def get(self, db: Session, email: str) -> Optional[LocalAccount]:
        account = db.get(UserAccountORM, self.normalize_email(email))
        if account is None or not account.is_active:
            return None
        return LocalAccount(
            email=account.email,
            display_name=account.display_name,
            is_active=account.is_active,
        )

    def update_display_name(self, db: Session, email: str, display_name: str) -> LocalAccount:
        normalized = self.normalize_email(email)
        account = db.get(UserAccountORM, normalized)
        if account is None or not account.is_active:
            raise InvalidCredentialsError("Account not found.")

        name = display_name.strip()
        if not name:
            raise InvalidCredentialsError("Display name must not be blank.")

        account.display_name = name[:120]
        account.updated_at = datetime.now(timezone.utc)

        preference = db.get(UserPreferenceORM, normalized)
        if preference is None:
            preference = UserPreferenceORM(user_id=normalized)
            db.add(preference)
        preference.display_name = account.display_name
        db.commit()

        return LocalAccount(
            email=account.email,
            display_name=account.display_name,
            is_active=account.is_active,
        )

    @staticmethod
    def _default_display_name(email: str) -> str:
        local_part = email.split("@", 1)[0]
        tokens = [
            token
            for token in local_part.replace(".", " ").replace("_", " ").replace("-", " ").split()
            if token
        ]
        if not tokens:
            return "CareerSync User"
        return " ".join(token.capitalize() for token in tokens)[:120]
