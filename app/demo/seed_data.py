"""
Curated demo data for CareerSync.

Two independent pieces live here:

``DEMO_APPLICATIONS``
    A diverse pipeline (applied, assessment, interview, offer, rejected) across
    technical and non-technical roles. Seeding is idempotent: an existing
    company + role pair is updated in place rather than duplicated.

``DEMO_EMAILS`` / :func:`demo_structured_emails`
    Realistic career emails that are fed through the exact same ingestion and
    state-derivation pipeline used for live Gmail. They let a reviewer exercise
    "email drives application status" without connecting a real mailbox.

Nothing here touches a real mailbox or persists secrets.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.domain.models import EmailAddress, EmailHeaders, StructuredEmail
from app.infrastructure.persistence.orm_models import ApplicationORM

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
# ``state`` values are canonical ApplicationLifecycleState strings.
DEMO_APPLICATIONS: List[Dict[str, Any]] = [
    {
        "company_name": "TCS",
        "job_title": "Senior Python Backend Engineer",
        "state": "INTERVIEW",
        "criteria": "interview",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "TCS-2026-1187",
    },
    {
        "company_name": "Infosys",
        "job_title": "Data Analyst",
        "state": "ASSESSMENT",
        "criteria": "test",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "INFY-DA-4412",
    },
    {
        "company_name": "Wipro",
        "job_title": "Backend Engineer",
        "state": "APPLIED",
        "criteria": "applying",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "WIPRO-BE-7781",
    },
    {
        "company_name": "Google",
        "job_title": "Software Engineer",
        "state": "OFFER_SELECTED",
        "criteria": "interview",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "GOOG-SWE-9021",
    },
    {
        "company_name": "UPES",
        "job_title": "Assistant Professor",
        "state": "REJECTED",
        "criteria": "applying",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "UPES-FAC-3301",
    },
    {
        "company_name": "Amazon",
        "job_title": "Frontend Engineer",
        "state": "APPLIED",
        "criteria": "applying",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "AMZN-FE-5520",
    },
    {
        "company_name": "Microsoft",
        "job_title": "Machine Learning Engineer",
        "state": "INTERVIEW",
        "criteria": "interview",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "MSFT-MLE-6650",
    },
    {
        "company_name": "Flipkart",
        "job_title": "Product Manager",
        "state": "DISCOVERED",
        "criteria": "applying",
        "source": "career_fair",
        "platform": "Campus Drive",
        "reference": "FK-PM-8102",
    },
    {
        "company_name": "Deloitte",
        "job_title": "Business Analyst",
        "state": "ASSESSMENT",
        "criteria": "test",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "DEL-BA-2244",
    },
    {
        "company_name": "Zomato",
        "job_title": "DevOps Engineer",
        "state": "APPLIED",
        "criteria": "applying",
        "source": "gmail",
        "platform": "Gmail",
        "reference": "ZOM-DEV-9910",
    },
]


def seed_demo_applications(db: Session, *, overwrite_states: bool = True) -> Dict[str, int]:
    """
    Creates or updates the curated demo pipeline. Idempotent by company + role.

    ``overwrite_states=False`` keeps the current lifecycle state and only fills
    in missing metadata (criteria/source) for existing rows.
    """
    existing = {
        ((row.company_name or "").strip().casefold(), (row.job_title or "").strip().casefold()): row
        for row in db.query(ApplicationORM).all()
    }

    created = 0
    updated = 0
    now = datetime.now(timezone.utc)

    for spec in DEMO_APPLICATIONS:
        key = (spec["company_name"].strip().casefold(), spec["job_title"].strip().casefold())
        row = existing.get(key)
        if row is None:
            row = ApplicationORM(
                id=f"app-{uuid.uuid4().hex[:12]}",
                company_name=spec["company_name"],
                job_title=spec["job_title"],
                platform=spec.get("platform") or "Gmail",
                application_ref_id=spec.get("reference"),
                current_state=spec["state"],
                review_status="CONFIRMED",
                criteria=spec.get("criteria", "applying"),
                source=spec.get("source"),
                created_at=now,
                updated_at=now,
            )
            db.add(row)
            existing[key] = row
            created += 1
        else:
            if overwrite_states:
                row.current_state = spec["state"]
            row.criteria = spec.get("criteria", row.criteria or "applying")
            if spec.get("source"):
                row.source = spec["source"]
            if spec.get("platform"):
                row.platform = spec["platform"]
            if spec.get("reference") and not row.application_ref_id:
                row.application_ref_id = spec["reference"]
            row.updated_at = now
            updated += 1

    db.commit()
    return {
        "created": created,
        "updated": updated,
        "total": len(DEMO_APPLICATIONS),
    }


# ---------------------------------------------------------------------------
# Career emails
# ---------------------------------------------------------------------------
# ``days_ago`` only affects received_at so the dashboard looks realistic.
DEMO_EMAILS: List[Dict[str, Any]] = [
    {
        "id": "demo-email-tcs-offer-v1",
        "subject": "Congratulations! Your offer for Senior Python Backend Engineer at TCS",
        "body": (
            "We are pleased to offer you the Senior Python Backend Engineer role at TCS. "
            "Your offer letter and joining details are attached."
        ),
        "sender_name": "TCS Talent Acquisition",
        "sender_email": "careers@tcs.com",
        "days_ago": 1,
    },
    {
        "id": "demo-email-wipro-interview-v1",
        "subject": "Interview Invitation for Backend Engineer at Wipro",
        "body": (
            "Wipro would like to schedule a technical interview for the Backend Engineer role. "
            "Please share your availability for this week."
        ),
        "sender_name": "Wipro Recruiting",
        "sender_email": "careers@wipro.com",
        "days_ago": 2,
    },
    {
        "id": "demo-email-infosys-assessment-v1",
        "subject": "Online Assessment for Data Analyst at Infosys",
        "body": (
            "Infosys has invited you to complete an online assessment for the Data Analyst role. "
            "The assessment covers SQL, statistics and data interpretation and must be "
            "completed within 5 days."
        ),
        "sender_name": "Infosys Careers",
        "sender_email": "careers@infosys.com",
        "days_ago": 3,
    },
    {
        "id": "demo-email-amazon-assessment-v1",
        "subject": "Online Assessment for Frontend Engineer at Amazon",
        "body": (
            "Amazon has invited you to complete an online assessment for the Frontend Engineer role. "
            "The assessment must be completed within 72 hours."
        ),
        "sender_name": "Amazon Recruiting",
        "sender_email": "careers@amazon.com",
        "days_ago": 4,
    },
    {
        "id": "demo-email-flipkart-application-v1",
        "subject": "Application Received: Product Manager at Flipkart",
        "body": (
            "Thank you for applying. Your application for Product Manager at Flipkart has been received "
            "and is under review."
        ),
        "sender_name": "Flipkart Careers",
        "sender_email": "careers@flipkart.com",
        "days_ago": 5,
    },
    {
        "id": "demo-email-deloitte-interview-v1",
        "subject": "Interview Scheduling for Business Analyst at Deloitte",
        "body": (
            "Deloitte would like to schedule an interview for the Business Analyst role. "
            "Please confirm a suitable time."
        ),
        "sender_name": "Deloitte Recruiting",
        "sender_email": "careers@deloitte.com",
        "days_ago": 6,
    },
    {
        "id": "demo-email-zomato-rejection-v1",
        "subject": "Update on your application for DevOps Engineer at Zomato",
        "body": (
            "Thank you for applying for the DevOps Engineer role at Zomato. After careful "
            "consideration, we regret to inform you that we have decided to move forward "
            "with other candidates."
        ),
        "sender_name": "Zomato Talent",
        "sender_email": "careers@zomato.com",
        "days_ago": 7,
    },
    {
        "id": "demo-email-upes-rejection-v1",
        "subject": "Update on your application for Assistant Professor at UPES",
        "body": (
            "Thank you for your interest. We regret to inform you that we are unable to move forward "
            "with your application at this time."
        ),
        "sender_name": "UPES HR",
        "sender_email": "careers@upes.ac.in",
        "days_ago": 8,
    },
    {
        "id": "demo-email-microsoft-offer-v1",
        "subject": "Your offer for Machine Learning Engineer at Microsoft",
        "body": (
            "Congratulations! We are pleased to offer you the Machine Learning Engineer role at Microsoft. "
            "Your offer letter includes compensation and joining details."
        ),
        "sender_name": "Microsoft Recruiting",
        "sender_email": "careers@microsoft.com",
        "days_ago": 9,
    },
]


def demo_structured_emails(now: datetime | None = None) -> List[StructuredEmail]:
    """Builds StructuredEmail objects for the demo career emails."""
    base = now or datetime.now(timezone.utc)
    emails: List[StructuredEmail] = []
    for item in DEMO_EMAILS:
        emails.append(
            StructuredEmail(
                subject=item["subject"],
                body=item["body"],
                sender=EmailAddress(name=item["sender_name"], email=item["sender_email"]),
                to=[],
                headers=EmailHeaders(message_id=item["id"]),
                received_at=base - timedelta(days=int(item["days_ago"])),
                # Synthetic data contains no personal information, so it is
                # marked pre-redacted. This also keeps role vocabulary intact
                # (Presidio would otherwise mask some job titles as <PERSON>,
                # which prevents the entity matcher from pairing the email with
                # the seeded application).
                redacted=True,
            )
        )
    return emails
