/**
 * DocuTrust – Query Handler
 * Sends queries to the CRAG pipeline via SSE streaming.
 */

const API_BASE = window.API_BASE || "http://localhost:8000";

// DOM refs
const queryTextarea  = document.getElementById("query-input");
const submitBtn      = document.getElementById("query-submit");
const clearBtn       = document.getElementById("query-clear");
const agentLog       = document.getElementById("agent-log");
const stepCounter    = document.getElementById("step-counter");
const logEmpty       = document.getElementById("log-empty");

let isRunning = false;

// ── Init ──────────────────────────────────────────────────────
export function initQuery() {
  submitBtn.addEventListener("click", handleQuery);
  clearBtn.addEventListener("click", clearAll);

  queryTextarea.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleQuery();
    }
  });
}

// ── Handle Query ──────────────────────────────────────────────
async function handleQuery() {
  const query = queryTextarea.value.trim();
  if (!query) {
    showToast("Please enter a question.", "info");
    return;
  }
  if (isRunning) return;

  const uploadedDocuments = window.uploadedDocuments || [];
  const docIds = uploadedDocuments.length > 0
    ? uploadedDocuments.map(d => d.id)
    : null;

  isRunning = true;
  submitBtn.disabled = true;
  submitBtn.textContent = "⏳ Analyzing...";

  // Clear previous results
  clearLogs();
  window.dispatchEvent(new CustomEvent("docutrust:clear-result"));

  // Show log panel
  logEmpty.style.display = "none";

  try {
    await streamQuery(query, docIds);
  } catch (err) {
    addStepCard({ step: "❌ Error", status: "error", detail: err.message });
    showToast(`Query failed: ${err.message}`, "error");
  } finally {
    isRunning = false;
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<span>⚡</span> Ask DocuTrust`;
  }
}

// ── SSE Streaming ─────────────────────────────────────────────
async function streamQuery(query, docIds) {
  const body = JSON.stringify({
    query,
    document_ids: docIds,
    top_k: 5,
  });

  const response = await fetch(`${window.API_BASE || "http://localhost:8000"}/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(err.detail || `HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let stepCount = 0;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      const raw = line.slice(6).trim();
      if (!raw) continue;

      try {
        const event = JSON.parse(raw);
        await handleSSEEvent(event, query, stepCount);
        if (event.type === "step") {
          stepCount++;
          stepCounter.textContent = `${stepCount} steps`;
        }
      } catch (_) { /* malformed JSON, skip */ }
    }
  }
}

// ── Handle SSE Events ─────────────────────────────────────────
async function handleSSEEvent(event, originalQuery, stepCount) {
  switch (event.type) {
    case "start":
      addStepCard({
        step: "🚀 Pipeline Started",
        status: "done",
        detail: `Processing: "${truncate(originalQuery, 70)}"`,
      });
      break;

    case "step":
      addStepCard(event.step);
      // Small delay for visual effect
      await sleep(120);
      break;

    case "result":
      window.dispatchEvent(new CustomEvent("docutrust:result", { detail: event }));
      addStepCard({
        step: "✅ Pipeline Complete",
        status: "done",
        detail: `Confidence: ${Math.round((event.confidence || 0) * 100)}% · ${event.citations?.length || 0} citations`,
      });
      break;

    case "error":
      addStepCard({ step: "❌ Pipeline Error", status: "error", detail: event.message });
      break;

    case "done":
      break;
  }
}

// ── Render Step Card ──────────────────────────────────────────
export function addStepCard(step) {
  const now = new Date().toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const statusIcons = {
    running: "⟳",
    done:    "✓",
    warning: "⚠",
    error:   "✕",
  };

  const card = document.createElement("div");
  card.className = `step-card status-${step.status || "done"}`;
  card.innerHTML = `
    <div class="step-status-icon">${statusIcons[step.status] || "✓"}</div>
    <div class="step-body">
      <div class="step-name">${step.step}</div>
      ${step.detail ? `<div class="step-detail">${escapeHtml(step.detail)}</div>` : ""}
    </div>
    <div class="step-time">${now}</div>
  `;

  agentLog.appendChild(card);
  agentLog.scrollTop = agentLog.scrollHeight;
}

// ── Clear ─────────────────────────────────────────────────────
function clearLogs() {
  agentLog.innerHTML = "";
  stepCounter.textContent = "0 steps";
}

function clearAll() {
  clearLogs();
  queryTextarea.value = "";
  logEmpty.style.display = "flex";
  window.dispatchEvent(new CustomEvent("docutrust:clear-result"));
}

// ── Utilities ─────────────────────────────────────────────────
function showToast(msg, type) {
  window.dispatchEvent(new CustomEvent("docutrust:toast", { detail: { msg, type } }));
}

function truncate(str, n) {
  return str.length > n ? str.slice(0, n) + "…" : str;
}

function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
