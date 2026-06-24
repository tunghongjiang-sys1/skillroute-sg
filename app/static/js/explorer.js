import { api } from "./api.js?v=20260624-ux3";
import { setState, skillPayload, state } from "./state.js?v=20260624-ux3";
import { empty, escapeHTML, navigate, tags, toast, truncate } from "./ui.js?v=20260624-ux3";
import { refreshDashboard } from "./dashboard.js?v=20260624-ux3";

let currentResults = [];
let renderedRoleLimit = 12;
let selectedRoleId = null;
let allJobsLoading = false;
let searchTimer = null;

const BROWSE_LIMIT = 48;
const MATCH_LIMIT = 24;
const ALL_JOBS_LIMIT = 2500;
const ROLE_LIST_INITIAL = 12;
const ROLE_LIST_STEP = 36;

function populateFilters() {
  const sector = document.querySelector("#role-sector");
  const track = document.querySelector("#role-track");
  sector.innerHTML = `<option value="">All sectors</option>${(state.filters.sectors || []).map((value) => `<option>${escapeHTML(value)}</option>`).join("")}`;
  track.innerHTML = `<option value="">All tracks</option>${(state.filters.tracks || []).map((value) => `<option>${escapeHTML(value)}</option>`).join("")}`;
  renderSectorShortcuts();
}

function renderSectorShortcuts() {
  const container = document.querySelector("#sector-shortcuts");
  const sectors = state.filters.sectors || [];
  if (!sectors.length) {
    container.innerHTML = "";
    return;
  }
  const selected = document.querySelector("#role-sector")?.value || "";
  const quick = sectors.slice(0, 10);
  container.innerHTML = `<button class="chip ${selected ? "" : "active"}" type="button" data-sector-shortcut="">All sectors</button>${quick.map((sector) => `
    <button class="chip ${sector === selected ? "active" : ""}" type="button" data-sector-shortcut="${escapeHTML(sector)}">${escapeHTML(sector)}</button>
  `).join("")}`;
}

function searchParams() {
  return {
    q: document.querySelector("#role-query").value.trim(),
    sector: document.querySelector("#role-sector").value,
    track: document.querySelector("#role-track").value,
  };
}

function rolesUrl({ q, sector, track, limit, offset = 0, summary = false }) {
  return `/roles?q=${encodeURIComponent(q)}&sector=${encodeURIComponent(sector)}&track=${encodeURIComponent(track)}&limit=${limit}&offset=${offset}&summary=${summary ? "true" : "false"}`;
}

function resultMeta(role) {
  const score = role.match_percentage;
  if (Number.isFinite(score)) return `${score}% match`;
  return `${role.skill_count || 0} mapped skills`;
}

function compactRoleRow(role) {
  const selected = Number(role.id) === Number(selectedRoleId) ? " selected" : "";
  return `<article class="role-row${selected}" data-role-row="${role.id}">
    <div class="role-row-main">
      <div class="role-row-top"><span class="tag">${escapeHTML(role.sector)}</span><span class="status-pill">${escapeHTML(resultMeta(role))}</span></div>
      <h3>${escapeHTML(role.name)}</h3>
      <p class="muted">${escapeHTML(role.track)}</p>
      ${role.description ? `<p>${escapeHTML(truncate(role.description, 150))}</p>` : ""}
      ${role.matched_skills ? `<div class="mini-tags"><small class="muted">Matched</small>${tags(role.matched_skills, 3)}</div>` : ""}
      ${role.missing_skills ? `<div class="mini-tags"><small class="muted">Gaps</small>${tags(role.missing_skills, 3)}</div>` : ""}
    </div>
    <div class="button-row role-actions">
      <button class="button secondary" type="button" data-view-role="${role.id}">Details</button>
      <button class="button primary" type="button" data-target-role="${role.id}">Target</button>
      <button class="button ghost" type="button" data-save-role="${role.id}">Save</button>
    </div>
  </article>`;
}

function renderDetailPrompt() {
  const detail = document.querySelector("#role-detail");
  selectedRoleId = null;
  detail.innerHTML = `
    <div class="detail-empty">
      <p class="eyebrow">Role details</p>
      <h2>Pick a job from the list</h2>
      <p class="muted">Open details to compare required skills, responsibilities and adjacent roles before choosing a target.</p>
    </div>`;
  renderRoleList();
}

function renderIdleState() {
  currentResults = [];
  selectedRoleId = null;
  document.querySelector("#role-results-count").textContent = "Ready";
  document.querySelector("#role-results").innerHTML = empty("Search jobs, browse the first results, or match from your confirmed skills.");
  document.querySelector("#show-more-roles").hidden = true;
  document.querySelector("#role-detail").innerHTML = `
    <div class="detail-empty">
      <p class="eyebrow">Role details</p>
      <h2>Pick a job from the list</h2>
      <p class="muted">Jobs load when you open this page so the rest of the app stays fast.</p>
    </div>`;
}

