"""Tests for the official company career-page apply-link resolver and API."""

import pytest
from fastapi.testclient import TestClient

from app.api import app as app_module
from app.opportunities.apply_links import (
    apply_links_for,
    resolve_apply_link,
)


@pytest.fixture
def client():
    return TestClient(app_module.app)


@pytest.mark.parametrize(
    "company,expected_host",
    [
        ("Google", "google.com"),
        ("google", "google.com"),
        ("TCS", "tcs.com"),
        ("Tata Consultancy Services", "tcs.com"),
        ("tata consultancy", "tcs.com"),
        ("HCL Technologies", "hcltech.com"),
        ("Meta Platforms", "metacareers.com"),
        ("Facebook", "metacareers.com"),
        ("  Infosys  ", "infosys.com"),
        ("MakeMyTrip", "makemytrip.com"),
        ("make my trip", "makemytrip.com"),
        ("BYJU'S", "byjus.com"),
    ],
)
def test_official_links_resolve_with_aliases(company, expected_host):
    link = resolve_apply_link(company)

    assert link.source == "official-careers"
    assert link.is_direct is True
    assert link.url.startswith("https://")
    assert expected_host in link.url


def test_unknown_company_uses_search_fallback():
    link = resolve_apply_link("Totally Unknown Startup")

    assert link.source == "search-fallback"
    assert link.is_direct is False
    assert link.url.startswith("https://www.google.com/search?q=")
    assert "Totally" in link.url or "Totally+Unknown" in link.url


def test_blank_company_does_not_produce_an_empty_label():
    link = resolve_apply_link("   ")
    assert link.company == "Unknown company"
    assert link.source == "search-fallback"


def test_batch_preserves_order_and_deduplicates():
    links = apply_links_for(["Google", "Infosys", "google", "Tata Consultancy Services"])

    assert [link.company for link in links] == ["Google", "Infosys", "TCS"]


def test_catalog_links_are_https_and_distinct():
    links = apply_links_for(
        [
            "TCS",
            "Infosys",
            "Wipro",
            "Google",
            "Microsoft",
            "Amazon",
            "Flipkart",
            "Zomato",
            "Stripe",
        ]
    )
    urls = [link.url for link in links]

    assert all(url.startswith("https://") for url in urls)
    assert len(urls) == len(set(urls))


def test_apply_links_endpoint_resolves_batch(client):
    response = client.get("/api/apply-links", params={"companies": "Google, Infosys,google"})

    assert response.status_code == 200
    body = response.json()
    assert [item["company"] for item in body] == ["Google", "Infosys"]
    assert all(item["source"] == "official-careers" for item in body)


def test_apply_link_endpoint_resolves_single_company(client):
    response = client.get("/api/apply-links/Wipro")

    assert response.status_code == 200
    body = response.json()
    assert body["company"] == "Wipro"
    assert body["url"] == "https://www.wipro.com/careers/"


def test_apply_link_endpoint_falls_back_for_unknown_company(client):
    response = client.get("/api/apply-links/Unknown%20Co")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "search-fallback"
    assert body["is_direct"] is False


def test_opportunities_and_applications_expose_apply_urls(client):
    """Read-time enrichment adds a direct URL to discovered rows."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api import features_router as features_module
    from app.infrastructure.persistence.database import Base
    from app.infrastructure.persistence.repository import ATSRepository
    from app.domain.ats_models import Application

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()

    def override_get_db():
        yield session

    app_module.app.dependency_overrides[app_module.get_db] = override_get_db
    app_module.app.dependency_overrides[features_module.get_db] = override_get_db
    try:
        repo = ATSRepository(session)
        with repo.transaction():
            repo.create_application(
                Application(company_name="Google", job_title="Software Engineer")
            )

        response = client.get("/applications")
        assert response.status_code == 200
        body = response.json()
        assert body[0]["apply_url"].startswith("https://www.google.com/")
        assert body[0]["apply_source"] == "official-careers"
    finally:
        app_module.app.dependency_overrides.clear()
        session.close()
        engine.dispose()
