// ClaudeMoney — Job Hunter Dashboard
const API = "";

// ---- State ----
let currentTab = "jobs";
let jobFilters = { status: "new", platform: "", min_score: 0, location: "", keywords: "", max_experience: "", offset: 0 };
let profileData = {};
let settingsData = {};
let _apiKey = "";

// ---- API key bootstrap ----
async function initApiKey() {
  try {
    const data = await fetch(`${API}/api/bootstrap`).then(r => r.json());
    _apiKey = data.api_key || "";
  } catch {}
}

// ---- Authenticated fetch wrapper ----
function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (_apiKey) headers["X-API-Key"] = _apiKey;
  return fetch(url, { ...options, headers });
}

// ---- Router ----
function showTab(tab) {
  currentTab = tab;
  document.querySelectorAll(".nav-item").forEach(el => el.classList.toggle("active", el.dataset.tab === tab));
  document.querySelectorAll(".tab-content").forEach(el => el.style.display = "none");
  const el = document.getElementById(`tab-${tab}`);
  if (el) el.style.display = "block";

  if (tab === "jobs") loadJobs();
  else if (tab === "applications") loadApplications();
  else if (tab === "profile") loadProfile();
  else if (tab === "settings") loadSettings();
}

// ---- Toast ----
function toast(msg, type = "info") {
  const c = document.getElementById("toast-container");
  const t = document.createElement("div");
  t.className = `toast ${type}`;
  t.textContent = msg;
  c.appendChild(t);
  setTimeout(() => t.remove(), 3500);
}

// ---- Status bar ----
async function loadStatus() {
  try {
    const s = await apiFetch(`${API}/api/status`).then(r => r.json());
    const el = document.getElementById("status-bar");
    const last = s.last_scrape ? new Date(s.last_scrape).toLocaleTimeString() : "Never";
    const next = s.next_scrape ? new Date(s.next_scrape).toLocaleTimeString() : "—";
    el.textContent = `Last scan: ${last} · Next: ${next}`;
  } catch {}
}

// ---- Stats ----
async function loadStats() {
  try {
    const s = await apiFetch(`${API}/api/jobs/stats/summary`).then(r => r.json());
    const j = s.jobs || {};
    const a = s.applications || {};
    document.getElementById("stat-new").textContent = j.new || 0;
    document.getElementById("stat-approved").textContent = j.approved || 0;
    document.getElementById("stat-applied").textContent = a.applied || 0;
    document.getElementById("stat-failed").textContent = a.failed || 0;
  } catch {}
}

