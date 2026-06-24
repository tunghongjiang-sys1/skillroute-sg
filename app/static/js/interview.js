import { api } from "./api.js?v=20260624-ux3";
import { state } from "./state.js?v=20260624-ux3";
import { empty, escapeHTML, toast } from "./ui.js?v=20260624-ux3";

let messages = [];
let activeRoleId = 0;

function roleId() { return Number(state.profile?.target_role_id || state.selectedRole?.id || 0); }
function roleName() { return state.selectedRole?.name || state.profile?.saved_roles?.find((item) => item.id === roleId())?.name || "Target role"; }

function feedbackBlock(feedback) {
  if (!feedback) return "";
  const starCount = Object.values(feedback.star).filter(Boolean).length;
  return `<details class="chat-feedback">
    <summary><span>Coach notes</span><span class="status-pill">${feedback.overall_score}/100 · structure ${starCount}/4</span></summary>
    <div class="progress"><span style="--value:${feedback.overall_score}%"></span></div>
    <ul>${feedback.suggestions.slice(0, 3).map((item) => `<li>${escapeHTML(item)}</li>`).join("")}</ul>
    ${feedback.matched_role_terms.length ? `<small class="muted">Role links: ${feedback.matched_role_terms.map(escapeHTML).join(", ")}</small>` : ""}
  </details>`;
}

function renderChat() {
  const chat = document.querySelector("#interview-chat");
  if (!messages.length) {
    chat.innerHTML = empty("Start practice to begin a role-specific interview chat.");
    return;
  }
  chat.innerHTML = messages.map((message) => `
    <div class="chat-message ${message.role === "user" ? "user" : "coach"}">
      <div class="chat-bubble">
        ${message.challenge ? `<span class="status-pill">${escapeHTML(message.challenge)}</span>` : ""}
        <p>${escapeHTML(message.content)}</p>
        ${message.question ? `<p><strong>${escapeHTML(message.question)}</strong></p>` : ""}
        ${feedbackBlock(message.feedback)}
      </div>
    </div>`).join("");
  chat.scrollTop = chat.scrollHeight;
}

function updateHeading() {
  const id = roleId();
  document.querySelector("#interview-role").textContent = id ? roleName() : "Choose a target role first";
  document.querySelector("#start-interview-chat").disabled = !id;
  document.querySelector("#send-interview-answer").disabled = !id;
}

async function requestCoach(answer = "") {
  const id = roleId();
  if (!id) return toast("Choose a target role first.");
  const button = answer ? document.querySelector("#send-interview-answer") : document.querySelector("#start-interview-chat");
  const history = messages.map((message) => ({ role: message.role === "user" ? "user" : "assistant", content: message.question || message.content }));
  button.disabled = true;
  const pending = { role: "coach", content: "Thinking about your answer...", pending: true };
  messages.push(pending);
  renderChat();
  try {
    const result = await api.post("/interview/chat", {
      role_id: id,
      situation: document.querySelector("#interview-situation").value.trim(),
      answer,
      history,
    });
    messages = messages.filter((message) => message !== pending);
    messages.push({
      role: "coach",
      content: result.coach_message,
      question: result.next_question,
      challenge: result.challenge_level,
      feedback: result.feedback,
    });
    renderChat();
  } catch (error) {
    messages = messages.filter((message) => message !== pending);
    toast(error.message);
  } finally {
    button.disabled = false;
    updateHeading();
  }
}

async function startChat() {
  activeRoleId = roleId();
  messages = [];
  renderChat();
  await requestCoach("");
}

async function sendAnswer(event) {
  event.preventDefault();
  if (!messages.length || activeRoleId !== roleId()) await startChat();
  const input = document.querySelector("#interview-answer");
  const answer = input.value.trim();
  if (!answer) return toast("Write an answer first.");
  messages.push({ role: "user", content: answer });
  input.value = "";
  renderChat();
  await requestCoach(answer);
}

export function initInterview() {
  updateHeading();
  renderChat();
  document.querySelector("#start-interview-chat").addEventListener("click", startChat);
  document.querySelector("#interview-chat-form").addEventListener("submit", sendAnswer);
  window.addEventListener("skillroute:state", (event) => {
    if (event.detail.profile || event.detail.selectedRole) updateHeading();
  });
  return { onShow: () => { updateHeading(); renderChat(); } };
}
