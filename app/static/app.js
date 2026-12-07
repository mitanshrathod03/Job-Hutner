"use strict";

const PAGE_SIZE = 50;
const MATCH_KEYWORDS = [
  "python", "ai", "fastapi", "react", "typescript", "javascript",
  "node", "sql", "backend", "full stack", "fullstack", "api", "llm",
];

const state = {
  jobs: [],
  selectedId: null,
  selectedBulkIds: new Set(),
  page: 1,
  filters: {
    q: "",
    status: "",
    work_mode: "",
    role_type: "",
    min_salary: 0,
  },
};

const els = {
  mastheadDate: document.getElementById("masthead-date"),
  themeToggleBtn: document.getElementById("theme-toggle-btn"),
  statTotal: document.getElementById("stat-total"),
  statSaved: document.getElementById("stat-saved"),
  statApplied: document.getElementById("stat-applied"),
  statInterviewing: document.getElementById("stat-interviewing"),
  statOffer: document.getElementById("stat-offer"),
  statAvg: document.getElementById("stat-avg"),
  scrapeForm: document.getElementById("scrape-form"),
  scrapeQuery: document.getElementById("scrape-query"),
  scrapeCity: document.getElementById("scrape-city"),
  scrapeStipend: document.getElementById("scrape-stipend"),
  scrapePages: document.getElementById("scrape-pages"),
  scrapeBtn: document.getElementById("scrape-btn"),
  scrapeStatus: document.getElementById("scrape-status"),
  presetBtns: document.querySelectorAll(".preset-btn[data-pack]"),
  exportCsvBtn: document.getElementById("export-csv-btn"),
  searchInput: document.getElementById("search-input"),
  roleTypeSelect: document.getElementById("role-type-select"),
  modeSelect: document.getElementById("mode-select"),
  salarySlider: document.getElementById("salary-slider"),
  salarySliderVal: document.getElementById("salary-slider-val"),
  statusPills: document.querySelectorAll(".pill[data-status]"),
  bulkBar: document.getElementById("bulk-bar"),
  bulkCount: document.getElementById("bulk-count"),
  bulkApplyBtn: document.getElementById("bulk-apply-btn"),
  bulkExportBtn: document.getElementById("bulk-export-btn"),
  bulkClearBtn: document.getElementById("bulk-clear-btn"),
  selectPageCb: document.getElementById("select-page-cb"),
  resultCount: document.getElementById("result-count"),
  jobList: document.getElementById("job-list"),
  prevPageBtn: document.getElementById("prev-page-btn"),
  nextPageBtn: document.getElementById("next-page-btn"),
  pageInfo: document.getElementById("page-info"),
  detailEmpty: document.getElementById("detail-empty"),
  detailCard: document.getElementById("detail-card"),
  detailUpdated: document.getElementById("detail-updated"),
  detailCompany: document.getElementById("detail-company"),
  detailMatchBadge: document.getElementById("detail-match-badge"),
  detailStatusBadge: document.getElementById("detail-status-badge"),
  detailTitle: document.getElementById("detail-title"),
  detailLocation: document.getElementById("detail-location"),
  detailMode: document.getElementById("detail-mode"),
  detailSalary: document.getElementById("detail-salary"),
  detailUrlWrap: document.getElementById("detail-url-wrap"),
  detailTags: document.getElementById("detail-tags"),
  detailStatusSelect: document.getElementById("detail-status-select"),
  detailNotes: document.getElementById("detail-notes"),
  saveNotesBtn: document.getElementById("save-notes-btn"),
  copyCoverBtn: document.getElementById("copy-cover-btn"),
  deleteJobBtn: document.getElementById("delete-job-btn"),
  openCreateBtn: document.getElementById("open-create-btn"),
  closeCreateBtn: document.getElementById("close-create-btn"),
  cancelCreateBtn: document.getElementById("cancel-create-btn"),
  createDialog: document.getElementById("create-dialog"),
  createForm: document.getElementById("create-form"),
  formError: document.getElementById("form-error"),
  toastContainer: document.getElementById("toast-container"),
};

function showToast(message, isError = false) {
  const toast = document.createElement("div");
  toast.className = "toast" + (isError ? " is-error" : "");
  toast.textContent = message;
  els.toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3500);
}

function formatSalary(min, max) {
  const fmt = (n) => {
    if (n >= 100000) {
      const lakhs = (n / 100000).toFixed(1).replace(/\.0$/, "");
      return `₹${lakhs}L/yr`;
    }
    return `₹${Math.round(n / 1000)}k/yr`;
  };
  if (min != null && max != null) return `${fmt(min)} – ${fmt(max)}`;
  if (min != null) return `${fmt(min)}+`;
  if (max != null) return `Up to ${fmt(max)}`;
  return "Undisclosed";
}

