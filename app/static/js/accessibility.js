function storageGet(key) {
  try { return localStorage.getItem(key); }
  catch { return null; }
}

function storageSet(key, value) {
  try { localStorage.setItem(key, value); }
  catch {}
}

export function initAccessibility() {
  const body = document.body;
  const contrast = storageGet("skillroute:contrast") === "high";
  const largeText = storageGet("skillroute:text") === "large";
  body.classList.toggle("high-contrast", contrast);
  body.classList.toggle("large-text", largeText);

  document.querySelector("#contrast-toggle").addEventListener("click", () => {
    body.classList.toggle("high-contrast");
    storageSet("skillroute:contrast", body.classList.contains("high-contrast") ? "high" : "normal");
  });
  document.querySelector("#font-toggle").addEventListener("click", () => {
    body.classList.toggle("large-text");
    storageSet("skillroute:text", body.classList.contains("large-text") ? "large" : "normal");
  });
}
