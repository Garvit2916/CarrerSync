# CareerSync — System Configuration Reference

This document provides a comprehensive reference for all configuration parameters, environment variables, YAML policy rules, and runtime command-line flags in **CareerSync**.

---

## 1. Environment Variable Reference

The system loads environment settings via `python-dotenv` or system environment variables:

| Environment Variable | Required? | Default Value | Purpose | Consumption Source |
|---|---|---|---|---|
| `DATABASE_URL` | No | `sqlite:///careersync.db` | Connection string for SQLAlchemy ORM persistence database. | [`app/infrastructure/persistence/database.py`](../app/infrastructure/persistence/database.py) |
| `OLLAMA_BASE_URL` | No | `http://localhost:11434` | Base HTTP endpoint for the local Ollama LLM provider. | [`app/ai/providers/ollama.py`](../app/ai/providers/ollama.py) |
| `OLLAMA_MODEL` | No | `llama3.1:8b` | Ollama model identifier used for entity extraction prompts. | [`app/ai/providers/ollama.py`](../app/ai/providers/ollama.py) |
| `CALENDAR_PROVIDER` | No | `memory` | Calendar backend: `memory` (in-process, no external writes) or `google` (Google Calendar v3). | [`app/api/app.py`](../app/api/app.py) |
| `AUTH_REQUIRED` | No | `true` | When `true`, data and feature routes require a live local-account session cookie (`401` otherwise). | [`app/auth/guards.py`](../app/auth/guards.py) |
| `REGISTRATION_ENABLED` | No | `true` | Allows new local accounts to be created from `/login`. Set to `false` after provisioning. | [`app/auth/routes.py`](../app/auth/routes.py) |
| `PASSWORD_MIN_LENGTH` | No | `8` | Minimum accepted password length for new accounts (floor: 6). | [`app/infrastructure/config/auth_config.py`](../app/infrastructure/config/auth_config.py) |
| `SESSION_IDLE_TIMEOUT_SECONDS` | No | `3600` | Idle timeout before a session is evicted. | [`app/auth/session_manager.py`](../app/auth/session_manager.py) |
| `SESSION_ABSOLUTE_TIMEOUT_SECONDS` | No | `604800` | Maximum session lifetime regardless of activity. | [`app/auth/session_manager.py`](../app/auth/session_manager.py) |
| `COOKIE_SECURE` | No | `false` | Adds the `Secure` flag to the session cookie. Set to `true` behind HTTPS. | [`app/auth/routes.py`](../app/auth/routes.py) |
| `CORS_ORIGINS` | No | local Vite/FastAPI origins | Comma-separated browser origins allowed to call the API with credentials. | [`app/api/app.py`](../app/api/app.py) |
| `GMAIL_TOKEN_FILE` | No | `credentials/token.json` | Optional pre-issued Gmail token file used only by the ingestion CLI. | [`app/ingestion/token_loader.py`](../app/ingestion/token_loader.py) |

