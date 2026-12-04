# CareerSync Documentation Hub & Index

Welcome to the **CareerSync** developer documentation package. This central index provides a quick summary (gist) of each document, target reader profiles, and direct navigation links to help team members quickly find the information they need.

---

## Documentation Map & Executive Summaries

| Document | Target Audience | Primary Focus & Gist | Link |
|---|---|---|---|
| **Master Report** | Everyone -- start here | **Formal project documentation**: scope, traceability matrix, architecture, layer-by-layer implementation, feature layer, frontend, defect remediation log, API summary, quality assurance, verification evidence, roadmap. | [`PROJECT_REPORT.md`](../PROJECT_REPORT.md) |
| **API Reference** | Backend Developers / Integrators | **Complete HTTP contract**: all application endpoints with request/response schemas, status-code semantics, identifier formats, and a worked end-to-end example. | [`API_REFERENCE.md`](API_REFERENCE.md) |
| **Frontend Guide** | Frontend Developers / Reviewers | **Dashboard documentation**: delivery model, API base resolution, component inventory, state model, design system, build commands, manual regression checklist. | [`FRONTEND_GUIDE.md`](FRONTEND_GUIDE.md) |
| **Change Log** | All Contributors | **Chronological record** of every milestone, feature, fix and refactor, with verification evidence per release. | [`CHANGELOG.md`](CHANGELOG.md) |
| **Root README** | All Teammates / Newcomers | **Central Entrypoint**: Project overview, current implementation status, quick-start commands, Docker instructions, tech stack, and limitations. | [`README.md`](../README.md) |
| **Project Guide** | Developers / Product Owners | **Project Story & Trajectory**: Evolution from legacy email-triage to ATS workflow engine, frozen D0-D17 deliverable roadmap, and current vs. target architecture. | [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md) |
| **Architecture Specification** | Technical Leads / Backend Engineers | **Technical System Design**: Multi-layer system diagrams, module maps, end-to-end data flow, external integrations (Gmail API, Ollama), AI vs. deterministic boundaries, and error handling. | [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| **Development Guide** | Contributers / Maintainers | **Code Navigation & Safety**: Lookup table mapping code changes to specific files, structural layer breakdown, and pre-modification checklist before submitting PRs. | [`DEVELOPMENT_GUIDE.md`](DEVELOPMENT_GUIDE.md) |
| **Setup Guide** | DevOps / Local Developers | **Reproducible Environment Setup**: Step-by-step installation instructions for Python virtual environments, spaCy models, local Ollama LLM models (`llama3.1:8b`), local account sign-in, optional Gmail token ingestion, Node.js frontend toolchain, and Docker containers. | [`SETUP.md`](SETUP.md) |
| **Testing Specification** | QA / Backend Engineers | **Test Suite & Validation Metrics**: Pytest suite breakdown (133 tests, 0 failures), coverage by layer, frontend lint/build gates, and D4/D9 benchmark results. | [`TESTING.md`](TESTING.md) |
| **Security & Privacy** | Security Engineers / Auditors | **Data Protection Safeguards**: Secret key management, PBKDF2 password storage, HttpOnly session cookies, Presidio PII anonymization boundary (`FailClosedRedactionException`), resume upload validation, and zero raw email logging policy. | [`SECURITY_AND_PRIVACY.md`](SECURITY_AND_PRIVACY.md) |
| **Configuration Reference** | Systems Engineers / DevOps | **Environment & Rule Parameters**: Environment variable table (`DATABASE_URL`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `CALENDAR_PROVIDER`, `VITE_API_BASE`), `policy_rules.yaml` rules matrix, and CLI argument flags. | [`CONFIGURATION.md`](CONFIGURATION.md) |
| **Troubleshooting Guide** | Operations / Support Engineers | **Diagnostic & Problem Resolution**: Solutions for missing spaCy models (`en_core_web_sm`), Presidio fail-closed errors, Ollama connectivity timeouts, sign-in/session errors, optional Gmail token errors, resume upload rejections, and blank/stale dashboard symptoms. | [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) |
| **Architectural Decisions (ADRs)** | System Architects | **Design Principles & ADR Records**: Foundational engineering principles (e.g. *AI Interprets, Deterministic Software Decides*) and decision records (ADR-001 to ADR-009). | [`DECISIONS.md`](DECISIONS.md) |
| **Database Specification** | Database Admins / Backend Developers | **Data Models & Repository API**: SQLite operational database schema, SQLAlchemy 2.0 ORM tables (`opportunities`, `applications`, `state_transitions`, `processed_messages`), ER diagram, and `ATSRepository` CRUD methods. | [`DATABASE.md`](DATABASE.md) |
| **Contributing Guidelines** | All Contributors | **Engineering Workflow**: 5-step contribution process (Understand -> Implement -> Test -> Review -> Document), coding style, and PR branch workflow. | [`CONTRIBUTING.md`](../CONTRIBUTING.md) |
| **Handover Guide** | Onboarding Engineers / Team Leads | **Operational Continuation**: Verified deliverable matrix, working features, incomplete functionality, technical debt, known risks, and immediate next engineering priorities. | [`HANDOVER.md`](../HANDOVER.md) |

---

## Recommended Reading Sequence for New Teammates

To get up to speed without needing verbal walkthroughs, follow this sequence:

```text
1. PROJECT_REPORT.md (Root) -> Formal overview: what was built, how, and the evidence.
2. README.md (Root)         -> Run the project locally.
3. docs/PROJECT_GUIDE.md   -> Learn why the project exists, how it evolved, and the D0-D17 roadmap.
4. docs/ARCHITECTURE.md    -> Understand system components, data flows, and AI boundaries.
5. docs/API_REFERENCE.md   -> Understand the HTTP contract before changing any endpoint.
6. docs/FRONTEND_GUIDE.md  -> Understand the dashboard before changing any component.
7. docs/SETUP.md           -> Verify environment setup, local account sign-in, and Ollama.
8. docs/TESTING.md         -> Run Pytest and the frontend gates; review harness results.
9. HANDOVER.md (Root)       -> Review known technical debt and pick the immediate next engineering task.
```
