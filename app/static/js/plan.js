import { api } from "./api.js?v=20260624-ux3";
import { setState, skillPayload, state } from "./state.js?v=20260624-ux3";
import { empty, escapeHTML, navigate, toast, truncate } from "./ui.js?v=20260624-ux3";
import { refreshDashboard } from "./dashboard.js?v=20260624-ux3";

let loadedRoleId = null;

function targetRoleId() { return Number(state.profile?.target_role_id || state.selectedRole?.id || 0); }

function renderTarget(role) {
  const banner = document.querySelector("#target-role-banner");
  if (!role) {
    banner.innerHTML = `<div><strong>No target role selected</strong><p class="muted">Choose a role in the career explorer first.</p></div><button class="button primary" data-go-explorer type="button">Open explorer</button>`;
    return;
  }
  banner.innerHTML = `<div><p class="eyebrow">Target role</p><strong>${escapeHTML(role.name)}</strong><p class="muted">${escapeHTML(role.sector)} · ${escapeHTML(role.track)}</p></div><button class="button ghost" data-go-explorer type="button">Change role</button>`;
}

function renderGaps(analysis) {
  const summary = document.querySelector("#gap-summary");
  const list = document.querySelector("#gap-list");
  if (!analysis) { summary.innerHTML = ""; list.innerHTML = empty("Choose a target role."); return; }
  summary.innerHTML = `<div class="section-heading"><div><strong>${analysis.match_percentage}% current match</strong><p class="muted">${analysis.ready_skills.length} ready · ${analysis.gaps.length} developing or not evidenced</p></div><div class="match-ring" style="--score:${analysis.match_percentage}" data-score="${analysis.match_percentage}"></div></div><div class="progress"><span style="--value:${analysis.coverage_percentage}%"></span></div><p class="muted">${escapeHTML(analysis.formula.description)}</p>`;
  list.innerHTML = analysis.gaps.length ? analysis.gaps.slice(0, 12).map((gap) => `
    <div class="suggestion-card">
      <div class="section-heading"><div><strong>${escapeHTML(gap.title)}</strong><p class="muted">Level ${gap.current_level || "not evidenced"} → ${gap.required_level}</p></div><span class="status-pill">${escapeHTML(gap.priority)}</span></div>
      <div class="progress"><span style="--value:${gap.coverage}%"></span></div>
      ${gap.proficiency_description ? `<p>${escapeHTML(truncate(gap.proficiency_description, 180))}</p>` : ""}
    </div>`).join("") : `<p class="callout success">Your confirmed levels meet the mapped role requirements. Focus on portfolio evidence and applications.</p>`;
}

function renderCourses(result) {
  const container = document.querySelector("#course-list");
  if (!result?.recommendations?.length) { container.innerHTML = empty("No skill gaps require a course search."); return; }
  container.innerHTML = result.recommendations.map((group) => `
    <div class="course-card"><div class="section-heading"><div><strong>${escapeHTML(group.skill)}</strong><p class="muted">Level ${group.current_level || "not evidenced"} → ${group.required_level}</p></div><span class="tag">${escapeHTML(group.priority)}</span></div>
      <div class="stack">${group.courses.map((course) => `
        <article>
          <h3>${escapeHTML(course.title)}</h3><p class="muted">${escapeHTML(course.provider)} · ${escapeHTML(course.delivery_mode || "Mode varies")}</p>
          <p>${escapeHTML(truncate(course.description, 210))}</p>
          <p class="callout info">${escapeHTML(course.why)}</p>
          ${course.search_keyword ? `<p><strong>Search keyword:</strong> <code>${escapeHTML(course.search_keyword)}</code></p>` : ""}
          <a class="button secondary" href="${escapeHTML(course.url)}" target="_blank" rel="noopener noreferrer">Open course source</a>
        </article>`).join("")}</div>
    </div>`).join("");
}

function renderPlan(plan) {
  const container = document.querySelector("#generated-plan");
  if (!plan) { container.innerHTML = ""; return; }
  container.innerHTML = `<div class="callout success"><strong>${escapeHTML(plan.title)}</strong><p>${escapeHTML(plan.next_action)}</p></div>${plan.milestones.map((milestone) => `
    <article class="milestone-card">
      <span class="milestone-number">${milestone.number}</span>
      <p class="eyebrow">Week ${escapeHTML(milestone.weeks)} · ${milestone.hours_per_week} hrs/week</p>
      <h3>${escapeHTML(milestone.skill)}</h3><p>${escapeHTML(milestone.objective)}</p>
      ${milestone.learn?.length ? `<details><summary><strong>Learn</strong> · ${milestone.learn.length} option(s)</summary><ul>${milestone.learn.map((course) => `<li>${escapeHTML(course.title)} — ${escapeHTML(course.provider)}</li>`).join("")}</ul></details>` : ""}
      <p><strong>Practise:</strong> ${escapeHTML(milestone.practice)}</p>
      <p><strong>Portfolio evidence:</strong> ${escapeHTML(milestone.evidence)}</p>
      <details><summary>Completion checks</summary><ul>${milestone.done_when.map((item) => `<li>${escapeHTML(item)}</li>`).join("")}</ul></details>
    </article>`).join("")}<p class="callout warning">${escapeHTML(plan.note)}</p>`;
  document.querySelector("#save-plan").disabled = false;
}

export async function refreshPlan() {
  const roleId = targetRoleId();
  if (!roleId) {
    loadedRoleId = null;
    renderTarget(null); renderGaps(null); renderCourses(null); renderPlan(null);
    return;
  }
  if (loadedRoleId === roleId && state.currentGap) {
    renderTarget(state.currentGap.role); renderGaps(state.currentGap); return;
  }
  const skills = skillPayload();
  try {
    const [analysis, courses] = await Promise.all([
      api.post("/gaps", { role_id: roleId, skills }),
      api.post("/courses/recommend", { role_id: roleId, skills }),
    ]);
    loadedRoleId = roleId;
    setState({ currentGap: analysis, selectedRole: analysis.role, currentPlan: null });
    renderTarget(analysis.role); renderGaps(analysis); renderCourses(courses); renderPlan(null);
  } catch (error) { toast(error.message); }
}

async function generate() {
  const roleId = targetRoleId();
  if (!roleId) return navigate("explorer");
  try {
    const plan = await api.post("/plans/generate", {
      role_id: roleId,
      skills: skillPayload(),
      preferences: {
        weeks: Number(document.querySelector("#plan-weeks").value),
        hours_per_week: Number(document.querySelector("#plan-hours").value),
        delivery_mode: document.querySelector("#plan-mode").value,
        budget: "Any",
      },
    });
    setState({ currentPlan: plan });
    renderPlan(plan);
  } catch (error) { toast(error.message); }
}

async function save() {
  if (!state.currentPlan) return;
  try {
    await api.post("/plans", { role_id: state.currentPlan.role.id, title: state.currentPlan.title, plan: state.currentPlan });
    toast("Pathway saved.");
    await refreshDashboard();
  } catch (error) { toast(error.message); }
}

export function initPlan() {
  document.querySelector("#target-role-banner").addEventListener("click", (event) => { if (event.target.closest("[data-go-explorer]")) navigate("explorer"); });
  document.querySelector("#generate-plan").addEventListener("click", generate);
  document.querySelector("#save-plan").addEventListener("click", save);
  window.addEventListener("skillroute:state", (event) => {
    if (event.detail.profile || event.detail.selectedRole) loadedRoleId = null;
  });
  return { onShow: refreshPlan };
}
