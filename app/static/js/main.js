import { api } from "./api.js?v=20260624-ux3";
import { initAccessibility } from "./accessibility.js?v=20260624-ux3";
import { initAuth } from "./auth.js?v=20260624-ux3";
import { initTheme } from "./theme.js?v=20260624-ux3";
import { initDashboard, refreshDashboard } from "./dashboard.js?v=20260624-ux3";
import { initProfile } from "./profile.js?v=20260624-ux3";
import { initExplorer } from "./explorer.js?v=20260624-ux3";
import { initPlan } from "./plan.js?v=20260624-ux3";
import { initCv } from "./cv.js?v=20260624-ux3";
import { initTracker } from "./tracker.js?v=20260624-ux3";
import { initInterview } from "./interview.js?v=20260624-ux3";
import { initSafety } from "./safety.js?v=20260624-ux3";
import { setState, state } from "./state.js?v=20260624-ux3";
import { toast } from "./ui.js?v=20260624-ux3";

const validViews = new Set(["dashboard", "profile", "explorer", "plan", "cv", "tracker", "interview", "safety"]);
let modules = {};

function safeInit(name, init) {
  try {
    return init();
  } catch (error) {
    console.error(`[SkillRoute] ${name} failed to initialise`, error);
    toast(`${name}: ${error.message}`);
    return {};
  }
}

function showView() {
  const requested = window.location.hash.replace("#", "") || "dashboard";
  const view = validViews.has(requested) ? requested : "dashboard";
  for (const panel of document.querySelectorAll("[data-view-panel]")) panel.hidden = panel.dataset.viewPanel !== view;
  for (const link of document.querySelectorAll("[data-view]")) {
    const active = link.dataset.view === view;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  }
  modules[view]?.onShow?.();
  document.querySelector("#main-content").focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: "instant" });
}

async function bootstrap() {
  safeInit("Theme", initTheme);
  safeInit("Accessibility", initAccessibility);
  const authReady = initAuth({
    onAuthChange: async () => {
      try {
        setState({ profile: await api.get("/profile"), selectedRole: null, currentGap: null, currentPlan: null });
        await refreshDashboard();
      } catch (error) {
        toast(`Account refresh: ${error.message}`);
      }
    },
  }).catch((error) => {
    console.error("[SkillRoute] Auth failed to initialise", error);
    toast(`Auth: ${error.message}`);
  });
  try {
    const [meta, filters, profile, dashboard] = await Promise.all([
      api.get("/meta"), api.get("/filters"), api.get("/profile"), api.get("/dashboard"),
    ]);
    setState({ meta, filters, profile, dashboard });
    const stats = meta.stats || {};
    const courseCount = Number(meta.course_count || 0);
    document.querySelector("#data-status").textContent = `${Number(stats.roles || 0).toLocaleString()} roles · ${Number(stats.skills || 0).toLocaleString()} skills${courseCount ? ` · ${courseCount.toLocaleString()} courses` : ""}`;
  } catch (error) {
    document.querySelector("#data-status").textContent = "Data unavailable";
    toast(`Startup error: ${error.message}`, 7000);
  }
  modules = {
    dashboard: safeInit("Dashboard", initDashboard),
    profile: safeInit("Profile", initProfile),
    explorer: safeInit("Career explorer", initExplorer),
    plan: safeInit("Plan", initPlan),
    cv: safeInit("CV builder", initCv),
    tracker: safeInit("Applications", initTracker),
    interview: safeInit("Interview practice", initInterview),
    safety: safeInit("Safety", initSafety),
  };
  window.addEventListener("hashchange", showView);
  showView();
  await authReady;
}

bootstrap().catch((error) => {
  console.error("[SkillRoute] Startup failed", error);
  toast(`Startup: ${error.message}`);
});
