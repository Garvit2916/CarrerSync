================================================================================
  CAREERSYNC PUBLIC DEPLOYMENT GUIDE
  Render / Vercel / Other Platform Edition
================================================================================

This guide explains how to deploy CareerSync to public hosting platforms
(Render, Vercel, Heroku, Railway, etc.). 

================================================================================
  CURRENT ARCHITECTURE STATUS
================================================================================

  ✅ 133/133 tests passed
  ✅ Frontend: React + Vite, build succeeds
  ✅ Backend: FastAPI, all endpoints verified
  ✅ Code: Pushed to GitHub (Garvit2916/CarrerSync)

  ⚠️ CURRENT LIMITATIONS (must fix for public deploy)
  1. SQLite database (local file, not network-ready)
  2. CORS restricted to localhost origins
  3. Cookie secure flag set for localhost only
  4. Backend binds to 127.0.0.1 (localhost only)
  5. In-memory session storage (lost on restart)
  6. Single-user local auth design

================================================================================
  DEPLOYMENT OPTIONS
================================================================================

================================================================================
  OPTION A: RENDER (Recommended - Full Stack)
  =================================================================

  1. Create new Web Service on Render
  2. Connect GitHub repo: Garvit2916/CarrerSync
  3. Build Command: 
        cd backend && pip install -r requirements.txt
     (or root level: pip install -r requirements.txt)
  2. Start Command:
        uvicorn app.api.app:app --host 0.0.0.0 --port $PORT
  3. Add PostgreSQL Database
     - Render dashboard > New > PostgreSQL
     - Note the DATABASE_URL it provides
  4. Set Environment Variables in Render Dashboard:
        DATABASE_URL=postgresql://user:pass@host:port/dbname
        AUTH_REQUIRED=true          # keep default (protects data routes)
        AUTH_REQUIRED=false         # optional: for demo without sign-in
        SECRET_KEY=your-super-secret-key  # required for session signing
        COOKIE_SECURE=true          # MUST set for HTTPS (Render provides HTTPS)
        CORS_ORIGINS=https://your-app.onrender.com  # YOUR deployed domain
        CALENDAR_PROVIDER=memory    # keep memory (no external writes)
        GMAIL_TOKEN_FILE=           # leave empty (optional CLI only)
        REGISTRATION_ENABLED=true  # or false after provisioning
        PASSWORD_MIN_LENGTH=8      # minimum password length

  5. Frontend (Vite) - ADD SEPARATE SERVICE or Render Static Site
     - In Render: New > Static Site
     - Root Dir: frontend
     - Build Command: npm run install && npm run build
     - Publish Path: frontend/dist
     - Environment Variables (same as above, CORS_ORIGINS matches)

  6. UPDATE FastAPI CORS configuration (critical!)
     - Open: app/api/app.py
     - Find: _cors_origins() function
     - Currently returns origins from CORS_ORIGINS env var
     - Ensure it reads the deployed domain correctly

  7. UPDATE Backend host binding
     - In: app/api/app.py, uvicorn command
     - Change: --host 127.0.0.1 to --host 0.0.0.0
     - The Render start command already does this

  8. Migrate SQLite → PostgreSQL
     - Render adds PostgreSQL automatically
     - You need to update: app/infrastructure/config/auth_config.py
     - And: app/infrastructure/persistence/database.py
     - And possibly: models.py (UserAccountORM, etc.)
     - OR: Keep SQLite for now and only access from same network (not truly public)

  9. UPDATE Authentication for Public Use
     - Current: Local accounts, single-user design
     - For public: You may want to
       a) Pre-create an admin account and set REGISTRATION_ENABLED=false
       b) Or implement multi-user account system (significant work)
     - Recommendation: Pre-create account, lock registration

  9. VERIFY
     - Visit your Render URL: https://your-app.onrender.com
     - Test /health, /auth/status, /auth/me
     - Test /login with pre-created account
     - Test /api/apply-links/Google (should return official career page)
     - Check CORS headers in browser dev tools

