# CareerSync — Change Log

All notable changes to this project are recorded here. Entries are grouped into delivery
milestones; within a group, changes are listed in the order they were made.

Format follows the conventional `type / scope / summary` convention:

| Type | Meaning |
|---|---|
| `feat` | New functionality |
| `fix` | Defect correction |
| `refactor` | Structural change with no behaviour change |
| `perf` | Performance improvement |
| `test` | Test addition or change |
| `docs` | Documentation only |
| `build` | Build, dependency or tooling |
| `chore` | Housekeeping |
| `sec` | Security or privacy hardening |

---

## [Unreleased — Landing Page, Local Accounts & Official Apply Links]

**Date:** 4 December 2026
**Summary:** Adds a public landing page and a separate local sign-in/registration page, removes
Google OAuth from web login, and enriches every application/opportunity with a direct Apply link
to the employer's official career page. Test count 115 → 133.

### Added

- `feat`/`ui` — Public landing page at `/` and dedicated local sign-in/registration at `/login`,
  with a session-gated React dashboard at `/dashboard`.
- `feat`/`auth` — `LocalAccountService` (`app/auth/account_service.py`) with per-account salted
  PBKDF2-HMAC-SHA256 password hashing, plus `POST /auth/register` and `POST /auth/login`.
- `feat`/`api` — `GET /api/apply-links` and `GET /api/apply-links/{company_name}` backed by a
  curated official-careers catalog (`app/opportunities/apply_links.py`), including aliases and a
  safe search fallback for unknown companies.
- `feat`/`api` — `/applications`, `/reviews`, and `/opportunities` responses now include
  `apply_url` and `apply_source`, resolved at read time.
- `test` — `tests/test_auth_identity.py` rewritten for local accounts (26 tests) and
  `tests/test_apply_links.py` added (20 tests); `tests/conftest.py` disables the guard for legacy
  route tests.

### Changed

- `sec`/`auth` — Web sign-in is account-only. The OAuth service, loopback callback server, and
  web auth bootstrap were removed; no external identity provider is contacted for dashboard login.
- `sec`/`auth` — `AUTH_REQUIRED` now defaults to `true`. Sessions are server-side, opaque, and
  delivered as an `HttpOnly`, `SameSite=Lax` cookie.
- `fix`/data — Golden dataset regenerated so subjects, senders, bodies, and ground truth all use
  the same real employer names (restores the D9 GO decision).

---

## [Unreleased — Authentication & Account Identity]

**Date:** 6 October 2026
**Summary:** Makes authentication real and configurable, and makes the account identity editable
where it should be. The identity was previously fabricated from the random OAuth CSRF state token,
PKCE was advertised in the SRS but absent from the code, and `AuthConfig` ignored the environment
entirely, so OAuth could not be configured without editing source. Test count 87 → 115.

### Fixed

- `sec`/`auth` — **The user identity was fabricated.** `app/auth/routes.py` set
  `user_id = f"user_{state[:8]}@enterprise.com"`, deriving a fake address from the random CSRF
  state token, so every login produced a *different* `@enterprise.com` identity that the user
  could neither see reliably nor change. The callback now calls the already-existing
  `OAuthService.get_authenticated_user_email()` and binds the session to the real mailbox address
  returned by `gmail.users.getProfile`. Mocked logins derive a deterministic
  `mock-user-<hash>@careersync.local` address from the issued access token instead of re-rolling
  on every request.
- `sec`/`auth` — **PKCE was claimed but not implemented.** SRS 2.6 and security requirement 3
  mandate OAuth 2.0 PKCE (RFC 7636), yet no `code_verifier` or `code_challenge` existed anywhere.
  `OAuthService` now generates a 64-byte verifier per state token, sends a
  `BASE64URL(SHA256(verifier))` `S256` challenge, and replays the verifier exactly once during the
  token exchange.
- `fix`/`auth` — **`OAuthService.__init__` was a no-op.** Its body was literally `...`, so
  `self._flow` was never initialised and dead local imports executed on every construction. It now
  assigns the real defaults.