function isSafeHttpUrl(url) {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

function detectSource(job) {
  const url = (job.url || "").toLowerCase();
  if (url.includes("internshala.com")) return "Internshala";
  if (url.includes("remoteok.com")) return "RemoteOK";
  if (url.includes("arbeitnow.com")) return "Arbeitnow";
  if (url.includes("wellfound.com")) return "Wellfound";
  if (url.includes("cutshort.io")) return "Cutshort";
  const tags = job.tags || [];
  for (const s of ["internshala", "remoteok", "arbeitnow", "wellfound", "cutshort"]) {
    if (tags.includes(s)) return s.charAt(0).toUpperCase() + s.slice(1);
  }
  return "Manual";
}

function computeMatchScore(job) {
  const hay = `${job.title} ${(job.tags || []).join(" ")} ${job.notes || ""}`.toLowerCase();
  let hits = 0;
  for (const kw of MATCH_KEYWORDS) {
    if (hay.includes(kw)) hits += 1;
  }
  return Math.min(99, 55 + hits * 9);
}

function csvCell(value) {
  const raw = String(value ?? "");
  const safe = /^[=+\-@\t\r]/.test(raw) ? "'" + raw : raw;
  return '"' + safe.replace(/"/g, '""') + '"';
}

function exportJobsListToCsv(jobsList, filename = "job-hunter-export.csv") {
  const headers = [
    "ID", "Company", "Role Title", "Location", "Work Mode",
    "Source", "Match %", "Salary Min (INR/yr)", "Salary Max (INR/yr)",
    "Status", "Apply URL", "Tags",
  ];
  const rows = jobsList.map((j) =>
    [
      j.id, j.company, j.title, j.location, j.work_mode,
      detectSource(j), computeMatchScore(j),
      j.salary_min ?? "", j.salary_max ?? "", j.status,
      j.url ?? "", (j.tags || []).join("; "),
    ].map(csvCell).join(",")
  );
  const csvContent = [headers.map(csvCell).join(","), ...rows].join("\r\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(link.href);
  showToast(`Exported ${jobsList.length} jobs to CSV.`);
}

function buildCoverNote(job) {
  const skills = (job.tags || [])
    .filter((t) => !["internship", "fresher-job", "internshala", "wellfound", "cutshort", "remoteok", "arbeitnow"].includes(t))
    .slice(0, 3)
    .join(", ");
  const skillPhrase = skills ? `hands-on experience in ${skills}` : "strong full-stack engineering fundamentals";
  return (
    `Hi ${job.company} team — I'm excited to apply for the ${job.title} (${job.work_mode}) role.\n` +
    `I bring ${skillPhrase}, with a focus on clean architecture, fast iteration, and reliable delivery.\n` +
    `I'd love to share relevant project work and discuss how I can contribute right away.`
  );
}

async function apiJson(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && body.detail) {
        msg = Array.isArray(body.detail)
          ? body.detail.map((d) => d.msg).join("; ")
          : String(body.detail);
      }
    } catch {
      // keep fallback message
    }
    throw new Error(msg);
  }
  if (res.status === 204) return null;
  return res.json();
}

async function loadStats() {
  const stats = await apiJson("/api/stats");
  els.statTotal.textContent = String(stats.total);
  els.statSaved.textContent = String(stats.saved);
  els.statApplied.textContent = String(stats.applied);
  els.statInterviewing.textContent = String(stats.interviewing);
  els.statOffer.textContent = String(stats.offer);
  els.statAvg.textContent =
    stats.avg_salary_mid != null
      ? "₹" + (stats.avg_salary_mid / 100000).toFixed(1).replace(/\.0$/, "") + "L"
      : "—";
}

async function loadJobs() {
  const params = new URLSearchParams();
  if (state.filters.q) params.set("q", state.filters.q);
  if (state.filters.status) params.set("status", state.filters.status);
  if (state.filters.work_mode) params.set("work_mode", state.filters.work_mode);
  if (state.filters.role_type) params.set("role_type", state.filters.role_type);
  if (state.filters.min_salary > 0) params.set("min_salary", String(state.filters.min_salary));

  const query = params.toString();
  state.jobs = await apiJson(`/api/jobs${query ? "?" + query : ""}`);

  const totalPages = Math.max(1, Math.ceil(state.jobs.length / PAGE_SIZE));
  if (state.page > totalPages) state.page = totalPages;

  if (state.selectedId && !state.jobs.some((j) => j.id === state.selectedId)) {
    state.selectedId = state.jobs.length ? state.jobs[0].id : null;
  } else if (!state.selectedId && state.jobs.length) {
    state.selectedId = state.jobs[0].id;
  }

  renderList();
  renderDetail();
  updateBulkBar();
}