================================================================================
  OPTION B: VERCEL (Frontend-First)
  =================================================================

  Vercel is primarily for frontend/Node.js. CareerSync's backend is FastAPI
  Python. Options:

  A) Vercel Frontend Only (Backend Separate)
     - Deploy frontend to Vercel (npm run build)
     - Keep backend on Render, Heroku, or your own server
     - Configure VITE_API_BASE to point to backend URL
     - In frontend/.env or vercel.json: VITE_API_BASE = "https://your-backend.url"

  B) Vercel Python Functions (Experimental)
     - Vercel supports Python via @vercel/python
     - Could potentially FastAPI endpoints as Vercel Functions
     - Limited; not ideal for full FastAPI app
     - Better to use Render for backend + Vercel for frontend

  B) Next.js Alternative
     - Rewrite frontend as Next.js
     - API Routes in Next.js proxy to FastAPI backend
     - Full Vercel deployment possible
     - ⚠️ Significant rewrite required

================================================================================
  OPTION C: HEROKU
  =================================================================

  1. Create new Herku app
  2. Set buildpack: heroku/python
  3. Configure requirements.txt (already present)
  3. Set env vars in Herku Dashboard:
        - Same as Render: DATABASE_URL, SECRET_KEY, CORS_ORIGINS, etc.
  3. Create Procfile:
        web: uvicorn app.api.app:app --host 0.0.0.0 --port $PORT
  4. Add PostgreSQL add-on (Heroku Postgres)
  5. Migrate SQLite data to PostgreSQL (or start fresh)
  6. Same CORS/cookie config changes as Render

================================================================================
  REQUIRED CONFIGURATION CHANGES
  =================================================================

  1. .env FILE (CREATE - do NOT commit .env!)
     Sample .env for Render public deployment:
        DATABASE_URL=postgresql://user:password@host:port/dbname
        SECRET_KEY=a-very-secret-key-minimum-32-chars
        AUTH_REQUIRED=true
        COOKIE_SECURE=true          # CRITICAL: HTTPS behind
        CORS_ORIGINS=https://your-app.onrender.com
        CALENDAR_PROVIDER=memory
        REGISTRATION_ENABLED=false  # lock after provisioning
        PASSWORD_MIN_LENGTH=8
        GMAIL_TOKEN_FILE=            # leave empty for public demo

  2. DATABASE MIGRATION (SQLite → PostgreSQL)
     - Required for public access
     - Render provides DATABASE_URL env var
     - Update app/infrastructure/config/auth_config.py to read from DATABASE_URL
     - Update app/infrastructure/persistence/database.py
     - Update ORM models if needed (UserAccountORM, etc.)
     - OR: Use SQLite but only for local/network-accessible deployment

  3. CORS CONFIGURATION
     - MUST set CORS_ORIGINS to your deployed domain
     - Cannot use '*' with credentials
     - Read from env var in app/api/app.py:_cors_origins()
     - Example: CORS_ORIGINS=https://your-app.onrender.com

  4. COOKIE SECURE
     - COOKIE_SECURE=true behind HTTPS
     - Render provides HTTPS automatically
     - Without this, cookies won't be sent over HTTPS (browser block)

  5. BACKEND HOST BINDING
     - Change from 127.0.0.1 to 0.0.0.0
     - Render start command already: uvicorn ... --host 0.0.0.0 --port $PORT
     - Or modify: app/api/app.py if running custom

  6. SESSION PERSISTENCE
     - In-memory sessions lost on restart
     - For production: Consider
       - Database-backed sessions (add session table)
       - Redis/Memcached (add-on on hosting platform)
       - Or accept session loss on restart (fine for single-user demo)

  7. FRONTEND ENVIRONMENT
     - VITE_API_BASE: auto-handled by Vite proxy in dev
     - In production: uses window.location.origin
     - If backend on different domain: set VITE_API_BASE in .env
       
