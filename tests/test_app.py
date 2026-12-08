from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app
from app.security import scrape_rate_limiter


@pytest.fixture()
def client(tmp_path: Path):
    scrape_rate_limiter.reset()
    db_file = tmp_path / "test_jobs.db"
    os.environ["JOB_HUNTER_DB"] = str(db_file)
    init_db(db_file, seed=True)
    with TestClient(app) as c:
        yield c
    os.environ.pop("JOB_HUNTER_DB", None)


def test_health_and_security_headers(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "demo_mode": False}
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]


def test_index_serves_editorial_ui(client: TestClient):
    res = client.get("/")
    assert res.status_code == 200
    assert "The Job Hunter" in res.text


def test_crud_lifecycle_and_stats(client: TestClient):
    list_res = client.get("/api/jobs")
    assert list_res.status_code == 200
    initial_count = len(list_res.json())
    assert initial_count >= 5

    create_res = client.post(
        "/api/jobs",
        json={
            "title": "Security Engineer",
            "company": "Acme Corp",
            "location": "Remote",
            "work_mode": "remote",
            "salary_min": 160000,
            "salary_max": 200000,
            "status": "saved",
            "url": "https://acme.example.com/jobs/1",
            "tags": ["AppSec", "FastAPI"],
            "notes": "Initial screening scheduled.",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    job_id = created["id"]
    assert created["tags"] == ["appsec", "fastapi"]

    patch_res = client.patch(
        f"/api/jobs/{job_id}",
        json={"status": "interviewing", "notes": "Passed technical screen."},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "interviewing"

    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["total"] == initial_count + 1

    del_res = client.delete(f"/api/jobs/{job_id}")
    assert del_res.status_code == 204
    assert client.get(f"/api/jobs/{job_id}").status_code == 404


def test_rejects_javascript_url_and_bad_salary_range(client: TestClient):
    bad_url = client.post(
        "/api/jobs",
        json={
            "title": "XSS Test Role",
            "company": "Evil Corp",
            "url": "javascript:alert(1)",
        },
    )
    assert bad_url.status_code == 422

    bad_salary = client.post(
        "/api/jobs",
        json={
            "title": "Salary Test Role",
            "company": "Test Corp",
            "salary_min": 200000,
            "salary_max": 100000,
        },
    )
    assert bad_salary.status_code == 422


def test_sql_injection_search_is_safe(client: TestClient):
    res = client.get("/api/jobs", params={"q": "'; DROP TABLE jobs; --"})
    assert res.status_code == 200
    assert res.json() == []
    # Table must still exist
    assert len(client.get("/api/jobs").json()) >= 5


def test_requires_json_content_type_on_mutations(client: TestClient):
    res = client.post(
        "/api/jobs",
        content='{"title":"Test","company":"Test"}',
        headers={"Content-Type": "text/plain"},
    )
    assert res.status_code == 415


def test_scraper_ssrf_allowlist_and_html_parsing():
    from app.models import WorkMode
    from app.scraper import _assert_allowed_url, parse_internshala_html

    with pytest.raises(ValueError):
        _assert_allowed_url("http://127.0.0.1:8000/admin")
    with pytest.raises(ValueError):
        _assert_allowed_url("https://169.254.169.254/latest/meta-data/")
    with pytest.raises(ValueError):
        _assert_allowed_url("https://evil.example.com/jobs")

    sample_html = """
    <div class="individual_internship" data-href="/internship/detail/python-dev-1">
      <h2 class="job-internship-name"><a class="job-title-href" href="/internship/detail/python-dev-1">Python Backend</a></h2>
      <div class="company_name"><p class="company-name">Bengaluru AI Labs</p></div>
      <div class="locations"><a>Bengaluru</a></div>
      <span class="stipend">₹ 15,000 - 25,000 /month</span>
    </div>
    <div class="individual_internship" data-href="/internship/detail/unpaid-2">
      <h2 class="job-internship-name"><a class="job-title-href" href="/internship/detail/unpaid-2">Unpaid Role</a></h2>
      <div class="company_name"><p class="company-name">ZeroPay</p></div>
      <div class="locations"><a>Work From Home</a></div>
      <span class="stipend">Unpaid</span>
    </div>
    """
    parsed = parse_internshala_html(
        sample_html,
        query="python",
        allowed_modes={WorkMode.ONSITE, WorkMode.REMOTE},
        min_stipend=8000,
        is_fresher_job=False,
    )
    assert len(parsed) == 1
    assert parsed[0].company == "Bengaluru AI Labs"
    assert parsed[0].work_mode == WorkMode.ONSITE
    assert parsed[0].salary_min == 180000
    assert parsed[0].url == "https://internshala.com/internship/detail/python-dev-1"


def test_scrape_endpoint_deduplicates_and_validates(client: TestClient, monkeypatch):
    from app.models import JobCreate, WorkMode

    async def fake_scrape(**_kwargs):
        return (
            [
                JobCreate(
                    title="FastAPI Intern",
                    company="Test Labs",
                    location="Bengaluru",
                    work_mode=WorkMode.HYBRID,
                    salary_min=240000,
                    salary_max=360000,
                    url="https://internshala.com/internship/detail/fastapi-test-999",
                    tags=["internship", "internshala", "python"],
                )
            ],
            {"internshala": "ok (1 matched)"},
        )

    monkeypatch.setattr("app.main.scrape_live_jobs", fake_scrape)

    res1 = client.post(
        "/api/scrape",
        json={"query": "python", "work_modes": ["hybrid"], "city": "Bengaluru", "min_stipend": 8000},
    )
    assert res1.status_code == 200
    assert res1.json()["inserted"] == 1
    assert res1.json()["skipped_duplicates"] == 0

    # Second call with same URL must deduplicate
    res2 = client.post(
        "/api/scrape",
        json={"query": "python", "work_modes": ["hybrid"], "city": "Bengaluru", "min_stipend": 8000},
    )
    assert res2.status_code == 200
    assert res2.json()["inserted"] == 0
    assert res2.json()["skipped_duplicates"] == 1

    # Invalid negative stipend must return 422
    bad_req = client.post("/api/scrape", json={"query": "python", "min_stipend": -100})
    assert bad_req.status_code == 422


def test_multipage_urls_rate_limit_payload_cap_and_bulk_status(client: TestClient, monkeypatch):
    from app.models import WorkMode
    from app.scraper import build_internshala_urls

    urls = build_internshala_urls("python", [WorkMode.REMOTE], "All India", max_pages=4)
    assert len(urls) == 8  # 4 pages internships + 4 pages fresher jobs
    assert any("/page-4/" in u[0] for u in urls)

    # HTML-entity sanitization before storage
    created = client.post(
        "/api/jobs",
        json={
            "title": "Engineer <script>alert(1)</script>",
            "company": "SafeCo",
            "notes": "<b>Bold</b>",
        },
    )
    assert created.status_code == 201
    assert "<script>" not in created.json()["title"]
    assert "&lt;script&gt;" in created.json()["title"]

    # Bulk status update
    job_id = created.json()["id"]
    bulk_res = client.post(
        "/api/jobs/bulk-status",
        json={"ids": [job_id], "status": "applied"},
    )
    assert bulk_res.status_code == 200
    assert bulk_res.json()["updated"] == 1
    assert client.get(f"/api/jobs/{job_id}").json()["status"] == "applied"

    # 16KB payload size limit -> HTTP 413
    oversized = client.post(
        "/api/jobs",
        content='{"title":"Big","company":"Co","notes":"' + ("a" * 17000) + '"}',
        headers={"Content-Type": "application/json"},
    )
    assert oversized.status_code == 413

    # Rate limit on /api/scrape -> 11th request returns HTTP 429
    async def empty_scrape(**_kwargs):
        return [], {"internshala": "ok (0 matched)"}

    monkeypatch.setattr("app.main.scrape_live_jobs", empty_scrape)
    for _ in range(10):
        ok_res = client.post("/api/scrape", json={"query": "python", "max_pages": 2})
        assert ok_res.status_code == 200

    limited = client.post("/api/scrape", json={"query": "python", "max_pages": 2})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


def test_demo_mode_blocks_destructive_writes(client: TestClient, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    assert client.get("/api/health").json()["demo_mode"] is True
    assert client.get("/api/jobs").status_code == 200

    for call in (
        lambda: client.post("/api/jobs", json={"title": "Blocked", "company": "Demo"}),
        lambda: client.patch("/api/jobs/1", json={"status": "applied"}),
        lambda: client.delete("/api/jobs/1"),
        lambda: client.post("/api/jobs/bulk-status", json={"ids": [1], "status": "applied"}),
    ):
        r = call()
        assert r.status_code == 403
        assert r.json()["detail"] == "Read-only public demo mode"

    async def empty_scrape(**_kwargs):
        return [], {"internshala": "ok (0 matched)"}

    monkeypatch.setattr("app.main.scrape_live_jobs", empty_scrape)
    assert client.post("/api/scrape", json={"query": "python", "max_pages": 2}).status_code == 200


def test_vercel_db_fallback_and_special_keyword_slugs(monkeypatch):
    from pathlib import Path
    from app.db import get_db_path
    from app.scraper import _slugify

    monkeypatch.delenv("JOB_HUNTER_DB", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    assert get_db_path() == Path("/tmp/job_hunter.db")

    assert _slugify("C++") == "c-plus-plus"
    assert _slugify("UI/UX") == "ui-ux"
    assert _slugify("Data Analyst") == "data-analyst"