function getPageJobs() {
  const start = (state.page - 1) * PAGE_SIZE;
  return state.jobs.slice(start, start + PAGE_SIZE);
}

function updateBulkBar() {
  const count = state.selectedBulkIds.size;
  els.bulkCount.textContent = `${count} SELECTED`;
  els.bulkBar.classList.toggle("is-hidden", count === 0);
}

function renderList() {
  els.jobList.replaceChildren();
  els.resultCount.textContent = `${state.jobs.length} ${state.jobs.length === 1 ? "ENTRY" : "ENTRIES"}`;

  const totalPages = Math.max(1, Math.ceil(state.jobs.length / PAGE_SIZE));
  els.pageInfo.textContent = `PAGE ${state.page} OF ${totalPages}`;
  els.prevPageBtn.disabled = state.page <= 1;
  els.nextPageBtn.disabled = state.page >= totalPages;

  const pageJobs = getPageJobs();
  els.selectPageCb.checked =
    pageJobs.length > 0 && pageJobs.every((j) => state.selectedBulkIds.has(j.id));

  if (!pageJobs.length) {
    const empty = document.createElement("li");
    empty.className = "detail-empty";
    empty.textContent = "No opportunities match your current filter.";
    els.jobList.appendChild(empty);
    return;
  }

  for (const job of pageJobs) {
    const li = document.createElement("li");
    li.className = "job-item" + (job.id === state.selectedId ? " is-selected" : "");

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.className = "job-row-check";
    cb.checked = state.selectedBulkIds.has(job.id);
    cb.setAttribute("aria-label", `Select ${job.title}`);
    cb.addEventListener("click", (e) => {
      e.stopPropagation();
      if (cb.checked) state.selectedBulkIds.add(job.id);
      else state.selectedBulkIds.delete(job.id);
      updateBulkBar();
    });

    const body = document.createElement("div");
    body.className = "job-row-body";

    const top = document.createElement("div");
    top.className = "job-item-top";

    const company = document.createElement("span");
    company.className = "job-company";
    company.textContent = job.company;

    const badges = document.createElement("div");
    badges.className = "badge-group";

    const matchBadge = document.createElement("span");
    matchBadge.className = "match-badge";
    matchBadge.textContent = `${computeMatchScore(job)}%`;

    const modeBadge = document.createElement("span");
    modeBadge.className = "mode-badge";
    modeBadge.textContent = job.work_mode;

    const sourceBadge = document.createElement("span");
    sourceBadge.className = "source-badge";
    sourceBadge.textContent = detectSource(job);

    const statusBadge = document.createElement("span");
    statusBadge.className = "status-badge";
    statusBadge.dataset.status = job.status;
    statusBadge.textContent = job.status;

    badges.append(matchBadge, modeBadge, sourceBadge, statusBadge);
    top.append(company, badges);

    const title = document.createElement("h3");
    title.className = "job-title";
    title.textContent = job.title;

    const meta = document.createElement("div");
    meta.className = "job-meta";

    const loc = document.createElement("span");
    loc.textContent = job.location;

    const sal = document.createElement("span");
    sal.textContent = formatSalary(job.salary_min, job.salary_max);

    meta.append(loc, sal);
    body.append(top, title, meta);
    li.append(cb, body);

    li.addEventListener("click", () => {
      state.selectedId = job.id;
      renderList();
      renderDetail();
    });

    els.jobList.appendChild(li);
  }
}

function renderDetail() {
  const job = state.jobs.find((j) => j.id === state.selectedId);
  if (!job) {
    els.detailCard.classList.add("is-hidden");
    els.detailEmpty.classList.remove("is-hidden");
    els.detailUpdated.textContent = "—";
    return;
  }

  els.detailEmpty.classList.add("is-hidden");
  els.detailCard.classList.remove("is-hidden");
  els.detailUpdated.textContent = `UPDATED ${job.updated_at.slice(0, 10)}`;
  els.detailCompany.textContent = `${job.company} · ${detectSource(job)}`;
  els.detailMatchBadge.textContent = `${computeMatchScore(job)}% MATCH`;
  els.detailStatusBadge.dataset.status = job.status;
  els.detailStatusBadge.textContent = job.status;
  els.detailTitle.textContent = job.title;
  els.detailLocation.textContent = job.location;
  els.detailMode.textContent = job.work_mode.toUpperCase();
  els.detailSalary.textContent = formatSalary(job.salary_min, job.salary_max);
  els.detailStatusSelect.value = job.status;
  els.detailNotes.value = job.notes || "";

  els.detailUrlWrap.replaceChildren();
  if (isSafeHttpUrl(job.url)) {
    const link = document.createElement("a");
    link.href = job.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Open Posting ↗";
    els.detailUrlWrap.appendChild(link);
  } else {
    els.detailUrlWrap.textContent = "—";
  }

  els.detailTags.replaceChildren();
  for (const tag of job.tags || []) {
    const span = document.createElement("span");
    span.className = "tag";
    span.textContent = `#${tag}`;
    els.detailTags.appendChild(span);
  }
}