================================================================================
  STEP-BY-STEP RENDER DEPLOYMENT
  ==============================================================

  PREREQUISITES
  ------------
  - GitHub account with CareerSync repo
  - Render account (free tier available)
  - PostgreSQL allowed (free tier: 300MB)

  STEP 1: Prepare Environment
  1.1. In repository root, CREATE .env (NOT committed):
     echo "DATABASE_URL=postgresql://..." > .env
     echo "SECRET_KEY=CareerSync-2026-Prod-Key-32-Chars!" >> .env
     echo "AUTH_REQUIRED=true" >> .env
     echo "COOKIE_SECURE=true" >> .env
     echo "CORS_ORIGINS=https://your-app.onrender.com" >> .env
     echo "CALENDAR_PROVIDER=memory" >> .env
     echo "REGISTRATION_ENABLED=false" >> .env
     echo "PASSWORD_MIN_LENGTH=8" >> .env

  1.2. UPDATE .env.example (commit this, NOT .env):
     See: docs/.env.example (already updated in codebase)
     Ensure it lists all the above vars with defaults.

  2. Migrate SQLite → PostgreSQL
  2.1. Render auto-provisions Postgres; note DATABASE_URL
  2.2. Update app/infrastructure/config/auth_config.py:
     - Read DATABASE_URL from env
     - Create SQLAlchemy engine from postgresql:// URL
     - Replace SQLite engine creation
  2.3. Update app/infrastructure/persistence/database.py:
     - Create tables on PostgreSQL
     - Or: run alembic migrations
  2.4. Migrate existing data (optional):
     - Export SQLite data
     - Import to PostgreSQL
     - Or: start with fresh database (drop existing accounts if any)

  3. CORS Configuration
  3.1. In app/api/app.py, verify _cors_origins():
     - Reads os.getenv("CORS_ORIGINS", "")
     - If configured, splits by comma, returns list
     - If empty, currently defaults to "*" but WITH creds BLOCKED by browser
     - MUST set CORS_ORIGINS env var in deployment

  3.2. Set CORS_ORIGINS in Render dashboard:
        https://your-app.onrender.com

  4. Deploy to Render
  4.1. New Web Service > Connect GitHub
  4.2. Root Directory: . (root of repo)
  4.3. Build Command: pip install -r requirements.txt
  4.3. Start Command: uvicorn app.api.app:app --host 0.0.0.0 --port $PORT
  4.4. Add PostgreSQL database (via dashboard)
  4.5. Set environment variables (see step 1)

  5. Deploy Frontend (Separate Static Site on Render)
  5.1. New > Static Site
  5.2. Root Dir: frontend
  5.2. Build Command: npm install && npm run build
  5.3. Publish Path: frontend/dist
  5.4. Environment Variables (copy from backend service):
        - DATABASE_URL (may not be needed for static frontend)
        - SECRET_KEY (if frontend needs it)
        - AUTH_REQUIRED
        - CORS_ORIGINS (MATCH backend service exactly)
        - All others from step 1

  5.5. VITE_API_BASE: If backend on different subdomain,
     set: VITE_API_BASE=https://your-backend-url.onrender.com
     In: frontend/.env or vercel.json

  5. TEST: Visit both URLs, verify:
        - Backend: https://your-app-name.onrender.com/health
        - Frontend: https://your-app-name-static.onrender.com/
        - Login: works with pre-created account
        - Apply links: /api/apply-links/Google works

  6. POST-DEPLOY VERIFICATION
  ─────────────────────
  ✅ /health returns 200 {"status":"ok","service":"careersync"}
  ✅ /auth/status returns identity state
  ✅ /auth/me returns account info (provider: local)
  ✅ /api/apply-links/Google returns official career URL
  ✅ CORS headers present in browser dev tools
  ✅ Session cookie Set-Cookie with Secure flag
  ✅ Login page at /login works
  ✅ Dashboard at /dashboard loads (authenticated)

================================================================================
  MINIMAL CHANGES CHECKLIST
  =============================================================

  ✅ DONE (already in codebase):
  - 133 tests pass
  - Frontend builds (vite v8.3.1)
  - GitHub repo hosted
  - .env.example updated for local auth
  - Docs updated (no OAuth references)
  - Apply links catalog created
  - Local auth backend implemented

  ⚠️ MUST DO for Public Deployment:
  1. ✅ CREATE .env (NOT committed) with:
     - DATABASE_URL (PostgreSQL)
     - SECRET_KEY (32+ chars)
     - AUTH_REQUIRED=true
     - COOKIE_SECURE=true
     - CORS_ORIGINS (your domain)
     - CALENDAR_PROVIDER=memory
     - REGISTRATION_ENABLED=false
  2. ✅ Migrate SQLite → PostgreSQL (Render provides DB)
  3. ✅ Set CORS_ORIGINS to deployed domain in Render dashboard
  4. ✅ Set COOKIE_SECURE=true (Render HTTPS automatic)
  5. ✅ Backend hosts on 0.0.0.0 (Render start command does this)
  6. ✅ (Optional) Pre-create account, set REGISTRATION_ENABLED=false
  7. ✅ Deploy frontend static site (separate Render service)
  8. ✅ Test end-to-end flow

  ⚠️ GOOD TO HAVE (later iterations):
  - Database-backed session persistence
  - Multi-user account system
  - Invitation-based sign-ups
  - Role-based access control
  - Rate limiting, logging, monitoring
  - Custom domain (e.g., careersync.yourdomain.com)

