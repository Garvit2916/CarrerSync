# CareerSync -- Testing & Validation Specification

This document describes the test harness, current test suite status, D4/D9 benchmark validation
results, frontend quality gates, and exact execution commands for **CareerSync**.

---

## 1. Test Suite Overview

CareerSync uses **Pytest** as its test runner. The suite contains **133 collected test cases** across
unit, module, domain, persistence, feature-layer, API, authentication, apply-link, and integration tests.

### Current Test Execution Summary
* **Total Collected Tests**: 133
* **Passed**: 133
* **Failed**: 0
* **Pass Rate**: 100.0%

Verified with:

```bash
.\venv\Scripts\python.exe -m pytest -q
# 133 passed, 1 warning
```

---

## 2. Test Files Breakdown & Verification Scope

| Test File | Test Count | Status | What it Verifies |
|---|---|---|---|
| [`tests/test_presidio_redaction.py`](../tests/test_presidio_redaction.py) | 5 | **5 Passed** | Presidio PII anonymization of names, email addresses, phone numbers, locations; fail-closed `FailClosedRedactionException` safety boundary; role-phrase over-redaction regression guard. |
| [`tests/test_ats_state_machine.py`](../tests/test_ats_state_machine.py) | 3 | **3 Passed** | Deterministic transition matrix validation; legal state updates (`APPLIED` -> `INTERVIEW`); illegal transitions blocked (`REJECTED` -> `INTERVIEW`) and `NEEDS_REVIEW` staging. |
| [`tests/test_entity_matcher.py`](../tests/test_entity_matcher.py) | 7 | **7 Passed** | 6-tier entity resolution hierarchy; requisition ID matching; exact company/role matching; role-containment and platform tiers; RapidFuzz fuzzy ratio; low-confidence fallback to `NEEDS_REVIEW`. |
| [`tests/test_enum_refactor.py`](../tests/test_enum_refactor.py) | 6 | **6 Passed** | Backward compatibility and string conversion for domain category, folder, and ATS lifecycle state enums. |
| [`tests/test_execution_layer.py`](../tests/test_execution_layer.py) | 7 | **7 Passed** | Provider-independent execution plan execution, action status aggregation, error handling, dry-run mode. |
| [`tests/test_outlook_provider.py`](../tests/test_outlook_provider.py) | 6 | **6 Passed** | Outlook execution provider stub, mock folder creation, action execution. |
| [`tests/test_planning_engine.py`](../tests/test_planning_engine.py) | 5 | **5 Passed** | Decision fusion combining policy rules with AI decisions, folder planning, label planning, action plan construction. |
| [`tests/test_refinement.py`](../tests/test_refinement.py) | 2 | **2 Passed** | Refinement service and policy adjustment rules. |
| [`tests/test_career_sync_engine.py`](../tests/test_career_sync_engine.py) | 3 | **3 Passed** | End-to-end vertical synchronisation loop: multi-email resolution to one application, five-run message-ID idempotency, contradictory-transition routing to `NEEDS_REVIEW`. |
| [`tests/test_ats_persistence.py`](../tests/test_ats_persistence.py) | 4 | **4 Passed** | Durable ATS effects: ordered audit trail, opportunity get-or-create deduplication, non-career archive path, unique-constraint integrity guard. |
| [`tests/test_pipeline_integration.py`](../tests/test_pipeline_integration.py) | 3 | **3 Passed** | `DefaultPipelineRunner` invokes the D6 ATS engine, attaches its summary, survives an ATS write failure, runs without an engine. |
| [`tests/test_api.py`](../tests/test_api.py) | 7 | **7 Passed** | FastAPI REST surface: health probe, application listing/lookup, 404 handling, `NEEDS_REVIEW` queue, review resolution, and `/dashboard` + static asset serving. |
| [`tests/test_calendar.py`](../tests/test_calendar.py) | 11 | **11 Passed** | D8 calendar HITL flow: proposal staging, approve/reject, idempotent approval, status filtering, 404/409 handling, provider-failure -> `FAILED`. |
| [`tests/test_features_api.py`](../tests/test_features_api.py) | 16 | **16 Passed** | Feature layer (`/api` prefix): real resume text extraction for PDF (via `pypdf`), DOCX (OOXML), TXT and MD; extension allow-list; 5 MiB size limit; scanned-PDF error path; compatibility scoring bands; AI draft generation; manual application creation idempotency. |
| [`tests/test_d9_evaluation.py`](../tests/test_d9_evaluation.py) | 2 | **2 Passed** | Golden dataset shape (150 samples / 6 buckets / unique ids) and that all D9 reliability targets are met (GO). |
| [`tests/test_auth_identity.py`](../tests/test_auth_identity.py) | 26 | **26 Passed** | Local account registration/login/logout, salted PBKDF2 password hashing, duplicate and weak-password rejection, HttpOnly session cookie flags, editable display name vs read-only identity, `AUTH_REQUIRED` enforcement, idle/absolute session expiry, and env-backed `AuthConfig`. |
| [`tests/test_apply_links.py`](../tests/test_apply_links.py) | 20 | **20 Passed** | Official company career-page resolution, alias/case/punctuation matching, unknown-company search fallback, batch order + de-duplication, `/api/apply-links` endpoints, and read-time `apply_url` enrichment on `/applications`. |
| **Total** | **133** | **133 Passed** | -- |

