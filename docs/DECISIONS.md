# CareerSync — Architectural Decisions & Guiding Principles

This document records the foundational architectural decision records (ADRs) and design principles governing **CareerSync**.

---

## Key Design Principles Summary

1. **AI Interprets; Deterministic Software Decides**: AI models extract text and suggest tags, but deterministic Python code manages state machine transitions and executes inbox mutations.
2. **Privacy Boundary Before Downstream AI**: Mandatory fail-closed Presidio PII redaction must scrub personal information before any data leaves the ingestion boundary.
3. **SQLite as Operational Source of Truth**: All application entities, lifecycle states, and state transition histories are persisted in a local SQLite relational database via SQLAlchemy ORM.
4. **Human Approval for Consequential Actions**: High-stakes operations (such as sending emails or scheduling calendar invites) require explicit human review.
5. **Idempotency Guarantee**: Email processing must be idempotent across repeated polling cycles.
6. **Explicit Uncertainty Routing**: Ambiguous classifications or illegal state transitions route payloads to a `NEEDS_REVIEW` queue rather than guessing or corrupting database records.
7. **Evaluation Before Sophistication**: Model performance and extraction precision must be validated via benchmark datasets (D4 checkpoint) before expanding agent capabilities.
8. **Avoiding Unnecessary Phase 2 Technology in Phase 1**: Complex stateful agent frameworks (LangGraph, MCP, multi-agent networks) are deferred to Phase 2.

---

## Architectural Decision Records (ADRs)

### ADR-001: Separation of AI Interpretation and Deterministic State Engine

* **Decision**: AI models are strictly constrained to entity extraction and classification. ATS lifecycle state transitions and database mutations are governed exclusively by a deterministic matrix (`app/domain/state_machine.py`).
* **Context**: LLMs are probabilistic and prone to hallucination or out-of-order state inference (e.g. interpreting a rejection follow-up as an interview invite).
* **Chosen Approach**: Built `ATSStateMachine` with explicit valid transition rules (`APPLIED` $\rightarrow$ `ASSESSMENT` $\rightarrow$ `INTERVIEW` $\rightarrow$ `OFFER_SELECTED`). Illegal transitions are blocked and flagged `NEEDS_REVIEW`.
* **Alternatives Considered**: Direct LLM application state updates. Rejected due to non-deterministic data corruption risk.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/domain/state_machine.py`, `tests/test_ats_state_machine.py`).

---

### ADR-002: Ingestion-Boundary Presidio PII Redaction

* **Decision**: Implement Microsoft Presidio (`PresidioAnalyzer` + `PresidioAnonymizer`) at the email ingestion boundary before any LLM inference or external API call.
* **Context**: Career emails contain sensitive PII (full names, phone numbers, home addresses, personal email addresses).
* **Chosen Approach**: Implemented `PIIRedactor` in `app/ingestion/redactor.py` with fail-closed security exception (`FailClosedRedactionException`).
* **Alternatives Considered**: Redacting output after LLM extraction. Rejected because unredacted PII would reach the LLM.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/ingestion/redactor.py`, `tests/test_presidio_redaction.py`).

---

### ADR-003: Local Ollama LLM Inference Engine

* **Decision**: Use local Ollama instance (`llama3.1:8b`) for email entity extraction instead of remote cloud APIs (e.g. OpenAI GPT-4).
* **Context**: Keeps AI processing local, reduces API costs, and ensures complete candidate data privacy.
* **Chosen Approach**: Built `OllamaProvider` (`app/ai/providers/ollama.py`) issuing HTTP requests to `http://localhost:11434/api/generate` with strict Pydantic JSON parsing.
* **Alternatives Considered**: Cloud LLM APIs. Deferred to potential Phase 2 opt-in.
* **Current Status**: **IMPLEMENTED & VALIDATED** (D4 Checkpoint 93.62% F1 score).

---

### ADR-004: 6-Tier Entity Resolution Hierarchy

