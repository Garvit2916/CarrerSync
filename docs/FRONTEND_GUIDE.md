# CareerSync -- Frontend Guide

| Field | Value |
|---|---|
| **Document ID** | CS-FE-001 |
| **Version** | 1.0 |
| **Last updated** | 5 October 2026 |
| **Framework** | React 19 + Vite 8.3.1 (JavaScript / JSX) |
| **Location** | `frontend/` |
| **Lint** | `oxlint` -- `npm run lint` |
| **Production output** | `frontend/dist/` -- served by FastAPI at `/` and `/dashboard` |
| **Fallback UI** | `app/api/static/` -- dependency-free dashboard |

---

## 1. Purpose and scope

This document explains the CareerSync web dashboard: how it is structured, how it talks to the
backend, how to develop and rebuild it, and which defects were corrected during the integration
and remediation pass. It is written for a developer or reviewer who needs to modify the UI safely.

---

## 2. Delivery model

CareerSync serves **two** dashboards from one FastAPI application:

```text
GET /  and  GET /dashboard
        |
        +- frontend/dist/index.html exists?
        |      |
        |      +-- YES -> React SPA  (primary; /assets/* mounted)
        |      |
        |      +-- NO  -> app/api/static/index.html  (zero-build fallback)
```

Consequences worth internalising:

1. **FastAPI serves the compiled bundle, never the JSX source.** After editing anything under
   `frontend/src`, you must run `npm run build`. Skipping this is the single most common reason a
   UI change appears not to work.
2. **The fallback guarantees a usable UI at all times.** Even with Node.js absent, the API still
   presents a working dashboard.
3. **Same-origin by default in production.** Because FastAPI serves the bundle, the frontend
   calls the API on its own origin and no CORS configuration is required.

---

## 3. Commands

```powershell
cd C:\Users\pc\Downloads\career_sync\career_sync\frontend

npm install        # install dependencies (first time / after package.json changes)
npm run dev        # Vite dev server (hot reload, default http://localhost:5173)
npm run lint       # static analysis via oxlint -- gate: 0 errors
npm run build      # production build into dist/ -- REQUIRED before testing in FastAPI
npm run preview    # serve the production build locally
```

Backend, for the dev-server workflow:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.api.app:app --host 127.0.0.1 --port 8000 --reload
```

### 3.1 Current quality-gate results

| Gate | Result |
|---|---|
| `npm run lint` | **0 errors**, 13 advisory warnings |
| `npm run build` | Succeeds -- 1899 modules / JS 275.48 kB (82.40 kB gzip) / CSS 11.74 kB |

Remaining warnings are benign and intentional: unused `catch` bindings where an error is already
surfaced to the user, and `set-state-in-effect` notices on data-fetch effects (the standard React
pattern for synchronising with an external system).

---

## 4. API base URL resolution

All network access is centralised in `frontend/src/api.js`:

```js
const API_BASE =
  import.meta.env.VITE_API_BASE ??
  (import.meta.env.DEV ? 'http://localhost:8000' : window.location.origin);

export default API_BASE;
```

| Context | Resolved base | Rationale |
|---|---|---|
| Production build served by FastAPI | `window.location.origin` | Same origin -- correct with no configuration |
| Vite dev server | `http://localhost:8000` | Dev server runs on a different port |
| Any environment with `VITE_API_BASE` | that value | Explicit override, e.g. a staging API |

**Rules for contributors**

- Never hard-code a URL in a component. Always `import API_BASE from '../api'`.
- `VITE_API_BASE` is read at **build** time by Vite. Changing it requires a rebuild.
- Vite only exposes variables prefixed with `VITE_` to client code.

---

## 5. Source layout

```text
frontend/
+-- index.html            Document shell; title and meta description
+-- package.json          Dependencies and scripts
+-- vite.config.js        Build configuration
+-- public/               Static assets copied verbatim (favicon)
+-- dist/                 Compiled output -- served by FastAPI (git-ignored)
+-- src/
    +-- main.jsx          React entry point
    +-- App.jsx           Root orchestrator: state, routing, data loading
    +-- App.css           Design system (700 lines)
    +-- index.css         Base/reset styles
    +-- api.js            API base resolution (single source of truth)
    +-- components/
        +-- Sidebar.jsx           Primary navigation
        +-- Header.jsx            Title, search, review bell, avatar
        +-- FilterTabs.jsx        Status filters with live counts; view switch
        +-- TableView.jsx         Dense application table
        +-- KanbanView.jsx        Six-column lifecycle board
        +-- OpportunitiesView.jsx Discovered leads
        +-- CalendarView.jsx      Calendar approval queue
        +-- ResumeManager.jsx     Standalone resume upload panel
        +-- ProfileView.jsx       Candidate profile and pipeline stats
        +-- ResumeRAGModal.jsx    Per-application match score + upload
        +-- AIEmailModal.jsx      AI draft generation
        +-- CreateAppModal.jsx    Manual application entry
        +-- ReviewQueueModal.jsx  Human review of flagged transitions
```

