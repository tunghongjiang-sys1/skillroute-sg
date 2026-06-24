import { api } from "./api.js?v=20260624-ux3";
import { escapeHTML, formatDate, toast } from "./ui.js?v=20260624-ux3";
import { refreshDashboard } from "./dashboard.js?v=20260624-ux3";

const statuses = ["Saved", "Applied", "Interview", "Offer", "Closed"];
let applications = [];

function render() {
  const board = document.querySelector("#application-list");
  board.innerHTML = statuses.map((status) => {
    const items = applications.filter((item) => item.status === status);
    return `<section class="tracker-column"><h2>${status} <span class="status-pill">${items.length}</span></h2><div class="stack">${items.map((item) => `
      <article class="application-card" data-application="${item.id}">
        <div class="section-heading"><div><strong>${escapeHTML(item.role_title)}</strong><p class="muted">${escapeHTML(item.company)}</p></div>${item.verified_listing ? `<span class="tag">Checked</span>` : ""}</div>
        ${item.deadline ? `<p><strong>Deadline:</strong> ${formatDate(item.deadline)}</p>` : ""}
        ${item.next_step ? `<p>${escapeHTML(item.next_step)}</p>` : ""}
        <label>Status<select data-app-status>${statuses.map((value) => `<option ${value === item.status ? "selected" : ""}>${value}</option>`).join("")}</select></label>
        <button class="button ghost" type="button" data-delete-app>Delete</button>
      </article>`).join("") || `<p class="empty-state">No items</p>`}</div></section>`;
  }).join("");
}

export async function loadApplications() {
  try { applications = await api.get("/applications"); render(); }
  catch (error) { toast(error.message); }
}

async function create(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  try {
    const item = await api.post("/applications", {
      company: form.get("company"), role_title: form.get("role_title"), status: form.get("status"),
      deadline: form.get("deadline"), next_step: form.get("next_step"), notes: "",
      verified_listing: form.get("verified_listing") === "on",
    });
    applications.push(item); render(); event.currentTarget.reset();
    toast("Application added."); await refreshDashboard();
  } catch (error) { toast(error.message); }
}

async function updateStatus(id, status) {
  const item = applications.find((entry) => entry.id === id);
  if (!item) return;
  try {
    const updated = await api.put(`/applications/${id}`, { ...item, status, verified_listing: Boolean(item.verified_listing) });
    applications = applications.map((entry) => entry.id === id ? updated : entry); render();
    await refreshDashboard();
  } catch (error) { toast(error.message); }
}

async function remove(id) {
  if (!window.confirm("Delete this application record?")) return;
  try {
    await api.delete(`/applications/${id}`); applications = applications.filter((item) => item.id !== id); render();
    await refreshDashboard();
  } catch (error) { toast(error.message); }
}

export function initTracker() {
  document.querySelector("#application-form").addEventListener("submit", create);
  document.querySelector("#application-list").addEventListener("change", (event) => {
    if (event.target.matches("[data-app-status]")) updateStatus(Number(event.target.closest("[data-application]").dataset.application), event.target.value);
  });
  document.querySelector("#application-list").addEventListener("click", (event) => {
    if (event.target.closest("[data-delete-app]")) remove(Number(event.target.closest("[data-application]").dataset.application));
  });
  loadApplications();
  return { onShow: loadApplications };
}
