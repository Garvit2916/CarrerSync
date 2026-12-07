"""
Google Calendar provider (D8).

Writes an approved proposal to Google Calendar via the Calendar v3 API. The
provider is credential-injected so it stays testable and so no OAuth flow is
triggered implicitly:

    provider = GoogleCalendarProvider(credentials=google_credentials)
    provider.create_event(proposal)
"""

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from app.calendar.interfaces import CalendarProvider
from app.calendar.models import CalendarEventProposal, CalendarProviderError

logger = logging.getLogger(__name__)


def _calendar_datetime(value: datetime) -> str:
    # SQLite reloads UTC proposal timestamps without timezone information.
    if value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


class GoogleCalendarProvider(CalendarProvider):
    """Google Calendar v3 provider backed by injected OAuth credentials."""

    provider_name = "google"

    def __init__(
        self,
        credentials: Optional[Any] = None,
        calendar_id: str = "primary",
        *,
        load_credentials: Optional[Callable[[], Any]] = None,
    ) -> None:
        self._credentials = credentials
        self.calendar_id = calendar_id
        self._load_credentials = load_credentials

    def _build_service(self):
        try:
            from googleapiclient.discovery import build
        except ImportError as exc:  # pragma: no cover - dependency present in prod
            raise CalendarProviderError(
                "google-api-python-client is not installed."
            ) from exc

        credentials = self._load_credentials() if self._load_credentials else self._credentials
        if credentials is None:
            raise CalendarProviderError(
                "Google Calendar credentials are not configured. "
                "Provide injected Google credentials before approving calendar events."
            )

        return build(
            "calendar",
            "v3",
            credentials=credentials,
            cache_discovery=False,
        )

    def create_event(self, proposal: CalendarEventProposal) -> str:
        body = {
            "summary": proposal.title,
            "description": proposal.description,
            "start": {"dateTime": _calendar_datetime(proposal.start_at)},
            "end": {"dateTime": _calendar_datetime(proposal.end_at)},
        }
        try:
            service = self._build_service()
            created = (
                service.events()
                .insert(calendarId=self.calendar_id, body=body)
                .execute()
            )
        except CalendarProviderError:
            raise
        except Exception as exc:
            logger.exception("Google Calendar event creation failed.")
            raise CalendarProviderError(f"Google Calendar event creation failed: {exc}") from exc

        event_id = created.get("id")
        if not event_id:  # pragma: no cover - defensive
            raise CalendarProviderError("Google Calendar returned no event id.")
        logger.info("Created Google Calendar event '%s' for application '%s'.", event_id, proposal.application_id)
        return event_id
