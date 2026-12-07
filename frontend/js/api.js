// API base URL detection: use same origin on FastAPI (:8000) & cloud deploys (Render),
// and point to local FastAPI when opened via Live Server (:5500) or file://
const isLocalStaticPreview =
  window.location.protocol === "file:" || window.location.port === "5500";
const API_BASE = isLocalStaticPreview ? "http://127.0.0.1:8000" : "";

const TOKEN_KEY = "hyundai_rag_token";
const USER_KEY = "hyundai_rag_user";

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function logoutUser() {
  clearSession();
  window.location.href = "login.html";
}

function requireAuth() {
  if (!getToken()) {
    window.location.href = "login.html";
    return false;
  }
  return true;
}

function redirectIfLoggedIn() {
  if (getToken()) {
    window.location.href = "dashboard.html";
  }
}

async function apiRequest(endpoint, options = {}) {
  const token = getToken();
  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && !endpoint.startsWith("/api/auth/login")) {
    clearSession();
    window.location.href = "login.html";
    throw new Error("Session expired. Please log in again.");
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Something went wrong. Please try again.");
  }
  return data;
}

function showAlert(elementId, message, type = "error") {
  const el = document.getElementById(elementId);
  if (!el) return;
  el.className = `alert alert-${type} show`;
  el.textContent = message;
}

function hideAlert(elementId) {
  const el = document.getElementById(elementId);
  if (!el) return;
  el.className = "alert";
  el.textContent = "";
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatInlineMarkdown(line) {
  let out = escapeHtml(line);
  out = out.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
  );
  return out;
}

// Lightweight safe Markdown renderer supporting headings, lists, and comparison tables
function renderMarkdown(markdownText) {
  if (!markdownText) return "";
  const lines = String(markdownText).replace(/\r\n/g, "\n").split("\n");
  const html = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();

    // Detect Markdown table block
    if (
      line.startsWith("|") &&
      i + 1 < lines.length &&
      /^\|[\s:-|]+\|$/.test(lines[i + 1].trim())
    ) {
      const headers = line
        .slice(1, -1)
        .split("|")
        .map((c) => `<th>${formatInlineMarkdown(c.trim())}</th>`)
        .join("");

      i += 2; // Skip header and separator row
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i]
          .trim()
          .slice(1, -1)
          .split("|")
          .map((c) => `<td>${formatInlineMarkdown(c.trim())}</td>`)
          .join("");
        rows.push(`<tr>${cells}</tr>`);
        i++;
      }
      html.push(
        `<div class="table-wrap"><table><thead><tr>${headers}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`
      );
      continue;
    }

    // Bullet lists
    if (line.startsWith("- ") || line.startsWith("* ")) {
      const items = [];
      while (
        i < lines.length &&
        (lines[i].trim().startsWith("- ") || lines[i].trim().startsWith("* "))
      ) {
        items.push(`<li>${formatInlineMarkdown(lines[i].trim().slice(2))}</li>`);
        i++;
      }
      html.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    // Headings
    if (line.startsWith("### ")) {
      html.push(`<h3>${formatInlineMarkdown(line.slice(4))}</h3>`);
    } else if (line.startsWith("## ")) {
      html.push(`<h2>${formatInlineMarkdown(line.slice(3))}</h2>`);
    } else if (line.startsWith("# ")) {
      html.push(`<h1>${formatInlineMarkdown(line.slice(2))}</h1>`);
    } else if (line !== "") {
      html.push(`<p>${formatInlineMarkdown(line)}</p>`);
    }
    i++;
  }

  return `<div class="md-content">${html.join("")}</div>`;
}

function renderCitationsHtml(sources) {
  if (!sources || sources.length === 0) return "";
  const chips = sources
    .map(
      (s) =>
        `<span class="citation-chip" title="${escapeHtml(s.excerpt || "")}">${escapeHtml(
          s.document_name
        )} (p. ${s.page_number})</span>`
    )
    .join("");
  return `<div class="citations-box"><strong>Sources:</strong><br>${chips}</div>`;
}

function formatDate(isoString) {
  if (!isoString) return "-";
  const date = new Date(isoString);
  return date.toLocaleString();
}