> **Note:** web sign-in is account-only. The legacy Google OAuth variables
> (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_CLIENT_SECRETS_FILE`,
> `OAUTH_REDIRECT_URI`, `OAUTH_SCOPES`, `OAUTH_STATE_TTL_SECONDS`) are no longer read for
> dashboard authentication. Gmail ingestion, when enabled for the CLI, reads an already-issued
> token file instead of starting an OAuth browser flow.

### 1.1 Frontend Environment Variable

The React/Vite dashboard resolves its API base URL at runtime through a single module
([`frontend/src/api.js`](../frontend/src/api.js)). Vite inlines `VITE_*` variables at **build
time**, so changing it requires `npm run build`.

| Environment Variable | Required? | Default Value | Purpose | Consumption Source |
|---|---|---|---|---|
| `VITE_API_BASE` | No | See resolution order below | Base URL the dashboard calls for all `/api`, `/applications`, `/reviews`, and `/calendar` traffic. | [`frontend/src/api.js`](../frontend/src/api.js) |

Resolution order in `frontend/src/api.js`:

```js
export const API_BASE =
  import.meta.env.VITE_API_BASE ??
  (import.meta.env.DEV ? '' : window.location.origin);
```

1. `VITE_API_BASE` if set at build time (empty string forces same-origin relative calls).
2. Same-origin relative paths when running `npm run dev`; Vite proxies API traffic to
   `http://127.0.0.1:8000`, keeping the session cookie first-party.
3. `window.location.origin` in a production build served by FastAPI -- the correct default for
   single-origin local use, and it needs no configuration.

### 1.2 Local Account Authentication
Sign-in is email + password against the `user_accounts` table. Passwords are salted and derived
with PBKDF2-HMAC-SHA256 (210,000 iterations). A successful login creates a server-side session and
sets an `HttpOnly`, `SameSite=Lax` `session_id` cookie; logout deletes both the server session and
the cookie. No external identity provider is contacted for web login.

### 1.3 Authentication Tiers
| Mode | Trigger | Behaviour |
|---|---|---|
| Enforced (default) | `AUTH_REQUIRED=true` | Data and feature routes return `401` without a live local-account session cookie. Landing, `/login`, `/health`, and `/auth/*` remain reachable. |
| Open demo | `AUTH_REQUIRED=false` | Routes are reachable without signing in; useful for a local demo. Account endpoints still work. |
| Registration locked | `REGISTRATION_ENABLED=false` | `/auth/register` returns `403`; existing accounts can still sign in. |

---

## 2. Policy Rules YAML Reference (`app/config/policy_rules.yaml`)

CareerSync uses declarative YAML configuration (`app/config/policy_rules.yaml`) to govern rule-based email pre-filtering, taxonomy mapping, and label prefixes.

### 2.1 Taxonomy Configuration

```yaml
taxonomy:
  folders:
    LEADS: "Career/Leads"
    APPLICATIONS: "Career/Applications"
    ASSESSMENTS: "Career/Assessments"
    INTERVIEWS: "Career/Interviews"
    OFFERS: "Career/Offers"
    REJECTIONS: "Career/Rejections"
    ARCHIVE: "Career/Archive"

  vendors:
    INDEED: "Indeed"
    UNSTOP: "Unstop"
    LINKEDIN: "LinkedIn"
    GLASSDOOR: "Glassdoor"
    GREENHOUSE: "Greenhouse"
    LEVER: "Lever"

  categories:
    JOB_OPPORTUNITY: "Job Opportunity"
    ONLINE_ASSESSMENT: "Online Assessment"
    INTERVIEW_INVITE: "Interview Invite"
    JOB_OFFER: "Job Offer"
    REJECTION: "Rejection"

  label_prefixes:
    priority: "Priority"
    importance: "Importance"
    vendor: "Platform"
    project: "Project"
    category: "Category"
```

### 2.2 Rule Rules Matrix

| Rule ID | Name | Conditions | Target Actions |
|---|---|---|---|
| `RULE-PLATFORM-INDEED` | Identify Indeed Communication | `sender_domain: indeed.com, indeedemail.com` | `vendor: INDEED` |
| `RULE-PLATFORM-UNSTOP` | Identify Unstop Communication | `sender_domain: unstop.com` | `vendor: UNSTOP` |
| `RULE-PLATFORM-LINKEDIN` | Identify LinkedIn Jobs | `sender_domain: linkedin.com, lnkd.in` | `vendor: LINKEDIN` |
| `RULE-PLATFORM-GLASSDOOR` | Identify Glassdoor | `sender_domain: glassdoor.com` | `vendor: GLASSDOOR` |
| `RULE-PLATFORM-GREENHOUSE` | Identify Greenhouse ATS | `sender_domain: greenhouse.io, greenhouse.com` | `vendor: GREENHOUSE` |
| `RULE-PLATFORM-LEVER` | Identify Lever ATS | `sender_domain: lever.co, jobs.lever.co` | `vendor: LEVER` |
| `RULE-CAT-REJECTION-SUBJECT` | Detect Rejections (subject) | `subject_contains: regret to inform, not selected, unfortunately, not moving forward, update on your application, application status` | `folder: REJECTIONS`, `category: REJECTION`, `priority: LOW`, `flag: false` |
| `RULE-CAT-REJECTION-BODY` | Detect Rejections (body) | `body_contains: unfortunate, other candidates, not match, no longer under consideration` | `folder: REJECTIONS`, `category: REJECTION`, `priority: LOW`, `flag: false` |
| `RULE-CAT-ASSESSMENT` | Detect Coding Tests | `subject_contains: assessment, coding test, online test, hackerrank, codility, glider, test link, take home` | `folder: ASSESSMENTS`, `category: ONLINE_ASSESSMENT`, `priority: HIGH`, `flag: true` |
| `RULE-CAT-INTERVIEW` | Detect Interviews | `subject_contains: interview, schedule, zoom, discussion, availability, recruiter screen` | `folder: INTERVIEWS`, `category: INTERVIEW_INVITE`, `priority: HIGH`, `flag: true` |
| `RULE-CAT-OFFER` | Detect Job Offers | `subject_contains: offer letter, your offer, congratulations, compensation, joining details, offer`<br/>`body_contains: offer letter, compensation, salary, joining date, we are pleased to offer` | `folder: OFFERS`, `category: JOB_OFFER`, `priority: URGENT`, `flag: true`, `is_override_allowed: false` |
| `RULE-NON-CAREER` | Archive Marketing / Digests | `subject_contains: unsubscribe, newsletter, promotional, weekly digest, product update`<br/>`body_contains: unsubscribe, promo code, 20% off, referral code` | `folder: ARCHIVE`, `categories: []`, `is_override_allowed: false` |

---

## 3. Command-Line Arguments (`main.py`)

The application entrypoint (`main.py`) accepts the following CLI flags:

| Flag | Type | Default | Purpose |
|---|---|---|---|
| `--live` | boolean flag | `False` | Enables live execution mode (applies real Gmail label mutations and database updates). |
| `--limit` | integer | `5` | Specifies maximum number of emails processed per batch/cycle. |
| `--daemon` | boolean flag | `False` | Runs continuous background polling service until SIGINT/SIGTERM. |
