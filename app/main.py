from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import (
    bulk_update_status,
    create_job,
    delete_job,
    get_job,
    get_stats,
    init_db,
    list_jobs,
    update_job,
    upsert_scraped_jobs,
)
from app.models import (
    BulkStatusRequest,
    BulkStatusResponse,
    JobCreate,
    JobOut,
    JobStatus,
    JobUpdate,
    PipelineStats,
    ScrapeRequest,
    ScrapeResponse,
    WorkMode,
)
from app.scraper import scrape_live_jobs
from app.security import SecurityHeadersMiddleware, is_demo_mode

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Job Hunter — Editorial Career Ledger",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, object]:
    return {"status": "ok", "demo_mode": is_demo_mode()}


@app.get("/api/stats", response_model=PipelineStats)
async def read_stats() -> PipelineStats:
    return get_stats()


@app.get("/api/jobs", response_model=list[JobOut])
async def read_jobs(
    q: Optional[str] = Query(default=None, max_length=100),
    status_filter: Optional[JobStatus] = Query(default=None, alias="status"),
    work_mode: Optional[WorkMode] = Query(default=None),
    min_salary: Optional[int] = Query(default=None, ge=0, le=5_000_000),
    role_type: Optional[str] = Query(default=None, pattern="^(internship|fresher)$"),
) -> list[JobOut]:
    return list_jobs(
        q=q,
        status=status_filter,
        work_mode=work_mode,
        min_salary=min_salary,
        role_type=role_type,
    )


@app.post("/api/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def add_job(payload: JobCreate) -> JobOut:
    return create_job(payload)


@app.get("/api/jobs/{job_id}", response_model=JobOut)
async def read_job(job_id: int) -> JobOut:
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.patch("/api/jobs/{job_id}", response_model=JobOut)
async def edit_job(job_id: int, payload: JobUpdate) -> JobOut:
    try:
        updated = update_job(job_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Job not found.")
    return updated


@app.delete("/api/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_job(job_id: int) -> Response:
    deleted = delete_job(job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Job not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/api/jobs/bulk-status", response_model=BulkStatusResponse)
async def bulk_status(payload: BulkStatusRequest) -> BulkStatusResponse:
    updated = bulk_update_status(payload.ids, payload.status)
    return BulkStatusResponse(updated=updated)


@app.post("/api/scrape", response_model=ScrapeResponse)
async def scrape_jobs(payload: ScrapeRequest) -> ScrapeResponse:
    jobs, sources = await scrape_live_jobs(
        query=payload.query,
        queries=payload.queries,
        work_modes=payload.work_modes,
        city=payload.city,
        min_stipend=payload.min_stipend,
        max_pages=payload.max_pages,
    )
    inserted, skipped = upsert_scraped_jobs(jobs)
    return ScrapeResponse(
        inserted=inserted,
        skipped_duplicates=skipped,
        fetched_total=len(jobs),
        sources=sources,
    )
