let pollTimer = null;

function initDocumentsPage() {
  initLayout("documents", "Document Management");

  const uploadForm = document.getElementById("upload-form");
  uploadForm.addEventListener("submit", handlePdfUpload);

  loadDocuments();
}

async function handlePdfUpload(e) {
  e.preventDefault();
  hideAlert("doc-alert");

  const modelInput = document.getElementById("vehicle-model");
  const fileInput = document.getElementById("pdf-file");
  const btn = document.getElementById("upload-btn");

  const vehicleModel = modelInput.value.trim();
  const file = fileInput.files[0];

  if (!vehicleModel) {
    showAlert("doc-alert", "Please enter the Hyundai vehicle model name.", "error");
    return;
  }
  if (!file) {
    showAlert("doc-alert", "Please choose a PDF brochure file.", "error");
    return;
  }
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    showAlert("doc-alert", "Only .pdf files are supported.", "error");
    return;
  }

  const formData = new FormData();
  formData.append("vehicle_model", vehicleModel);
  formData.append("file", file);

  btn.disabled = true;
  btn.textContent = "Uploading & Indexing...";

  try {
    await apiRequest("/api/documents/upload", {
      method: "POST",
      body: formData,
    });
    showAlert(
      "doc-alert",
      `Brochure "${file.name}" uploaded! RAG indexing has started automatically.`,
      "success"
    );
    document.getElementById("upload-form").reset();
    await loadDocuments();
  } catch (err) {
    showAlert("doc-alert", err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Upload & Process PDF";
  }
}

async function loadDocuments() {
  const tbody = document.getElementById("documents-table-body");
  try {
    const data = await apiRequest("/api/documents");
    const docs = data.documents || [];

    if (docs.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="5" style="text-align:center; color: var(--text-muted); padding: 24px;">No Hyundai PDF brochures uploaded yet. Use the form above to upload one.</td></tr>';
      stopPolling();
      return;
    }

    tbody.innerHTML = docs
      .map((doc) => {
        const sizeKb = (doc.file_size_bytes / 1024).toFixed(1);
        const infoNote =
          doc.processing_status === "Completed"
            ? `<div style="font-size:12px; color:var(--text-muted);">${doc.page_count} pages &bull; ${doc.chunk_count} chunks</div>`
            : doc.processing_status === "Failed" && doc.error_message
            ? `<div style="font-size:12px; color:var(--danger-text);">${escapeHtml(doc.error_message)}</div>`
            : "";

        return `
          <tr>
            <td>
              <strong>${escapeHtml(doc.document_name)}</strong>
              <div style="font-size:12px; color:var(--text-muted);">${sizeKb} KB</div>
            </td>
            <td>${escapeHtml(doc.vehicle_model)}</td>
            <td>${formatDate(doc.uploaded_at)}</td>
            <td>
              <span class="status-badge status-${doc.processing_status}">${doc.processing_status}</span>
              ${infoNote}
            </td>
            <td>
              <div style="display:flex; gap:8px; flex-wrap:wrap;">
                <button class="btn btn-secondary btn-sm" onclick="reprocessDoc('${doc.id}')">Reprocess</button>
                <button class="btn btn-danger btn-sm" onclick="deleteDoc('${doc.id}', '${escapeHtml(doc.document_name)}')">Delete</button>
              </div>
            </td>
          </tr>`;
      })
      .join("");

    const anyPending = docs.some(
      (d) => d.processing_status === "Uploaded" || d.processing_status === "Processing"
    );
    if (anyPending) {
      startPolling();
    } else {
      stopPolling();
    }
  } catch (err) {
    showAlert("doc-alert", err.message, "error");
  }
}

function startPolling() {
  if (pollTimer) return;
  pollTimer = setInterval(loadDocuments, 2500);
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function reprocessDoc(docId) {
  hideAlert("doc-alert");
  try {
    await apiRequest(`/api/documents/${docId}/process`, { method: "POST" });
    showAlert("doc-alert", "Reprocessing triggered.", "info");
    await loadDocuments();
  } catch (err) {
    showAlert("doc-alert", err.message, "error");
  }
}

async function deleteDoc(docId, docName) {
  if (!confirm(`Delete "${docName}" and remove it from the AI vector index?`)) {
    return;
  }
  hideAlert("doc-alert");
  try {
    await apiRequest(`/api/documents/${docId}`, { method: "DELETE" });
    showAlert("doc-alert", `"${docName}" was deleted.`, "success");
    await loadDocuments();
  } catch (err) {
    showAlert("doc-alert", err.message, "error");
  }
}
