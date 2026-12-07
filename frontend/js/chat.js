let currentSessionId = null;

async function initChatPage() {
  initLayout("chat", "AI Automotive Consultant");

  await populateModelFilter();

  // Check if user opened an existing session from Chat History
  const params = new URLSearchParams(window.location.search);
  const sessionIdParam = params.get("session_id");
  if (sessionIdParam) {
    await loadExistingSession(sessionIdParam);
  }

  const form = document.getElementById("chat-form");
  form.addEventListener("submit", handleSendMessage);
}

async function populateModelFilter() {
  const select = document.getElementById("model-filter");
  try {
    const stats = await apiRequest("/api/documents/stats");
    const models = stats.available_models || [];
    models.forEach((model) => {
      const opt = document.createElement("option");
      opt.value = model;
      opt.textContent = `Hyundai ${model}`;
      select.appendChild(opt);
    });
  } catch {
    // Non-blocking
  }
}

async function loadExistingSession(sessionId) {
  hideAlert("chat-alert");
  try {
    const data = await apiRequest(`/api/chat/sessions/${sessionId}`);
    currentSessionId = data.session.id;
    const container = document.getElementById("chat-messages");
    container.innerHTML = "";
    data.messages.forEach((msg) => {
      appendMessageBubble(msg.role, msg.content, msg.sources);
    });
  } catch (err) {
    showAlert("chat-alert", err.message, "error");
  }
}

function startNewChat() {
  currentSessionId = null;
  window.history.replaceState({}, "", "chat.html");
  const container = document.getElementById("chat-messages");
  container.innerHTML = `
    <div class="chat-bubble assistant">
      <div class="md-content">
        <p>Hello! I am your <strong>Hyundai Automotive Assistant</strong>.</p>
        <p>Ask me about features, engine specifications, variants, safety, or comparisons based on your uploaded Hyundai PDF brochures.</p>
      </div>
    </div>
  `;
}

function useSamplePrompt(text) {
  const input = document.getElementById("chat-input");
  input.value = text;
  input.focus();
}

function appendMessageBubble(role, content, sources = []) {
  const container = document.getElementById("chat-messages");
  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${role}`;

  if (role === "user") {
    bubble.textContent = content;
  } else {
    bubble.innerHTML = renderMarkdown(content) + renderCitationsHtml(sources);
  }

  container.appendChild(bubble);
  container.scrollTop = container.scrollHeight;
}

async function handleSendMessage(e) {
  e.preventDefault();
  hideAlert("chat-alert");

  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("send-btn");
  const modelFilter = document.getElementById("model-filter").value || null;
  const message = input.value.trim();

  if (!message) return;

  appendMessageBubble("user", message);
  input.value = "";
  input.disabled = true;
  sendBtn.disabled = true;

  // Temporary loading indicator bubble
  const container = document.getElementById("chat-messages");
  const loadingBubble = document.createElement("div");
  loadingBubble.className = "chat-bubble assistant";
  loadingBubble.id = "loading-bubble";
  loadingBubble.innerHTML =
    '<span class="spinner"></span> Searching Hyundai brochures and generating answer...';
  container.appendChild(loadingBubble);
  container.scrollTop = container.scrollHeight;

  try {
    const data = await apiRequest("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        session_id: currentSessionId,
        vehicle_model_filter: modelFilter,
      }),
    });

    currentSessionId = data.session_id;
    loadingBubble.remove();
    appendMessageBubble(
      "assistant",
      data.assistant_message.content,
      data.assistant_message.sources
    );
  } catch (err) {
    loadingBubble.remove();
    showAlert("chat-alert", err.message, "error");
  } finally {
    input.disabled = false;
    sendBtn.disabled = false;
    input.focus();
  }
}
