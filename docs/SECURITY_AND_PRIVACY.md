# CareerSync — Security & Privacy Specification

This document details the verified security and privacy architecture of **CareerSync**, focusing on local account authentication, secret management, Microsoft Presidio PII redaction, logging safeguards, and data retention policies.

---

## 1. Secrets & Credentials Management

### 1.1 Local Account Credentials
* **Password storage**: `app/auth/account_service.py` salts each password with 16 random bytes and derives a 32-byte key with PBKDF2-HMAC-SHA256 (210,000 iterations). The stored value is `pbkdf2_sha256$<iterations>$<salt>$<hash>`; plaintext passwords are never stored or logged.
* **Session storage**: successful sign-in creates an opaque server-side session (`sess_<uuid4hex>`) held in memory by `SessionManagerImpl`. Only the opaque id is sent to the browser.
* **Failed-login hygiene**: unknown-account attempts still run a dummy password derivation, reducing account enumeration by response timing, and always return the same `Incorrect email or password.` message.

### 1.2 Confidential Files & `.gitignore` Safeguards
The following files contain sensitive authentication or operational data and are strictly excluded from version control via `.gitignore`:
* `.env` — Environment secret overrides.
* `credentials/token.json` (or `GMAIL_TOKEN_FILE`) — optional pre-issued Gmail token for CLI ingestion.
* `careersync.db` — Local SQLite operational database, including hashed account passwords.

---

## 2. Local Account Authentication

### 2.1 Web Sign-In
Web sign-in is account-only: `POST /auth/register` creates an account and `POST /auth/login` verifies an email + password. No external identity provider, OAuth callback, PKCE state, or provider token participates in the browser session.

### 2.2 Account Identity Integrity
* `email` (also returned as `user_id`) is the account key and **read-only**. A user cannot set or change their own identity through the API; `PATCH /auth/me` accepts `display_name` only and ignores any `user_id`/`email` field.
* The display name is the only user-writable identity field, mirrored in the `user_preferences` table.
* Sign-out deletes the server-side session and clears the cookie, so a captured cookie cannot be replayed after logout.

### 2.3 Session Lifecycle
| Control | Default | Environment variable |
|---|---|---|
| Idle timeout | 3600 s | `SESSION_IDLE_TIMEOUT_SECONDS` |
| Absolute lifetime | 604800 s (7 days) | `SESSION_ABSOLUTE_TIMEOUT_SECONDS` |
| Route enforcement | enabled | `AUTH_REQUIRED` |
| Secure cookie flag | disabled (localhost) | `COOKIE_SECURE` |
| Registration | enabled | `REGISTRATION_ENABLED` |
| Minimum password length | 8 | `PASSWORD_MIN_LENGTH` |

* Expired sessions are evicted from the in-memory store on access, so they cannot accumulate.
* The session cookie is `HttpOnly` and `SameSite=Lax`; set `COOKIE_SECURE=true` when serving over HTTPS.
* The cookie uses `Path=/` and `Max-Age` equal to the absolute session timeout.

### 2.4 Route Enforcement
`AUTH_REQUIRED` defaults to **true**: `app.auth.guards.require_session` rejects unauthenticated requests to the data and feature routes with `401`. Set it to `false` only for a deliberate no-sign-in local demo.

`/health`, `/docs`, `/redoc`, `/`, `/login`, `/dashboard`, `/auth/register`, `/auth/login`, `/auth/me` and `/auth/status` remain public by design; identity endpoints must stay reachable so the UI can report sign-in state.

### 2.5 Optional Gmail Ingestion
The CLI ingestion path does not start a browser OAuth flow. `app/ingestion/token_loader.py` reads a pre-issued token file if present; without it, email ingestion is skipped and every dashboard feature remains usable.

> **Limitations.** This is a coarse "is there a live session" gate on a single-user local application. It is not a substitute for per-resource ownership checks, and it provides no multi-tenant isolation. The server must remain bound to loopback.

---

## 3. Presidio PII Privacy Boundary (D2)

CareerSync enforces a mandatory **Privacy-First Invariant**:
> *No raw email body, candidate name, phone number, physical address, or personal email address may be transmitted to external or local LLM inference engines.*

### 3.1 Presidio Analyzer & Anonymizer Implementation
The privacy boundary is implemented in `app/ingestion/redactor.py` using Microsoft Presidio (`PresidioAnalyzer` + `PresidioAnonymizer`):
* **Supported PII Entities Anonymized**:
  - `PERSON` $\rightarrow$ Replaced with `<PERSON>`
  - `EMAIL_ADDRESS` $\rightarrow$ Replaced with `<EMAIL_ADDRESS>`
  - `PHONE_NUMBER` $\rightarrow$ Replaced with `<PHONE_NUMBER>`
  - `LOCATION` $\rightarrow$ Replaced with `<LOCATION>`
  - Custom regex patterns for candidate identifiers.

