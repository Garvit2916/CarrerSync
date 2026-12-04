# CareerSync — Project Running Status

**Status:** Running and verified
**API URL:** `http://127.0.0.1:8099`
**Date:** 3 December 2026

## Live API Verification

All critical endpoints are confirmed operational:

| Endpoint | Result |
|---|---|
| `GET /health` | 200 OK — `{"status":"ok","service":"careersync"}` |
| `GET /auth/me` | 200 OK — returns identity (is_mocked, display_name, email, provider, scopes, auth_required) |
| `GET /applications` | 200 OK — lists applications from SQLite |
| `GET /dashboard` | 200 OK — serves React/Vite production build |

## What's Complete

### 1. Employer Data
- 26 real employer names active across codebase, tests, and golden dataset
- No fictional placeholders (Acme/Globex/Initech) remain anywhere

### 2. Backend API
- `PATCH /applications/{id}` — edit company_name, job_title, platform, requisition_id
- `DELETE /applications/{id}` — cascade remove calendar proposals
- `PATCH /api/applications/{id}` — under feature router
- ATS state machine: 5 legal transitions expanded
- `list_active_applications()` predicate fixed

### 3. Frontend
- Review Queue nav fixed (no longer blanks workspace)
- Sidebar: semantic `<button>` with `aria-current` for keyboard access
- Modals: single accessible primitive (Escape, backdrop, focus return)
- Req ID column + row actions (Edit/State/Delete) wired to API
- Resume upload: extension gate relaxed, scores refresh after upload
- RAG modal: Escape/backdrop handling fixed
- Header avatar: clickable, real display name/initials
- No external Google Fonts; favicon 404 resolved

### 4. Verification
- `pytest -q`: **115 passed, 0 failed**
- `npm run build`: successful
- `oxlint`: **0 errors**
- UTF-8: all Markdown files pass strict decode
- All `docs/*.md` internally consistent

### 5. Known Running State
- API server: `127.0.0.1:8099` (uvicorn, PID 33940)
- `AUTH_REQUIRED=false` by default (optional auth, local dashboard works without credentials)
- `user_id` is provider-issued and read-only; only `display_name` is editable
- Internal `id` (`app-...`) is immutable; `application_ref_id` is display/search data

## Verification Commands (for reference)

```bash
# Run tests
pytest -q  # 115 passed, 0 failed

# Lint
oxlint src --deny-warnings  # 0 errors

# Build
npm run build  # successful (index-BgaYhC4k.js, index-CeZSfg8D.css)

# Health check
curl http://127.0.0.1:8099/health
```

## Next Steps (if continuing development)

1. Fix `app/api/app.py` decorator structure if adding more endpoints
2. Implement drag-and-drop Kanban (was claimed in PPT but not shipped)
3. Add TypeScript migration (not adopted in shipped product)
4. Configure optional live Gmail ingestion (pre-issued token file) or Google Calendar credentials
5. Set up CI/CD pipeline (currently no verified upstream)
