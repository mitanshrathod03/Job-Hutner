# The Job Hunter — High-Volume Career Engine

A local-first, live-search job & internship career platform built with **FastAPI**, **SQLite**, and a **minimalist editorial UI** (Dark & Light modes).

## Features
- **High-Volume Live Scraper (`POST /api/scrape`):** Paginates through Pages 1–5 on Internshala (Remote, Hybrid, and Onsite across India or specific cities) plus public JSON feeds from RemoteOK and Arbeitnow, with automatic URL deduplication.
- **Preset Keyword Packs:** One-click multi-keyword sweeps (`Python & AI`, `Full Stack / React`, `Backend / APIs`, `Mobile / Flutter`).
- **Editorial Workspace UI:** Dark/Light theme toggle, 50-row pagination, Salary Range slider, Role Type filter (`All Roles`, `Internships Only`, `Full-Time Fresher`), `%` Match Score badges, Bulk Actions (`Mark Applied`, `Export Selected CSV`), **Copy Cover Note**, and Toast notifications.
- **Public Demo Safe-Mode (`DEMO_MODE`):** Set `DEMO_MODE=true` for public deployments so visitors can browse, filter, export CSV, and run scrapes while blocking destructive/personal writes (`POST /api/jobs`, `PATCH`, `DELETE`, `bulk-status`) with `HTTP 403`.
- **Security-Hardened:** Sliding-window rate limiting on `/api/scrape` (`10 req/min/IP`), `16KB` request payload cap (`HTTP 413`), HTML-entity sanitization, strict CSP (`default-src 'self'`), `X-Frame-Options: DENY`, `application/json` enforcement, and SSRF allowlist.

## Quick Start (Local)
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```
Open `http://127.0.0.1:8000` (API docs at `http://127.0.0.1:8000/api/docs`).

## 1-Click / Fast Deploy (Render & Railway)
1. Push this repository to GitHub.
2. **On Render:**
   - Click **New + → Web Service** and connect your GitHub repo.
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (also defined in `Procfile`).
   - **Environment Variables:** Add `DEMO_MODE=true` for a safe public read-only demo (or `DEMO_MODE=false` for private use).
3. **On Railway:**
   - Click **New Project → Deploy from GitHub repo**; Railway automatically detects `Procfile` and `requirements.txt`.
   - Set `DEMO_MODE=true` in **Variables** if sharing publicly.

## Running Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

See [SECURITY_AUDIT.md](./SECURITY_AUDIT.md) for the security review and [tut.pdf](./tut.pdf) for the beginner-friendly architecture & interview guide.
