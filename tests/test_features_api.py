"""Tests for the extended feature API: resume upload, RAG scoring, AI drafts, manual entry."""

import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import app as app_module
from app.api import features_router as features_module
from app.infrastructure.persistence.database import Base


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch):
    """Use a throwaway in-memory SQLite database and reset the in-memory resume each test.

    An in-memory engine is created per test so the suite can never touch the developer's
    real ``careersync.db``. The previous version imported the production ``engine`` and
    called ``drop_all`` on it, which silently destroyed the local database schema
    whenever the suite was run.
    """
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    TestSession = sessionmaker(bind=test_engine)

    monkeypatch.setattr(features_module, "CANDIDATE_RESUME_TEXT", "Python FastAPI Docker SQL React")

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    overrides = app_module.app.dependency_overrides
    monkeypatch.setitem(overrides, app_module.get_db, override_get_db)
    monkeypatch.setitem(overrides, features_module.get_db, override_get_db)
    yield
    test_engine.dispose()


@pytest.fixture
def client():
    return TestClient(app_module.app)


def _make_docx(text: str) -> bytes:
    """Build a minimal valid .docx so DOCX extraction is tested for real."""
    buffer = io.BytesIO()
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types/>')
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def test_upload_resume_from_txt_file(client):
    response = client.post(
        "/api/resume/upload",
        files={"file": ("resume.txt", b"Python and FastAPI and Docker experience", "text/plain")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["character_count"] > 0
    assert {"python", "fastapi", "docker"}.issubset(set(body["extracted_skills"]))


def test_upload_resume_from_docx_extracts_real_text(client):
    """A .docx is a zip; decoding it as UTF-8 previously produced garbage."""
    payload = _make_docx("Kubernetes and Terraform and PostgreSQL")
    response = client.post(
        "/api/resume/upload",
        files={
            "file": (
                "resume.docx",
                payload,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    skills = set(response.json()["extracted_skills"])
    assert {"kubernetes", "postgresql"}.issubset(skills)


def _make_pdf(text: str) -> bytes:
    """Build a minimal but structurally valid single-page PDF."""
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects.append(b"<</Length " + str(len(stream)).encode() + b">>stream\n" + stream + b"\nendstream")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"

    xref_position = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{xref_position}\n%%EOF\n".encode()
    return bytes(out)


def test_upload_resume_from_pdf_extracts_real_text(client):
    """PDFs are binary; decoding them as UTF-8 previously yielded zero skills."""
    pytest.importorskip("pypdf")
    payload = _make_pdf("Python FastAPI Docker Kubernetes SQL")

    response = client.post(
        "/api/resume/upload",
        files={"file": ("cv.pdf", payload, "application/pdf")},
    )
    assert response.status_code == 200
    skills = set(response.json()["extracted_skills"])
    assert {"python", "fastapi", "docker", "kubernetes", "sql"}.issubset(skills)


def test_upload_pdf_without_text_returns_clear_error(client):
    pytest.importorskip("pypdf")
    from pypdf import PdfWriter

    pdf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(pdf)

    response = client.post(
        "/api/resume/upload",
        files={"file": ("scan.pdf", pdf.getvalue(), "application/pdf")},
    )
    assert response.status_code == 400
    assert "Could not extract text" in response.json()["detail"]


def test_upload_resume_rejects_unsupported_extension(client):
    response = client.post(
        "/api/resume/upload",
        files={"file": ("resume.exe", b"MZ\x90\x00binary", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]


def test_upload_resume_rejects_empty_upload(client):
    response = client.post("/api/resume/upload")
    assert response.status_code == 400
    assert response.json()["detail"] == "No resume content provided."


def test_upload_resume_accepts_raw_text(client):
    response = client.post(
        "/api/resume/upload",
        data={"raw_text": "Go developer with Rust and Kubernetes experience"},
    )
    assert response.status_code == 200
    assert "kubernetes" in response.json()["extracted_skills"]


def test_uploaded_resume_changes_compatibility_score(client):
    weak = client.post(
        "/api/resume/upload",
        data={"raw_text": "Graphic designer. Skills: illustration and branding."},
    )
    assert weak.status_code == 200

    created = client.post(
        "/api/applications/create",
        json={"company_name": "TCS", "job_title": "Senior Python Backend Engineer", "requisition_id": "REQ-1"},
    )
    assert created.status_code == 200
    app_id = created.json()["id"]

    low = client.get(f"/api/applications/{app_id}/compatibility").json()

    strong = client.post(
        "/api/resume/upload",
        data={"raw_text": "Senior Python FastAPI engineer with Docker, SQL, REST API and Git experience."},
    )
    assert strong.status_code == 200
    high = client.get(f"/api/applications/{app_id}/compatibility").json()

    # Scores must actually respond to the uploaded resume.
    assert low["match_score"] != high["match_score"]
    assert high["match_score"] > low["match_score"]
    assert high["matching_skills"]


def test_compatibility_requires_existing_application(client):
    response = client.get("/api/applications/does-not-exist/compatibility")
    assert response.status_code == 404


@pytest.mark.parametrize(
    "intent",
    ["interview_confirm", "reschedule", "follow_up", "salary_inquiry", "decline"],
)
def test_draft_response_intents(client, intent):
    created = client.post(
        "/api/applications/create",
        json={"company_name": "Infosys", "job_title": "Data Analyst", "requisition_id": f"REQ-{intent}"},
    )
    app_id = created.json()["id"]

    response = client.post(
        f"/api/applications/{app_id}/draft-response",
        json={"intent": intent, "custom_notes": "Candidate note."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == intent
    assert body["company_name"] == "Infosys"
    assert "Candidate note." in body["draft_body"]


def test_draft_response_requires_existing_application(client):
    response = client.post("/api/applications/missing/draft-response", json={"intent": "follow_up"})
    assert response.status_code == 404


def test_create_application_is_idempotent(client):
    payload = {"company_name": "Wipro", "job_title": "Backend Engineer", "requisition_id": "REQ-99"}
    first = client.post("/api/applications/create", json=payload)
    second = client.post("/api/applications/create", json=payload)
    assert first.status_code == 200
    assert first.json()["id"] == second.json()["id"]
