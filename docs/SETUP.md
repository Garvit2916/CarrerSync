# CareerSync — Reproducible Local & Docker Setup Guide

This guide provides verified, step-by-step instructions for setting up and running **CareerSync** locally and in a Docker container environment.

---

## 1. System Requirements & Prerequisites

Before setting up CareerSync, verify that your environment meets the following requirements:

* **Operating System**: Windows 10/11, macOS, or Linux
* **Python**: Python 3.12 or higher (`python --version`)
* **Git**: Installed (`git --version`)
* **Ollama**: Installed and running locally (Download from [ollama.ai](https://ollama.ai))
* **Docker** *(Optional)*: Docker Desktop installed for containerized execution

---

## 2. Step-by-Step Local Setup

### Step 1: Clone Repository
```bash
git clone <repository-url>
cd careersync
```

### Step 2: Create Python Virtual Environment
```bash
# Create virtual environment named 'venv'
python -m venv venv

# Activate on Windows (PowerShell / CMD):
venv\Scripts\activate

# Activate on macOS / Linux:
# source venv/bin/activate
```

### Step 3: Install Dependencies
```bash
# Upgrade pip
python -m pip install --upgrade pip

# Install project dependencies
pip install -r requirements.txt

# Download mandatory spaCy language model for Presidio PII Redactor
python -m spacy download en_core_web_sm
```

### Step 4: Environment Configuration
Copy `.env.example` to create `.env`:
```bash
cp .env.example .env
```

Verify contents of `.env`:
```ini
DATABASE_URL=sqlite:///careersync.db
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
# ENCRYPTION_KEY=
```

---

## 3. Local LLM Setup (Ollama)

CareerSync requires a running Ollama server for AI entity extraction (D3):

1. **Start Ollama Service**:
   Ensure the Ollama application is active and running on `http://localhost:11434`.

2. **Pull Required Model**:
   ```bash
   ollama pull llama3.1:8b
   ```
   *(Alternatively, `ollama pull llama3.2` can be used if configured in `.env`)*

3. **Verify Ollama Endpoint**:
   ```bash
   curl http://localhost:11434/api/tags
   ```

---

## 4. Local Account & Optional Google OAuth Setup

### 4.1 Web sign-in (required for the dashboard)

The dashboard uses local email + password accounts. No Google Cloud project or OAuth client
is needed to sign in, track applications, or use the demo Gmail sync.

1. Start the API (see 5.5) and open `http://127.0.0.1:8000/login`.
2. Choose **Create account**, enter an email, a password of at least `PASSWORD_MIN_LENGTH`
   characters (default 8), and an optional display name.
3. You are signed in and redirected to the dashboard.

Registration can be locked after provisioning by setting `REGISTRATION_ENABLED=false`.
`AUTH_REQUIRED` defaults to `true`; set it to `false` only for a deliberate no-sign-in demo.

### Dashboard data and existing CLI records

Each signed-in account has a workspace under `credentials/workspaces/` by default.
The workspace contains applications, leads, reviews, calendar proposals, and the
current resume. `CAREERSYNC_WORKSPACE_DIR` changes where those databases are stored.

An existing CLI or older dashboard database stays at `DATABASE_URL` (or
`careersync.db` by default). If it contains data belonging to a single account,
register that account first and set `CAREERSYNC_WORKSPACE_OWNER` to its login email
before starting the API. This makes the existing data available to that account
and keeps CLI updates visible in its dashboard. Leave the setting unset for
databases with data from multiple users.

### 4.2 Connect Gmail in the dashboard (live sync)

The **Gmail Email Sync** tab can fetch career mail directly from a mailbox using
server-side OAuth 2.0. You need a Google Cloud OAuth client; nothing is sent to
third parties and tokens stay on this server.

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and create
   (or select) a project.
2. **APIs & Services → Library → Gmail API → Enable.**
3. **APIs & Services → OAuth consent screen**: choose *External* (or *Internal*
   for a Workspace org), fill in the app name/support email, and add your Google
   account under **Test users** while the app is in testing mode.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID →
   Web application.** Under **Authorized redirect URIs** add exactly:
   - `http://localhost:8000/gmail/callback`
   - `http://127.0.0.1:8000/gmail/callback` (only if you browse via `127.0.0.1`)

   The scheme, host, port, and path must match the URL you actually browse; a
   mismatch produces Google's `redirect_uri_mismatch` error.
5. Copy the client ID and secret into `.env` (create it from `.env.example`):
   ```env
   GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-client-secret
   # Optional: only if the Gmail callback differs from the login callback
   # GMAIL_REDIRECT_URI=http://localhost:8000/gmail/callback
   ```
6. Restart the API so the new environment is loaded, then open the dashboard →
   **Gmail Email Sync → Connect Gmail**, approve the read-only Gmail consent,
   and choose **Sync important email**.

Tokens are written per account under the git-ignored
`credentials/gmail_tokens/` directory and refreshed automatically. The sync only
requests `https://www.googleapis.com/auth/gmail.readonly` (plus `openid email`
to identify the mailbox). **Run demo sync** remains available without any Google
credentials.

### 4.3 Optional Gmail ingestion (CLI)

The command-line ingestion path can consume an **already-issued** token file
instead of using the dashboard flow.

1. Issue a Gmail token with the `gmail.modify` scope using your preferred Google tooling.
2. Save it as `credentials/token.json`, or point `GMAIL_TOKEN_FILE` at another path.
3. Run `python main.py --live --limit 10`.

Without a token file, ingestion is skipped and every dashboard feature remains usable.

---

## 5. Running the Application

### 5.1 Run Automated Tests
```bash
pytest
```
*(Runs tests across unit, state machine, matcher, API, persistence, feature-layer, auth/apply-link, Gmail, job-fit, and integration tests)*

### 5.2 Single Execution Cycle (Dry-Run Mode)
```bash
python main.py --limit 5
```
Processes up to 5 emails without mutating Gmail inbox state. When the token file is absent, a single dry run processes synthetic career emails against an in-memory database. Live and daemon modes require a provisioned token file.

### 5.3 Single Execution Cycle (Live Gmail Mode)
```bash
python main.py --live --limit 10
```
Processes up to 10 emails, applying real Gmail labels and database updates.

### 5.4 Continuous Daemon Mode
```bash
python main.py --daemon --limit 5
```
Runs a continuous polling loop processing emails in batches. Press `Ctrl+C` for graceful shutdown.

### 5.5 Run the Web App (Landing → Sign-In → Dashboard)
```bash
uvicorn app.api.app:app --reload --host 127.0.0.1 --port 8000
```
* Landing page: `http://127.0.0.1:8000/`
* Sign-in / registration: `http://127.0.0.1:8000/login`
* Dashboard: `http://127.0.0.1:8000/dashboard`
* API docs: `http://127.0.0.1:8000/docs`

For frontend development, run `npm install && npm run dev` in `frontend/` (Vite proxies API
calls to `:8000`). Use `npm run build` to produce `frontend/dist`, which FastAPI serves.

---

## 6. Docker Setup & Execution

CareerSync includes a production `Dockerfile` for containerized execution.

### Step 1: Build Docker Image
```bash
docker build -t careersync:latest .
```

### Step 2: Run Docker Container (Dry-Run Mode)
```bash
docker run --rm \
  -e DATABASE_URL=sqlite:////app/data/careersync.db \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -v ./credentials:/app/credentials \
  careersync:latest python main.py --limit 5
```
*(Note: `host.docker.internal` allows the Docker container to access Ollama running on the host machine).*
