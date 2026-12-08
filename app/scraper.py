from __future__ import annotations

import asyncio
import re
from typing import Iterable, Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.models import JobCreate, JobStatus, WorkMode

ALLOWED_SCRAPE_HOSTS = frozenset(
    {
        "internshala.com",
        "wellfound.com",
        "cutshort.io",
        "remoteok.com",
        "www.arbeitnow.com",
    }
)
_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def _slugify(text: str) -> str:
    normalized = text.strip().lower()
    normalized = normalized.replace("c++", "c-plus-plus").replace("c#", "c-sharp")
    return re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")


def _assert_allowed_url(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in ALLOWED_SCRAPE_HOSTS:
        raise ValueError(f"Disallowed scrape target: {url}")
    return url


def _parse_salary_inr_annual(text: str) -> tuple[Optional[int], Optional[int]]:
    """Parse monthly stipend or annual LPA/INR text into annual (min, max) INR."""
    clean = text.replace(",", "").strip()
    lower = clean.lower()
    if not clean or "unpaid" in lower:
        return None, None

    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", clean)]
    if not nums:
        return None, None

    if "lpa" in lower or "/year" in lower or "year" in lower:
        scale = 100_000 if ("lpa" in lower or max(nums) < 100) else 1
    elif "/month" in lower or "month" in lower:
        scale = 12
    else:
        scale = 100_000 if max(nums) < 100 else 12

    sal_min = int(round(nums[0] * scale))
    sal_max = int(round((nums[1] if len(nums) > 1 else nums[0]) * scale))
    if sal_max < sal_min:
        sal_max = sal_min
    return sal_min, sal_max


def _detect_work_mode(card_text: str, location_text: str) -> WorkMode:
    combined = f"{card_text} {location_text}".lower()
    if "work from home" in combined or "remote" in combined or "wfh" in combined:
        return WorkMode.REMOTE
    if "hybrid" in combined:
        return WorkMode.HYBRID
    return WorkMode.ONSITE


def parse_internshala_html(
    html: str,
    query: str,
    allowed_modes: set[WorkMode],
    min_stipend: int,
    is_fresher_job: bool = False,
) -> list[JobCreate]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(".individual_internship")
    results: list[JobCreate] = []
    min_annual = min_stipend * 12

    for card in cards:
        title_el = card.select_one(".job-internship-name a, .job-internship-name, .profile a")
        company_el = card.select_one(".company-name, .company_name p")
        loc_el = card.select_one(".locations, .location_link")
        stipend_el = card.select_one(".stipend")

        if not title_el or not company_el:
            continue

        title = " ".join(title_el.get_text(" ", strip=True).split())[:140]
        company = " ".join(company_el.get_text(" ", strip=True).split())[:100]
        location = " ".join(loc_el.get_text(" ", strip=True).split())[:100] if loc_el else "India"
        stipend_raw = " ".join(stipend_el.get_text(" ", strip=True).split()) if stipend_el else ""

        href = card.get("data-href") or (title_el.get("href") if title_el.name == "a" else None)
        if not href:
            link_el = card.select_one("a.job-title-href")
            href = link_el.get("href") if link_el else None
        if not href:
            continue

        apply_url = href if href.startswith("https://") else f"https://internshala.com{href}"
        if urlparse(apply_url).hostname not in ALLOWED_SCRAPE_HOSTS:
            continue

        work_mode = _detect_work_mode(card.get_text(" ", strip=True), location)
        if allowed_modes and work_mode not in allowed_modes:
            continue

        sal_min, sal_max = _parse_salary_inr_annual(stipend_raw)
        if min_stipend > 0 and (sal_max is None or sal_max < min_annual):
            continue

        role_type = "fresher-job" if is_fresher_job else "internship"
        tags = [role_type, "internshala"]
        q_slug = _slugify(query)
        if q_slug:
            tags.append(q_slug[:32])

        notes = f"Pay: {stipend_raw or 'Listed on Internshala'}\nSource: Internshala ({work_mode.value})"
        results.append(
            JobCreate(
                title=title,
                company=company,
                location=location or "India",
                work_mode=work_mode,
                salary_min=sal_min,
                salary_max=sal_max,
                status=JobStatus.SAVED,
                url=apply_url,
                tags=tags,
                notes=notes,
            )
        )

    return results


def build_internshala_urls(
    query: str,
    work_modes: Iterable[WorkMode],
    city: str,
    max_pages: int = 2,
) -> list[tuple[str, bool, str]]:
    q_slug = _slugify(query) or "software"
    city_slug = _slugify(city)
    is_all_india = not city_slug or city_slug in {"all-india", "india", "all"}
    modes = set(work_modes)

    base_paths: list[tuple[str, bool]] = []
    if WorkMode.REMOTE in modes:
        base_paths.append((f"https://internshala.com/internships/work-from-home-{q_slug}-internships", False))
        base_paths.append((f"https://internshala.com/jobs/work-from-home-{q_slug}-jobs", True))

    if WorkMode.HYBRID in modes or WorkMode.ONSITE in modes:
        if is_all_india:
            base_paths.append((f"https://internshala.com/internships/{q_slug}-internship", False))
            base_paths.append((f"https://internshala.com/jobs/{q_slug}-jobs", True))
        else:
            base_paths.append((f"https://internshala.com/internships/{q_slug}-internship-in-{city_slug}", False))
            base_paths.append((f"https://internshala.com/jobs/{q_slug}-jobs-in-{city_slug}", True))

    urls: list[tuple[str, bool, str]] = []
    for base, is_job in base_paths:
        for page in range(1, max_pages + 1):
            page_url = f"{base}/" if page == 1 else f"{base}/page-{page}/"
            urls.append((_assert_allowed_url(page_url), is_job, query))
    return urls


def _parse_remoteok_json(
    data: object,
    keywords: list[str],
    allowed_modes: set[WorkMode],
) -> list[JobCreate]:
    if WorkMode.REMOTE not in allowed_modes or not isinstance(data, list):
        return []
    results: list[JobCreate] = []
    kw_lower = [k.lower() for k in keywords if k]
    for item in data[1:]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("position") or "").strip()
        company = str(item.get("company") or "").strip()
        url = str(item.get("url") or "").strip()
        tags = [str(t).lower()[:32] for t in (item.get("tags") or []) if t]
        haystack = f"{title} {' '.join(tags)}".lower()
        if not title or not company or not url:
            continue
        if kw_lower and not any(k in haystack for k in kw_lower):
            continue
        sal_min = item.get("salary_min")
        sal_max = item.get("salary_max")
        inr_min = int(sal_min * 84) if isinstance(sal_min, (int, float)) and sal_min > 0 else None
        inr_max = int(sal_max * 84) if isinstance(sal_max, (int, float)) and sal_max > 0 else None
        if inr_min and inr_max and inr_max < inr_min:
            inr_max = inr_min
        try:
            results.append(
                JobCreate(
                    title=title[:140],
                    company=company[:100],
                    location=str(item.get("location") or "Remote")[:100],
                    work_mode=WorkMode.REMOTE,
                    salary_min=inr_min,
                    salary_max=inr_max,
                    status=JobStatus.SAVED,
                    url=url[:500],
                    tags=["fresher-job", "remoteok", *tags[:6]],
                    notes="Source: RemoteOK public JSON feed",
                )
            )
        except ValueError:
            continue
        if len(results) >= 20:
            break
    return results


