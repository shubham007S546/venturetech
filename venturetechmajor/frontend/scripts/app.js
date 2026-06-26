/**
 * DocuTrust – Main Application Controller
 * Initializes all modules and wires up global events.
 */

import { initUpload, renderDocList } from "./upload.js";
import { initQuery }    from "./query.js";
import { initRenderer } from "./renderer.js";

// ── Bootstrap ─────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  initUpload();
  initQuery();
  initRenderer();
  checkBackendHealth();
  initToastSystem();
  console.log("🚀 DocuTrust initialized");
});

// ── Backend Health Check ──────────────────────────────────────
async function checkBackendHealth() {
  const statusDot  = document.getElementById("status-dot");
  const statusText = document.getElementById("status-text");

  const check = async () => {
    try {
      const resp = await fetch(`${window.API_BASE || "http://localhost:8000"}/health`, { signal: AbortSignal.timeout(3000) });
      const data = await resp.json();
      statusDot.classList.remove("offline");
      statusText.textContent = `Backend Online · ${data.vector_store_size || 0} vectors`;
    } catch (_) {
      statusDot.classList.add("offline");
      statusText.textContent = "Backend Offline";
    }
  };

  await check();
  setInterval(check, 10000); // re-check every 10s
}

// ── Toast Notification System ─────────────────────────────────
function initToastSystem() {
  const container = document.getElementById("toast-container");

  window.addEventListener("docutrust:toast", (e) => {
    const { msg, type = "info" } = e.detail;
    const icons = { success: "✅", error: "❌", info: "ℹ️", warning: "⚠️" };

    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `<span>${icons[type] || "ℹ️"}</span> <span>${msg}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.animation = "toast-out 0.3s ease forwards";
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  });
}
