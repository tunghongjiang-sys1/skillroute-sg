import { api } from "./api.js?v=20260624-ux3";
import { setState, state } from "./state.js?v=20260624-ux3";
import { empty, escapeHTML, formatDate, navigate, toast } from "./ui.js?v=20260624-ux3";

function render() {
  const data = state.dashboard;
  if (!data) return;
  const next = data.next_action;
  const nextElement = document.querySelector("#dashboard-next");
  nextElement.classList.remove("skeleton");
  nextElement.innerHTML = `
    <p class="eyebrow">Today’s next action</p>
    <h2>${escapeHTML(next.title)}</h2>
    <p>${escapeHTML(next.description)}</p>
    <button class="button" type="button" data-next-view="${escapeHTML(next.view)}">Start this action</button>`;

  const hasSkills = Boolean(data.profile?.skills?.length);
  const hasTarget = Boolean(data.profile?.target_role_id);
  const actions = [
    {
      view: "profile",
      icon: "◎",
      title: hasSkills ? "Update skills" : "Add skills",
      text: hasSkills ? `${data.profile.skills.length} confirmed` : "Start with one experience",
    },
    {
      view: "explorer",
      icon: "⌕",
      title: hasTarget ? "Compare jobs" : "Find jobs",
      text: hasTarget ? "Browse adjacent options" : "Search or match roles",
    },
    {
      view: "plan",
      icon: "↗",
      title: "Build plan",
      text: hasTarget ? "Check gaps and actions" : "Choose a target first",
    },
    {
      view: "interview",
      icon: "◌",
      title: "Practise interview",
      text: hasTarget ? "Role-based coaching" : "Ready after target role",
    },
  ];
  document.querySelector("#dashboard-actions").innerHTML = actions.map((item) => `
    <button class="action-card" type="button" data-action-view="${escapeHTML(item.view)}">
      <span class="action-icon" aria-hidden="true">${item.icon}</span>
      <span><strong>${escapeHTML(item.title)}</strong><small>${escapeHTML(item.text)}</small></span>
    </button>`).join("");

  const labels = {
    confirmed_skills: { label: "Confirmed skills", icon: "◎" },
    saved_roles: { label: "Saved roles", icon: "⌕" },
    active_plans: { label: "Active pathways", icon: "↗" },
    applications: { label: "Applications", icon: "✓" },
  };
  document.querySelector("#dashboard-stats").innerHTML = Object.entries(data.stats)
    .map(([key, value]) => {
      const item = labels[key] || { label: key.replaceAll("_", " "), icon: "•" };
      return `<div class="stat-card" data-stat="${escapeHTML(key)}"><span class="stat-icon" aria-hidden="true">${item.icon}</span><div><strong>${Number(value).toLocaleString()}</strong><span>${item.label}</span></div></div>`;
    })
    .join("");

  document.querySelector("#dashboard-deadlines").innerHTML = data.upcoming_deadlines.length
    ? data.upcoming_deadlines.map((item) => `<div class="application-card"><strong>${escapeHTML(item.role_title)}</strong><p>${escapeHTML(item.company)}</p><span class="status-pill">${formatDate(item.deadline)}</span></div>`).join("")
    : empty("No upcoming application deadlines.");

  document.querySelector("#dashboard-plans").innerHTML = data.plans.length
    ? data.plans.map((item) => `<div class="application-card"><strong>${escapeHTML(item.title)}</strong><div class="progress" aria-label="${item.progress}% complete"><span style="--value:${item.progress}%"></span></div><small>${item.progress}% complete</small></div>`).join("")
    : empty("No saved pathway yet.");
}

export async function refreshDashboard() {
  try {
    setState({ dashboard: await api.get("/dashboard") });
    render();
  } catch (error) {
    toast(`Dashboard: ${error.message}`);
  }
}

export function initDashboard() {
  document.querySelector("#dashboard-refresh").addEventListener("click", refreshDashboard);
  document.querySelector("#dashboard-next").addEventListener("click", (event) => {
    const button = event.target.closest("[data-next-view]");
    if (button) navigate(button.dataset.nextView);
  });
  document.querySelector("#dashboard-actions").addEventListener("click", (event) => {
    const button = event.target.closest("[data-action-view]");
    if (button) navigate(button.dataset.actionView);
  });
  render();
  return { onShow: render };
}