---

## 3. Feature-Layer Coverage Detail (`tests/test_features_api.py`)

The 16 test cases (12 test functions, one of them parameterised over 5 draft intents) cover the
endpoints added during the React/Vite integration:

| Test Function | Cases | Coverage |
|---|---|---|
| `test_upload_resume_from_txt_file` | 1 | TXT plain-text extraction and skill tokenisation |
| `test_upload_resume_from_docx_extracts_real_text` | 1 | DOCX extraction via OOXML `word/document.xml` |
| `test_upload_resume_from_pdf_extracts_real_text` | 1 | Real binary PDF generated in-test with `pypdf`; asserts extracted text and skills |
| `test_upload_pdf_without_text_returns_clear_error` | 1 | Scanned/image-only PDF returns HTTP 400 with a clear message |
| `test_upload_resume_rejects_unsupported_extension` | 1 | Extension outside the allow-list returns HTTP 400 |
| `test_upload_resume_rejects_empty_upload` | 1 | Empty upload returns HTTP 400 |
| `test_upload_resume_accepts_raw_text` | 1 | `raw_text` path bypasses file parsing correctly |
| `test_uploaded_resume_changes_compatibility_score` | 1 | Compatibility score responds to uploaded resume content |
| `test_compatibility_requires_existing_application` | 1 | Unknown `application_id` returns 404 rather than raising |
| `test_draft_response_intents[...]` | 5 | `interview_confirm`, `reschedule`, `follow_up`, `salary_inquiry`, `decline` produce the correct subject/body template |
| `test_draft_response_requires_existing_application` | 1 | Unknown `application_id` returns 404 |
| `test_create_application_is_idempotent` | 1 | First call creates; a repeat returns the existing `application_ref_id` instead of duplicating |

### Uncovered branches in the same module

The following behaviours are implemented in `app/api/features_router.py` but are **not** asserted by
an automated test. They are verified by live smoke testing only, and are worth adding:

| Behaviour | Implementation | Test status |
|---|---|---|
| 5 MiB upload limit -> HTTP 413 | `MAX_RESUME_BYTES`, `upload_resume` (line 163) | **Untested** |
| Normalised `company_name` + `job_title` match when `requisition_id` is absent | `create_application` | **Untested** |
| `pypdf` not installed -> warning + 400 | `_extract_pdf_text` (line 34) | **Untested** |

---

## 4. Frontend Quality Gates

The React/Vite dashboard is verified with two build gates. Both must pass before a frontend change
is considered verified, because FastAPI serves the compiled bundle from `frontend/dist/`.

```bash
cd frontend
npm run lint     # oxlint -- gate: 0 errors (warnings advisory only)
npm run build    # vite build -> frontend/dist/
```

| Gate | Command | Pass Criterion | Last Result |
|---|---|---|---|
| Lint | `npm run lint` | 0 errors | 0 errors, advisory warnings only |
| Production build | `npm run build` | Exit 0, `frontend/dist/index.html` emitted | Succeeded -- 1899 modules / JS 275.48 kB (82.40 kB gzip) / CSS 11.74 kB |

Note: the suite contains **no automated frontend component tests**. Frontend correctness is
established by the lint/build gates plus the manual regression checklist in
[`FRONTEND_GUIDE.md`](FRONTEND_GUIDE.md). See Section 8 for this gap.

---

## 5. Resolved Integration Failures (Historical)

The two previously failing `test_career_sync_engine.py` cases are now green. Root causes and fixes:

1. **`test_multi_email_sequence_updates_single_application`** -- Presidio over-redacted job-title
   phrases and absorbed trailing words ("at Stripe") into the `<PERSON>` span, so company/role
   extraction yielded `"Unknown Company"` and a duplicate application was created. Fixed by scoping
   case-insensitivity to the salutation prefix, preserving all-role phrases, and treating redaction
   placeholders as unparseable in `_extract_company_from_subject` (falling back to sender domain).
2. **`test_illegal_contradictory_transition_routes_to_needs_review`** -- the rejection policy rule
   required subject AND body keywords, so a Cisco rejection was not classified. Fixed by splitting
   rejection into subject-keyword and body-keyword rules, and by keeping terminal applications
   matchable until a human resolves their review.

---

## 6. D4 Validation Checkpoint Results

