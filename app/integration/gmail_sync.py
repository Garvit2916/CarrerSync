"""
Gmail fetch + application-status derivation service.

This is the bridge between a connected Gmail mailbox and the deterministic ATS
state engine:

    Gmail API -> GmailMessageParser -> StructuredEmail -> Presidio redaction
    -> PolicyEngine -> EntityMatcher -> ATSStateMachine -> SQLite

The same ``process_structured_emails`` function is used by the live Gmail sync
and by the curated demo sync, so demo behaviour is not a separate code path.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.demo.seed_data import demo_structured_emails, seed_demo_applications
from app.domain.models import StructuredEmail
from app.infrastructure.persistence.orm_models import ApplicationORM
from app.ingestion.config import GmailConfig
from app.ingestion.gmail_client import GmailClient
from app.ingestion.models import EmailQueryFilter
from app.ingestion.redactor import PIIRedactor
from app.ingestion.service import EmailIngestionService
from app.integration.gmail_token_store import GmailAuthError, GmailTokenStore
from app.processing.sync_engine import CareerSyncEngine

logger = logging.getLogger(__name__)


# Only career-signal mail is requested from Gmail. This keeps the API quota low
# and avoids pulling newsletters/promotions into the ATS pipeline.
IMPORTANT_GMAIL_QUERY = (
    "newer_than:180d -in:spam -in:trash -category:promotions "
    "(subject:(application OR interview OR assessment "
    'OR "coding challenge" OR "next steps" OR "thank you for applying" '
    'OR "job offer" OR "offer letter" OR "offer of employment" '
    'OR "employment offer") '
    "OR from:(greenhouse.io OR lever.co OR myworkdayjobs.com OR workday.com "
    "OR smartrecruiters.com OR workable.com OR ashbyhq.com OR icims.com))"
)

DEFAULT_MAX_RESULTS = 25


class GmailNotConnectedError(Exception):
    """Raised when a sync is requested before Gmail is connected."""


class GmailSyncError(Exception):
    """Raised when Gmail fetching fails in a way the API should report."""


def summarize_results(details: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregates per-email engine results into a caller-friendly summary."""
    summary = {
        "emails_scanned": len(details),
        "created_applications": 0,
        "updated_applications": 0,
        "opportunities_discovered": 0,
        "needs_review": 0,
        "duplicates_skipped": 0,
        "ignored_non_career": 0,
        "errors": 0,
        "state_changes": [],
        "details": details,
    }
    for detail in details:
        result = detail.get("result") or {}
        action = result.get("action")
        status = result.get("status")
        if status == "SKIPPED_DUPLICATE":
            summary["duplicates_skipped"] += 1
        elif action == "CREATED_APPLICATION":
            summary["created_applications"] += 1
        elif action == "UPDATED_APPLICATION":
            summary["updated_applications"] += 1
            summary["state_changes"].append(
                {
                    "application_id": result.get("application_id"),
                    "previous_state": result.get("previous_state"),
                    "current_state": result.get("current_state"),
                }
            )
        elif action == "CREATED_OPPORTUNITY":
            summary["opportunities_discovered"] += 1
        elif status == "STAGED_FOR_REVIEW" or action == "NEEDS_REVIEW":
            summary["needs_review"] += 1
        elif action == "ARCHIVE" or status == "PROCESSED_NON_CAREER":
            summary["ignored_non_career"] += 1
        elif status == "ERROR":
            summary["errors"] += 1
    return summary


