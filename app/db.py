from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from app.models import JobCreate, JobOut, JobStatus, JobUpdate, PipelineStats, WorkMode

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "job_hunter.db"


def get_db_path() -> Path:
    env_path = os.environ.get("JOB_HUNTER_DB")
    if env_path:
        return Path(env_path)
    if os.environ.get("VERCEL") or not os.access(DEFAULT_DB_PATH.parent, os.W_OK):
        return Path("/tmp/job_hunter.db")
    return DEFAULT_DB_PATH


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    conn = sqlite3.connect(path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def init_db(db_path: Optional[Path] = None, seed: bool = True) -> None:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT NOT NULL,
                work_mode TEXT NOT NULL,
                salary_min INTEGER,
                salary_max INTEGER,
                status TEXT NOT NULL,
                url TEXT,
                tags_json TEXT NOT NULL DEFAULT '[]',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_updated_at ON jobs(updated_at DESC);")

        if seed:
            count = conn.execute("SELECT COUNT(*) FROM jobs;").fetchone()[0]
            if count == 0:
                _seed_initial_jobs(conn)


def _seed_initial_jobs(conn: sqlite3.Connection) -> None:
    now = _utc_now()
    samples = [
        (
            "Front End Development (Internship)",
            "Global Groupware Solutions Limited",
            "Remote (India)",
            "remote",
            300000,
            420000,
            "saved",
            "https://internshala.com/internship/detail/work-from-home-front-end-development-internship-at-global-groupware-solutions-limited1795075257",
            json.dumps(["internship", "internshala", "javascript", "react", "react-native"]),
            "Pay: ₹25,000 - ₹35,000 /month (6 Months; PPO up to ₹11 LPA post internship).\nVerified on Internshala (EmployWise HR SaaS).\nResponsibilities: Build pixel-perfect UIs across Android, iOS, and web; leverage native APIs; diagnose performance bottlenecks.",
            now,
            now,
        ),
        (
            "Flutter Development (Internship)",
            "RemoteWard Care Private Limited",
            "Remote (India)",
            "remote",
            120000,
            180000,
            "saved",
            "https://internshala.com/internship/detail/work-from-home-flutter-development-internship-at-remoteward-care-private-limited1796335986",
            json.dumps(["internship", "internshala", "flutter", "dart", "firebase", "azure"]),
            "Pay: ₹10,000 - ₹15,000 /month (6 Months).\nVerified on Internshala (incubated in Yenepoya Technology Incubator).\nResponsibilities: Build cross-platform Flutter apps, maintain REST/GraphQL APIs, integrate AI services, manage cloud deployments.",
            now,
            now,
        ),
        (
            "Full Stack Software Engineer Intern",
            "Gridbricks",
            "Remote (India / Bengaluru)",
            "remote",
            360000,
            600000,
            "applied",
            "https://wellfound.com/jobs/4866665-full-stack-software-engineer-clone",
            json.dumps(["internship", "wellfound", "react.js", "python", "fastapi"]),
            "Pay: ₹3.6L – ₹6L /year (₹30,000 – ₹50,000 /month equivalent).\nVerified on Wellfound (Bengaluru energy AI startup).\nResponsibilities: Build 0-to-1 full-stack features, React interfaces, and Python/FastAPI backend APIs with tests and CI.",
            now,
            now,
        ),
        (
            "Full Stack Engineer Intern",
            "Auroscale",
            "Remote (India)",
            "remote",
            100000,
            150000,
            "saved",
            "https://wellfound.com/jobs/4688521-full-stack-engineer-intern",
            json.dumps(["internship", "wellfound", "typescript", "react.js", "node.js"]),
            "Pay: ₹1L – ₹1.5L /year (₹8,333 – ₹12,500 /month equivalent).\nVerified on Wellfound (Pre-Seed funded Oct 2026).\nResponsibilities: Develop React/TypeScript UIs for AI Agent-led workflows and support backend API connectors.",
            now,
            now,
        ),
        (
            "FullStack Developer Internship",
            "suntekai",
            "Remote (India)",
            "remote",
            204000,
            264000,
            "interviewing",
            "https://cutshort.io/job/FullStack-Developer-Internship-suntekai-773kYSXk",
            json.dumps(["internship", "cutshort", "typescript", "next.js", "react", "postgresql"]),
            "Pay: ₹17,000 - ₹22,000 /month.\nVerified on Cutshort (Founded 2023, profitable).\nResponsibilities: Build AI-powered product features (chatbots, semantic search), Next.js/React frontends, RESTful APIs, and SQL queries.",
            now,
            now,
        ),
        (
            "Full Stack Developer (Fresher)",
            "Echotalk",
            "Remote (India / Bangalore)",
            "remote",
            600000,
            1200000,
            "applied",
            "https://internshala.com/job/detail/remote-full-stack-developer-job-at-echotalk1795587257",
            json.dumps(["fresher-job", "internshala", "react", "node.js", "rest-apis"]),
            "Pay: ₹6,00,000 - ₹12,00,000 /year (1 year experience required).\nVerified on Internshala (echotalk.in).\nResponsibilities: Design full-stack web apps in React.js and Node.js, integrate REST APIs, debug performance, and write tests.",
            now,
            now,
        ),
        (
            "Associate Backend Developer (Part Time)",
            "Desnor Destination",
            "Remote (India / Delhi)",
            "remote",
            300000,
            450000,
            "saved",
            "https://internshala.com/job/detail/fresher-remote-part-time-associate-backend-developer-work-from-home-part-time-job-at-desnor-destination1796457815",
            json.dumps(["fresher-job", "internshala", "node.js", "python", "django", "mysql"]),
            "Pay: ₹3,00,000 - ₹4,50,000 /year (No experience required).\nVerified on Internshala (founded 2017, Delhi).\nResponsibilities: Design backend solutions and RESTful APIs for the travel platform and optimize database schemas.",
            now,
            now,
        ),
        (
            "Front-End Developer (ReactJS)",
            "Bhumio",
            "Remote (India)",
            "remote",
            400000,
            500000,
            "saved",
            "https://wellfound.com/jobs/3833952-front-end-developer-reactjs",
            json.dumps(["fresher-job", "wellfound", "reactjs", "typescript", "material-ui"]),
            "Pay: ₹4L – ₹5L /year (1 year experience required).\nVerified on Wellfound (bhumio.com, Early Stage real estate tech).\nResponsibilities: Build responsive ReactJS/Material UI interfaces, integrate backend APIs, and write unit tests.",
            now,
            now,
        ),
        (
            "Founding Software Engineer",
            "Neugence Technology",
            "Remote (India / Gurugram)",
            "remote",
            600000,
            1000000,
            "interviewing",
            "https://wellfound.com/jobs/4742380-founding-software-engineer",
            json.dumps(["fresher-job", "wellfound", "react.js", "node.js", "tauri", "mcp"]),
            "Pay: ₹6L – ₹10L /year + 0.0% – 5.0% equity (1 year experience required).\nVerified on Wellfound (acehub.ai / WhipScribe).\nResponsibilities: Work with founding team on desktop/web engineering, APIs, AI workflows, and MCP integrations.",
            now,
            now,
        ),
        (
            "PHP / Laravel Developer",
            "Mayura Consultancy Services",
            "Remote (India)",
            "remote",
            300000,
            550000,
            "saved",
            "https://cutshort.io/job/PHP-Laravel-Developer-Mayura-Consultancy-Services-9F5lzsYy",
            json.dumps(["fresher-job", "cutshort", "php", "laravel", "mysql", "rest-apis"]),
            "Pay: ₹3L - ₹5.5L /year (0 - 7 years experience).\nVerified on Cutshort (mayuraconsultancy.com).\nResponsibilities: Build Laravel MVC apps with Eloquent ORM, REST APIs with JWT/Sanctum, and optimize DB queries.",
            now,
            now,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO jobs (
            title, company, location, work_mode, salary_min, salary_max,
            status, url, tags_json, notes, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        samples,
    )


def _row_to_job(row: sqlite3.Row) -> JobOut:
    return JobOut(
        id=row["id"],
        title=row["title"],
        company=row["company"],
        location=row["location"],
        work_mode=WorkMode(row["work_mode"]),
        salary_min=row["salary_min"],
        salary_max=row["salary_max"],
        status=JobStatus(row["status"]),
        url=row["url"],
        tags=json.loads(row["tags_json"] or "[]"),
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_jobs(
    q: Optional[str] = None,
    status: Optional[JobStatus] = None,
    work_mode: Optional[WorkMode] = None,
    min_salary: Optional[int] = None,
    role_type: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> list[JobOut]:
    clauses: list[str] = []
    params: list[object] = []

    if q:
        like = f"%{q.strip().lower()}%"
        clauses.append(
            "(LOWER(title) LIKE ? OR LOWER(company) LIKE ? OR LOWER(location) LIKE ? OR LOWER(tags_json) LIKE ?)"
        )
        params.extend([like, like, like, like])
    if status is not None:
        clauses.append("status = ?")
        params.append(status.value)
    if work_mode is not None:
        clauses.append("work_mode = ?")
        params.append(work_mode.value)
    if min_salary is not None and min_salary > 0:
        clauses.append("(salary_max >= ? OR salary_min >= ?)")
        params.extend([min_salary, min_salary])
    if role_type == "internship":
        clauses.append("(LOWER(tags_json) LIKE '%internship%' OR LOWER(title) LIKE '%intern%')")
    elif role_type == "fresher":
        clauses.append("(LOWER(tags_json) LIKE '%fresher-job%' OR (LOWER(tags_json) NOT LIKE '%internship%' AND LOWER(title) NOT LIKE '%intern%'))")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM jobs {where_sql} ORDER BY updated_at DESC, id DESC;"

    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_job(r) for r in rows]


def get_job(job_id: int, db_path: Optional[Path] = None) -> Optional[JobOut]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
    return _row_to_job(row) if row else None


def create_job(payload: JobCreate, db_path: Optional[Path] = None) -> JobOut:
    now = _utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO jobs (
                title, company, location, work_mode, salary_min, salary_max,
                status, url, tags_json, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload.title,
                payload.company,
                payload.location,
                payload.work_mode.value,
                payload.salary_min,
                payload.salary_max,
                payload.status.value,
                payload.url,
                json.dumps(payload.tags),
                payload.notes,
                now,
                now,
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (new_id,)).fetchone()
    return _row_to_job(row)


def update_job(job_id: int, payload: JobUpdate, db_path: Optional[Path] = None) -> Optional[JobOut]:
    existing = get_job(job_id, db_path)
    if not existing:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return existing

    new_min = updates.get("salary_min", existing.salary_min)
    new_max = updates.get("salary_max", existing.salary_max)
    if new_min is not None and new_max is not None and new_max < new_min:
        raise ValueError("salary_max must be greater than or equal to salary_min.")

    field_map: dict[str, object] = {}
    for col in ("title", "company", "location", "salary_min", "salary_max", "url", "notes"):
        if col in updates:
            field_map[col] = updates[col]
    if "work_mode" in updates and updates["work_mode"] is not None:
        field_map["work_mode"] = updates["work_mode"].value
    if "status" in updates and updates["status"] is not None:
        field_map["status"] = updates["status"].value
    if "tags" in updates and updates["tags"] is not None:
        field_map["tags_json"] = json.dumps(updates["tags"])

    field_map["updated_at"] = _utc_now()

    set_sql = ", ".join(f"{k} = ?" for k in field_map.keys())
    params = list(field_map.values()) + [job_id]

    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE jobs SET {set_sql} WHERE id = ?;", params)
        row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
    return _row_to_job(row)


def delete_job(job_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM jobs WHERE id = ?;", (job_id,))
        return cur.rowcount > 0


def bulk_update_status(ids: list[int], new_status: JobStatus, db_path: Optional[Path] = None) -> int:
    if not ids:
        return 0
    now = _utc_now()
    placeholders = ",".join("?" for _ in ids)
    params: list[object] = [new_status.value, now, *ids]
    with get_conn(db_path) as conn:
        cur = conn.execute(
            f"UPDATE jobs SET status = ?, updated_at = ? WHERE id IN ({placeholders});",
            params,
        )
        return cur.rowcount


def upsert_scraped_jobs(jobs: list[JobCreate], db_path: Optional[Path] = None) -> tuple[int, int]:
    """Insert scraped jobs, skipping any whose apply URL already exists in SQLite."""
    if not jobs:
        return 0, 0

    now = _utc_now()
    inserted = 0
    skipped = 0

    with get_conn(db_path) as conn:
        existing_urls = {
            row["url"].strip()
            for row in conn.execute("SELECT url FROM jobs WHERE url IS NOT NULL;").fetchall()
            if row["url"]
        }

        to_insert: list[tuple[object, ...]] = []
        for job in jobs:
            norm_url = job.url.strip() if job.url else None
            if norm_url and norm_url in existing_urls:
                skipped += 1
                continue
            if norm_url:
                existing_urls.add(norm_url)
            to_insert.append(
                (
                    job.title,
                    job.company,
                    job.location,
                    job.work_mode.value,
                    job.salary_min,
                    job.salary_max,
                    job.status.value,
                    norm_url,
                    json.dumps(job.tags),
                    job.notes,
                    now,
                    now,
                )
            )

        if to_insert:
            conn.executemany(
                """
                INSERT INTO jobs (
                    title, company, location, work_mode, salary_min, salary_max,
                    status, url, tags_json, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                to_insert,
            )
            inserted = len(to_insert)

    return inserted, skipped


def get_stats(db_path: Optional[Path] = None) -> PipelineStats:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM jobs GROUP BY status;"
        ).fetchall()
        avg_row = conn.execute(
            """
            SELECT AVG((COALESCE(salary_min, salary_max) + COALESCE(salary_max, salary_min)) / 2.0) AS mid
            FROM jobs
            WHERE salary_min IS NOT NULL OR salary_max IS NOT NULL;
            """
        ).fetchone()

    counts = {s.value: 0 for s in JobStatus}
    for r in rows:
        counts[r["status"]] = r["cnt"]

    total = sum(counts.values())
    avg_mid = int(round(avg_row["mid"])) if avg_row and avg_row["mid"] is not None else None
    return PipelineStats(
        total=total,
        saved=counts["saved"],
        applied=counts["applied"],
        interviewing=counts["interviewing"],
        offer=counts["offer"],
        archived=counts["archived"],
        avg_salary_mid=avg_mid,
    )
