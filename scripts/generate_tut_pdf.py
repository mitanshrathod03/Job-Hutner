from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _draw_box(ax, x, y, w, h, title, subtitle, facecolor="#FFFFFF", edgecolor="#141413", title_color="#141413"):
    box = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.03",
        linewidth=1.5,
        edgecolor=edgecolor,
        facecolor=facecolor,
    )
    ax.add_patch(box)
    ax.text(x + w / 2, y + h * 0.63, title, ha="center", va="center", fontsize=10, fontweight="bold", color=title_color)
    ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center", fontsize=8, color="#5C5A55")


def generate_diagrams(out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. System Architecture Diagram
    fig, ax = plt.subplots(figsize=(9.5, 4.2), dpi=200)
    fig.patch.set_facecolor("#FAF8F5")
    ax.set_facecolor("#FAF8F5")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.5)
    ax.axis("off")

    ax.text(
        5.0,
        4.18,
        "The Job Hunter — Layered Architecture",
        ha="center",
        va="center",
        fontsize=13,
        fontweight="bold",
        color="#141413",
    )

    _draw_box(ax, 0.3, 2.2, 2.1, 1.35, "Browser UI", "index.html + styles.css\napp.js (textContent only)", facecolor="#FFFFFF", edgecolor="#141413")
    _draw_box(ax, 2.9, 2.2, 2.1, 1.35, "Security Middleware", "security.py\nCSP, X-Frame, JSON check", facecolor="#F7EAE6", edgecolor="#C84B31", title_color="#C84B31")
    _draw_box(ax, 5.5, 2.2, 2.0, 1.35, "FastAPI + Pydantic", "main.py + models.py\nRoutes & input validation", facecolor="#FFFFFF", edgecolor="#141413")
    _draw_box(ax, 8.0, 2.2, 1.7, 1.35, "SQLite DB", "db.py + job_hunter.db\nParameterized ? SQL", facecolor="#EAF6EE", edgecolor="#1B6B3A", title_color="#1B6B3A")

    _draw_box(ax, 2.9, 0.4, 4.6, 1.05, "Automated Verification (tests/test_app.py)", "6 pytest checks: CRUD lifecycle, SQLi safety, XSS URL rejection, CSP & 415 enforcement", facecolor="#FFFFFF", edgecolor="#5C5A55")

    arrow_kw = dict(arrowstyle="->", lw=1.6, color="#141413")
    ax.annotate("", xy=(2.85, 2.88), xytext=(2.45, 2.88), arrowprops=arrow_kw)
    ax.annotate("", xy=(5.45, 2.88), xytext=(5.05, 2.88), arrowprops=arrow_kw)
    ax.annotate("", xy=(7.95, 2.88), xytext=(7.55, 2.88), arrowprops=arrow_kw)
    ax.annotate("", xy=(5.2, 2.15), xytext=(5.2, 1.50), arrowprops=dict(arrowstyle="->", lw=1.2, ls="--", color="#5C5A55"))

    arch_path = out_dir / "arch_diagram.png"
    plt.tight_layout()
    plt.savefig(arch_path, dpi=200, facecolor="#FAF8F5")
    plt.close(fig)

    # 2. Request & Security Flow Diagram
    fig2, ax2 = plt.subplots(figsize=(9.5, 3.8), dpi=200)
    fig2.patch.set_facecolor("#FAF8F5")
    ax2.set_facecolor("#FAF8F5")
    ax2.set_xlim(0, 10)
    ax2.set_ylim(0, 4.0)
    ax2.axis("off")

    ax2.text(
        5.0,
        3.68,
        "Write Request & Security Flow (POST /api/jobs or PATCH /api/jobs/{id})",
        ha="center",
        va="center",
        fontsize=12.5,
        fontweight="bold",
        color="#141413",
    )

    steps = [
        ("1. UI Action", "User submits form\nfetch() sends JSON", "#FFFFFF", "#141413"),
        ("2. Middleware", "Requires Content-Type:\napplication/json (else 415)", "#F7EAE6", "#C84B31"),
        ("3. Pydantic", "Checks lengths, enums,\nsalary & http/https URL", "#FFFFFF", "#141413"),
        ("4. SQLite", "Executes ?-bound SQL\nCommits WAL transaction", "#EAF6EE", "#1B6B3A"),
        ("5. Safe Render", "Returns JSON + CSP\napp.js uses textContent", "#FFFFFF", "#141413"),
    ]
    xs = [0.25, 2.2, 4.15, 6.1, 8.05]
    for idx, (t, sub, fc, ec) in enumerate(steps):
        _draw_box(ax2, xs[idx], 1.55, 1.7, 1.5, t, sub, facecolor=fc, edgecolor=ec, title_color=ec)
        if idx < len(steps) - 1:
            ax2.annotate("", xy=(xs[idx + 1] - 0.04, 2.3), xytext=(xs[idx] + 1.74, 2.3), arrowprops=arrow_kw)

    ax2.text(
        5.0,
        0.75,
        "If any validation fails -> HTTP 422 (no stack trace leaked). Non-JSON mutation -> HTTP 415.",
        ha="center",
        va="center",
        fontsize=9,
        style="italic",
        color="#5C5A55",
    )

    flow_path = out_dir / "flow_diagram.png"
    plt.tight_layout()
    plt.savefig(flow_path, dpi=200, facecolor="#FAF8F5")
    plt.close(fig2)

    return arch_path, flow_path