def process_structured_emails(
    db: Session,
    emails: List[StructuredEmail],
    *,
    redactor: Optional[PIIRedactor] = None,
) -> Dict[str, Any]:
    """Runs emails through the full ATS derivation pipeline and summarizes it."""
    engine = CareerSyncEngine(db_session=db, redactor=redactor)
    details: List[Dict[str, Any]] = []

    for email in emails:
        message_id = (
            email.headers.message_id
            if email.headers and email.headers.message_id
            else "UNKNOWN"
        )
        detail: Dict[str, Any] = {
            "message_id": message_id,
            "subject": email.subject,
            "sender": email.sender.email if email.sender else None,
            "received_at": email.received_at.isoformat() if email.received_at else None,
        }
        try:
            detail["result"] = engine.process_email(email)
        except Exception as exc:  # noqa: BLE001 - one bad email must not abort the sync
            logger.exception("Failed to process Gmail message '%s'.", message_id)
            detail["result"] = {
                "message_id": message_id,
                "status": "ERROR",
                "action": "ERROR",
                "error": str(exc),
            }
        details.append(detail)

    summary = summarize_results(details)
    logger.info(
        "Gmail sync processed %d email(s): %d updated, %d created, %d review, %d duplicates.",
        summary["emails_scanned"],
        summary["updated_applications"],
        summary["created_applications"],
        summary["needs_review"],
        summary["duplicates_skipped"],
    )
    return summary


def fetch_important_emails(
    credentials,
    *,
    max_results: int = DEFAULT_MAX_RESULTS,
) -> List[StructuredEmail]:
    """Fetches and parses career-signal emails from Gmail."""
    config = GmailConfig(max_results=max_results, use_mock_fallback=False)
    try:
        client = GmailClient(credentials=credentials, config=config)
        service = EmailIngestionService(client=client, config=config)
        return service.fetch_emails(
            EmailQueryFilter(
                max_results=max_results,
                query_string=IMPORTANT_GMAIL_QUERY,
            )
        )
    except GmailAuthError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface a single actionable error
        raise GmailSyncError("Could not fetch Gmail messages. Check mailbox access and the local redaction setup.") from exc


def sync_gmail(
    db: Session,
    user_id: str,
    *,
    store: Optional[GmailTokenStore] = None,
    max_results: int = DEFAULT_MAX_RESULTS,
) -> Dict[str, Any]:
    """Fetches important Gmail messages and derives application statuses."""
    store = store or GmailTokenStore()
    try:
        credentials = store.load_credentials(user_id)
    except GmailAuthError:
        raise
    if credentials is None:
        raise GmailNotConnectedError(
            "Gmail is not connected for this account. Connect Gmail first."
        )

    emails = fetch_important_emails(credentials, max_results=max_results)
    # Gmail returns recent messages first. Apply older lifecycle evidence first.
    emails.sort(key=lambda email: email.received_at.timestamp() if email.received_at else float("-inf"))
    summary = process_structured_emails(db, emails)
    summary["query"] = IMPORTANT_GMAIL_QUERY
    summary["source"] = "gmail"
    summary["account"] = user_id
    store.mark_synced(
        user_id,
        emails_scanned=summary["emails_scanned"],
        updates=summary["updated_applications"] + summary["created_applications"],
    )
    return summary


def sync_demo(
    db: Session,
    *,
    redactor: Optional[PIIRedactor] = None,
) -> Dict[str, Any]:
    """
    Seeds a diverse demo pipeline and derives status from curated career emails.

    This exercises the same engine as a live Gmail sync, without any mailbox or
    network access, so the feature is reviewable offline.
    """
    # Never reset lifecycle states that already exist: a repeat demo run skips
    # the already-processed emails (idempotency ledger) and must therefore leave
    # the pipeline exactly as the previous run derived it.
    seed_result = seed_demo_applications(db, overwrite_states=False)
    emails = demo_structured_emails()
    summary = process_structured_emails(db, emails, redactor=redactor)
    summary["source"] = "demo"
    summary["seeded_applications"] = seed_result
    return summary


def list_application_states(db: Session) -> List[Dict[str, Any]]:
    """Lightweight state snapshot used by the sync UI after a run."""
    return [
        {
            "id": row.id,
            "company_name": row.company_name,
            "job_title": row.job_title,
            "current_state": row.current_state,
            "criteria": row.criteria,
            "source": row.source,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        }
        for row in db.query(ApplicationORM).order_by(ApplicationORM.updated_at.desc()).all()
    ]