### 3.2 Fail-Closed Security Boundary
In `app/ingestion/service.py`, redaction is enforced fail-closed:
```python
try:
    redacted_email = self.redactor.redact_email(raw_email)
except Exception as exc:
    raise FailClosedRedactionException(f"Redaction failed: {exc}")
```
If Presidio fails to analyze or anonymize an email payload (e.g. missing language model or runtime exception), the payload is discarded immediately. Unredacted text is never written to disk or sent downstream.

---

## 4. Logging & PII Protection

### Logging Rules
* **No Raw Email Logging**: `main.py` and processing services log operational metadata (Message ID, category, decision audit status, execution duration), but **never log raw email bodies or unscrubbed candidate PII**.
* **Log Level**: Default logging level is set to `INFO`.

---

## 5. Data Retention & Persistence

* **Operational State Retention**: Active applications, opportunities, and state transition records persist indefinitely in the local `careersync.db` SQLite database until manually deleted or reset.
* **Message Ledger Retention**: Message IDs are retained in `processed_messages` to guarantee processing idempotency across continuous polling cycles.

---

## 6. Resume Upload Hardening (Feature Layer)

The `/api/resume/upload` endpoint in [`app/api/features_router.py`](../app/api/features_router.py)
accepts user-supplied files and therefore has its own input-validation boundary.

| Control | Implementation | Behaviour |
|---|---|---|
| **Extension allow-list** | `upload_resume` (line 153) | Only `.pdf`, `.docx`, `.txt`, `.md` are parsed. Anything else returns **400** `Unsupported file type`. |
| **Size limit** | `MAX_RESUME_BYTES = 5 * 1024 * 1024` | Files larger than 5 MiB are rejected before parsing with **413** and an explicit byte count. |
| **Empty payload guard** | `upload_resume` | A zero-byte upload returns **400** rather than an opaque parser error. |
| **Parser isolation** | `_extract_pdf_text`, `_extract_docx_text` | A corrupt or scanned PDF is caught and reported as **400** "could not extract text"; it never reaches application logic. |
| **Optional dependency guard** | `_extract_pdf_text` | If `pypdf` is not installed the endpoint logs a warning and returns a clear error instead of raising `ImportError`. |
| **Upload isolation** | `upload_resume` | Uploads are handled in-memory for the request only and are not written to disk by this endpoint. |

### 6.1 Unparsed binary content

`_extract_resume_text` (line 61) does **not** reject unknown extensions on its own. For a suffix
outside the allow-list it falls back to `content.decode("utf-8", errors="ignore")` and returns that
text if non-empty, otherwise it attempts a DOCX container read. The allow-list is therefore enforced
one level up, in `upload_resume`.

**Known limitation:** the extension check at line 153 is skipped whenever `raw_text` is also
supplied (`... and not raw_text`). A caller that posts an arbitrary file *together with* a `raw_text`
field bypasses the extension gate, and the file bytes are then run through the lossy UTF-8 fallback.
This is harmless for the current single-user local install, but add binary content sniffing
(`python-magic`) if untrusted uploads ever reach this endpoint.

---

## 7. Network Exposure & CORS

| Control | Current State | Risk Assessment |
|---|---|---|
| **CORS policy** | `CORSMiddleware` in [`app/api/app.py`](../app/api/app.py) uses an explicit allow-list (`CORS_ORIGINS`) with `allow_credentials=True` | Local Vite/FastAPI origins by default; set `CORS_ORIGINS` for another deployment origin. |
| **Server bind address** | Local runs use `--host 127.0.0.1` | Safe -- the service is not reachable from other machines. Do not bind `0.0.0.0` without TLS and `COOKIE_SECURE=true`. |
| **Feature route authentication** | `/api/*` requires a live session when `AUTH_REQUIRED=true` (the default) | `401` for anonymous callers. |
| **ATS/calendar route authentication** | `/applications`, `/reviews`, `/opportunities`, `/calendar/*` require a live session when `AUTH_REQUIRED=true` | `401` for anonymous callers. |

### 7.1 Hardening required before network deployment

1. Set `CORS_ORIGINS` to the exact frontend origin; do not widen it to `*` with credentials.
2. Serve over HTTPS and set `COOKIE_SECURE=true`.
3. Keep `REGISTRATION_ENABLED=false` after provisioning accounts.
4. Do not bind to `0.0.0.0` until items 1-3 are complete.

These are tracked as known limitations in [`PROJECT_REPORT.md`](../PROJECT_REPORT.md) and
[`HANDOVER.md`](../HANDOVER.md); they are documented rather than fixed because the current
deployment target is a single-user local install.