// ---- Jobs ----
async function loadJobs() {
  const params = new URLSearchParams();
  if (jobFilters.status) params.set("status", jobFilters.status);
  if (jobFilters.platform) params.set("platform", jobFilters.platform);
  if (jobFilters.min_score) params.set("min_score", jobFilters.min_score);
  if (jobFilters.location) params.set("location", jobFilters.location);
  if (jobFilters.keywords) params.set("keywords", jobFilters.keywords);
  if (jobFilters.max_experience !== "") params.set("max_experience", jobFilters.max_experience);
  params.set("offset", jobFilters.offset);
  params.set("limit", 20);

  const jobs = await apiFetch(`${API}/api/jobs?${params}`).then(r => r.json()).catch(() => []);
  const container = document.getElementById("jobs-list");
  container.innerHTML = "";

  if (!jobs.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="icon">🔍</div>
        <p>No jobs found. Trigger a scan to find jobs.</p>
      </div>`;
    return;
  }

  jobs.forEach(job => {
    container.appendChild(buildJobCard(job));
  });

  loadStats();
}

function buildJobCard(job) {
  const div = document.createElement("div");
  div.className = "job-card";
  div.id = `job-${job.id}`;

  const platformEmoji = { indeed: "🔵", linkedin: "🔷", greenhouse: "🌿", lever: "⚡" };
  const scoreColor = job.score >= 70 ? "var(--green)" : job.score >= 40 ? "var(--yellow)" : "var(--red)";

  const statusBadge = {
    new: '<span class="badge badge-new">New</span>',
    approved: '<span class="badge badge-approved">✓ Approved</span>',
    rejected: '<span class="badge badge-rejected">✗ Rejected</span>',
  }[job.status] || "";

  div.innerHTML = `
    <div class="job-logo">${platformEmoji[job.platform] || "💼"}</div>
    <div class="job-body">
      <div class="job-header">
        <div class="job-title"><a href="${job.url}" target="_blank">${job.title}</a></div>
        <span class="badge badge-score" style="color:${scoreColor}">⭐ ${job.score}/100</span>
      </div>
      <div class="job-meta">
        <span>🏢 ${job.company}</span>
        <span>📍 ${job.location || "—"}</span>
        ${job.salary_text ? `<span>💰 ${job.salary_text}</span>` : ""}
        ${job.min_experience != null
            ? `<span class="badge badge-exp">${job.min_experience}+ yrs exp</span>`
            : ""}
        <span class="badge badge-platform">${job.platform}</span>
        ${statusBadge}
        ${job.application_status ? `<span class="badge badge-applied">🚀 ${job.application_status}</span>` : ""}
      </div>
      <div class="job-desc">${job.description.slice(0, 300).replace(/\n/g, ' ')}</div>
      <div class="job-actions">
        ${job.status === "new" ? `
          <button class="btn btn-approve" onclick="setJobStatus(${job.id}, 'approved')">✓ Approve</button>
          <button class="btn btn-reject" onclick="setJobStatus(${job.id}, 'rejected')">✗ Skip</button>
        ` : ""}
        ${job.status === "approved" ? `
          <button class="btn btn-reject" onclick="setJobStatus(${job.id}, 'rejected')">✗ Undo</button>
        ` : ""}
        ${job.status === "rejected" ? `
          <button class="btn btn-ghost" onclick="setJobStatus(${job.id}, 'new')">↩ Restore</button>
        ` : ""}
        <a href="${job.url}" target="_blank" class="btn btn-ghost">🔗 View listing</a>
      </div>
    </div>`;
  return div;
}

async function setJobStatus(jobId, status) {
  await apiFetch(`${API}/api/jobs/${jobId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  toast(status === "approved" ? "Job approved — queued for apply!" : "Job updated.", status === "approved" ? "success" : "info");
  loadJobs();
}

// ---- Filter handlers ----
function applyFilters() {
  jobFilters.status = document.getElementById("filter-status").value;
  jobFilters.platform = document.getElementById("filter-platform").value;
  jobFilters.min_score = parseInt(document.getElementById("filter-score").value) || 0;
  jobFilters.location = document.getElementById("filter-location").value.trim();
  jobFilters.keywords = document.getElementById("filter-keywords").value.trim();
  jobFilters.max_experience = document.getElementById("filter-max-exp").value.trim();
  jobFilters.offset = 0;
  loadJobs();
}

// ---- Trigger scrape ----
async function triggerScrape() {
  await apiFetch(`${API}/api/scrape/now`);
  toast("Scan started! New jobs will appear shortly.", "info");
  loadStatus();
}

// ---- Trigger apply ----
async function triggerApply() {
  await apiFetch(`${API}/api/apply/run`);
  toast("Apply queue running — check Applications tab for updates.", "info");
}

// ---- Applications ----
async function loadApplications() {
  const apps = await apiFetch(`${API}/api/applications`).then(r => r.json()).catch(() => []);
  const tbody = document.getElementById("apps-tbody");
  tbody.innerHTML = "";

  if (!apps.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:40px">No applications yet. Approve jobs and run Apply.</td></tr>`;
    return;
  }

  apps.forEach(app => {
    const statusColor = { applied: "var(--green)", failed: "var(--red)", applying: "var(--yellow)", queued: "var(--muted)" }[app.status] || "var(--muted)";
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><a href="${app.url}" target="_blank">${app.job_title}</a></td>
      <td>${app.company}</td>
      <td><span class="badge badge-platform">${app.platform}</span></td>
      <td style="color:${statusColor};font-weight:600">${app.status}</td>
      <td>${app.applied_at ? new Date(app.applied_at).toLocaleDateString() : "—"}</td>
      <td style="color:var(--red);font-size:0.78rem">${app.error_log || ""}</td>`;
    tbody.appendChild(tr);
  });
}

// ---- Profile ----
async function loadProfile() {
  try {
    profileData = await apiFetch(`${API}/api/profile`).then(r => r.json());
    document.getElementById("p-name").value = profileData.name || "";
    document.getElementById("p-email").value = profileData.email || "";
    document.getElementById("p-phone").value = profileData.phone || "";
    document.getElementById("p-location").value = profileData.location || "";
    document.getElementById("p-linkedin").value = profileData.linkedin_url || "";
    document.getElementById("p-years").value = profileData.years_experience || 0;
    document.getElementById("p-cover").value = profileData.cover_letter_template || "";
    renderTags("skills-container", "skills-input", profileData.skills || []);
    if (profileData.resume_path) {
      document.getElementById("resume-zone").textContent = "✓ Resume uploaded: " + profileData.resume_path;
      document.getElementById("resume-zone").classList.add("has-file");
    }
  } catch {}
}

async function saveProfile() {
  const skills = getTagValues("skills-container");
  const body = {
    name: document.getElementById("p-name").value,
    email: document.getElementById("p-email").value,
    phone: document.getElementById("p-phone").value,
    location: document.getElementById("p-location").value,
    linkedin_url: document.getElementById("p-linkedin").value,
    years_experience: parseInt(document.getElementById("p-years").value) || 0,
    cover_letter_template: document.getElementById("p-cover").value,
    skills,
  };
  await apiFetch(`${API}/api/profile`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  toast("Profile saved!", "success");
}

async function uploadResume() {
  const input = document.getElementById("resume-file");
  if (!input.files[0]) return;
  const form = new FormData();
  form.append("file", input.files[0]);
  const resp = await apiFetch(`${API}/api/profile/resume`, { method: "POST", body: form });
  if (resp.ok) {
    toast("Resume uploaded!", "success");
    document.getElementById("resume-zone").textContent = "✓ Resume: " + input.files[0].name;
    document.getElementById("resume-zone").classList.add("has-file");
  } else {
    toast("Upload failed — only PDF allowed.", "error");
  }
}

// ---- Settings ----
async function loadSettings() {
  try {
    settingsData = await apiFetch(`${API}/api/settings`).then(r => r.json());
    renderTags("titles-container", "titles-input", settingsData.job_titles || []);
    renderTags("locations-container", "locations-input", settingsData.locations || []);
    renderTags("keywords-container", "keywords-input", settingsData.keywords || []);
    renderTags("exclude-container", "exclude-input", settingsData.exclude_keywords || []);
    renderTags("companies-container", "companies-input", settingsData.target_companies || []);
    document.getElementById("s-salary").value = settingsData.min_salary || 0;
    document.getElementById("s-remote").checked = settingsData.remote_only || false;
    document.getElementById("s-location-scope").value = settingsData.location_scope || "any";
    const platforms = settingsData.platforms || [];
    ["indeed", "linkedin", "greenhouse", "lever"].forEach(p => {
      const cb = document.getElementById(`p-${p}`);
      if (cb) cb.checked = platforms.includes(p);
    });
  } catch {}
}

async function saveSettings() {
  const platforms = ["indeed", "linkedin", "greenhouse", "lever"].filter(p => {
    const cb = document.getElementById(`p-${p}`);
    return cb && cb.checked;
  });
  const body = {
    job_titles: getTagValues("titles-container"),
    locations: getTagValues("locations-container"),
    keywords: getTagValues("keywords-container"),
    exclude_keywords: getTagValues("exclude-container"),
    target_companies: getTagValues("companies-container"),
    min_salary: parseInt(document.getElementById("s-salary").value) || 0,
    remote_only: document.getElementById("s-remote").checked,
    location_scope: document.getElementById("s-location-scope").value,
    platforms,
  };
  await apiFetch(`${API}/api/settings`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  toast("Settings saved!", "success");
}

// ---- Tag input helpers ----
function renderTags(containerId, inputId, values) {
  const container = document.getElementById(containerId);
  // Remove existing tags (keep input)
  container.querySelectorAll(".tag").forEach(t => t.remove());
  values.forEach(v => addTagElement(container, inputId, v));
}

function addTagElement(container, inputId, value) {
  const tag = document.createElement("span");
  tag.className = "tag";
  tag.dataset.value = value;
  tag.innerHTML = `${value} <span class="tag-remove" onclick="removeTag(this)">×</span>`;
  container.insertBefore(tag, document.getElementById(inputId));
}

function removeTag(el) {
  el.closest(".tag").remove();
}

function getTagValues(containerId) {
  return Array.from(document.getElementById(containerId).querySelectorAll(".tag")).map(t => t.dataset.value);
}

function tagInputKeydown(e, containerId, inputId) {
  if (e.key === "Enter" || e.key === ",") {
    e.preventDefault();
    const input = document.getElementById(inputId);
    const val = input.value.trim().replace(/,$/, "");
    if (val) {
      addTagElement(document.getElementById(containerId), inputId, val);
      input.value = "";
    }
  } else if (e.key === "Backspace" && !e.target.value) {
    const tags = document.getElementById(containerId).querySelectorAll(".tag");
    if (tags.length) tags[tags.length - 1].remove();
  }
}

// ---- Resume drag & drop ----
function setupResumeZone() {
  const zone = document.getElementById("resume-zone");
  zone.addEventListener("click", () => document.getElementById("resume-file").click());
  zone.addEventListener("dragover", e => { e.preventDefault(); zone.style.borderColor = "var(--accent)"; });
  zone.addEventListener("dragleave", () => { zone.style.borderColor = ""; });
  zone.addEventListener("drop", e => {
    e.preventDefault();
    zone.style.borderColor = "";
    const file = e.dataTransfer.files[0];
    if (file) {
      const dt = new DataTransfer();
      dt.items.add(file);
      document.getElementById("resume-file").files = dt.files;
      uploadResume();
    }
  });
  document.getElementById("resume-file").addEventListener("change", uploadResume);
}

// ---- Init ----
document.addEventListener("DOMContentLoaded", async () => {
  await initApiKey();
  setupResumeZone();
  loadStatus();
  setInterval(loadStatus, 30000);
  showTab("jobs");
});
