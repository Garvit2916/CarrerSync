# CareerSync -- API Reference

| Field | Value |
|---|---|
| **Document ID** | CS-API-001 |
| **Version** | 1.0 |
| **Last updated** | 5 October 2026 |
| **Base URL (local)** | `http://127.0.0.1:8099` |
| **OpenAPI schema** | `GET /openapi.json` |
| **Interactive docs** | `/docs` (Swagger UI) / `/redoc` (ReDoc) |
| **Total routes** | 23 application endpoints (21 JSON operations in OpenAPI + `/` and `/dashboard`), plus 4 built-in docs routes and 2 static mounts |

---

## 1. Conventions

### 1.1 Authentication

CareerSync uses **local email + password accounts**. Users open the public landing page (`/`),
sign in or register at `/login`, and the API issues a server-side session in an `HttpOnly`,
`SameSite=Lax` `session_id` cookie. No external OAuth/identity provider is contacted for web login.

`AUTH_REQUIRED` defaults to `true`, so data and feature routes require a valid session; see
[section 6.3](#63-session-enforcement). `GET /auth/me` and `GET /auth/status` always remain
reachable so the UI can bootstrap identity state. Set `AUTH_REQUIRED=false` for a no-sign-in local
demo.

Passwords are salted and hashed with PBKDF2-HMAC-SHA256. Sessions live in the server process and
are evicted on logout or expiry. The optional Gmail ingestion CLI consumes a pre-issued token file
and is unrelated to dashboard authentication.

### 1.2 Content types

| Purpose | Content type |
|---|---|
| JSON request/response | `application/json` |
| Resume upload | `multipart/form-data` |
| Dashboard | `text/html` |

### 1.3 Identifier formats

| Entity | Format | Example |
|---|---|---|
| Application | `app-` + 12 hex chars | `app-c44d0c3fb9c5` |
| Opportunity | `opp-` + 12 hex chars | `opp-9f2b1c8a44d1` |
| State transition | `txn-` + 12 hex chars | `txn-31a7c0e9b2f5` |
| Calendar proposal | `cal-` + 12 hex chars | `cal-d2428933f064` |

> **Important -- which application id goes in the path.**
> Every `{application_id}` path parameter takes the **internal `id`** field (format `app-...`).
> It does **not** take `application_ref_id` (the requisition ID, e.g. `REQ-DOC-2`).
> Passing `application_ref_id` returns **404 Application not found**, because that value is a
> human-facing requisition label rather than a primary key.
>
> ```
> GET /api/applications/REQ-DOC-2/compatibility   -> 404  (wrong)
> GET /api/applications/app-37b0d2326de6/compatibility -> 200  (correct)
> ```
>
> `POST /api/applications/create` is the one exception: it accepts `requisition_id` in the **body**,
> and the response contains both `id` and `application_ref_id`. Use `id` from that response for all
> follow-up calls.
>
> `application_ref_id` is used for **display and search only** -- the dashboard's Req ID column and
> its search filter both read that field.

### 1.4 Status codes

| Code | Meaning here |
|---|---|
| 200 | Success |
| 201 | Resource created (calendar proposal staging) |
| 400 | Invalid input -- empty resume, unsupported file type, unextractable PDF |
| 404 | Unknown application, review or proposal |
| 409 | Illegal state transition for the requested action |
| 413 | Upload exceeds the 5 MiB resume limit |
| 422 | Pydantic request validation failed |
| 502 | External calendar provider failed during approval |

---

## 2. System endpoints

### `GET /health`

Liveness probe.

```json
{ "status": "ok", "service": "careersync" }
```

### `GET /` and `GET /dashboard`

Serve the dashboard. Returns the compiled React application
(`frontend/dist/index.html`) when it exists, otherwise the dependency-free dashboard in
`app/api/static/index.html`. Both routes are excluded from the OpenAPI schema.

### `GET /docs`, `GET /redoc`, `GET /openapi.json`

Generated API documentation.

---

## 3. Applications

### `GET /applications`

Returns applications in the active matching pool.

**Response -- `Application[]`**

| Field | Type | Notes |
|---|---|---|
| `id` | string | `app-...` |
| `opportunity_id` | string? | Set when promoted from a lead |
| `company_name` | string | |
| `job_title` | string | |
| `platform` | string? | Default `"Unknown"` |
| `application_ref_id` | string? | **Requisition ID.** This is the field the dashboard displays -- *not* `requisition_id` |
| `current_state` | enum | `DISCOVERED` / `INTERESTED` / `APPLIED` / `ASSESSMENT` / `INTERVIEW` / `OFFER_SELECTED` / `REJECTED` / `WITHDRAWN` / `EXPIRED` |
| `review_status` | enum | `CONFIRMED` / `NEEDS_REVIEW` / `REJECTED` |
| `created_at` | datetime | |
| `updated_at` | datetime | |

### `GET /applications/{application_id}`

Single application. **404** if unknown.

### `GET /applications/{application_id}/transitions`

Append-only audit trail, oldest first. **404** if the application is unknown.

**Response -- `StateTransitionRecord[]`**

| Field | Type | Notes |
|---|---|---|
| `id` | string | `txn-...` |
| `application_id` | string | |
| `previous_state` | enum | |
| `new_state` | enum | |
| `triggering_message_id` | string | Source email that prompted the change |
| `evidence` | object | `source_message_id`, `company_name`, `job_title`, `platform`, `application_id`, `deadline`, `snippet` |
| `review_status` | enum | `NEEDS_REVIEW` when a human confirmed this |
| `reasoning` | string | Explanation of why the transition was applied |
| `timestamp` | datetime | |

### `GET /opportunities`

Discovered leads that have not yet been promoted to applications.

**Response -- `Opportunity[]`**

| Field | Type |
|---|---|
| `id` | string (`opp-...`) |
| `company_name` | string |
| `job_title` | string |
| `platform` | string? |
| `source_email_id` | string |
| `discovered_at` | datetime |
| `is_promoted` | boolean |

---

## 4. Human review queue

### `GET /reviews`

Returns applications whose `review_status` is `NEEDS_REVIEW` -- events the deterministic state
machine refused to apply, such as a rejection followed by an interview invitation.

### `POST /reviews/{application_id}/resolve`

Records a human decision. The write is executed inside `repo.transaction()`, so it is atomic.

**Request**

```json
{
  "confirmed_state": "INTERVIEW",
  "note": "Company confirmed the rejection was sent in error."
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `confirmed_state` | lifecycle enum | Yes | The state the human confirms |
| `note` | string | No | Reviewer note, stored in the audit trail |

**Response** -- the updated `Application`. **404** if the application is unknown.

---

## 5. Calendar -- human-in-the-loop

> **Safety contract.** Staging a proposal never writes to an external provider. A proposal is
> persisted as `PENDING`; the external write happens only on `approve`. Rejection and provider
> failure never modify ATS state.

### `GET /calendar/proposals`

Query parameter: `status` -- optional filter (`PENDING`, `CREATED`, `REJECTED`, `FAILED`).

**Response -- `CalendarEventProposal[]`**

| Field | Type | Notes |
|---|---|---|
| `id` | string | `cal-...` |
| `application_id` | string | Owning application |
| `event_type` | enum | `INTERVIEW` / `ASSESSMENT_DEADLINE` / `OFFER_DEADLINE` / `FOLLOW_UP` |
| `title` | string | |
| `description` | string | |
| `start_at` | datetime | Defaults to +1 day |
| `end_at` | datetime | Derived from duration |
| `status` | enum | `PENDING` / `CREATED` / `REJECTED` / `FAILED` |
| `provider` | string? | e.g. `memory`, `google` |
| `provider_event_id` | string? | Set once the external event exists |
| `created_at` | datetime | |
| `decided_at` | datetime? | Set on approve/reject |
| `note` | string | Decision note |

### `POST /applications/{application_id}/calendar/propose`

Stages a proposal. **201 Created** on success, **404** if the application is unknown.

**Request**

| Field | Type | Default | Notes |
|---|---|---|---|
| `event_type` | enum? | derived from state | Override the automatic type |
| `start_at` | datetime? | +1 day | UTC |
| `duration_minutes` | int | `45` | Range 5-480 |
| `title` | string? | derived | |
| `description` | string? | derived | |

**Automatic event type from lifecycle state**

| Application state | Event type |
|---|---|
| `INTERVIEW` | Interview |
| `ASSESSMENT` | Assessment Deadline |
| `OFFER_SELECTED` | Offer Deadline |
| anything else | Follow-up |

### `POST /calendar/proposals/{proposal_id}/approve`

Performs the external write.

| Outcome | Status |
|---|---|
| Approved and event created | `200` with `status: CREATED` |
| Already approved | `200` -- **idempotent**, no duplicate event |
| Proposal not `PENDING` | `409` |
| Proposal unknown | `404` |
| External provider failure | `502` with `status: FAILED` |

### `POST /calendar/proposals/{proposal_id}/reject`

**Request** (optional body)

```json
{ "note": "Interview already handled by phone." }
```

`200` with `status: REJECTED`. `409` if the proposal is not `PENDING`; `404` if unknown.
**ATS state is not modified.**

---

## 6. Authentication and account identity

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/register` | Create a local account and start a session (`201`) |
| `POST` | `/auth/login` | Sign in with email + password and receive a session cookie |
| `POST` | `/auth/logout` | Delete the server session and clear the cookie |
| `GET` | `/auth/status` | Report whether the session is authenticated |
| `GET` | `/auth/me` | Return the current account identity and editable display name |
| `PATCH` | `/auth/me` | Update the display name (requires a session) |

### 6.1 `POST /auth/register`

```json
{
  "email": "atiksh.ghildiyal@example.com",
  "password": "correct horse battery",
  "display_name": "Atiksh Ghildiyal"
}
```

`201` with an authenticated `AccountProfile`. `409` when the email already exists, `403` when
`REGISTRATION_ENABLED=false`, `400` when the password is below `PASSWORD_MIN_LENGTH`, and `422`
for an invalid email or an absent/short password field.

### 6.2 `POST /auth/login`

```json
{ "email": "atiksh.ghildiyal@example.com", "password": "correct horse battery" }
```

`200` with an authenticated profile and a `Set-Cookie: session_id=...; HttpOnly; SameSite=Lax`.
Unknown accounts and wrong passwords both return `401` with `Incorrect email or password.`

### 6.3 `GET /auth/me`

Always returns an identity, so the dashboard can render an account control even
while signed out.

```json
{
  "is_authenticated": true,
  "user_id": "atiksh.ghildiyal@example.com",
  "display_name": "Atiksh Ghildiyal",
  "email": "atiksh.ghildiyal@example.com",
  "provider": "local",
  "auth_required": true
}
```

When signed out, `is_authenticated` is `false`, `email` is `null`, `user_id` is empty,
and `provider` is `local`.

| Field | Notes |
|---|---|
| `user_id` | The authenticated account email. Read-only. |
| `display_name` | Editable. Mirrored into the `user_preferences` table. |
| `auth_required` | Mirrors `AUTH_REQUIRED`, so the UI can explain why routes are locked. |

### 6.4 `PATCH /auth/me`

```json
{ "display_name": "Atiksh Ghildiyal" }
```

Requires a live session (`401` otherwise). Only `display_name` is writable (`1-120` characters,
non-blank; blank values return `422`). Any attempt to send `user_id` or `email` is ignored: the
identity is the account email and is not user-writable. Returns the updated `AccountProfile`.

### 6.5 Session enforcement

`AUTH_REQUIRED` defaults to `true`; set it to `false` for a no-sign-in local demo.

| Route group | Behaviour |
|---|---|
| `/applications`, `/reviews`, `/opportunities`, `/calendar/*` | `401` when unauthenticated and `AUTH_REQUIRED=true` |
| `/api/*` (feature layer) | Same |
| `/health`, `/docs`, `/redoc`, `/`, `/login`, `/dashboard` | Always public |
| `/auth/me`, `/auth/status`, `/auth/register`, `/auth/login` | Always public (identity bootstrap) |

Sessions expire after `SESSION_IDLE_TIMEOUT_SECONDS` (default 3600) of
inactivity or `SESSION_ABSOLUTE_TIMEOUT_SECONDS` (default 604800) total.

---

## 7. Feature layer -- `/api` prefix

Mounted from `app/api/features_router.py`.

### `POST /api/resume/upload`

Uploads and indexes a candidate resume for match scoring.

**Content type:** `multipart/form-data`

| Part | Type | Required | Notes |
|---|---|---|---|
| `file` | binary | One of | `.pdf`, `.docx`, `.txt`, `.md` |
| `raw_text` | text | One of | Pasted resume text or skills list |

**Processing by extension**

| Extension | Method | Library |
|---|---|---|
| `.pdf` | Text extraction per page | `pypdf` |
| `.docx` | Reads `word/document.xml` from the OOXML zip, converts paragraph breaks, strips markup, unescapes entities | standard library |
| `.txt`, `.md` | UTF-8 decode with byte replacement | standard library |
| unknown | UTF-8 decode, then DOCX container fallback | standard library |

**Limits and errors**

| Condition | Status | Detail |
|---|---|---|
| No content | 400 | `No resume content provided.` |
| Unsupported extension (and no `raw_text`) | 400 | `Unsupported file type '...'` |
| PDF/DOCX yields no text (e.g. a scan) | 400 | `Could not extract text from the uploaded file...` |
| Larger than 5 MiB | 413 | `Resume is too large (... bytes). Limit is 5242880 bytes.` |

**Response**

```json
{
  "status": "success",
  "character_count": 1186,
  "extracted_skills": ["ai", "fastapi", "pytest", "python", "sql"],
  "message": "Resume successfully parsed and indexed for RAG matching."
}
```

> The indexed text is held in process memory. Restarting the API clears it, at which point the
> built-in sample profile is used until a new resume is uploaded.

### `GET /api/applications/{application_id}/compatibility`

Scores the indexed resume against an application.

**Scoring method**

1. Required skills are inferred by matching the job title and company name against
   `SKILL_TAXONOMY`.
2. If nothing matches, the default requirement set is
   `{python, react, sql, git, rest api}`.
3. `score = round((matching / required) * 60 + 35)`, clamped to **40-98**.
4. Category: `<= 80` Strong Match / `<= 60` Moderate Match / otherwise Potential Skills Gap.

**Response**

```json
{
  "application_id": "app-c44d0c3fb9c5",
  "company_name": "Doc Verification Co",
  "job_title": "Senior Python Backend Engineer",
  "match_score": 95,
  "match_category": "Strong Match",
  "matching_skills": ["python"],
  "missing_skills": [],
  "summary_analysis": "Candidate profile matches 1 out of 1 key requirements for the Senior Python Backend Engineer role at Doc Verification Co."
}
```

**404** if the application is unknown.

### `POST /api/applications/{application_id}/draft-response`

Generates a candidate email draft.

**Request**

| Field | Type | Default | Notes |
|---|---|---|---|
| `intent` | string | `interview_confirm` | See table below |
| `custom_notes` | string? | `""` | Appended to the body in every intent |

| Intent | Subject produced |
|---|---|
| `interview_confirm` | `Re: Interview Confirmation -- {role} at {company}` |
| `reschedule` | `Re: Interview Reschedule Request -- {role} at {company}` |
| `follow_up` | `Status Inquiry -- Application for {role} at {company}` |
| `salary_inquiry` | `Re: {role} Offer Details & Discussion -- {company}` |
| any other value | Treated as `decline` -> `Re: Application Update -- {role} at {company}` |

**Response**

```json
{
  "application_id": "app-c44d0c3fb9c5",
  "company_name": "Doc Verification Co",
  "job_title": "Senior Python Backend Engineer",
  "subject": "Re: Interview Confirmation -- Senior Python Backend Engineer at Doc Verification Co",
  "draft_body": "Dear Hiring Team at Doc Verification Co,\n\n...",
  "intent": "interview_confirm"
}
```

**404** if the application is unknown.

### `POST /api/applications/create`

Idempotent manual application entry.

**Request**

| Field | Type | Required | Default |
|---|---|---|---|
| `company_name` | string | Yes | -- |
| `job_title` | string | Yes | -- |
| `requisition_id` | string? | No | `null` |
| `platform` | string? | No | `Manual Entry` |
| `initial_state` | lifecycle enum | No | `APPLIED` |

**Behaviour**

1. Wrapped in `repo.transaction()` -- atomic.
2. Resolved by `ATSRepository.get_or_create_application()`:
   existing match by `requisition_id` -> else by normalised `company_name` + `job_title` ->
   else create.
3. Submitting the same payload twice returns the **same application id**.

**Response** -- the created or matched `Application`.

### `GET /api/apply-links`

Resolves official company career-page URLs for one or more employers.

| Query parameter | Type | Required | Notes |
|---|---|---|---|
| `companies` | string | No | Comma-separated company names; duplicates are removed and input order is preserved |

```json
[
  {
    "company": "Google",
    "url": "https://www.google.com/about/careers/applications/jobs/results/",
    "source": "official-careers",
    "is_direct": true
  },
  {
    "company": "Infosys",
    "url": "https://www.infosys.com/careers.html",
    "source": "official-careers",
    "is_direct": true
  }
]
```

### `GET /api/apply-links/{company_name}`

Resolves one company. Matching is case- and punctuation-insensitive and understands aliases
(for example `Tata Consultancy Services` -> TCS, `Facebook` -> Meta). Unknown companies receive a
Google search fallback with `source: "search-fallback"` and `is_direct: false`.

`/applications` and `/opportunities` responses are enriched at read time with `apply_url` and
`apply_source`, so every row can render a direct Apply action without persisting a stale job-board
URL.

---

## 8. Worked example -- complete feature round trip

```powershell
$base = "http://127.0.0.1:8099"

# 1. Create an application
$app = Invoke-RestMethod "$base/api/applications/create" -Method Post `
  -ContentType "application/json" `
  -Body '{"company_name":"TCS","job_title":"Senior Python Backend Engineer","requisition_id":"REQ-1"}'

# 2. Upload a resume (file or pasted text)
curl.exe -X POST "$base/api/resume/upload" -F "file=@C:\path\cv.pdf;type=application/pdf"
#    ...or
Invoke-RestMethod "$base/api/resume/upload" -Method Post `
  -Body @{ raw_text = "Python FastAPI Docker SQL engineer" }

# 3. Score the fit
Invoke-RestMethod "$base/api/applications/$($app.id)/compatibility"

# 4. Draft a reply
Invoke-RestMethod "$base/api/applications/$($app.id)/draft-response" -Method Post `
  -ContentType "application/json" -Body '{"intent":"interview_confirm"}'

# 5. Stage a calendar proposal, then approve it explicitly
Invoke-RestMethod "$base/applications/$($app.id)/calendar/propose" -Method Post `
  -ContentType "application/json" -Body '{"duration_minutes":45}'
Invoke-RestMethod "$base/calendar/proposals/cal-XXXX/approve" -Method Post -Body '{}'
```

---

## 9. Error handling conventions

- All errors return FastAPI's standard envelope: `{"detail": "<human readable message>"}`.
- The frontend surfaces `detail` directly to the user in inline error banners rather than
  logging silently -- a defect corrected during the remediation pass (DEF-07).
- `502` is reserved for genuine upstream provider failures so that a Google Calendar outage is
  never confused with a client mistake.