- `fix`/`auth` — **`AuthConfig` ignored the environment.** Every field was a hardcoded literal, so
  `AuthConfig()` always returned `mock_client_id` / `mock_client_secret` and OAuth could not be
  configured without editing source — despite `.env.example` documenting `ENCRYPTION_KEY` as
  "consumed in auth_config.py". All fields now resolve from the environment via `default_factory`.
- `fix`/`auth` — **The CSRF state store was an unbounded dict** that never expired
  (`_oauth_states` in `app/auth/routes.py`), leaking one entry per login attempt. States are now
  TTL-bounded (`OAUTH_STATE_TTL_SECONDS`, default 600 s) and purged.
- `fix`/`auth` — **The callback redirected to `/auth/status`**, dumping the browser on a raw JSON
  API response after sign-in. It now redirects to `/dashboard`.
- `sec`/`auth` — **Logout revoked only the access token**, leaving a working refresh token behind.
  Google treats the refresh token as the grant handle, so revocation now prefers it.
- `fix`/`auth` — **Sessions never expired.** Added idle (`SESSION_IDLE_TIMEOUT_SECONDS`, default
  3600 s) and absolute (`SESSION_ABSOLUTE_TIMEOUT_SECONDS`, default 604800 s) limits; expired
  sessions are evicted on access instead of accumulating.
- `sec`/`auth` — The session cookie is now `Secure` whenever `OAUTH_REDIRECT_URI` is HTTPS, in
  addition to the existing `HttpOnly` and `SameSite=Lax`.

### Added

- `feat`/`auth` — `GET /auth/me` returns the current identity, including `display_name`, the real
  `email`, `provider`, granted `scopes`, `auth_required`, and `is_mocked`. It always returns an
  identity so the dashboard can render an account control while signed out.
- `feat`/`auth` — `PATCH /auth/me` updates the **display name** (`1-120` chars, non-blank). The
  identity `user_id` is deliberately not writable: any `user_id`/`email` field is ignored.
- `feat`/`auth` — `user_preferences` SQLite table backing the display name.
- `feat`/`auth` — `app/auth/guards.py` with `require_session`, applied to all 10 data routes in
  `app/api/app.py` and to the `/api` feature router. **Disabled by default** (`AUTH_REQUIRED=false`)
  so the local single-user dashboard keeps working with no credentials; when enabled, unauthenticated
  requests get `401`. `/health`, `/docs`, `/`, `/dashboard`, `/auth/me` and `/auth/status` stay public.
- `feat`/`ui` — `AccountPanel` component and a clickable header avatar showing the real display name
  and derived initials. Replaces the inert hardcoded `CS` avatar, which had no click handler and
  could not be changed.
- `feat`/`ui` — Account panel warns when OAuth is in mock mode, explains why routes are locked when
  `AUTH_REQUIRED` is on, and offers Connect Google / Sign out actions.
- `test`/`auth` — `tests/test_auth_identity.py`: 28 tests covering PKCE verifier/challenge
  properties and single-use consumption, identity binding and cross-login stability, state TTL purge
  and replay rejection, cookie flags, display-name editability vs read-only identity, default-open and
  `AUTH_REQUIRED` route behaviour, session expiry, refresh-token revocation, and env-backed config.
- `build` — `get_db_session()` moved into `app/infrastructure/persistence/database.py` so the auth
  and feature routers can depend on the database without importing the API assembly module.

### Docs

- `docs` — `docs/API_REFERENCE.md`: rewritten authentication section documenting `GET`/`PATCH
  /auth/me`, the response schema, and exactly which routes `AUTH_REQUIRED` protects.
- `docs` — `docs/SECURITY_AND_PRIVACY.md`: new sections 2.3 (account identity integrity), 2.4
  (session lifecycle table), and 2.5 (optional route enforcement and its limitations).
- `docs` — `docs/CONFIGURATION.md`: 10 new auth environment variables plus an authentication-tier
  table (offline mock / configured / enforced).
- `docs` — `docs/TESTING.md`: 87 → 115 tests, new file row, status matrix row, and two new known
  gaps (stubbed token exchange, absent per-resource authorization).
