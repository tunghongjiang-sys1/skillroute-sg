const STORAGE_KEY = "skillroute-theme";
const choices = new Set(["system", "light", "dark"]);
let mediaQuery;

function storageGet(key) {
  try { return window.localStorage?.getItem(key); }
  catch { return null; }
}

function storageSet(key, value) {
  try { window.localStorage?.setItem(key, value); }
  catch {}
}

function selectedTheme() {
  const stored = storageGet(STORAGE_KEY);
  return choices.has(stored) ? stored : "system";
}

function resolvedTheme(theme = selectedTheme()) {
  if (theme === "system") return window.matchMedia?.("(prefers-color-scheme: dark)")?.matches ? "dark" : "light";
  return theme;
}

function applyTheme(theme = selectedTheme()) {
  const resolved = resolvedTheme(theme);
  document.documentElement.dataset.theme = resolved;
  document.documentElement.dataset.themePreference = theme;
  document.documentElement.style.colorScheme = resolved;
  for (const button of document.querySelectorAll("[data-theme-choice]")) {
    const active = button.dataset.themeChoice === theme;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  }
}

export function initTheme() {
  applyTheme();
  mediaQuery = window.matchMedia?.("(prefers-color-scheme: dark)");
  mediaQuery?.addEventListener("change", () => {
    if (selectedTheme() === "system") applyTheme("system");
  });
  document.querySelector("#theme-switcher")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-theme-choice]");
    if (!button) return;
    const theme = button.dataset.themeChoice;
    if (!choices.has(theme)) return;
    storageSet(STORAGE_KEY, theme);
    applyTheme(theme);
  });
}