function renderResults(results) {
  currentResults = results;
  renderedRoleLimit = Math.min(renderedRoleLimit, Math.max(results.length, ROLE_LIST_INITIAL));
  renderRoleList();
  if (!selectedRoleId) renderDetailPrompt();
}

function renderRoleList() {
  const shown = Math.min(currentResults.length, renderedRoleLimit);
  document.querySelector("#role-results-count").textContent = currentResults.length
    ? `Showing ${shown} of ${currentResults.length} jobs`
    : "No jobs found";
  document.querySelector("#role-results").innerHTML = currentResults.length
    ? currentResults.slice(0, shown).map(compactRoleRow).join("")
    : empty("No jobs matched these filters. Try a broader keyword or clear filters.");
  const more = document.querySelector("#show-more-roles");
  more.hidden = shown >= currentResults.length;
  more.textContent = `Show ${Math.min(ROLE_LIST_STEP, currentResults.length - shown)} more jobs`;
}

function resetListingState() {
  renderedRoleLimit = ROLE_LIST_INITIAL;
  selectedRoleId = null;
}

function setResultsLoading(message = "Loading jobs...") {
  document.querySelector("#role-results-count").textContent = message;
  document.querySelector("#role-results").innerHTML = `<p class="empty-state">${escapeHTML(message)}</p>`;
}

function setResultsError(error) {
  document.querySelector("#role-results-count").textContent = "Could not load jobs";
  document.querySelector("#role-results").innerHTML = `<p class="callout danger">${escapeHTML(error.message || "Career Explorer could not load jobs. Try clearing filters or refreshing.")}</p>`;
}

async function browse() {
  const { q, sector, track } = searchParams();
  setResultsLoading(q ? `Searching for "${q}"...` : "Loading jobs...");
  try {
    const results = await api.get(rolesUrl({ q, sector, track, limit: BROWSE_LIMIT }));
    document.querySelector("#match-logic").hidden = true;
    resetListingState();
    renderSectorShortcuts();
    renderResults(results);
  } catch (error) {
    setResultsError(error);
    toast(error.message);
  }
}

async function showAllJobs() {
  if (allJobsLoading) return;
  const button = document.querySelector("#show-all-roles");
  allJobsLoading = true;
  button.disabled = true;
  button.textContent = "Loading all jobs...";
  setResultsLoading("Loading all jobs...");
  try {
    document.querySelector("#role-query").value = "";
    document.querySelector("#role-sector").value = "";
    document.querySelector("#role-track").value = "";
    const total = Number(state.meta?.stats?.roles || ALL_JOBS_LIMIT);
    const results = await api.get(rolesUrl({ q: "", sector: "", track: "", limit: Math.min(total, ALL_JOBS_LIMIT), summary: true }));
    resetListingState();
    renderSectorShortcuts();
    document.querySelector("#match-logic").hidden = true;
    renderResults(results);
  } catch (error) {
    setResultsError(error);
    toast(error.message);
  } finally {
    allJobsLoading = false;
    button.disabled = false;
    button.textContent = "Show all jobs in database";
  }
}

async function match() {
  const skills = skillPayload();
  if (!skills.length) {
    toast("Add confirmed skills before matching.");
    return navigate("profile");
  }
  const { sector, track } = searchParams();
  setResultsLoading("Matching your skills to jobs...");
  try {
    const result = await api.post("/matches", { skills, sector, track, limit: MATCH_LIMIT });
    const logic = document.querySelector("#match-logic");
    logic.hidden = false;
    logic.textContent = `${result.logic.score} ${result.logic.unknowns}`;
    resetListingState();
    renderSectorShortcuts();
    renderResults(result.results);
  } catch (error) {
    setResultsError(error);
    toast(error.message);
  }
}

function groupTasks(tasks) {
  const groups = new Map();
  for (const task of tasks.slice(0, 20)) {
    if (!groups.has(task.critical_work_function)) groups.set(task.critical_work_function, []);
    groups.get(task.critical_work_function).push(task.key_task);
  }
  return [...groups.entries()].map(([name, items]) => `<div><h3>${escapeHTML(name)}</h3><ul>${items.slice(0, 4).map((item) => `<li>${escapeHTML(item)}</li>`).join("")}</ul></div>`).join("");
}

async function saveRole(roleId) {
  try {
    const result = await api.post(`/roles/${roleId}/save`, {});
    toast(result.saved ? "Role saved." : "Role removed from saved list.");
    await refreshDashboard();
  } catch (error) {
    toast(error.message);
  }
}

