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

## 4. Local Account & Optional Gmail Token Setup

### 4.1 Web sign-in (required for the dashboard)

The dashboard uses local email + password accounts. No Google Cloud project or OAuth client
is needed.

1. Start the API (see 5.5) and open `http://127.0.0.1:8000/login`.
2. Choose **Create account**, enter an email, a password of at least `PASSWORD_MIN_LENGTH`
   characters (default 8), and an optional display name.
3. You are signed in and redirected to the dashboard.

Registration can be locked after provisioning by setting `REGISTRATION_ENABLED=false`.
`AUTH_REQUIRED` defaults to `true`; set it to `false` only for a deliberate no-sign-in demo.

### 4.2 Optional Gmail ingestion (CLI)

Live email ingestion consumes an **already-issued** token file; CareerSync does not open a
browser consent screen.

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
*(Runs 133 test cases across unit, state machine, matcher, API, persistence, feature-layer, auth/apply-link, and integration tests)*

### 5.2 Single Execution Cycle (Dry-Run Mode)
```bash
python main.py --limit 5
```
Processes up to 5 emails in simulated dry-run mode without mutating Gmail inbox state.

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