---

## 6. Application state

State is owned by `App.jsx` and passed down as props. No global state library is used -- the state
count is small enough that props are clearer than a store.

| State | Type | Purpose |
|---|---|---|
| `activeTab` | string | Which view is visible (`applications`, `opportunities`, `calendar`, `resume`, `profile`, `ai-draft`) |
| `applications` | array | All applications from `/applications` |
| `opportunities` | array | Leads from `/opportunities` |
| `proposals` | array | Calendar proposals from `/calendar/proposals` |
| `reviewsCount` | number | Drives the sidebar badge and bell badge |
| `scores` | object | Map of `application_id -> match_score`, fetched from the compatibility endpoint |
| `resumeInfo` | object\|null | Metadata about the most recently indexed resume |
| `statusFilter`, `viewMode`, `searchQuery` | string | Table/Kanban presentation state |
| `loading`, `loadingExtras` | boolean | Loading flags |
| `apiError`, `calendarError`, `toast` | string | User-facing messaging |

### 6.1 Data loading flow

```text
mount
 +---> loadAll()
      +---> fetchApplications()   GET /applications
      +---> fetchReviewCount()    GET /reviews
      +---> fetchScores(rows)     GET /api/applications/{id}/compatibility  (parallel)
 +---> on tab change -> lazy-load that tab's data
```

`fetchScores` issues one request per application in parallel and maps `null` for failures, so a
single unavailable score never breaks the table. Scores are colour-coded by band:

| Band | Presentation |
|---|---|
| <= 80 | Green -- `NN% Match` |
| 60-79 | Amber -- `NN% Match` |
| < 60 | Red -- `NN% Match` |
| unavailable | Grey -- `--` |

### 6.2 Refresh triggers

`refreshAll()` re-runs applications, review count and scores. It is invoked after any mutation
(manual creation, review resolution) so the UI never shows stale data.

---

## 7. Views

### 7.1 Applications (`applications`, `ai-draft`)

`FilterTabs` + `TableView` or `KanbanView`.

- **Filters** carry live counts derived from the loaded application list.
- **`CLOSED`** groups `REJECTED`, `WITHDRAWN` and `EXPIRED`.
- **`Needs Review`** filters on `review_status === 'NEEDS_REVIEW'`.
- **Table** columns: requisition reference, role & company, match score, platform & date, status,
  actions.
- **Kanban** columns: Leads, Applied, Assessment, Interview, Offer, Closed -- every lifecycle state
  maps to exactly one column, so nothing can silently disappear.
- Per-row actions: **RAG** (score breakdown), **AI Reply** (draft), **Calendar** (stage a proposal).

### 7.2 Candidate Profile (`profile`)

Pipeline statistics: total applications, items awaiting review, pending calendar approvals,
discovered leads, indexed skill count, plus a per-state distribution bar.

### 7.3 Resume RAG Matcher (`resume`)

`ResumeManager` -- file picker (PDF/DOCX/TXT/MD) or pasted text, with explicit success and error
feedback reporting character count and detected skills.

### 7.4 Calendar HITL (`calendar`)

`CalendarView` -- lists proposals with status, and exposes **Approve** and **Reject** controls.
Approval is the only path that triggers an external calendar write; rejection records a note and
leaves ATS state untouched.

### 7.5 Discovered Leads (`opportunities`)

`OpportunitiesView` -- table of leads with company, role, platform, discovery date and promotion
status.

### 7.6 Review Queue (`review`)

`ReviewQueueModal` -- lists `NEEDS_REVIEW` applications flagged by the deterministic state machine
and offers one-click confirmation of the intended state.

### 7.7 AI Response Generator (`ai-draft`)

Renders the applications table with an explanatory banner; selecting **AI Reply** opens
`AIEmailModal`, where an intent is chosen, a draft is generated, and it can be copied to the
clipboard.

---

## 8. Error and empty-state handling

Every view distinguishes four states, and the UI states honestly rather than substituting sample
data:

| State | Presentation |
|---|---|
| Loading | `Loading applications...` or a skeleton panel |
| API unreachable | Red banner naming the resolved `API_BASE` and the start command, plus a **Retry** button |
| Empty result | Dashed `empty-panel` with a clear message |
| Action failure | Inline `inline-error` banner carrying the server's `detail` message |

> **Design rule adopted during remediation:** never render fabricated data when a request fails.
> The upstream implementation substituted hard-coded sample applications on error, which made an
> API outage look like a working system. That was removed (defect DEF-06).

