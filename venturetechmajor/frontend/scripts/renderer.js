/**
 * DocuTrust – Answer Renderer
 * Renders the validated answer, confidence meter, and citation cards.
 */

// DOM refs
const answerEmpty    = document.getElementById("answer-empty");
const answerResult   = document.getElementById("answer-result");
const answerMeta     = document.getElementById("answer-meta");
const queryEcho      = document.getElementById("query-echo");
const answerText     = document.getElementById("answer-text");
const citationsGrid  = document.getElementById("citations-grid");
const confidenceFill = document.getElementById("confidence-fill");
const confidenceVal  = document.getElementById("confidence-value");

let currentQuery = "";

// ── Init ──────────────────────────────────────────────────────
export function initRenderer() {
  window.addEventListener("docutrust:result", (e) => {
    const data = e.detail;
    renderResult(data);
  });

  window.addEventListener("docutrust:clear-result", () => {
    clearResult();
  });
}

// ── Render Result ─────────────────────────────────────────────
function renderResult(data) {
  answerEmpty.style.display = "none";
  answerResult.classList.add("visible");

  const queryInput = document.getElementById("query-input");
  currentQuery = queryInput ? queryInput.value.trim() : "";

  // Meta badges
  const confidence = data.confidence || 0;
  const pct = Math.round(confidence * 100);
  const confColor = pct >= 70 ? "var(--accent-green)" : pct >= 40 ? "var(--accent-amber)" : "var(--accent-rose)";

  answerMeta.innerHTML = `
    <div class="meta-badge badge-confidence">
      <span>🎯</span> Confidence: ${pct}%
    </div>
    <div class="meta-badge badge-citations">
      <span>📎</span> ${(data.citations || []).length} Citations
    </div>
    ${data.used_web_fallback ? `<div class="meta-badge badge-web"><span>🌐</span> Web Fallback Used</div>` : ""}
    ${data.query_rewritten ? `<div class="meta-badge badge-rewritten"><span>✏️</span> Query Rewritten</div>` : ""}
  `;

  // Confidence meter
  confidenceFill.style.width = `${pct}%`;
  confidenceFill.style.background = pct >= 70
    ? "var(--grad-success)"
    : pct >= 40
    ? "linear-gradient(135deg, #f093fb, #f5576c)"
    : "linear-gradient(135deg, #f87171, #ef4444)";
  confidenceVal.textContent = `${pct}%`;
  confidenceVal.style.color = confColor;

  // Query echo
  queryEcho.textContent = `"${currentQuery}"`;
  if (data.query_rewritten) {
    queryEcho.innerHTML += `<span style="color:var(--text-muted);font-size:0.75rem;margin-left:8px">→ rewritten to: "${data.query_rewritten}"</span>`;
  }

  // Format answer text
  answerText.innerHTML = formatAnswer(data.answer || "No answer generated.", data.citations || []);

  // Citations
  renderCitations(data.citations || []);

  // Scroll to top of answer
  const answerContainer = document.getElementById("answer-container");
  if (answerContainer) answerContainer.scrollTop = 0;
}

// ── Format Answer Text ────────────────────────────────────────
function formatAnswer(text, citations) {
  // Convert markdown-ish formatting
  let html = escapeHtml(text);

  // Bold
  html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  // Italic
  html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  // Citation references [1], [2], etc.
  html = html.replace(/\[(\d+)\]/g, (_, num) => {
    const idx = parseInt(num) - 1;
    const cit = citations[idx];
    if (!cit) return `[${num}]`;
    return `<span class="citation-inline" title="${escapeAttr(cit.source || 'Source')}, Page ${cit.page || '—'}">${num}</span>`;
  });
  // Paragraphs
  html = html.split("\n\n").map(p => p.trim() ? `<p>${p.replace(/\n/g, "<br>")}</p>` : "").join("");
  if (!html.includes("<p>")) html = `<p>${html}</p>`;

  return html;
}

// ── Render Citations ──────────────────────────────────────────
function renderCitations(citations) {
  if (!citations.length) {
    citationsGrid.innerHTML = `<div style="color:var(--text-muted);font-size:0.78rem;padding:12px 0;">No citations available.</div>`;
    return;
  }

  citationsGrid.innerHTML = citations.map((cit, i) => `
    <div class="citation-card" style="animation-delay:${i * 0.08}s">
      <div class="citation-num">${cit.ref || i + 1}</div>
      <div class="citation-body">
        <div class="citation-source">
          ${cit.metadata?.source === "web" || cit.url ? "🌐" : "📄"}
          ${escapeHtml(cit.source || "Document")}
          ${cit.page ? `<span class="citation-page">p. ${cit.page}</span>` : ""}
        </div>
        <div class="citation-text">${escapeHtml(cit.text || "")}</div>
        ${cit.url ? `<a class="citation-url" href="${escapeAttr(cit.url)}" target="_blank" rel="noopener">🔗 ${escapeHtml(cit.url)}</a>` : ""}
        ${cit.score !== undefined ? `<div class="citation-score">Relevance: ${(cit.score * 100).toFixed(1)}%</div>` : ""}
      </div>
    </div>
  `).join("");
}

// ── Clear ─────────────────────────────────────────────────────
function clearResult() {
  answerResult.classList.remove("visible");
  answerEmpty.style.display = "flex";
  answerText.innerHTML = "";
  citationsGrid.innerHTML = "";
  answerMeta.innerHTML = "";
  queryEcho.textContent = "";
  confidenceFill.style.width = "0%";
  confidenceVal.textContent = "—";
}

// ── Utilities ─────────────────────────────────────────────────
function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(str) {
  if (!str) return "";
  return String(str).replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}