def _parse_arbeitnow_json(
    data: object,
    keywords: list[str],
    allowed_modes: set[WorkMode],
) -> list[JobCreate]:
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        return []
    results: list[JobCreate] = []
    kw_lower = [k.lower() for k in keywords if k]
    for item in data["data"]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        company = str(item.get("company_name") or "").strip()
        url = str(item.get("url") or "").strip()
        is_remote = bool(item.get("remote"))
        mode = WorkMode.REMOTE if is_remote else WorkMode.ONSITE
        if mode not in allowed_modes:
            continue
        tags = [str(t).lower()[:32] for t in (item.get("tags") or []) if t]
        haystack = f"{title} {' '.join(tags)}".lower()
        if not title or not company or not url:
            continue
        if kw_lower and not any(k in haystack for k in kw_lower):
            continue
        try:
            results.append(
                JobCreate(
                    title=title[:140],
                    company=company[:100],
                    location=str(item.get("location") or ("Remote" if is_remote else "Global"))[:100],
                    work_mode=mode,
                    status=JobStatus.SAVED,
                    url=url[:500],
                    tags=["fresher-job", "arbeitnow", *tags[:6]],
                    notes="Source: Arbeitnow public JSON feed",
                )
            )
        except ValueError:
            continue
        if len(results) >= 20:
            break
    return results


