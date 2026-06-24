export const state = {
  auth: { authenticated: false, account: null },
  meta: null,
  filters: { sectors: [], tracks: [] },
  profile: null,
  dashboard: null,
  selectedRole: null,
  currentGap: null,
  currentPlan: null,
  cvMarkdown: "",
};

export function setState(patch) {
  Object.assign(state, patch);
  window.dispatchEvent(new CustomEvent("skillroute:state", { detail: patch }));
}

export function skillPayload() {
  return (state.profile?.skills || []).map((skill) => ({
    skill_id: Number(skill.skill_id),
    level: Number(skill.level || 1),
    evidence: skill.evidence || "",
  }));
}
