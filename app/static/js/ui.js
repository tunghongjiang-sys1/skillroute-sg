export function escapeHTML(value = "") {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function truncate(value = "", length = 170) {
  const text = String(value).trim();
  return text.length <= length ? text : `${text.slice(0, length - 1).trim()}…`;
}

export function levelLabel(level) {
  const labels = { 1: "Foundational", 2: "Basic", 3: "Independent", 4: "Advanced", 5: "Expert", 6: "Strategic" };
  return `${level} · ${labels[Number(level)] || "Level"}`;
}

export function toast(message, duration = 3200) {
  if (message) console.info(`[SkillRoute] ${message}`);
  try {
    if (window.localStorage?.getItem("skillroute:toasts") === "off") return;
  } catch {
    // Keep showing the toast when storage is unavailable.
  }
  const region = document.querySelector("#toast-region");
  if (!region) return;
  const item = document.createElement("div");
  item.className = "toast";
  item.textContent = message;
  region.append(item);
  window.setTimeout(() => item.remove(), duration);
}

export function navigate(view) {
  window.location.hash = view;
}

export function empty(message) {
  return `<p class="empty-state">${escapeHTML(message)}</p>`;
}

export function tags(items = [], maximum = 5) {
  return items.slice(0, maximum).map((item) => `<span class="tag">${escapeHTML(item.title || item)}</span>`).join(" ");
}

export function downloadText(filename, content, type = "text/plain") {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function formatDate(value) {
  if (!value) return "No date";
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.valueOf()) ? value : parsed.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}
