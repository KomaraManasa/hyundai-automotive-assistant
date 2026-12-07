function initLayout(activePage, pageTitle) {
  if (!requireAuth()) return;

  const user = getStoredUser();
  const navItems = [
    { id: "dashboard", label: "Dashboard", href: "dashboard.html" },
    { id: "documents", label: "Documents (PDFs)", href: "documents.html" },
    { id: "chat", label: "AI Chat Assistant", href: "chat.html" },
    { id: "compare", label: "Vehicle Comparison", href: "compare.html" },
    { id: "recommend", label: "Recommendations", href: "recommend.html" },
    { id: "history", label: "Chat History", href: "history.html" },
    { id: "profile", label: "Profile & Logout", href: "profile.html" },
  ];

  const navLinksHtml = navItems
    .map(
      (item) =>
        `<a href="${item.href}" class="nav-link ${
          item.id === activePage ? "active" : ""
        }">${item.label}</a>`
    )
    .join("");

  const sidebarContainer = document.getElementById("sidebar-container");
  if (sidebarContainer) {
    sidebarContainer.innerHTML = `
      <div id="sidebar-overlay" class="sidebar-overlay" onclick="toggleSidebar(false)"></div>
      <aside id="app-sidebar" class="sidebar">
        <div class="sidebar-header">
          <div class="sidebar-logo">H</div>
          <div>
            <div class="sidebar-title">Hyundai AI</div>
            <div class="sidebar-subtitle">Automotive Consultant</div>
          </div>
        </div>
        <nav class="sidebar-nav">${navLinksHtml}</nav>
        <div class="sidebar-footer">
          <div class="user-mini">
            Signed in as:
            <strong id="sidebar-user-name">${escapeHtml(user?.full_name || "User")}</strong>
            <span>${escapeHtml(user?.email || "")}</span>
          </div>
          <button class="btn btn-secondary btn-sm btn-block" onclick="logoutUser()">Logout</button>
        </div>
      </aside>
    `;
  }

  const topbarContainer = document.getElementById("topbar-container");
  if (topbarContainer) {
    topbarContainer.innerHTML = `
      <header class="topbar">
        <div class="topbar-left">
          <button class="menu-toggle" onclick="toggleSidebar(true)" aria-label="Open menu">&#9776;</button>
          <h1 class="page-title">${escapeHtml(pageTitle)}</h1>
        </div>
        <a href="chat.html" class="btn btn-primary btn-sm">Ask Hyundai AI</a>
      </header>
    `;
  }
}

function toggleSidebar(open) {
  const sidebar = document.getElementById("app-sidebar");
  const overlay = document.getElementById("sidebar-overlay");
  if (!sidebar || !overlay) return;
  if (open) {
    sidebar.classList.add("open");
    overlay.classList.add("show");
  } else {
    sidebar.classList.remove("open");
    overlay.classList.remove("show");
  }
}