The D4 Validation Checkpoint ([`D4_VALIDATION_REPORT.md`](D4_VALIDATION_REPORT.md)) evaluates the
local LLM email intelligence pipeline against a hand-labeled benchmark dataset
(`tests/data/d4_validation_dataset.json`) containing 25 career emails across 9 categories.

### Quantitative Benchmark Metrics
* **Classification Precision**: **88.00%** (Target >= 85.0%) -- **PASSED**
* **Classification Recall**: **100.00%** (Target >= 80.0%) -- **PASSED**
* **Classification F1-Score**: **93.62%**
* **Pydantic Schema Pass Rate**: **100.00%** (Target 100.0%) -- **PASSED**
* **Company Field Exact Match F1**: **90.91%**
* **Role Field Exact Match F1**: **95.45%**

**Checkpoint Decision**: Formal **`GO`** recommendation issued for Phase 1 backend progression.

---

## 7. D9 Reliability Evaluation

The D9 harness scores the full 150-email golden dataset. All eight tracked metrics reach **100%**,
producing an overall **`[GO]`** verdict.

| Metric | Target | Result |
|---|---|---|
| Relevance F1 | >= 95.0% | 100.00% |
| Category accuracy | >= 95.0% | 100.00% |
| Extraction accuracy | >= 90.0% | 100.00% |
| State decision accuracy | >= 95.0% | 100.00% |
| Idempotency rate | 100.0% | 100.00% |
| Contradiction detection | >= 95.0% | 100.00% |
| Pydantic schema pass rate | 100.0% | 100.00% |
| No raw content in logs | 100.0% | 100.00% |

Report: [`D9_EVALUATION_REPORT.md`](D9_EVALUATION_REPORT.md)

---

## 8. Status Distinction Matrix

| Feature / Component | Status | Empirical Evidence |
|---|---|---|
| Presidio Fail-Closed Privacy Boundary | **Tested** | 5 passing tests in `tests/test_presidio_redaction.py` |
| ATS Lifecycle State Machine | **Tested** | 3 passing tests in `tests/test_ats_state_machine.py` |
| 6-Tier Entity Resolution Matcher | **Tested** | 7 passing tests in `tests/test_entity_matcher.py` |
| D3 Local Ollama LLM Extraction | **Validated** | D4 benchmark report with 25 hand-labeled samples |
| Synchronisation Idempotency Ledger | **Tested** | `test_five_run_message_idempotency` passed |
| End-to-End Presidio + Sync Engine Integration | **Tested** | 3 passing tests in `test_career_sync_engine.py` + 4 in `test_ats_persistence.py` |
| Production Pipeline <-> ATS Integration | **Tested** | 3 passing tests in `tests/test_pipeline_integration.py` |
| FastAPI REST Surface + Dashboard Serving | **Tested** | 7 passing tests in `tests/test_api.py` (includes `/dashboard` + static assets) |
| Calendar HITL Approval Flow (D8) | **Tested** | 11 passing tests in `tests/test_calendar.py` |
| Feature Layer -- Resume Parsing / Scoring / Drafting / Manual Creation | **Tested** | 16 passing tests in `tests/test_features_api.py` |
| Local Accounts, Sessions & Route Enforcement | **Tested** | 26 passing tests in `tests/test_auth_identity.py` |
| Official Apply-Link Resolution | **Tested** | 20 passing tests in `tests/test_apply_links.py` |
| React/Vite Landing, Sign-In & Dashboard | **Gate-verified, not unit-tested** | `npm run lint` (0 errors, 2 fast-refresh warnings) + `npm run build` (success); no component test runner is configured |
| Full 150-Email Reliability Suite (D9) | **Validated** | 100% on all 8 metrics; report in `docs/D9_EVALUATION_REPORT.md` |

**Total suite: 133 passed, 0 failed.**

---

## 9. Known Testing Gaps

| Gap | Impact | Recommended Action |
|---|---|---|
| No frontend component/unit tests | UI regressions are caught only at lint/build time | Add Vitest + Testing Library; prioritise `App.jsx` routing, `TableView` filtering, and score-band rendering |
| No end-to-end browser test | Serving path (`/` -> `dist` -> fallback) is only smoke-tested manually | Add Playwright covering dashboard load and one calendar approval |
| Live external integrations untested | Gmail, Ollama, and Google Calendar paths run against mocks only | Add opt-in integration tests guarded by environment variables |
| Live Gmail ingestion untested | The CLI token loader is only exercised with a token file; no live Gmail call runs in the suite | Add an opt-in integration test guarded by `GMAIL_TOKEN_FILE` |
| No per-resource authorization tests | `require_session` proves a session exists but there are no ownership checks, so a multi-user deployment would have no isolation | Keep the server loopback-only, or implement per-resource ownership before any multi-user use |
| No load/performance testing | No evidence of behaviour under bulk application volumes | Add a benchmark over 1,000 seeded applications |
