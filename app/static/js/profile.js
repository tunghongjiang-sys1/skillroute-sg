import { api } from "./api.js?v=20260624-ux3";
import { setState, state } from "./state.js?v=20260624-ux3";
import { empty, escapeHTML, levelLabel, toast, truncate } from "./ui.js?v=20260624-ux3";
import { refreshDashboard } from "./dashboard.js?v=20260624-ux3";

const selected = new Map();

function normaliseSkill(skill) {
  return {
    skill_id: Number(skill.skill_id ?? skill.id),
    title: skill.title,
    description: skill.description || "",
    skill_type: skill.skill_type || "tsc",
    emerging: Boolean(skill.emerging),
    casl: Boolean(skill.casl),
    level: Number(skill.level || skill.suggested_level || 1),
    evidence: skill.evidence || "",
  };
}

function syncFromProfile() {
  selected.clear();
  for (const skill of state.profile?.skills || []) {
    const item = normaliseSkill(skill);
    selected.set(item.skill_id, item);
  }
  renderSelected();
}

function addSkill(skill) {
  const item = normaliseSkill(skill);
  const existing = selected.get(item.skill_id);
  selected.set(item.skill_id, existing ? { ...item, level: existing.level, evidence: existing.evidence } : item);
  renderSelected();
}

function renderSelected() {
  document.querySelector("#selected-skill-count").textContent = `${selected.size} selected`;
  const container = document.querySelector("#selected-skills");
  if (!selected.size) {
    container.innerHTML = empty("Add or confirm skills to begin matching.");
    return;
  }
  container.innerHTML = [...selected.values()]
    .sort((a, b) => a.title.localeCompare(b.title))
    .map((skill) => `
      <div class="skill-editor" data-skill-id="${skill.skill_id}">
        <div class="skill-editor-head">
          <div><strong>${escapeHTML(skill.title)}</strong><br><small class="muted">${escapeHTML(truncate(skill.description, 115))}</small></div>
          <button type="button" data-remove-skill="${skill.skill_id}" aria-label="Remove ${escapeHTML(skill.title)}">Remove</button>
        </div>
        <div class="skill-controls">
          <label>Level<select data-level>${[1,2,3,4,5,6].map((level) => `<option value="${level}" ${skill.level === level ? "selected" : ""}>${levelLabel(level)}</option>`).join("")}</select></label>
          <label>Evidence<input data-evidence value="${escapeHTML(skill.evidence)}" placeholder="What proves this skill?"></label>
        </div>
      </div>`)
    .join("");
}

function renderSuggestions(items) {
  const container = document.querySelector("#skill-suggestions");
  if (!items.length) {
    container.innerHTML = `<p class="callout info">No strong matches found. Add more detail about your actions, tools and outcomes, or search the framework below.</p>`;
    return;
  }
  container.innerHTML = items.map((item) => `
    <div class="suggestion-card">
      <div class="section-heading"><div><strong>${escapeHTML(item.title)}</strong><p class="muted">${escapeHTML(item.reason)}</p></div><span class="status-pill">${Math.round(item.confidence * 100)}% match</span></div>
      <div class="button-row"><button class="button secondary" type="button" data-add-suggestion="${item.skill_id}">Confirm skill</button><span class="tag">Suggested ${levelLabel(item.suggested_level)}</span><span class="status-pill">${escapeHTML((item.source || "dataset").replaceAll("_", " "))}</span></div>
    </div>`).join("");
  container._items = items;
}

async function extract() {
  const text = document.querySelector("#experience-text").value.trim();
  if (text.length < 3) return toast("Describe an experience first.");
  const button = document.querySelector("#extract-skills");
  const container = document.querySelector("#skill-suggestions");
  button.disabled = true;
  container.innerHTML = `<p class="callout info">AI-matching your experience against SkillsFuture skill titles, aliases and descriptions...</p>`;
  try {
    const result = await api.post("/skills/extract", { text, limit: 12 });
    renderSuggestions(result.suggestions);
  } catch (error) {
    container.innerHTML = `<p class="callout danger">${escapeHTML(error.message || "Could not suggest skills. Try again with a shorter experience description.")}</p>`;
    toast(error.message);
  } finally {
    button.disabled = false;
  }
}

async function searchSkills() {
  const query = document.querySelector("#skill-search").value.trim();
  if (!query) return;
  try {
    const results = await api.get(`/skills?q=${encodeURIComponent(query)}&limit=16`);
    const container = document.querySelector("#skill-search-results");
    container.innerHTML = results.length
      ? results.map((item) => `<button class="chip" type="button" data-search-skill="${item.id}">${escapeHTML(item.title)}</button>`).join("")
      : empty("No matching skills.");
    container._items = results;
  } catch (error) {
    toast(error.message);
  }
}

async function save() {
  for (const editor of document.querySelectorAll(".skill-editor")) {
    const id = Number(editor.dataset.skillId);
    const item = selected.get(id);
    item.level = Number(editor.querySelector("[data-level]").value);
    item.evidence = editor.querySelector("[data-evidence]").value.trim();
  }
  try {
    const result = await api.put("/profile/skills", {
      skills: [...selected.values()].map((item) => ({ skill_id: item.skill_id, level: item.level, evidence: item.evidence })),
    });
    setState({ profile: { ...state.profile, skills: result.skills } });
    syncFromProfile();
    await refreshDashboard();
    toast("Skills profile saved.");
  } catch (error) {
    toast(error.message);
  }
}

export function initProfile() {
  syncFromProfile();
  document.querySelector("#extract-skills").addEventListener("click", extract);
  document.querySelector("#clear-experience").addEventListener("click", () => {
    document.querySelector("#experience-text").value = "";
    document.querySelector("#skill-suggestions").innerHTML = "";
  });
  document.querySelector("#skill-search-button").addEventListener("click", searchSkills);
  document.querySelector("#skill-search").addEventListener("keydown", (event) => {
    if (event.key === "Enter") { event.preventDefault(); searchSkills(); }
  });
  document.querySelector("#skill-suggestions").addEventListener("click", (event) => {
    const button = event.target.closest("[data-add-suggestion]");
    if (!button) return;
    const item = event.currentTarget._items?.find((entry) => Number(entry.skill_id) === Number(button.dataset.addSuggestion));
    if (item) addSkill(item);
  });
  document.querySelector("#skill-search-results").addEventListener("click", (event) => {
    const button = event.target.closest("[data-search-skill]");
    if (!button) return;
    const item = event.currentTarget._items?.find((entry) => Number(entry.id) === Number(button.dataset.searchSkill));
    if (item) addSkill({ ...item, suggested_level: 1 });
  });
  document.querySelector("#selected-skills").addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove-skill]");
    if (button) { selected.delete(Number(button.dataset.removeSkill)); renderSelected(); }
  });
  document.querySelector("#save-skills").addEventListener("click", save);
  window.addEventListener("skillroute:state", (event) => {
    if (event.detail.profile) syncFromProfile();
  });
  return { onShow: renderSelected };
}
