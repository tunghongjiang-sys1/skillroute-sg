import { api } from "./api.js?v=20260624-ux3";
import { setState, state } from "./state.js?v=20260624-ux3";
import { escapeHTML, toast } from "./ui.js?v=20260624-ux3";

let onAuthChange = async () => {};
let listenersAttached = false;

function showAuthError(message = "") {
  const error = document.querySelector("#auth-error");
  if (!error) return;
  error.hidden = !message;
  error.textContent = message;
}

function initials(account) {
  const source = account?.name || account?.email || "Guest";
  return source.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]?.toUpperCase()).join("") || "SR";
}

function renderAuth(session = state.auth) {
  const open = document.querySelector("#auth-open");
  const account = document.querySelector("#auth-account");
  const name = document.querySelector("#auth-name");
  const email = document.querySelector("#auth-email");
  const avatar = document.querySelector("#auth-avatar");
  if (!open || !account || !name || !email || !avatar) return;
  const signedIn = Boolean(session?.authenticated && session.account);

  open.hidden = signedIn;
  account.hidden = !signedIn;
  if (!signedIn) {
    name.textContent = "";
    email.textContent = "";
    avatar.textContent = "";
    return;
  }

  name.textContent = session.account.name || "Signed in";
  email.textContent = session.account.email || "Saved account";
  avatar.innerHTML = session.account.avatar_url
    ? `<img src="${escapeHTML(session.account.avatar_url)}" alt="">`
    : `<span>${escapeHTML(initials(session.account))}</span>`;
}

function openModal() {
  const modal = document.querySelector("#auth-modal");
  showAuthError("");
  modal.hidden = false;
  document.querySelector("#auth-email-input")?.focus();
}

function closeModal() {
  document.querySelector("#auth-modal").hidden = true;
}

async function applySession(session, message) {
  setState({ auth: session });
  renderAuth(session);
  closeModal();
  await onAuthChange();
  if (message) toast(message);
}

async function emailSignIn(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button[type='submit']");
  const previousLabel = button.textContent;
  const email = form.elements.email.value.trim();
  showAuthError("");
  if (!email) {
    showAuthError("Enter an email address.");
    return;
  }
  button.disabled = true;
  button.textContent = "Signing in...";
  try {
    const session = await api.post("/auth/email", {
      name: form.elements.name.value.trim() || "SkillRoute User",
      email,
    });
    await applySession(session, "Signed in.");
    form.reset();
  } catch (error) {
    showAuthError(error.message || "Could not sign in. Check the email and try again.");
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = previousLabel;
  }
}

async function logout() {
  try {
    const session = await api.post("/auth/logout", {});
    setState({ auth: session, selectedRole: null, currentGap: null, currentPlan: null });
    renderAuth(session);
    await onAuthChange();
    toast("Signed out.");
  } catch (error) {
    toast(error.message);
  }
}

function attachAuthListeners() {
  if (listenersAttached) return;
  listenersAttached = true;
  document.querySelector("#auth-open").addEventListener("click", openModal);
  document.querySelector("#auth-modal-close").addEventListener("click", closeModal);
  document.querySelector("#auth-modal").addEventListener("click", (event) => {
    if (event.target.id === "auth-modal") closeModal();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !document.querySelector("#auth-modal").hidden) closeModal();
  });
  document.querySelector("#email-login-form").addEventListener("submit", emailSignIn);
  document.querySelector("#auth-logout").addEventListener("click", logout);
  window.addEventListener("skillroute:state", (event) => {
    if (event.detail.auth) renderAuth(event.detail.auth);
  });
}

export async function initAuth(options = {}) {
  onAuthChange = options.onAuthChange || onAuthChange;
  attachAuthListeners();
  renderAuth(state.auth);
  try {
    const session = await api.get("/auth/session");
    setState({ auth: session });
    renderAuth(session);
  } catch (error) {
    showAuthError(error.message || "Could not check the current sign-in session.");
    toast(error.message);
  }
}