* **Decision**: Implement a 6-tier hierarchical matcher (`app/domain/matching/entity_matcher.py`) connecting emails to ATS applications.
* **Context**: Ingested emails lack standardized application IDs and require robust multi-attribute matching.
* **Chosen Approach**:
  1. Requisition / Application ID Match (Confidence 1.0)
  2. Platform Reference ID Match (Confidence 0.95)
  3. Exact Company Name + Exact Job Title (Confidence 0.90)
  4. Exact Company Name + Platform Match (Confidence 0.80)
  5. RapidFuzz Normalized Company Match (Ratio $\ge 85$) + Role Match (Confidence 0.75)
  6. Ambiguous / Score $< 0.75$ $\rightarrow$ Route to `NEEDS_REVIEW` (Confidence $< 0.75$)
* **Alternatives Considered**: Single fuzzy string search. Rejected due to high false-positive matching rate.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/domain/matching/entity_matcher.py`, `tests/test_entity_matcher.py`).

---

### ADR-005: SQLite Operational Source of Truth

* **Decision**: Use SQLite with SQLAlchemy 2.0 ORM (`careersync.db`) as the operational database for storing applications, opportunities, transition logs, and message idempotency records.
* **Context**: Need a lightweight, zero-configuration local database for individual job seeker deployments.
* **Chosen Approach**: Implemented ORM models (`app/infrastructure/persistence/orm_models.py`) and repository pattern (`ATSRepository`).
* **Alternatives Considered**: PostgreSQL / MySQL. Rejected for Phase 1 local desktop developer experience.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/infrastructure/persistence/`).

---

### ADR-006: Build-Free Vanilla Dashboard over a React/TypeScript SPA