================================================================================
  TROUBLESHOOTING COMMON ISSUES
  ==============================================================

  ❌ "CORS policy: No 'Access-Control-Allow-Origin' header is present"
  - FIX: Set CORS_ORIGINS env var in Render dashboard to your exact domain
  - FIX: Ensure COOKIE_SECURE=true if using HTTPS

  ❌ "401 Authentication required" on public routes
  - FIX: Check AUTH_REQUIRED setting (true = default, protects routes)
  - FIX: Login first, then access protected routes
  - FIX: For demo: set AUTH_REQUIRED=false (not recommended for production)

  ❌ "Database is locked" or connection errors
  - FIX: SQLite not suitable for network; migrate to PostgreSQL
  - FIX: Check DATABASE_URL env var format

  ❌ "Session cookie not secure" browser warning
  - FIX: COOKIE_SECURE=true (required for HTTPS)
  - FIX: Ensure backend serves over HTTPS (Render provides this)

  ❌ "Cannot read properties of undefined (reading 'user_id')"
  - FIX: Check AUTH_REQUIRED guard behavior
  - FIX: Ensure session exists after login

  ❌ "Apply links return search fallback instead of official URL"
  - FIX: This is normal for unknown companies; Google returns search-fallback
  - ✅ Expected behavior: unknown companies get search fallback

  ❌ "Build failed on Render"
  - FIX: Ensure all deps in requirements.txt
  - FIX: Node.js version compatibility for frontend build
  - FIX: Check Node version matches package.json engines field

================================================================================
  ALTERNATIVE: LOCAL NETWORK DEPLOYMENT (Easier, not "public")
  ============================================================

  If "publicly visible to all" isn't strictly required, consider:

  1. LAN Deployment
     - Bind to 0.0.0.0 (not 127.0.0.1)
     - On same network, other devices can access via internal IP
     - Set COOKIE_SECURE=false
     - CORS_ORIGINS: local IP addresses (192.168.x.x, 10.x.x.x)

  2. Internal Tool/Intranet
     - Deploy on internal network
     - No HTTPS needed (HTTP only)
     - CORS for internal origins only
     - SQLite fine for single-location use

  3. Docker on Local Network
     - Docker container on server
     - Internal DNS name
     - Same config changes as above

================================================================================
  SUMMARY: WHAT YOU NEED TO DO
  =============================================================

  1. ✅ Code ready (pushed to GitHub, 133 tests pass)
  2. ✅ Frontend build ready (Vite dist generated)
  3. ⚠️ CREATE .env file (NOT committed) with PostgreSQL config
  4. ⚠️ Migrate SQLite → PostgreSQL (Render provides DB)
  5. ⚠️ Set CORS_ORIGINS to your Render domain
  6. ⚠️ Set COOKIE_SECURE=true
  7. ⚠️ Deploy backend to Render (FastAPI service)
  8. ⚠️ Deploy frontend to Render (Static Site)
  9. ⚠️ Pre-create account, lock registration
  10. ✅ Test end-to-end flow

  Estimated effort: 30-60 minutes for minimal deployment
  (most time spent on PostgreSQL migration and CORS config)

================================================================================
  NEED HELP WITH SPECIFIC STEP?
  =============================================================

  - PostgreSQL migration? I can help update config files.
  - CORS issues? I can review the _cors_origins() function.
  - Session problems? I can help with persistence setup.
  - Frontend deployment? I can review vite.config.js and build steps.

================================================================================