def build_pdf(output_path: Path) -> None:
    diagrams_dir = output_path.parent / "docs"
    arch_png, flow_png = generate_diagrams(diagrams_dir)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="The Job Hunter — Beginner Tutorial, Architecture & Interview Guide",
        author="Job Hunter Project",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EditorialTitle",
        parent=styles["Title"],
        fontName="Times-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#141413"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "EditorialSubtitle",
        parent=styles["Normal"],
        fontName="Times-Italic",
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#5C5A55"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "EditorialH2",
        parent=styles["Heading2"],
        fontName="Times-Bold",
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#C84B31"),
        spaceBefore=12,
        spaceAfter=6,
    )
    h3_style = ParagraphStyle(
        "EditorialH3",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#141413"),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "EditorialBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14.5,
        textColor=colors.HexColor("#141413"),
        spaceAfter=6,
    )
    code_style = ParagraphStyle(
        "EditorialCode",
        parent=styles["Code"],
        fontName="Courier",
        fontSize=8.8,
        leading=12.5,
        backColor=colors.HexColor("#FAF8F5"),
        textColor=colors.HexColor("#141413"),
        leftIndent=8,
        rightIndent=8,
        spaceBefore=4,
        spaceAfter=8,
    )

    story = [
        Paragraph("The Job Hunter", title_style),
        Paragraph("Beginner-Friendly Architecture Guide, Code Walkthrough & Interview Prep", subtitle_style),
        Paragraph(
            "Welcome! This guide explains how <b>The Job Hunter</b> works from top to bottom—even if you are new to "
            "FastAPI, SQLite, or web security. It tracks real remote Indian internships and fresher roles in a local "
            "SQLite database and serves a clean, newspaper-inspired interface.",
            body_style,
        ),
        Paragraph("1. Visual System Architecture", h2_style),
        Image(str(arch_png), width=6.8 * inch, height=3.0 * inch),
        Spacer(1, 6),
        Paragraph("2. How a Request Travels Safely (Request Flow)", h2_style),
        Image(str(flow_png), width=6.8 * inch, height=2.7 * inch),
        Spacer(1, 6),
        Paragraph("3. Quick Start Commands", h2_style),
        Paragraph(
            "python -m venv .venv<br/>"
            ".\\.venv\\Scripts\\pip.exe install -r requirements.txt<br/>"
            ".\\.venv\\Scripts\\uvicorn.exe app.main:app --reload<br/>"
            ".\\.venv\\Scripts\\python.exe -m pytest -v",
            code_style,
        ),
        PageBreak(),
        Paragraph("4. Plain-English Walkthrough of Every File", h2_style),
        Paragraph("app/main.py — The Traffic Controller (FastAPI Routes)", h3_style),
        Paragraph(
            "Think of <b>main.py</b> as the reception desk. When your browser visits <i>/</i>, it serves <i>index.html</i>. "
            "When the JavaScript frontend asks for jobs (<i>GET /api/jobs</i>), logs a new role (<i>POST /api/jobs</i>), "
            "updates notes/stage (<i>PATCH /api/jobs/{id}</i>), or deletes an entry (<i>DELETE /api/jobs/{id}</i>), "
            "<i>main.py</i> routes each request to the right database function and returns clean JSON. On startup, its "
            "<i>lifespan</i> hook calls <i>init_db()</i> so the SQLite tables and 10 real Indian jobs exist automatically.",
            body_style,
        ),
        Paragraph("app/models.py — The Bouncer (Pydantic Validation)", h3_style),
        Paragraph(
            "Before any data touches the database, <b>models.py</b> checks it. <i>JobCreate</i> and <i>JobUpdate</i> "
            "make sure titles aren't empty, notes stay under 4,000 characters, salaries aren't negative (and max &gt;= min), "
            "and URLs only start with <i>http://</i> or <i>https://</i>. If someone tries to sneak in a malicious "
            "<i>javascript:alert(1)</i> link, Pydantic rejects it with HTTP 422.",
            body_style,
        ),
        Paragraph("app/db.py — The Filing Cabinet (SQLite Persistence)", h3_style),
        Paragraph(
            "<b>db.py</b> talks to <i>job_hunter.db</i> using Python's built-in <i>sqlite3</i> module. It enables WAL "
            "(Write-Ahead Logging) for smooth reads/writes and uses <i>?</i> placeholders in every SQL query. Why? Because "
            "parameterized queries treat user text strictly as data, never as SQL commands—making SQL injection impossible. "
            "On an empty database, it seeds 10 verified Indian roles from Internshala, Wellfound, and Cutshort.",
            body_style,
        ),
        Paragraph("app/security.py — The Security Guard (HTTP Headers & CSRF Defense)", h3_style),
        Paragraph(
            "<b>security.py</b> wraps every HTTP response with protective headers: <i>Content-Security-Policy</i> blocks "
            "inline scripts, <i>X-Frame-Options: DENY</i> stops other sites from embedding our app in an iframe "
            "(clickjacking), and <i>X-Content-Type-Options: nosniff</i> prevents MIME-type tricks. It also rejects "
            "<i>POST/PUT/PATCH</i> API calls that don't send <i>Content-Type: application/json</i> (HTTP 415).",
            body_style,
        ),
        Paragraph("app/static/app.js — The Safe Painter (Frontend Logic)", h3_style),
        Paragraph(
            "<b>app.js</b> fetches data from <i>/api/jobs</i> and <i>/api/stats</i> and builds the UI using "
            "<i>document.createElement()</i> and <i>element.textContent</i>. It never uses <i>innerHTML</i> with user data, "
            "which eliminates DOM-based XSS. It also formats Indian salaries in Lakhs/year (₹) and double-checks external "
            "Apply links with <i>isSafeHttpUrl()</i> before rendering them with <i>rel='noopener noreferrer'</i>.",
            body_style,
        ),
        PageBreak(),
        Paragraph("5. 10 Realistic Interview Q&amp;As", h2_style),
    ]

    qas = [
        (
            "Q1. Why did you choose FastAPI + SQLite for this project?",
            "FastAPI gives automatic Pydantic request/response validation, async support, and OpenAPI docs out of the box. "
            "SQLite is zero-configuration, single-file, and ideal for a local-first personal ledger—with WAL mode handling concurrent reads cleanly.",
        ),
        (
            "Q2. How do you prevent SQL injection in db.py?",
            "Every SQL statement uses sqlite3 '?' parameter binding rather than string formatting. Even in update_job(), "
            "the dynamic SET column names are pulled from an internal allowlist, never from raw user keys.",
        ),
        (
            "Q3. How does your app stop Cross-Site Scripting (XSS)?",
            "Three layers: (1) Strict CSP (script-src 'self', no inline scripts), (2) app.js uses textContent instead of innerHTML, "
            "and (3) both Pydantic (_validate_http_url) and app.js (isSafeHttpUrl) block javascript: or data: URLs.",
        ),
        (
            "Q4. Why enforce Content-Type: application/json on POST/PATCH?",
            "HTML forms can only send application/x-www-form-urlencoded, multipart/form-data, or text/plain. Requiring "
            "application/json (returning HTTP 415 otherwise) blocks simple cross-origin form-based CSRF attacks.",
        ),
        (
            "Q5. What is the difference between JobCreate and JobUpdate in models.py?",
            "JobCreate requires mandatory fields like title and company. JobUpdate makes every field Optional so PATCH "
            "requests can update just status or notes without resending the entire object.",
        ),
        (
            "Q6. How do you handle partial salary updates safely?",
            "In update_job(), we merge incoming salary_min/salary_max with the existing database row values before checking "
            "that new_max >= new_min, raising ValueError (mapped to HTTP 422) if the range is invalid.",
        ),
        (
            "Q7. Why use FastAPI's lifespan context manager instead of @app.on_event?",
            "lifespan is the modern FastAPI pattern (replacing deprecated on_event). It guarantees init_db() runs cleanly "
            "before the server accepts traffic and works predictably inside TestClient.",
        ),
        (
            "Q8. How does your test suite isolate tests from production data?",
            "tests/test_app.py uses pytest's tmp_path fixture and sets JOB_HUNTER_DB to a temporary file per test, "
            "so tests never touch the real job_hunter.db.",
        ),
        (
            "Q9. Why did you add rel='noopener noreferrer' to external Apply links?",
            "It prevents the newly opened job board tab from accessing window.opener (tabnabbing) and avoids leaking "
            "the local referrer header.",
        ),
        (
            "Q10. What would you add before deploying this to a multi-user cloud server?",
            "I would add OAuth2/OIDC authentication, per-user row ownership checks (IDOR prevention) on every query, "
            "HTTPS termination with HSTS, and per-IP rate limiting.",
        ),
    ]

    for q, a in qas:
        story.append(Paragraph(q, h3_style))
        story.append(Paragraph(a, body_style))

    doc.build(story)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "tut.pdf"
    build_pdf(out)
    print(f"Generated {out} ({out.stat().st_size} bytes)")