* **Decision**: Ship the Phase 1 dashboard as self-contained vanilla HTML/CSS/JS (`app/api/static/`) served directly by FastAPI at `/dashboard`, rather than a React/TypeScript single-page app.
* **Context**: The dashboard must run fully offline for a single local user and be trivial to install. A Node/npm build pipeline adds a second toolchain, lockfile churn, and a build step that can silently break.
* **Chosen Approach**: Static assets are mounted via `StaticFiles` and `index.html` is returned by a `FileResponse` route. State is fetched from the existing REST surface; all user-controlled strings pass through an `esc()` helper to prevent XSS.
* **Alternatives Considered**: React + Vite + TypeScript SPA. Rejected for Phase 1; may be revisited in Phase 2 if the UI grows.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/api/static/`, `tests/test_api.py::test_dashboard_and_static_assets_are_served`).

---

### ADR-007: Provider-Abstracted Calendar with Persisted HITL Proposals

* **Decision**: Model calendar integration behind a `CalendarProvider` interface, persist every proposed event as a `PENDING` `CalendarEventProposal`, and only write to an external provider after an explicit human `approve`.
* **Context**: Scheduling is a consequential, externally-visible action. Silently writing events (or performing implicit OAuth) is unsafe and untestable offline.
* **Chosen Approach**: `CalendarService` derives an event type from ATS state (`STATE_TO_EVENT_TYPE`), persists proposals via `CalendarRepository`, and exposes `/calendar/proposals/*` approve/reject endpoints. `InMemoryCalendarProvider` (`CALENDAR_PROVIDER=memory`) is the default; `GoogleCalendarProvider` is credential-injected and raises `CalendarProviderError` when credentials are absent. Provider failures mark the proposal `FAILED` without mutating ATS state.
* **Alternatives Considered**: Direct Google Calendar writes on state change; implicit desktop OAuth flow. Rejected — violates the human-approval principle and blocks deterministic testing.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/calendar/`, `tests/test_calendar.py`).

---

### ADR-008: React Dashboard as Primary UI with a Zero-Build Fallback (Supersedes ADR-006)

* **Decision**: Adopt the React 19 + Vite dashboard under `frontend/` as the primary UI, served by FastAPI at `/` and `/dashboard`, while **retaining** the vanilla dashboard in `app/api/static/` as a fallback for when no production build is present.
* **Status**: **SUPERSEDES ADR-006** (recorded 5 October 2026).
* **Context**: The upstream project (`onceshah/Career-Sync`, commit `12d8ebb`) introduced a React/Vite frontend plus a feature layer (resume RAG matching, AI draft generation, manual application entry). The UI surface grew past what vanilla JS could express maintainably: seven navigable destinations, per-application match scores, live filter counts, and file upload with progress and error feedback. ADR-006's core concern — "must run anywhere the API runs" — is now satisfied differently: the *fallback* guarantees that, while the React bundle provides the maintained primary experience.
* **Chosen Approach**:
  * `app/api/app.py` mounts `frontend/dist/assets` at `/assets` and serves `frontend/dist/index.html` from both `/` and `/dashboard` when a build exists.
  * `_dashboard_response()` falls back to `app/api/static/index.html` when the build is absent, so a missing `dist/` can never produce a blank page.
  * API base URL resolution is centralised in `frontend/src/api.js` (`VITE_API_BASE` ? dev default `http://localhost:8000` ? same origin in production), so no component hard-codes a URL and production needs no CORS configuration.
  * `npm run build` is a required step after any `frontend/src` change; this is documented in `docs/FRONTEND_GUIDE.md` §2 and §12.
* **Alternatives Considered**:
  * *Replace* the vanilla dashboard outright — rejected: loses the guaranteed-offline fallback that motivated ADR-006.
  * *Keep* vanilla as primary — rejected: the feature layer's UI complexity is not maintainable in vanilla JS.
  * *Host the SPA on a separate dev server* — rejected for production; same-origin delivery is simpler and avoids CORS entirely.
* **Consequences**:
  * A Node.js toolchain is now required to *modify* the UI (not to run the system).
  * A stale `dist/` is a real failure mode; it is called out prominently in the frontend guide.
  * Lint (`oxlint`) and build (`vite build`) act as frontend quality gates alongside pytest.
* **Current Status**: **IMPLEMENTED & TESTED** (`frontend/`, `app/api/app.py`, `tests/test_api.py::test_dashboard_and_static_assets_are_served`). `npm run lint` reports 0 errors; `npm run build` succeeds.

---

### ADR-009: Explicit, Format-Aware Resume Text Extraction

* **Decision**: Parse uploaded resumes with format-specific extractors — `pypdf` for PDF, standard-library OOXML parsing for DOCX, UTF-8 decode for plain text — behind an extension allow-list and a 5 MiB size ceiling, and fail with an explicit client error when no text can be recovered.
* **Context**: The upstream upload endpoint decoded raw bytes with `decode("utf-8", errors="ignore")`. PDFs and DOCX files are binary containers, so this silently produced mojibake: uploads "succeeded" (HTTP 200) while extracting **zero** skills, and the dashboard's match score never changed. Combined with a UI that had no file input at all, resume upload appeared entirely non-functional. Silently accepting a file we cannot read is worse than refusing it.
* **Chosen Approach**:
  * `_extract_pdf_text()` — uses `pypdf`, joins per-page text, and returns `""` on malformed input rather than raising.
  * `_extract_docx_text()` — reads `word/document.xml` from the OOXML zip, converts paragraph/line/tab breaks, strips markup, and unescapes entities. Uses only the standard library, avoiding a heavyweight Office dependency.
  * `_extract_resume_text()` — dispatches on file extension, with a decode-then-DOCX fallback for unknown extensions.
  * Allow-list: `.pdf`, `.docx`, `.txt`, `.md`. Anything else returns **400** naming the offending file.
  * Size ceiling `MAX_RESUME_BYTES = 5 MiB` returns **413**.
  * Empty or unextractable content returns **400** with guidance ("if it is a PDF or DOCX, make sure it is a real text-based document (not a scan)").
* **Alternatives Considered**:
  * *Accept any file and decode optimistically* — rejected; this is precisely the defect being corrected.
  * *Add heavy Office/PDF suites* (`python-docx`, `pdfplumber`) — deferred; DOCX is handled with the standard library, and `pypdf` covers the dominant format with a light footprint.
  * *Accept binary and hand the bytes to the LLM* — rejected; violates the deterministic-boundary principle (ADR-001) and the privacy boundary (ADR-002).
* **Consequences**:
  * `python-multipart` and `pypdf` are pinned dependencies.
  * Image-only (scanned) PDFs are correctly reported as unextractable rather than silently scoring zero. OCR is a documented future enhancement.
  * The indexed resume lives in process memory, so scores reset on restart — persistence is listed in `PROJECT_REPORT.md` §17.1.
* **Current Status**: **IMPLEMENTED & TESTED** (`app/api/features_router.py`, `tests/test_features_api.py` — TXT, DOCX, real PDF, blank PDF, unsupported type, empty upload, and score-sensitivity tests; plus a live `curl` verification extracting 7 skills from a binary PDF).