async def scrape_live_jobs(
    query: str,
    work_modes: list[WorkMode],
    city: str,
    min_stipend: int,
    max_pages: int = 2,
    queries: Optional[list[str]] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> tuple[list[JobCreate], dict[str, str]]:
    """Fetch Internshala (parallel pages), RemoteOK, and Arbeitnow concurrently via asyncio.gather."""
    allowed_modes = set(work_modes) if work_modes else {WorkMode.REMOTE, WorkMode.HYBRID, WorkMode.ONSITE}
    keyword_list = [q.strip() for q in (queries or [query]) if q and q.strip()][:4]

    targets: list[tuple[str, bool, str]] = []
    for kw in keyword_list:
        targets.extend(build_internshala_urls(kw, allowed_modes, city, max_pages=max_pages))

    collected: list[JobCreate] = []
    seen_urls: set[str] = set()
    source_status: dict[str, str] = {}

    def _add_unique(items: list[JobCreate]) -> int:
        added = 0
        for item in items:
            if item.url and item.url not in seen_urls:
                seen_urls.add(item.url)
                collected.append(item)
                added += 1
        return added

    sem = asyncio.Semaphore(6)

    async with httpx.AsyncClient(
        headers={"User-Agent": _USER_AGENT},
        timeout=10.0,
        follow_redirects=False,
        transport=transport,
    ) as client:

        async def _fetch_internshala_page(url: str, is_job: bool, kw: str) -> list[JobCreate]:
            async with sem:
                resp = await client.get(url)
                if resp.status_code == 200:
                    return parse_internshala_html(
                        resp.text,
                        query=kw,
                        allowed_modes=allowed_modes,
                        min_stipend=min_stipend,
                        is_fresher_job=is_job,
                    )
                return []

        async def _fetch_remoteok() -> tuple[str, list[JobCreate]]:
            try:
                resp = await client.get(_assert_allowed_url("https://remoteok.com/api"))
                if resp.status_code == 200:
                    return "ok", _parse_remoteok_json(resp.json(), keyword_list, allowed_modes)
                return f"skipped (HTTP {resp.status_code})", []
            except (httpx.HTTPError, ValueError):
                return "skipped (unreachable)", []

        async def _fetch_arbeitnow() -> tuple[str, list[JobCreate]]:
            try:
                resp = await client.get(_assert_allowed_url("https://www.arbeitnow.com/api/job-board-api"))
                if resp.status_code == 200:
                    return "ok", _parse_arbeitnow_json(resp.json(), keyword_list, allowed_modes)
                return f"skipped (HTTP {resp.status_code})", []
            except (httpx.HTTPError, ValueError):
                return "skipped (unreachable)", []

        internshala_tasks = [_fetch_internshala_page(u, j, k) for u, j, k in targets]
        all_results = await asyncio.gather(
            *internshala_tasks,
            _fetch_remoteok(),
            _fetch_arbeitnow(),
            return_exceptions=True,
        )

        internshala_results = all_results[: len(internshala_tasks)]
        rok_res = all_results[len(internshala_tasks)]
        arb_res = all_results[len(internshala_tasks) + 1]

        internshala_hits = 0
        for res in internshala_results:
            if isinstance(res, list):
                internshala_hits += _add_unique(res)
        source_status["internshala"] = f"ok ({internshala_hits} matched)"

        if isinstance(rok_res, tuple):
            status_str, items = rok_res
            rok_hits = _add_unique(items)
            source_status["remoteok"] = f"ok ({rok_hits} matched)" if status_str == "ok" else status_str
        else:
            source_status["remoteok"] = "skipped (error)"

        if isinstance(arb_res, tuple):
            status_str, items = arb_res
            arb_hits = _add_unique(items)
            source_status["arbeitnow"] = f"ok ({arb_hits} matched)" if status_str == "ok" else status_str
        else:
            source_status["arbeitnow"] = "skipped (error)"

    return collected, source_status
