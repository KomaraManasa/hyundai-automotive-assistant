async function initHistoryPage() {
  initLayout("history", "Chat History");
  await loadSessions();
}

async function loadSessions() {
  hideAlert("history-alert");
  const tbody = document.getElementById("history-table-body");

  try {
    const sessions = await apiRequest("/api/chat/sessions");
    if (!sessions || sessions.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="4" style="text-align:center; color: var(--text-muted); padding: 24px;">No chat sessions yet. Start a conversation in <a href="chat.html">AI Chat Assistant</a>.</td></tr>';
      return;
    }

    tbody.innerHTML = sessions
      .map(
        (s) => `
        <tr>
          <td><strong>${escapeHtml(s.title)}</strong></td>
          <td>${s.message_count} messages</td>
          <td>${formatDate(s.updated_at)}</td>
          <td>
            <div style="display:flex; gap:8px; flex-wrap:wrap;">
              <a href="chat.html?session_id=${encodeURIComponent(s.id)}" class="btn btn-primary btn-sm">Open Chat</a>
              <button class="btn btn-secondary btn-sm" onclick="previewSession('${s.id}')">Preview</button>
              <button class="btn btn-danger btn-sm" onclick="deleteSession('${s.id}')">Delete</button>
            </div>
          </td>
        </tr>`
      )
      .join("");
  } catch (err) {
    showAlert("history-alert", err.message, "error");
  }
}

async function previewSession(sessionId) {
  hideAlert("history-alert");
  const previewCard = document.getElementById("session-preview-card");
  const previewTitle = document.getElementById("preview-title");
  const previewMessages = document.getElementById("preview-messages");

  try {
    const data = await apiRequest(`/api/chat/sessions/${sessionId}`);
    previewTitle.textContent = data.session.title;
    previewMessages.innerHTML = data.messages
      .map((m) => {
        const contentHtml =
          m.role === "user"
            ? escapeHtml(m.content)
            : renderMarkdown(m.content) + renderCitationsHtml(m.sources);
        return `<div class="chat-bubble ${m.role}">${contentHtml}</div>`;
      })
      .join("");
    previewCard.style.display = "block";
    previewCard.scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    showAlert("history-alert", err.message, "error");
  }
}

async function deleteSession(sessionId) {
  if (!confirm("Delete this chat session permanently?")) return;
  hideAlert("history-alert");

  try {
    await apiRequest(`/api/chat/sessions/${sessionId}`, { method: "DELETE" });
    document.getElementById("session-preview-card").style.display = "none";
    showAlert("history-alert", "Chat session deleted.", "success");
    await loadSessions();
  } catch (err) {
    showAlert("history-alert", err.message, "error");
  }
}