async function viewRole(roleId) {
  try {
    const [role, adjacent] = await Promise.all([api.get(`/roles/${roleId}`), api.get(`/roles/${roleId}/adjacent?limit=6`)]);
    selectedRoleId = Number(roleId);
    setState({ selectedRole: role });
    renderRoleList();
    const detail = document.querySelector("#role-detail");
    detail.innerHTML = `
      <div class="section-heading">
        <div><p class="eyebrow">${escapeHTML(role.sector)} - ${escapeHTML(role.track)}</p><h2>${escapeHTML(role.name)}</h2></div>
        <div class="button-row">
          <button class="button ghost" type="button" data-close-role-detail>Minimize</button>
          <button class="button secondary" type="button" data-save-role="${role.id}">Save</button>
          <button class="button primary" type="button" data-target-role="${role.id}">Choose target</button>
        </div>
      </div>
      <div class="role-facts">
        <span class="status-pill">${role.skills.length} required skills</span>
        <span class="status-pill">${role.tasks.length} responsibilities</span>
        <span class="status-pill">${escapeHTML(role.data_status || "ready")}</span>
      </div>
      <p>${escapeHTML(role.description || "No description available.")}</p>
      ${role.performance_expectation ? `<p class="callout info"><strong>Performance expectation:</strong> ${escapeHTML(role.performance_expectation)}</p>` : ""}
      <div class="role-detail-grid">
        <div><h3>Required skills</h3><div class="table-wrap"><table><thead><tr><th>Skill</th><th>Level</th><th>Signals</th></tr></thead><tbody>${role.skills.slice(0, 24).map((skill) => `<tr><td>${escapeHTML(skill.title)}</td><td>${skill.required_level}</td><td>${skill.emerging ? "Emerging " : ""}${skill.casl ? "CASL" : ""}</td></tr>`).join("")}</tbody></table></div></div>
        <div><h3>Responsibilities</h3>${groupTasks(role.tasks)}</div>
      </div>
      <hr><h3>Adjacent roles by shared skills</h3>
      <div class="chip-list">${adjacent.map((item) => `<button class="chip" type="button" data-view-role="${item.id}">${escapeHTML(item.name)} - ${item.similarity_percentage}% similar</button>`).join("") || "No adjacent roles found."}</div>`;
    if (window.matchMedia?.("(max-width: 1050px)")?.matches) detail.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    toast(error.message);
  }
}

async function chooseTarget(roleId) {
  try {
    const role = state.selectedRole?.id === roleId ? state.selectedRole : await api.get(`/roles/${roleId}`);
    const profile = state.profile || {};
    const updated = await api.put("/profile", {
      name: profile.name || "", email: profile.email || "", bio: profile.bio || "",
      target_role_id: roleId, preferences: profile.preferences || {},
    });
    setState({ selectedRole: role, profile: updated, currentGap: null, currentPlan: null });
    await refreshDashboard();
    toast(`${role.name} set as your target.`);
    navigate("plan");
  } catch (error) {
    toast(error.message);
  }
}

function clearFilters() {
  document.querySelector("#role-query").value = "";
  document.querySelector("#role-sector").value = "";
  document.querySelector("#role-track").value = "";
  browse();
}

function scheduleBrowse() {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => {
    const query = document.querySelector("#role-query").value.trim();
    if (!query || query.length > 1) browse();
  }, 380);
}

export function initExplorer() {
  populateFilters();
  renderIdleState();
  document.querySelector("#browse-roles").addEventListener("click", browse);
  document.querySelector("#show-all-roles").addEventListener("click", showAllJobs);
  document.querySelector("#match-roles").addEventListener("click", match);
  document.querySelector("#clear-role-filters").addEventListener("click", clearFilters);
  document.querySelector("#show-more-roles").addEventListener("click", () => {
    renderedRoleLimit += ROLE_LIST_STEP;
    renderRoleList();
  });
  document.querySelector("#role-query").addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      browse();
    }
  });
  document.querySelector("#role-query").addEventListener("input", scheduleBrowse);
  document.querySelector("#role-sector").addEventListener("change", () => { renderSectorShortcuts(); browse(); });
  document.querySelector("#role-track").addEventListener("change", browse);
  document.querySelector("#sector-shortcuts").addEventListener("click", (event) => {
    const button = event.target.closest("[data-sector-shortcut]");
    if (!button) return;
    document.querySelector("#role-sector").value = button.dataset.sectorShortcut;
    renderSectorShortcuts();
    browse();
  });

  const handler = (event) => {
    const view = event.target.closest("[data-view-role]");
    const target = event.target.closest("[data-target-role]");
    const save = event.target.closest("[data-save-role]");
    const close = event.target.closest("[data-close-role-detail]");
    if (close) renderDetailPrompt();
    else if (view) viewRole(Number(view.dataset.viewRole));
    else if (target) chooseTarget(Number(target.dataset.targetRole));
    else if (save) saveRole(Number(save.dataset.saveRole));
  };
  document.querySelector("#role-results").addEventListener("click", handler);
  document.querySelector("#role-detail").addEventListener("click", handler);
  return { onShow: () => { populateFilters(); if (!currentResults.length) browse(); } };
}
