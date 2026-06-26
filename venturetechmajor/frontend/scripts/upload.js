/**
 * DocuTrust – Upload Handler
 * Manages drag-and-drop and file input PDF uploads.
 */

const API_BASE = "http://localhost:8000";
let uploadedDocuments = [];

// Expose globally
window.uploadedDocuments = uploadedDocuments;
window.API_BASE = API_BASE;

// ── DOM refs ──────────────────────────────────────────────────
const dropZone     = document.getElementById("drop-zone");
const fileInput    = document.getElementById("file-input");
const progressWrap = document.getElementById("upload-progress");
const progressBar  = document.getElementById("progress-bar-fill");
const progressText = document.getElementById("progress-text");
const docList      = document.getElementById("doc-list");

// ── Init ──────────────────────────────────────────────────────
export function initUpload() {
  dropZone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", (e) => {
    const files = Array.from(e.target.files).filter(f => f.type === "application/pdf");
    if (files.length) processFiles(files);
    fileInput.value = "";
  });

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("drag-over");
  });
  dropZone.addEventListener("dragleave", () => dropZone.classList.remove("drag-over"));
  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("drag-over");
    const files = Array.from(e.dataTransfer.files).filter(f => f.type === "application/pdf");
    if (files.length) processFiles(files);
    else showToast("Only PDF files are supported.", "error");
  });

  // Load existing docs on startup
  fetchDocuments();
}

// ── Process Uploaded Files ────────────────────────────────────
async function processFiles(files) {
  for (const file of files) {
    await uploadFile(file);
  }
}

async function uploadFile(file) {
  progressWrap.classList.add("visible");
  progressBar.style.width = "10%";
  progressText.textContent = `Uploading ${file.name}...`;

  const formData = new FormData();
  formData.append("file", file);

  try {
    // Fake progress animation
    let progress = 10;
    const fakeProgress = setInterval(() => {
      if (progress < 85) {
        progress += Math.random() * 15;
        progressBar.style.width = `${Math.min(progress, 85)}%`;
      }
    }, 200);

    const resp = await fetch(`${API_BASE}/upload`, {
      method: "POST",
      body: formData,
    });

    clearInterval(fakeProgress);
    progressBar.style.width = "100%";

    if (!resp.ok) {
      const err = await resp.json();
      throw new Error(err.detail || "Upload failed");
    }

    const data = await resp.json();
    progressText.textContent = `✅ ${data.filename}: ${data.page_count} pages, ${data.chunk_count} chunks`;

    // Add to local list
    uploadedDocuments.push({
      id: data.document_id,
      filename: data.filename,
      page_count: data.page_count,
      chunk_count: data.chunk_count,
      file_size: file.size,
      created_at: new Date().toISOString(),
      status: "ready",
    });
    window.uploadedDocuments = uploadedDocuments;

    renderDocList();
    showToast(`✅ ${data.filename} uploaded successfully!`, "success");

    setTimeout(() => {
      progressWrap.classList.remove("visible");
      progressBar.style.width = "0%";
    }, 2500);

  } catch (err) {
    progressText.textContent = `❌ Error: ${err.message}`;
    progressBar.style.width = "0%";
    showToast(`Upload failed: ${err.message}`, "error");
    setTimeout(() => progressWrap.classList.remove("visible"), 3000);
  }
}

// ── Fetch Existing Documents ──────────────────────────────────
async function fetchDocuments() {
  try {
    const resp = await fetch(`${API_BASE}/documents`);
    if (!resp.ok) return;
    const docs = await resp.json();
    uploadedDocuments.length = 0;
    uploadedDocuments.push(...docs.map(d => ({
      id: d.id,
      filename: d.filename,
      page_count: d.page_count,
      chunk_count: d.chunk_count,
      file_size: d.file_size,
      created_at: d.created_at,
      status: d.status,
    })));
    window.uploadedDocuments = uploadedDocuments;
    renderDocList();
  } catch (_) {
    // Backend not running yet
  }
}

// ── Render Document List ──────────────────────────────────────
export function renderDocList() {
  if (!uploadedDocuments.length) {
    docList.innerHTML = `<div class="doc-empty">📂 No documents yet.<br>Drop a PDF above to get started.</div>`;
    return;
  }

  docList.innerHTML = uploadedDocuments.map((doc, idx) => `
    <div class="doc-item" data-id="${doc.id}" data-idx="${idx}">
      <div class="doc-icon">📄</div>
      <div class="doc-info">
        <div class="doc-name" title="${doc.filename}">${doc.filename}</div>
        <div class="doc-meta">${doc.page_count} pages · ${doc.chunk_count} chunks · ${formatSize(doc.file_size)}</div>
      </div>
      <button class="doc-delete" data-id="${doc.id}" title="Remove document">🗑</button>
    </div>
  `).join("");

  // Delete handlers
  docList.querySelectorAll(".doc-delete").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = btn.dataset.id;
      await deleteDocument(id);
    });
  });
}

// ── Delete Document ───────────────────────────────────────────
async function deleteDocument(id) {
  try {
    await fetch(`${API_BASE}/documents/${id}`, { method: "DELETE" });
    const idx = uploadedDocuments.findIndex(d => d.id === id);
    if (idx !== -1) uploadedDocuments.splice(idx, 1);
    window.uploadedDocuments = uploadedDocuments;
    renderDocList();
    showToast("Document removed.", "info");
  } catch (err) {
    showToast(`Delete failed: ${err.message}`, "error");
  }
}

// ── Utilities ─────────────────────────────────────────────────
function formatSize(bytes) {
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Make showToast available globally (defined in app.js)
function showToast(msg, type = "info") {
  window.dispatchEvent(new CustomEvent("docutrust:toast", { detail: { msg, type } }));
}
