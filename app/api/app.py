"""
CareerSync FastAPI application assembly (D7 HTTP surface).

Exposes read/mutate endpoints over the D5 ATS persistence layer so a student (or
a future web dashboard) can:
  - inspect tracked applications and their full audit trail,
  - review the human-in-the-loop (HITL) queue of low-confidence / contradictory
    transitions, and
  - resolve a staged review into a confirmed lifecycle state.

Run locally:
    uvicorn app.api.app:app --reload
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

try:  # python-dotenv is optional at runtime
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv absent
    pass

from app.api.auth_router import router as auth_router
from app.api.features_router import router as features_router
from app.api.gmail_router import get_calendar_token_store, router as gmail_router
from app.calendar.interfaces import CalendarProvider
from app.calendar.models import (
    CalendarEventProposal,
    CalendarEventType,
    CalendarProviderError,
    ProposalStateError,
    ProposalStatus,
)
from app.calendar.providers.google import GoogleCalendarProvider
from app.calendar.providers.memory import InMemoryCalendarProvider
from app.calendar.service import CalendarService
from app.domain.ats_enums import ApplicationLifecycleState
from app.domain.ats_models import Application, Opportunity, StateTransitionRecord
from app.infrastructure.persistence.calendar_repository import CalendarRepository
from app.api.workspace import get_workspace_db
from app.auth.guards import require_session, resolve_session
from app.infrastructure.persistence.database import init_db
from app.infrastructure.persistence.repository import ATSRepository
from app.opportunities.apply_links import resolve_apply_link

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensures ATS tables exist before the API starts serving traffic."""
    init_db()
    logger.info("CareerSync API started; ATS schema ensured.")
    yield
    logger.info("CareerSync API shutting down.")


app = FastAPI(
    title="CareerSync API",
    description="Intelligent AI-Assisted Career Opportunity and Application Workflow System",
    version="1.0.0",
    lifespan=lifespan,
)

def _cors_origins() -> List[str]:
    """Returns explicit local-dev origins (credentials cannot use a wildcard)."""
    configured = os.getenv("CORS_ORIGINS", "").strip()
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(features_router)
app.include_router(gmail_router)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
FRONTEND_DIST = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
)