---

## 9. Design system

`App.css` defines the visual language: a 260 px sidebar, a 72 px header, card radii of 12-16 px,
a primary indigo (`#4F75FF`), and semantic colours for state (blue applied, amber assessment,
green interview, violet offer, red rejected, orange review).

Key classes:

| Class | Use |
|---|---|
| `.sidebar`, `.nav-item`, `.nav-item.active` | Navigation |
| `.top-header`, `.search-box`, `.icon-btn` | Header |
| `.filter-section`, `.filter-tab`, `.filter-count` | Filters |
| `.table-card-wrapper`, `.custom-table`, `.table-body-row` | Table |
| `.status-pill` + `.applied/.assessment/.interview/.offer/.rejected/.review` | State badges |
| `.modal-backdrop`, `.modal-card`, `.modal-header` | Modals |
| `.error-banner`, `.info-banner`, `.toast-banner` | Messaging |
| `.empty-panel`, `.inline-error` | Empty and error states |
| `.panel-card`, `.panel-actions` | Card lists |
| `.avatar-initials` | Offline-safe avatar |
| `.animate-fade-in` | View transition |

Accessibility and safety details:

- Status is never conveyed by colour alone -- every pill carries a text label.
- The offline avatar uses local initials; no external image request is made.
- All user-controlled strings are rendered through React's JSX escaping (the vanilla fallback
  dashboard additionally uses an `esc()` helper).

---

## 10. Defects corrected in this frontend

Recorded for traceability; the full table with root causes is in `PROJECT_REPORT.md` Section9.

| ID | Defect | Fix |
|---|---|---|
| DEF-01 | Sidebar options all rendered the same view | Implemented real tab routing for seven destinations |
| DEF-02 | No file input existed for resume upload | Added file pickers to `ResumeManager` and `ResumeRAGModal` |
| DEF-04 | Hard-coded "88% Match" everywhere | Live per-application scores with banded colours |
| DEF-05 | Read non-existent `requisition_id` | Corrected to `application_ref_id` |
| DEF-06 | Fake data masked API outages | Honest error banner with Retry |
| DEF-07 | Failures only logged to console | Inline error banners showing server `detail` |
| DEF-08 | Filters omitted states | `CLOSED` groups three states; added `Needs Review`; live counts |
| DEF-09 | Kanban missing a column | Six columns covering every state |
| DEF-10 | Bell was inert | Opens the review queue with a live badge |
| DEF-11 | Avatar loaded from Unsplash | Local initials badge |
| DEF-12 | Candidate Profile did nothing | New `ProfileView`, wired to navigation |
| DEF-13 | Page title read "frontend" | Correct title and meta description |
| DEF-14 | Duplicate `border` style key | Removed |
| DEF-15 | `Date.now()` called during render | Explicit "--" fallback |
| DEF-16 | `decline` drafts dropped candidate notes | Notes appended in all intents (backend) |

---

## 11. Adding a new view -- checklist

1. Create `frontend/src/components/<Name>View.jsx`; keep it presentational, receiving data via props.
2. Import `API_BASE` from `../api` if it fetches. Never hard-code a URL.
3. Add the navigation entry in `Sidebar.jsx` and the render branch in `App.jsx`.
4. Extend `Header.jsx` page titles so the heading matches the tab.
5. Add any new CSS classes to the "Design system" section of `App.css`.
6. Run `npm run lint` -- must report 0 errors.
7. Run `npm run build` -- required for the change to appear when served by FastAPI.
8. If you added an endpoint, document it in `docs/API_REFERENCE.md` and add a test in
   `tests/test_features_api.py`.

---

## 12. Testing the frontend

There is no JavaScript unit-test harness; quality is enforced by:

1. `npm run lint` -- 0 errors.
2. `npm run build` -- must succeed.
3. Manual verification against the live API on `http://127.0.0.1:8099`.

Recommended manual regression pass after any UI change:

| Check | Expected |
|---|---|
| Load `/` | Dashboard renders with real data |
| Stop the API, reload | Red banner with Retry; **no fake data** |
| Click every sidebar item | Each shows a distinct view |
| Switch Table -> Kanban | Both render all applications |
| Apply each filter | Counts match the visible rows |
| Upload a PDF resume | Success message with character count and skills |
| Upload a `.exe` | Clear "unsupported file type" error |
| Open a match score | Score and skill gaps shown; no "88%" placeholder |
| Stage then approve a proposal | Status becomes `CREATED` |
| Reject a proposal | Status becomes `REJECTED`; ATS state unchanged |

> Adding Vitest with React Testing Library is listed as a recommended next step in
> `PROJECT_REPORT.md` Section17.1.