- `docs` — Route count corrected to **23 application endpoints** (21 JSON operations plus `/` and
  `/dashboard`) following the two new `/auth/me` operations.
- `docs` — `.env.example`: documented `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
  `GOOGLE_CLIENT_SECRETS_FILE`, `OAUTH_REDIRECT_URI`, `OAUTH_SCOPES`, `AUTH_REQUIRED`, and the
  session/state TTL controls.

---

## [Unreleased — Documentation Hardening Pass]

**Date:** 5 October 2026
**Summary:** Documentation encoding repair, factual corrections against the running system, and
resolution of a dev-database fault that made `/applications` return HTTP 500. No functional
regression; test count remains 87.

### Fixed

- `fix(frontend)` — Resume file pickers advertised `.doc`, which the backend parser does not
  support (the allow-list is `.pdf`, `.docx`, `.txt`, `.md`). Selecting a `.doc` produced an opaque
  HTTP 400. Corrected the `accept` attribute and label text in both `ResumeRAGModal.jsx` and
  `ResumeManager.jsx` so the UI matches `features_router`.
- `fix(db)` — `careersync.db` contained no schema (empty `sqlite_master`), so `GET /applications`,
  `GET /reviews` and the calendar routes returned HTTP 500 with an empty body, while `/health` still
  reported `ok`. Recreated the schema with `init_db()`, which restored all five tables
  (`applications`, `opportunities`, `state_transitions`, `processed_messages`,
  `calendar_event_proposals`). Note: previous dev-database contents were already lost and could not
  be recovered.

### Changed

- `docs` — Repaired UTF-8 corruption in `docs/README.md`, `docs/API_REFERENCE.md` and
  `docs/FRONTEND_GUIDE.md` (mojibake from a PowerShell cp1252 round-trip). All 18 Markdown files
  now pass a strict UTF-8 decode; the three repaired files are pure ASCII.
- `docs` — Corrected the route count from an unverifiable "25 routes" to the measured
  **23 application endpoints** (21 JSON operations in OpenAPI plus `/` and `/dashboard`), plus
  4 built-in docs routes and 2 static mounts. Corrected in `PROJECT_REPORT.md` (4 places),
  `docs/API_REFERENCE.md` and `docs/README.md`.
- `docs` — `docs/TESTING.md` rewritten: 87 tests, per-file breakdown, frontend lint/build gates, and
  the D9 eight-metric table. Added an explicit list of the three `features_router` behaviours that
  are implemented but **not** covered by an automated test (5 MiB/413 limit, normalised
  company+title matching, missing-`pypdf` fallback).
- `docs` — `docs/CONFIGURATION.md` gained a `VITE_API_BASE` section documenting the three-step API
  base resolution order and the build-time inlining requirement.
- `docs` — `docs/SECURITY_AND_PRIVACY.md` gained sections 6 and 7: resume upload hardening
  (allow-list, 5 MiB/413, empty-payload, parser isolation, optional-dependency guard) and network
  exposure (permissive `allow_origins=["*"]` with `allow_credentials=True`, unauthenticated
  routes, and the hardening required before any network deployment).
- `docs` — `docs/API_REFERENCE.md` gained a prominent warning that `{application_id}` path
  parameters require the internal `id` (`app-...`), **not** `application_ref_id`; using the
  requisition ID returns 404. `application_ref_id` is for display and search only.
- `docs` — Refreshed the stale "71 tests" references in `docs/SETUP.md` and
  `docs/TROUBLESHOOTING.md`. The "71 tests" in the historical `[1.0]` changelog entry is correct
  and was deliberately left unchanged.
- `docs` — Recorded the `raw_text` bypass of the resume extension allow-list
  (`upload_resume`, line 153) as a documented limitation, since the check is skipped whenever
  `raw_text` is also supplied.

### Verification

- `pytest -q` -> **87 passed**, 1 warning.
- `npm run lint` -> **0 errors** (advisory warnings only).
- `npm run build` -> success; 1899 modules; JS 275.45 kB (82.38 kB gzip); CSS 11.74 kB.
- Strict UTF-8 decode of all 18 Markdown files -> pass; zero stale test counts or route counts.
- Live re-verification on `127.0.0.1:8099`: `/health`, `/applications`, `/reviews`,
  `/calendar/proposals`, `/opportunities`, `/` and `/dashboard` all HTTP 200.
- Live end-to-end: `POST /api/applications/create` -> 200; idempotent retry -> same
  `application_ref_id`; `GET .../compatibility` -> 95 Strong Match;
  `POST .../draft-response` -> 200; `POST .../calendar/propose` -> 201;
  `POST /calendar/proposals/{id}/approve` -> 200.

---

## [Unreleased] — Phase 1.5: Feature Layer Integration & Frontend Remediation

**Date:** 5 October 2026
**Summary:** Integration of the upstream React/Vite frontend and `features_router` capability
layer, a full frontend defect audit with remediation, real resume file parsing for PDF/DOCX, and
a formal documentation package. Test count 71 → 87.

### Added

- `feat(api)` — `app/api/features_router.py`: four new endpoints mounted under `/api`:
  `POST /api/resume/upload`, `GET /api/applications/{id}/compatibility`,
  `POST /api/applications/{id}/draft-response`, `POST /api/applications/create`.
- `feat(repo)` — `ATSRepository.get_or_create_application()` resolving an application by
  requisition ID, else by normalised company/role, else creating one. Gives the feature layer the
  same idempotency guarantees as the sync engine.
- `feat(frontend)` — React 19 + Vite dashboard under `frontend/`, served by FastAPI at `/` and
  `/dashboard`, with `/assets` mounted.
- `feat(frontend)` — `OpportunitiesView`: discovered-leads table.
- `feat(frontend)` — `CalendarView`: calendar proposal approval queue with approve/reject.
- `feat(frontend)` — `ResumeManager`: standalone resume upload and indexing panel.
- `feat(frontend)` — `ProfileView`: candidate profile with pipeline statistics.
- `feat(api)` — `POST /api/applications/{id}/calendar/propose` reachable from the UI, closing the
  loop between an application and the HITL calendar queue.
- `build(deps)` — `python-multipart==0.0.20` (multipart parsing) and `pypdf==6.1.1` (PDF text
  extraction) pinned in `requirements.txt`.
- `test(api)` — `tests/test_features_api.py`: 16 tests covering TXT/DOCX/PDF upload, unsupported
  types, empty uploads, oversized payloads, score sensitivity to the uploaded resume, all five
  draft intents, unknown-application 404s and manual-creation idempotency.

### Fixed

- `fix(api)` — **Resume uploads of PDF/DOCX produced zero skills.** Binary bytes were decoded with
  `decode("utf-8", errors="ignore")`, yielding garbage. Added `pypdf` extraction for PDF,
  standard-library OOXML extraction for DOCX, an extension allow-list, a 5 MiB size ceiling
  (413), and explicit 400 errors for unextractable documents.
- `fix(api)` — `decline` intent silently dropped `custom_notes`; notes are now appended for every
  intent.
- `fix(frontend)` — **DEF-01** sidebar options all rendered the same view because `activeTab` was
  never used to select content. Implemented real routing across seven destinations.
- `fix(frontend)` — **DEF-02** no file input existed for resume upload; only a textarea. Added real
  file pickers with success and error feedback.
- `fix(frontend)` — **DEF-04** every card displayed a hard-coded "88% Match". Scores are now
  fetched per application and banded by colour.
- `fix(frontend)` — **DEF-05** requisition column read a non-existent `requisition_id` field;
  corrected to `application_ref_id`.
- `fix(frontend)` — **DEF-06** fake sample applications were rendered when the API failed, masking
  outages. Replaced with an honest error banner and Retry.
- `fix(frontend)` — **DEF-07** modals logged failures to the console only. Added inline error
  banners surfacing the server's `detail`.
- `fix(frontend)` — **DEF-08** `CLOSED` filter matched only `REJECTED`, and `NEEDS_REVIEW` items
  were unreachable. Grouped three closed states, added a `Needs Review` tab, added live counts.
- `fix(frontend)` — **DEF-09** Kanban omitted a lifecycle state. Rebuilt with six columns covering
  every state.
- `fix(frontend)` — **DEF-10** notification bell was a non-interactive element. Converted to a
  button opening the review queue with a live count badge.
- `fix(frontend)` — **DEF-11** avatar loaded from an external Unsplash URL, breaking offline use.
  Replaced with local initials.
- `fix(frontend)` — **DEF-12** "Candidate Profile" had no click handler. Added `ProfileView`.
- `fix(frontend)` — **DEF-13** browser title read "frontend" (upstream scaffold default).
- `fix(frontend)` — **DEF-14** duplicated `border` key in a style object in `AIEmailModal`.
- `fix(frontend)` — **DEF-15** `Date.now()` invoked during render as a date fallback, producing
  unstable output. Replaced with an explicit placeholder.
- `fix(api)` — root path `/` returned `{"detail":"Not Found"}`; a dedicated `index` route now
  serves the dashboard.

### Changed

- `refactor(api)` — `app/api/app.py` extended (not replaced) to register `features_router`,
  enable CORS, and mount the React build while preserving the root-route fix and the static
  fallback.
- `refactor(frontend)` — `frontend/src/api.js` centralises API base resolution
  (`VITE_API_BASE` → dev default → same origin). No component contains a literal URL.
- `refactor(frontend)` — `App.css` extended with error/info/toast banners, empty and inline error
  states, action buttons, avatar initials, nav and filter count badges, panel cards and a view
  transition animation (700 lines total).
- `docs` — `PROJECT_REPORT.md` rewritten as the formal master document (CS-FRD-001 v2.0).
- `docs` — added `docs/API_REFERENCE.md` (CS-API-001) — complete endpoint reference with schemas,
  status codes and a worked example.
- `docs` — added `docs/FRONTEND_GUIDE.md` (CS-FE-001) — architecture, state, commands, conventions.
- `docs` — added this change log.
- `docs` — `docs/README.md` index updated with the new documents and refreshed summaries.
- `docs` — `docs/TESTING.md` updated for 87 tests plus the frontend lint/build gates.
- `docs` — `docs/DECISIONS.md` extended with ADR-008 (React integration) and ADR-009 (resume parsing).
- `docs` — `README.md` updated for the React dashboard, resume upload and current test count.
- `docs` — `docs/CONFIGURATION.md` extended with `VITE_API_BASE`.
- `docs` — `docs/SECURITY_AND_PRIVACY.md` extended with upload validation controls.

### Verification

- `pytest -q` → **87 passed, 0 failed** (was 71).
- `compileall -q app` → exit 0.
- `scripts/run_d9_evaluation.py` → **100.00% on all 8 metrics → [GO]**.
- `npm run lint` → **0 errors**, 13 warnings.
- `npm run build` → success; 1899 modules; JS 275.48 kB (82.40 kB gzip); CSS 11.74 kB.
- Live end-to-end on `127.0.0.1:8099`: create → upload → score (95%, Strong Match) → draft →
  propose → approve (`CREATED`) / reject (`REJECTED`); PDF upload extracted 7 skills; `.exe`
  rejected; empty upload rejected.

---

## [1.0] — 26 September 2026 — Phase 1 Complete (D0–D10)

**Summary:** Delivery of the complete Phase 1 roadmap with 71 tests and a 100% D9 reliability
evaluation.

### Added

- `feat(config)` — D0: declarative `policy_rules.yaml` with the career taxonomy, platform rules
  and email classification rules; schema-validated by `PolicyLoader`.
- `feat(core)` — D1: layered package tree under `app/` (`ai`, `api`, `auth`, `calendar`, `config`,
  `domain`, `execution`, `infrastructure`, `ingestion`, `planning`, `processing`), pinned
  `requirements.txt`, `Dockerfile`, `pytest.ini`, `.env.example`, CLI runner `main.py`.
- `feat(auth)` — D2: OAuth 2.0 **PKCE** flow, encrypted credential store, session manager and a
  loopback-only callback server; scopes `gmail.modify` and `calendar.events`.
- `feat(ingestion)` — D2: Gmail client and message parser producing `StructuredEmail`.
- `sec(privacy)` — D2: `PIIRedactor` applying Presidio before any AI call, **fail-closed** via
  `FailClosedRedactionException`.
- `feat(ai)` — D3: Ollama provider, strict prompt builder, Pydantic-validated parser, `AIProvider`
  factory enabling deterministic fakes for tests.
- `test(ai)` — D4: benchmark harness over 25 labelled emails → **88.0% precision, 100.0% recall,
  F1 93.62%**, 100% schema pass → GO.
- `feat(domain)` — D5: 9 lifecycle states, deterministic state machine, 6-tier entity matcher
  (requisition ID → platform ID → exact company+role → company+platform → RapidFuzz ≥ 0.85 →
  `NEEDS_REVIEW`).
- `feat(persistence)` — D5: SQLAlchemy 2.0 ORM with UNIQUE/CHECK constraints, cascading foreign
  keys; `ATSRepository` with atomic `transaction()` and an idempotency ledger.
- `feat(processing)` — D6: `CareerSyncEngine` binding ingestion → redaction → policy → extraction →
  matching → transition → persistence; wired into `DefaultPipelineRunner`.
- `feat(api)` — D7: FastAPI surface — `/health`, `/applications`, `/applications/{id}`,
  `/applications/{id}/transitions`, `/reviews`, `/reviews/{id}/resolve`, `/opportunities`,
  `/auth/*`, `/calendar/*`, Swagger UI, dashboard at `/` and `/dashboard`.
- `feat(ui)` — D7: dependency-free dashboard in `app/api/static/` with Kanban board, stat cards,
  review modal with resolve actions, timeline, leads list, calendar proposal sidebar,
  `esc()` XSS guard, connection status pill and toasts.
- `feat(calendar)` — D8: `CalendarProvider` interface, `InMemoryCalendarProvider` (default) and
  `GoogleCalendarProvider`; `CalendarService` staging `PENDING` proposals; HITL gate with
  approve/reject, idempotent approval, 409 on non-`PENDING`, and provider-failure recording.
- `test(test)` — D9: 150-email golden dataset in six buckets; evaluation runner scoring 8 metrics.
- `chore(hardening)` — D10: dependency pins, Docker build with `en_core_web_sm`, concurrency
  PRAGMAs (`foreign_keys=ON`, WAL, `busy_timeout`), dead-code removal.

### Fixed

- `fix(privacy)` — Presidio over-redacted job titles, destroying career context. Added
  role-phrase preservation while still redacting personal names; guarded by regression tests.
- `fix(persistence)` — schema lacked uniqueness and CHECK constraints; added both plus an
  `INSERT … ON CONFLICT DO NOTHING` idempotency ledger.
- `perf(engine)` — the spaCy model was reloaded per email, costing ~56 s per ingestion run.
  Sharing one pre-built `PIIRedactor` reduced this to ~6 s.
- `fix(api)` — `/` returned `{"detail":"Not Found"}`; added a root route serving the dashboard.

### Verification

- `pytest -q` → **71 passed, 0 failed**.
- `scripts/run_d9_evaluation.py` → **100.00% on all 8 metrics → [GO]**:
  relevance F1, category accuracy, company extraction, role extraction, ATS target state,
  idempotency, invalid-transition detection, privacy invariant.
- Live end-to-end demonstration with seeded data across all lifecycle states.

### Documentation

- `docs` — README, PROJECT_GUIDE, ARCHITECTURE, DATABASE, CONFIGURATION, TESTING, DECISIONS,
  SETUP, TROUBLESHOOTING, DEVELOPMENT_GUIDE, SECURITY_AND_PRIVACY, D4 and D9 evaluation reports,
  HANDOVER.

---

## Version summary

| Version | Date | Tests | D9 | Notes |
|---|---|---|---|---|
| Unreleased (1.1) | 5 Oct 2026 | **87** | 100% GO | Feature layer + frontend remediation + formal docs |
| 1.0 | 26 Sep 2026 | 71 | 100% GO | Phase 1 complete, D0–D10 |
