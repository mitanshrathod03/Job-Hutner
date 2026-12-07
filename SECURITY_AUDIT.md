# Security Audit Report — The Job Hunter

**Scope:** `app/main.py`, `app/db.py`, `app/models.py`, `app/security.py`, `app/static/`  
**Methodology:** Data-flow tracing, OWASP Top 10 (2021) & ASVS review, and automated verification (`pytest`).

---

## 1. Threat Model & Data Flow
1. **Entry Points:** HTTP `GET /`, `GET /api/health`, `GET /api/stats`, `GET /api/jobs`, `POST /api/jobs`, `PATCH /api/jobs/{id}`, `DELETE /api/jobs/{id}`.
2. **Validation Layer (`app/models.py`):** Pydantic v2 models enforce strict types, bounded string lengths (`title <= 140`, `notes <= 4000`, `url <= 500`), enum constraints (`JobStatus`, `WorkMode`), salary range integrity (`salary_max >= salary_min`), and `http`/`https` URL scheme validation.
3. **Middleware (`app/security.py`):** `SecurityHeadersMiddleware` enforces `application/json` on mutating `/api/` requests (`POST`, `PUT`, `PATCH`) and attaches defense-in-depth HTTP headers to all responses.
4. **Persistence (`app/db.py`):** Local SQLite (`PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`) using parameterized `?` queries exclusively.
5. **Client Rendering (`app/static/app.js`):** DOM updates use `textContent` and `createElement` only (no `innerHTML`), plus client-side `isSafeHttpUrl()` verification with `rel="noopener noreferrer"`.

---

## 2. Findings & Controls Verified

| Control / Risk Area | Status | Implementation & Verification |
| :--- | :--- | :--- |
| **SQL Injection (A03)** | Mitigated | All SQLite queries use `?` parameter binding; dynamic `UPDATE` column names are derived strictly from an internal allowlist in `app/db.py`. Verified by `test_sql_injection_search_is_safe`. |
| **Stored / DOM XSS (A03)** | Mitigated | Zero `innerHTML` usage in `app/static/app.js`; strict CSP (`default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'`); `javascript:`/`data:` URLs rejected at both API (`_validate_http_url`) and UI (`isSafeHttpUrl`). Verified by `test_rejects_javascript_url_and_bad_salary_range`. |
| **Clickjacking & MIME Sniffing (A05)** | Mitigated | `X-Frame-Options: DENY`, `frame-ancestors 'none'`, and `X-Content-Type-Options: nosniff` applied globally. |
| **Cross-Site Request Forgery** | Mitigated | Same-origin deployment (no wildcard CORS) + `415 Unsupported Media Type` on non-JSON mutating API requests. Verified by `test_requires_json_content_type_on_mutations`. |
| **Information Disclosure** | Mitigated | `Cache-Control: no-store` on `/api/*`; ReDoc disabled; Pydantic validation errors return structured `422` responses without stack traces. |

---

## 3. Residual Risk & Production Recommendations
- **Authentication:** Currently designed as a single-user local-first ledger without login. If deployed to a shared network or cloud host, add OAuth2/OIDC or session-based authentication and per-user row ownership checks (IDOR prevention).
- **HTTPS / HSTS:** Terminate TLS at a reverse proxy (e.g., Caddy or Nginx) and enable `Strict-Transport-Security` before exposing beyond `localhost`.
- **Rate Limiting:** Add per-IP rate limiting at the reverse proxy or via middleware if exposed publicly.