# Serve the React/Vite build when it exists, otherwise fall back to the
# dependency-free static dashboard in app/api/static/.
if os.path.isdir(os.path.join(FRONTEND_DIST, "assets")):
    app.mount(
        "/assets",
        StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")),
        name="assets",
    )

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _dashboard_response() -> FileResponse:
    """Prefers the React/Vite production build, falling back to the static UI.

    The HTML entry point must never be cached by the browser: it references
    hashed asset filenames, so a stale copy would point at a bundle that no
    longer exists and render a blank page after a rebuild.
    """
    no_store = {"Cache-Control": "no-store, must-revalidate"}
    react_index = os.path.join(FRONTEND_DIST, "index.html")
    if os.path.exists(react_index):
        return FileResponse(react_index, headers=no_store)
    return FileResponse(os.path.join(STATIC_DIR, "index.html"), headers=no_store)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Serves the dashboard at the root path for easy local browsing."""
    return _dashboard_response()


@app.get("/app", include_in_schema=False)
@app.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    """Serves the CareerSync dashboard (React build when built, else static UI)."""
    return _dashboard_response()


@app.get("/login", include_in_schema=False)
def login_page() -> FileResponse:
    """Serves the sign-in page for local email + password accounts."""
    return _dashboard_response()


def get_db(session=Depends(resolve_session)):
    yield from get_workspace_db(session)


class ResolveReviewRequest(BaseModel):
    """Payload for resolving a staged NEEDS_REVIEW application."""

    confirmed_state: ApplicationLifecycleState = Field(
        description="The lifecycle state a human has confirmed for this application."
    )
    note: str = Field(default="", description="Optional reviewer note.")


@app.get("/health", tags=["System"], summary="Liveness probe")
def health() -> dict:
    return {"status": "ok", "service": "careersync"}


def _with_apply_links(items: List[Application] | List[Opportunity]):
    """
    Adds the live official careers URL to each application/opportunity.

    Resolution happens at read time so links always reflect the current
    company-career catalog and no stale job-board URL is persisted.
    """
    for item in items:
        link = resolve_apply_link(item.company_name)
        item.apply_url = link.url
        item.apply_source = link.source
    return items


@app.get(
    "/applications",
    response_model=List[Application],
    tags=["Applications"],
    summary="List tracked applications",
    dependencies=[Depends(require_session)],
)
def list_applications(
    criteria: Optional[str] = Query(
        default=None,
        description="Filter by criteria: applying, interview, or test",
    ),
    db: Session = Depends(get_db),
) -> List[Application]:
    """Returns all applications still in the active matching pool."""
    apps = ATSRepository(db).list_active_applications()
    if criteria:
        apps = [a for a in apps if getattr(a, "criteria", "applying") == criteria]
    return _with_apply_links(apps)


@app.get(
    "/applications/{application_id}",
    response_model=Application,
    tags=["Applications"],
    summary="Fetch a single application",
    dependencies=[Depends(require_session)],
)
def get_application(application_id: str, db: Session = Depends(get_db)) -> Application:
    application = ATSRepository(db).get_application_by_id(application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )
    return _with_apply_links([application])[0]

@app.patch(
    "/applications/{application_id}/criteria",
    response_model=Application,
    tags=["Applications"],
    summary="Update application criteria (applying / interview / test)",
    dependencies=[Depends(require_session)],
)
def update_application_criteria(
    application_id: str,
    criteria: str = Query(..., description="One of: applying, interview, test"),
    db: Session = Depends(get_db),
) -> Application:
    """Update the criteria tag for an application."""
    if criteria not in {"applying", "interview", "test"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid criteria '{criteria}'. Must be one of: applying, interview, test.",
        )
    repo = ATSRepository(db)
    application = repo.get_application_by_id(application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )
    from app.infrastructure.persistence.orm_models import ApplicationORM
    from datetime import datetime, timezone
    orm = db.query(ApplicationORM).filter(ApplicationORM.id == application_id).first()
    if orm is None:
        raise HTTPException(status_code=404, detail=f"Application '{application_id}' not found.")
    orm.criteria = criteria
    orm.updated_at = datetime.now(timezone.utc)
    db.add(orm)
    db.commit()
    db.refresh(orm)
    updated = repo.get_application_by_id(application_id)
    return _with_apply_links([updated])[0] if updated else application



@app.get(
    "/applications/{application_id}/transitions",
    response_model=List[StateTransitionRecord],
    tags=["Applications"],
    summary="Fetch the audit trail for an application",
    dependencies=[Depends(require_session)],
)
def get_application_transitions(
    application_id: str, db: Session = Depends(get_db)
) -> List[StateTransitionRecord]:
    repo = ATSRepository(db)
    if repo.get_application_by_id(application_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )
    return repo.list_transitions(application_id)


@app.patch(
    "/applications/{application_id}",
    response_model=Application,
    tags=["Applications"],
    summary="Edit application fields (company_name, job_title, platform, requisition_id)",
    dependencies=[Depends(require_session)],
)
def patch_application(
    application_id: str,
    company_name: Optional[str] = None,
    job_title: Optional[str] = None,
    platform: Optional[str] = None,
    requisition_id: Optional[str] = None,
    db: Session = Depends(get_db),
) -> Application:
    repo = ATSRepository(db)
    with repo.transaction():
        updated = repo.update_application_fields(
            application_id,
            company_name=company_name,
            job_title=job_title,
            platform=platform,
            requisition_id=requisition_id,
        )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )
    return _with_apply_links([updated])[0]


@app.delete(
    "/applications/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Applications"],
    summary="Delete an application and its dependent calendar proposals",
    dependencies=[Depends(require_session)],
)
def delete_application(application_id: str, db: Session = Depends(get_db)) -> None:
    repo = ATSRepository(db)
    with repo.transaction():
        deleted = repo.delete_application(application_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )


@app.get(
    "/reviews",
    response_model=List[Application],
    tags=["Reviews"],
    summary="List applications awaiting human review (HITL queue)",
    dependencies=[Depends(require_session)],
)
def list_reviews(db: Session = Depends(get_db)) -> List[Application]:
    return _with_apply_links(ATSRepository(db).list_needs_review())


@app.post(
    "/reviews/{application_id}/resolve",
    response_model=Application,
    tags=["Reviews"],
    summary="Resolve a staged review into a confirmed state",
    dependencies=[Depends(require_session)],
)
def resolve_review(
    application_id: str,
    payload: ResolveReviewRequest,
    db: Session = Depends(get_db),
) -> Application:
    repo = ATSRepository(db)
    if repo.get_application_by_id(application_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )
    with repo.transaction():
        repo.resolve_review(application_id, payload.confirmed_state)
    resolved = repo.get_application_by_id(application_id)
    logger.info(
        "Review resolved for application '%s' -> %s (%s)",
        application_id,
        payload.confirmed_state.value,
        payload.note or "no note",
    )
    return _with_apply_links([resolved])[0]


@app.get(
    "/opportunities",
    response_model=List[Opportunity],
    tags=["Opportunities"],
    summary="List discovered job opportunities (leads)",
    dependencies=[Depends(require_session)],
)
def list_opportunities(db: Session = Depends(get_db)) -> List[Opportunity]:
    return _with_apply_links(ATSRepository(db).list_opportunities())


# ---------------------------------------------------------------------------
# D8: Google Calendar integration + human-in-the-loop approval
# ---------------------------------------------------------------------------

_calendar_provider: Optional[CalendarProvider] = None


def _build_calendar_provider(session=None) -> CalendarProvider:
    """Selects the calendar provider from ``CALENDAR_PROVIDER`` (memory by default)."""
    provider_name = os.getenv("CALENDAR_PROVIDER", "memory").strip().lower()
    if provider_name == "google":
        from google.oauth2.credentials import Credentials

        def load_credentials():
            from app.calendar.models import CalendarProviderError
            from app.integration.gmail_token_store import GmailAuthError

            try:
                account = get_calendar_token_store().load_credentials(session.user_id) if session else None
            except GmailAuthError as exc:
                raise CalendarProviderError(str(exc)) from exc
            if account is None:
                raise CalendarProviderError("Connect Google Calendar before approving an event.")
            return Credentials(token=account.tokens.access_token)

        return GoogleCalendarProvider(load_credentials=load_credentials)
    return InMemoryCalendarProvider()


def get_calendar_provider(session=Depends(resolve_session)) -> CalendarProvider:
    """Process-wide calendar provider singleton (overridable in tests)."""
    if os.getenv("CALENDAR_PROVIDER", "memory").strip().lower() == "google":
        return _build_calendar_provider(session)
    global _calendar_provider
    if _calendar_provider is None:
        _calendar_provider = _build_calendar_provider()
    return _calendar_provider


@app.get("/calendar/connection", dependencies=[Depends(require_session)])
def calendar_connection(session=Depends(resolve_session)) -> dict:
    enabled = os.getenv("CALENDAR_PROVIDER", "memory").strip().lower() == "google"
    connected = bool(enabled and session and get_calendar_token_store().status(session.user_id)["connected"])
    return {"enabled": enabled, "connected": connected}


def get_calendar_service(
    db: Session = Depends(get_db),
    provider: CalendarProvider = Depends(get_calendar_provider),
) -> CalendarService:
    return CalendarService(CalendarRepository(db), provider)


class ProposeEventRequest(BaseModel):
    """Payload for staging a calendar event proposal for an application."""

    event_type: Optional[CalendarEventType] = Field(
        default=None,
        description="Override the event type; defaults to the application's lifecycle state.",
    )
    start_at: Optional[datetime] = Field(default=None, description="Event start (UTC).")
    duration_minutes: int = Field(default=45, ge=5, le=480)
    title: Optional[str] = None
    description: Optional[str] = None


class RejectProposalRequest(BaseModel):
    note: str = Field(default="", description="Optional reviewer note.")


@app.get(
    "/calendar/proposals",
    response_model=List[CalendarEventProposal],
    tags=["Calendar"],
    summary="List calendar event proposals (HITL staging queue)",
    dependencies=[Depends(require_session)],
)
def list_calendar_proposals(
    status_filter: Optional[ProposalStatus] = Query(default=None, alias="status"),
    service: CalendarService = Depends(get_calendar_service),
) -> List[CalendarEventProposal]:
    return service.list_proposals(status=status_filter)


@app.post(
    "/applications/{application_id}/calendar/propose",
    response_model=CalendarEventProposal,
    status_code=status.HTTP_201_CREATED,
    tags=["Calendar"],
    summary="Stage a calendar event proposal for an application",
    dependencies=[Depends(require_session)],
)
def propose_calendar_event(
    application_id: str,
    payload: ProposeEventRequest,
    db: Session = Depends(get_db),
    service: CalendarService = Depends(get_calendar_service),
) -> CalendarEventProposal:
    application = ATSRepository(db).get_application_by_id(application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application '{application_id}' not found.",
        )
    return service.propose(
        application,
        event_type=payload.event_type,
        start_at=payload.start_at,
        duration_minutes=payload.duration_minutes,
        title=payload.title,
        description=payload.description,
    )


@app.post(
    "/calendar/proposals/{proposal_id}/approve",
    response_model=CalendarEventProposal,
    tags=["Calendar"],
    summary="Approve a proposal and create the external calendar event",
    dependencies=[Depends(require_session)],
)
def approve_calendar_proposal(
    proposal_id: str,
    service: CalendarService = Depends(get_calendar_service),
) -> CalendarEventProposal:
    if service.get_proposal(proposal_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calendar proposal '{proposal_id}' not found.",
        )
    try:
        return service.approve(proposal_id)
    except ProposalStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except CalendarProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@app.post(
    "/calendar/proposals/{proposal_id}/reject",
    response_model=CalendarEventProposal,
    tags=["Calendar"],
    summary="Reject a pending calendar proposal",
    dependencies=[Depends(require_session)],
)
def reject_calendar_proposal(
    proposal_id: str,
    payload: RejectProposalRequest,
    service: CalendarService = Depends(get_calendar_service),
) -> CalendarEventProposal:
    if service.get_proposal(proposal_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calendar proposal '{proposal_id}' not found.",
        )
    try:
        return service.reject(proposal_id, note=payload.note)
    except ProposalStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
