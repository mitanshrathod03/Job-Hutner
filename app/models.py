from __future__ import annotations

import html
from enum import Enum
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


class JobStatus(str, Enum):
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    ARCHIVED = "archived"


class WorkMode(str, Enum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"


def _validate_http_url(value: Optional[str]) -> Optional[str]:
    if value is None or value == "":
        return None
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must use http:// or https:// and include a valid host.")
    return value.strip()


def _sanitize_text(value: str) -> str:
    return html.escape(value.strip(), quote=True)


class JobCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=140)
    company: str = Field(..., min_length=1, max_length=100)
    location: str = Field(default="Remote", min_length=1, max_length=100)
    work_mode: WorkMode = Field(default=WorkMode.REMOTE)
    salary_min: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    salary_max: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    status: JobStatus = Field(default=JobStatus.SAVED)
    url: Optional[str] = Field(default=None, max_length=500)
    tags: list[str] = Field(default_factory=list, max_length=12)
    notes: str = Field(default="", max_length=4000)

    @field_validator("title", "company", "location", "notes", mode="before")
    @classmethod
    def sanitize_fields(cls, v: str) -> str:
        if isinstance(v, str):
            return _sanitize_text(v)
        return v

    @field_validator("url")
    @classmethod
    def check_url(cls, v: Optional[str]) -> Optional[str]:
        return _validate_http_url(v)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: list[str]) -> list[str]:
        cleaned = []
        for item in v:
            tag = _sanitize_text(item).lower()[:32]
            if tag and tag not in cleaned:
                cleaned.append(tag)
        return cleaned

    @field_validator("salary_max")
    @classmethod
    def check_salary_range(cls, v: Optional[int], info) -> Optional[int]:
        salary_min = info.data.get("salary_min")
        if v is not None and salary_min is not None and v < salary_min:
            raise ValueError("salary_max must be greater than or equal to salary_min.")
        return v


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=140)
    company: Optional[str] = Field(default=None, min_length=1, max_length=100)
    location: Optional[str] = Field(default=None, min_length=1, max_length=100)
    work_mode: Optional[WorkMode] = None
    salary_min: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    salary_max: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    status: Optional[JobStatus] = None
    url: Optional[str] = Field(default=None, max_length=500)
    tags: Optional[list[str]] = Field(default=None, max_length=12)
    notes: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("title", "company", "location", "notes", mode="before")
    @classmethod
    def sanitize_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            return _sanitize_text(v)
        return v

    @field_validator("url")
    @classmethod
    def check_url(cls, v: Optional[str]) -> Optional[str]:
        return _validate_http_url(v)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        if v is None:
            return None
        cleaned = []
        for item in v:
            tag = _sanitize_text(item).lower()[:32]
            if tag and tag not in cleaned:
                cleaned.append(tag)
        return cleaned


class JobOut(BaseModel):
    id: int
    title: str
    company: str
    location: str
    work_mode: WorkMode
    salary_min: Optional[int]
    salary_max: Optional[int]
    status: JobStatus
    url: Optional[str]
    tags: list[str]
    notes: str
    created_at: str
    updated_at: str


class PipelineStats(BaseModel):
    total: int
    saved: int
    applied: int
    interviewing: int
    offer: int
    archived: int
    avg_salary_mid: Optional[int]


class ScrapeRequest(BaseModel):
    query: str = Field(default="python", min_length=1, max_length=60)
    queries: Optional[list[str]] = Field(default=None, max_length=4)
    work_modes: list[WorkMode] = Field(
        default_factory=lambda: [WorkMode.REMOTE, WorkMode.HYBRID, WorkMode.ONSITE]
    )
    city: str = Field(default="All India", min_length=1, max_length=50)
    min_stipend: int = Field(default=8000, ge=0, le=500_000)
    max_pages: int = Field(default=2, ge=1, le=5)

    @field_validator("query", "city", mode="before")
    @classmethod
    def strip_inputs(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v


class ScrapeResponse(BaseModel):
    inserted: int
    skipped_duplicates: int
    fetched_total: int
    sources: dict[str, str]


class BulkStatusRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=200)
    status: JobStatus


class BulkStatusResponse(BaseModel):
    updated: int
