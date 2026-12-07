async function initDashboard() {
  initLayout("dashboard", "Dashboard Overview");

  try {
    const [stats, health, docsData] = await Promise.all([
      apiRequest("/api/documents/stats"),
      apiRequest("/api/health").catch(() => null),
      apiRequest("/api/documents"),
    ]);

    document.getElementById("stat-total-docs").textContent = stats.total_documents;
    document.getElementById("stat-completed-docs").textContent = stats.completed_documents;
    document.getElementById("stat-chunks").textContent = stats.total_chunks_indexed;
    document.getElementById("stat-chats").textContent = stats.total_chat_sessions;

    // Show system status banner if Gemini API key is not yet configured
    if (health && !health.gemini_configured) {
      showAlert(
        "dashboard-alert",
        "Reminder: Add your GEMINI_API_KEY inside backend/.env and restart the backend to enable Gemini AI responses.",
        "info"
      );
    }

    // Available Hyundai models
    const modelsBox = document.getElementById("models-list");
    if (stats.available_models.length === 0) {
      modelsBox.innerHTML =
        '<p style="color: var(--text-muted);">No indexed models yet. Upload a Hyundai PDF brochure on the <a href="documents.html">Documents</a> page.</p>';
    } else {
      modelsBox.innerHTML = stats.available_models
        .map((m) => `<span class="citation-chip">${escapeHtml(m)}</span>`)
        .join("");
    }

    // Recent documents
    const recentBody = document.getElementById("recent-docs-body");
    const docs = docsData.documents.slice(0, 5);
    if (docs.length === 0) {
      recentBody.innerHTML =
        '<tr><td colspan="4" style="text-align:center; color: var(--text-muted);">No brochures uploaded yet.</td></tr>';
    } else {
      recentBody.innerHTML = docs
        .map(
          (doc) => `
          <tr>
            <td>${escapeHtml(doc.document_name)}</td>
            <td>${escapeHtml(doc.vehicle_model)}</td>
            <td><span class="status-badge status-${doc.processing_status}">${doc.processing_status}</span></td>
            <td>${formatDate(doc.uploaded_at)}</td>
          </tr>`
        )
        .join("");
    }
  } catch (err) {
    showAlert("dashboard-alert", err.message, "error");
  }
}