async function refreshAll() {
  await Promise.all([loadStats(), loadJobs()]);
}

async function runScrape(payload) {
  els.scrapeBtn.disabled = true;
  els.scrapeBtn.textContent = "Fetching…";
  els.scrapeStatus.textContent = `Sweeping ${payload.max_pages} pages for "${payload.queries ? payload.queries.join(", ") : payload.query}" (${payload.city})…`;

  try {
    const res = await apiJson("/api/scrape", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const summary = `Fetched ${res.fetched_total} roles: ${res.inserted} new added, ${res.skipped_duplicates} duplicates skipped.`;
    els.scrapeStatus.textContent =
      summary +
      " (" +
      Object.entries(res.sources)
        .map(([k, v]) => `${k}: ${v}`)
        .join(" | ") +
      ")";
    showToast(summary);
    state.page = 1;
    await refreshAll();
  } catch (err) {
    els.scrapeStatus.textContent = `Scrape error: ${err.message}`;
    showToast(err.message, true);
  } finally {
    els.scrapeBtn.disabled = false;
    els.scrapeBtn.textContent = "Fetch New Jobs";
  }
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  els.themeToggleBtn.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
  localStorage.setItem("jh_theme", theme);
}

function bindEvents() {
  els.themeToggleBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
  });

  els.scrapeForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const checkedModes = Array.from(
      document.querySelectorAll('input[name="scrape_mode"]:checked')
    ).map((el) => el.value);

    if (!checkedModes.length) {
      showToast("Select at least one work mode.", true);
      return;
    }

    await runScrape({
      query: els.scrapeQuery.value.trim() || "python",
      work_modes: checkedModes,
      city: els.scrapeCity.value || "All India",
      min_stipend: Number(els.scrapeStipend.value || 0),
      max_pages: Number(els.scrapePages.value || 4),
    });
  });

  els.presetBtns.forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pack = (btn.dataset.pack || "").split(",").filter(Boolean);
      const checkedModes = Array.from(
        document.querySelectorAll('input[name="scrape_mode"]:checked')
      ).map((el) => el.value);
      els.scrapeQuery.value = pack[0] || "python";
      await runScrape({
        query: pack[0] || "python",
        queries: pack,
        work_modes: checkedModes.length ? checkedModes : ["remote", "hybrid", "onsite"],
        city: els.scrapeCity.value || "All India",
        min_stipend: Number(els.scrapeStipend.value || 0),
        max_pages: Number(els.scrapePages.value || 4),
      });
    });
  });

  els.exportCsvBtn.addEventListener("click", () => exportJobsListToCsv(state.jobs));

  let searchTimer = null;
  els.searchInput.addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.filters.q = e.target.value.trim();
      state.page = 1;
      loadJobs();
    }, 180);
  });

  els.roleTypeSelect.addEventListener("change", (e) => {
    state.filters.role_type = e.target.value;
    state.page = 1;
    loadJobs();
  });

  els.modeSelect.addEventListener("change", (e) => {
    state.filters.work_mode = e.target.value;
    state.page = 1;
    loadJobs();
  });

  els.salarySlider.addEventListener("input", (e) => {
    const val = Number(e.target.value || 0);
    els.salarySliderVal.textContent = `₹${Math.round(val / 100000)}L/yr`;
    state.filters.min_salary = val;
    state.page = 1;
    loadJobs();
  });

  els.statusPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      els.statusPills.forEach((p) => p.classList.remove("is-active"));
      pill.classList.add("is-active");
      state.filters.status = pill.dataset.status || "";
      state.page = 1;
      loadJobs();
    });
  });

  els.selectPageCb.addEventListener("change", () => {
    const pageJobs = getPageJobs();
    if (els.selectPageCb.checked) {
      pageJobs.forEach((j) => state.selectedBulkIds.add(j.id));
    } else {
      pageJobs.forEach((j) => state.selectedBulkIds.delete(j.id));
    }
    renderList();
    updateBulkBar();
  });

  els.bulkApplyBtn.addEventListener("click", async () => {
    const ids = Array.from(state.selectedBulkIds);
    if (!ids.length) return;
    try {
      const res = await apiJson("/api/jobs/bulk-status", {
        method: "POST",
        body: JSON.stringify({ ids, status: "applied" }),
      });
      state.selectedBulkIds.clear();
      showToast(`Marked ${res.updated} entries as Applied.`);
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  els.bulkExportBtn.addEventListener("click", () => {
    const selected = state.jobs.filter((j) => state.selectedBulkIds.has(j.id));
    exportJobsListToCsv(selected, "job-hunter-selected.csv");
  });

  els.bulkClearBtn.addEventListener("click", () => {
    state.selectedBulkIds.clear();
    renderList();
    updateBulkBar();
  });

  els.prevPageBtn.addEventListener("click", () => {
    if (state.page > 1) {
      state.page -= 1;
      renderList();
    }
  });

  els.nextPageBtn.addEventListener("click", () => {
    const totalPages = Math.max(1, Math.ceil(state.jobs.length / PAGE_SIZE));
    if (state.page < totalPages) {
      state.page += 1;
      renderList();
    }
  });

  els.detailStatusSelect.addEventListener("change", async (e) => {
    if (!state.selectedId) return;
    try {
      await apiJson(`/api/jobs/${state.selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: e.target.value }),
      });
      showToast(`Stage updated to ${e.target.value}.`);
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
      renderDetail();
    }
  });

  els.saveNotesBtn.addEventListener("click", async () => {
    if (!state.selectedId) return;
    try {
      await apiJson(`/api/jobs/${state.selectedId}`, {
        method: "PATCH",
        body: JSON.stringify({ notes: els.detailNotes.value }),
      });
      showToast("Notes saved.");
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  els.copyCoverBtn.addEventListener("click", async () => {
    const job = state.jobs.find((j) => j.id === state.selectedId);
    if (!job) return;
    const pitch = buildCoverNote(job);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(pitch);
      }
      showToast("Cover note copied to clipboard.");
    } catch {
      els.detailNotes.value = `${pitch}\n\n${els.detailNotes.value}`.trim();
      showToast("Cover note inserted into notes.");
    }
  });

  els.deleteJobBtn.addEventListener("click", async () => {
    if (!state.selectedId) return;
    try {
      await apiJson(`/api/jobs/${state.selectedId}`, { method: "DELETE" });
      state.selectedId = null;
      showToast("Entry deleted.");
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  els.openCreateBtn.addEventListener("click", () => {
    els.formError.textContent = "";
    els.createForm.reset();
    els.createDialog.showModal();
  });

  const closeModal = () => els.createDialog.close();
  els.closeCreateBtn.addEventListener("click", closeModal);
  els.cancelCreateBtn.addEventListener("click", closeModal);

  els.createForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    els.formError.textContent = "";
    const fd = new FormData(els.createForm);
    const salMin = fd.get("salary_min");
    const salMax = fd.get("salary_max");
    const rawTags = String(fd.get("tags") || "");
    const payload = {
      title: String(fd.get("title") || ""),
      company: String(fd.get("company") || ""),
      location: String(fd.get("location") || "Remote"),
      work_mode: String(fd.get("work_mode") || "remote"),
      salary_min: salMin ? Number(salMin) : null,
      salary_max: salMax ? Number(salMax) : null,
      status: String(fd.get("status") || "saved"),
      url: String(fd.get("url") || "").trim() || null,
      tags: rawTags
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      notes: String(fd.get("notes") || ""),
    };

    try {
      const created = await apiJson("/api/jobs", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.selectedId = created.id;
      closeModal();
      showToast("Opportunity added to ledger.");
      await refreshAll();
    } catch (err) {
      els.formError.textContent = err.message;
    }
  });
}

(function init() {
  const savedTheme = localStorage.getItem("jh_theme") || "light";
  applyTheme(savedTheme);
  const today = new Date().toLocaleDateString("en-US", {
    weekday: "short",
    year: "numeric",
    month: "short",
    day: "numeric",
  });
  els.mastheadDate.textContent = today.toUpperCase();
  apiJson("/api/health")
    .then((h) => {
      if (h && h.demo_mode) {
        els.mastheadDate.textContent = `${today.toUpperCase()} · READ-ONLY PUBLIC DEMO`;
      }
    })
    .catch(() => {});
  bindEvents();
  refreshAll();
})();
