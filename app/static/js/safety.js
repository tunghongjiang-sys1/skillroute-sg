import { api } from "./api.js?v=20260624-ux3";
import { setState } from "./state.js?v=20260624-ux3";
import { escapeHTML, toast } from "./ui.js?v=20260624-ux3";
import { refreshDashboard } from "./dashboard.js?v=20260624-ux3";

async function check() {
  const text = document.querySelector("#scam-text").value.trim();
  if (!text) return toast("Paste a message first.");
  const button = document.querySelector("#check-scam");
  const resultBox = document.querySelector("#scam-result");
  const previousLabel = button.textContent;
  button.disabled = true;
  button.textContent = "Checking...";
  resultBox.innerHTML = `<p class="callout info">Checking the message for recruitment scam warning patterns...</p>`;
  try {
    const result = await api.post("/scam/check", { text });
    const findings = result.findings || [];
    const advice = result.advice || [];
    const className = result.risk === "High" ? "danger" : result.risk === "Medium" ? "warning" : "success";
    resultBox.innerHTML = `
      <div class="risk-score"><div class="risk-badge" style="color:var(--${className})">${result.score}</div><div><h3>${escapeHTML(result.risk)} warning-pattern score</h3><p>${escapeHTML(result.summary || "This is a screening result, not proof.")}</p></div></div>
      ${findings.length ? findings.map((item) => `
        <article class="callout ${item.severity === "high" ? "danger" : "warning"}">
          <div class="section-heading">
            <div>
              <strong>${escapeHTML(item.title || "Warning pattern")}</strong>
              <p>${escapeHTML(item.explanation || "")}</p>
            </div>
            ${item.points ? `<span class="status-pill">+${Number(item.points)}</span>` : ""}
          </div>
          ${item.evidence ? `<blockquote class="evidence-snippet">${escapeHTML(item.evidence)}</blockquote>` : ""}
        </article>`).join("") : `<p class="callout success">No listed warning pattern was found in this text. Still verify the employer independently before sharing personal information.</p>`}
      <div><strong>Safer next steps</strong><ul>${advice.map((item) => `<li>${escapeHTML(item)}</li>`).join("")}</ul></div>`;
  } catch (error) {
    resultBox.innerHTML = `<p class="callout danger">${escapeHTML(error.message || "Could not check this message. Try shortening it and checking again.")}</p>`;
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = previousLabel;
  }
}

async function deleteData() {
  if (!window.confirm("Delete your saved profile, skills, plans and applications from this app?")) return;
  try {
    await api.delete("/privacy/data");
    const profile = await api.get("/profile");
    setState({ profile, selectedRole: null, currentGap: null, currentPlan: null });
    await refreshDashboard();
    toast("Saved user data deleted.");
  } catch (error) { toast(error.message); }
}

export function initSafety() {
  document.querySelector("#check-scam").addEventListener("click", check);
  document.querySelector("#export-data").addEventListener("click", () => { window.location.href = "/api/privacy/export"; });
  document.querySelector("#delete-data").addEventListener("click", deleteData);
  return { onShow: () => {} };
}
