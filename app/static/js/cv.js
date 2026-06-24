import { api } from "./api.js?v=20260624-ux3";
import { skillPayload, state } from "./state.js?v=20260624-ux3";
import { downloadText, empty, escapeHTML, toast } from "./ui.js?v=20260624-ux3";

let experienceIndex = 0;
let latestMarkdown = "";
let latestPortfolioHtml = "";
let latestPortfolioEmbed = "";

function experienceTemplate(values = {}) {
  const id = experienceIndex++;
  return `<div class="experience-editor" data-experience="${id}">
    <div class="section-heading"><strong>Experience</strong><button class="button ghost" type="button" data-remove-experience>Remove</button></div>
    <div class="form-grid"><label>Title<input data-field="title" value="${escapeHTML(values.title || "")}" placeholder="e.g. School event organiser"></label><label>Organisation<input data-field="organisation" value="${escapeHTML(values.organisation || "")}" placeholder="School, club, employer"></label><label>Context<select data-field="context">${["Project","School","Work","Volunteering","Hobby"].map((item) => `<option ${values.context === item ? "selected" : ""}>${item}</option>`).join("")}</select></label></div>
    <label>What you did<textarea data-field="description" rows="3" placeholder="Describe your own actions. Do not add experience you did not have.">${escapeHTML(values.description || "")}</textarea></label>
    <label>Evidence or result<textarea data-field="evidence" rows="2" placeholder="Observable result, feedback, output or link description">${escapeHTML(values.evidence || "")}</textarea></label>
  </div>`;
}

function addExperience(values) {
  document.querySelector("#cv-experiences").insertAdjacentHTML("beforeend", experienceTemplate(values));
}

function collectExperiences() {
  return [...document.querySelectorAll("[data-experience]")].map((element) => {
    const value = (name) => element.querySelector(`[data-field="${name}"]`).value.trim();
    return { title: value("title"), organisation: value("organisation"), context: value("context"), description: value("description"), evidence: value("evidence") };
  }).filter((item) => item.title || item.description || item.evidence);
}

function syncProfileFields() {
  const profile = state.profile || {};
  if (!document.querySelector("#cv-name").value) document.querySelector("#cv-name").value = profile.name || "";
  if (!document.querySelector("#cv-email").value) document.querySelector("#cv-email").value = profile.email || "";
}

async function generate() {
  const button = document.querySelector("#generate-cv");
  const previousLabel = button.textContent;
  button.disabled = true;
  button.textContent = "Generating...";
  try {
    const result = await api.post("/cv/generate", {
      full_name: document.querySelector("#cv-name").value.trim(),
      email: document.querySelector("#cv-email").value.trim(),
      phone: document.querySelector("#cv-phone").value.trim(),
      location: document.querySelector("#cv-location").value.trim(),
      target_role_id: state.profile?.target_role_id || null,
      summary_notes: document.querySelector("#cv-summary").value.trim(),
      experiences: collectExperiences(),
      skills: skillPayload(),
    });
    latestMarkdown = result.markdown;
    latestPortfolioHtml = result.portfolio_html || "";
    latestPortfolioEmbed = result.portfolio_embed || "";
    document.querySelector("#cv-preview").innerHTML = result.html;
    document.querySelector("#cv-warnings").innerHTML = result.warnings.length ? result.warnings.map((item) => `<p class="callout warning">${escapeHTML(item)}</p>`).join("") : "";
    document.querySelector("#download-cv").disabled = false;
    document.querySelector("#copy-cv-html").disabled = !latestPortfolioEmbed;
    document.querySelector("#download-cv-html").disabled = !latestPortfolioHtml;
    document.querySelector("#cv-portfolio-code").value = latestPortfolioEmbed;
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = previousLabel;
  }
}

async function copyPortfolioHtml() {
  if (!latestPortfolioEmbed) return toast("Generate a CV first.");
  try {
    await navigator.clipboard.writeText(latestPortfolioEmbed);
    toast("Portfolio HTML copied.");
  } catch {
    const field = document.querySelector("#cv-portfolio-code");
    field.focus();
    field.select();
    document.execCommand("copy");
    toast("Portfolio HTML copied.");
  }
}

export function initCv() {
  syncProfileFields();
  if (!document.querySelector("#cv-experiences").children.length) addExperience();
  document.querySelector("#add-experience").addEventListener("click", () => addExperience());
  document.querySelector("#cv-experiences").addEventListener("click", (event) => {
    if (event.target.closest("[data-remove-experience]")) event.target.closest("[data-experience]").remove();
  });
  document.querySelector("#generate-cv").addEventListener("click", generate);
  document.querySelector("#download-cv").addEventListener("click", () => {
    if (latestMarkdown) downloadText("skillroute-cv.md", latestMarkdown, "text/markdown");
  });
  document.querySelector("#copy-cv-html").addEventListener("click", copyPortfolioHtml);
  document.querySelector("#download-cv-html").addEventListener("click", () => {
    if (latestPortfolioHtml) downloadText("skillroute-portfolio-cv.html", latestPortfolioHtml, "text/html");
  });
  return { onShow: syncProfileFields };
}
