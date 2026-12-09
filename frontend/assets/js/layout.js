import { apiFetch } from "./api.js";
import { logout, hasRole } from "./auth.js";
import { escapeHtml, openModal, closeModal, showToast, setCurrency } from "./utils.js";

const NAV_SECTIONS = [
  {
    label: "OVERVIEW",
    items: [
      { id: "dashboard", title: "Dashboard", href: "/pages/dashboard.html", icon: "layout-dashboard", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
    ],
  },
  {
    label: "OPERATIONS",
    items: [
      { id: "products", title: "Products", href: "/pages/products.html", icon: "package", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
      { id: "inventory", title: "Inventory", href: "/pages/inventory.html", icon: "boxes", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
      { id: "movements", title: "Stock Movements", href: "/pages/movements.html", icon: "arrow-left-right", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
      { id: "suppliers", title: "Suppliers", href: "/pages/suppliers.html", icon: "truck", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
      { id: "orders", title: "Purchase Orders", href: "/pages/orders.html", icon: "clipboard-list", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
      { id: "warehouses", title: "Warehouses", href: "/pages/warehouses.html", icon: "warehouse", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
    ],
  },
  {
    label: "INTELLIGENCE",
    items: [
      { id: "forecasting", title: "Demand Forecasting", href: "/pages/forecasting.html", icon: "trending-up", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST"] },
      { id: "recommendations", title: "AI Recommendations", href: "/pages/recommendations.html", icon: "sparkles", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST"] },
      { id: "analytics", title: "Analytics", href: "/pages/analytics.html", icon: "bar-chart-3", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST"] },
    ],
  },
  {
    label: "MANAGEMENT",
    items: [
      { id: "alerts", title: "Alerts", href: "/pages/alerts.html", icon: "bell", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"], badgeId: "nav-alert-badge" },
      { id: "reports", title: "Reports", href: "/pages/reports.html", icon: "file-spreadsheet", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST"] },
      { id: "users", title: "Users", href: "/pages/users.html", icon: "users", roles: ["ADMIN"] },
      { id: "settings", title: "Settings", href: "/pages/settings.html", icon: "settings", roles: ["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"] },
    ],
  },
];

export async function initShell({ user, activeNav, breadcrumb }) {
  try {
    const settings = await apiFetch("/settings");
    if (settings.map && settings.map.currency) {
      setCurrency(settings.map.currency);
    }
  } catch {
    // fallback to cached currency
  }

  let unreadAlerts = 0;
  try {
    const alertsRes = await apiFetch("/alerts?per_page=1");
    unreadAlerts = alertsRes.unread_count || 0;
  } catch {
    unreadAlerts = 0;
  }

  const sidebarHtml = NAV_SECTIONS.map((sec) => {
    const visibleItems = sec.items.filter((it) => it.roles.includes(user.role));
    if (!visibleItems.length) return "";
    const links = visibleItems
      .map((it) => {
        const badge =
          it.badgeId && unreadAlerts > 0
            ? `<span class="nav-badge" id="${it.badgeId}">${unreadAlerts}</span>`
            : "";
        return `
          <a href="${it.href}" class="nav-item ${activeNav === it.id ? "active" : ""}">
            <i data-lucide="${it.icon}"></i>
            <span>${escapeHtml(it.title)}</span>
            ${badge}
          </a>
        `;
      })
      .join("");
    return `<div class="nav-section-label">${escapeHtml(sec.label)}</div>${links}`;
  }).join("");

  const initials = (user.full_name || user.username || "SP")
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const shell = document.getElementById("app-shell");
  const pageContent = document.getElementById("page-content");
  const contentHtml = pageContent ? pageContent.innerHTML : "";

  shell.innerHTML = `
    <aside class="sidebar" id="sidebar">
      <div class="sidebar-brand">
        <img src="/assets/images/logo.svg" alt="StockPilot AI" width="32" height="32" />
        <div class="sidebar-brand-text">
          <span class="sidebar-brand-title">StockPilot AI</span>
          <span class="sidebar-brand-sub">Predict smarter. Stock better.</span>
        </div>
      </div>
      <nav class="sidebar-nav" aria-label="Main navigation">
        ${sidebarHtml}
      </nav>
      <div class="sidebar-footer">
        <div>Role: <strong>${escapeHtml(user.role)}</strong></div>
      </div>
    </aside>
    <div class="main-wrapper">
      <header class="topbar">
        <div class="topbar-left">
          <button type="button" class="mobile-menu-btn" id="mobile-menu-btn" aria-label="Toggle menu">
            <i data-lucide="menu"></i>
          </button>
          <div class="breadcrumbs" aria-label="Breadcrumb">
            <a href="/pages/dashboard.html">StockPilot AI</a>
            <span>/</span>
            <span class="crumb-current">${escapeHtml(breadcrumb)}</span>
          </div>
        </div>
        <div class="topbar-right">
          <div class="global-search">
            <i data-lucide="search" class="global-search-icon"></i>
            <input type="search" id="global-search-input" placeholder="Search SKU, supplier, PO..." autocomplete="off" />
            <div class="search-dropdown hidden" id="global-search-dropdown"></div>
          </div>
          <a href="/pages/alerts.html" class="icon-btn" title="Alerts Center" aria-label="Alerts Center">
            <i data-lucide="bell"></i>
            ${unreadAlerts > 0 ? `<span class="dot-badge">${unreadAlerts > 99 ? "99+" : unreadAlerts}</span>` : ""}
          </a>
          <div class="user-menu">
            <button type="button" class="user-pill" id="user-menu-btn">
              <span class="user-avatar">${escapeHtml(initials)}</span>
              <span class="user-meta">
                <span class="user-name">${escapeHtml(user.full_name)}</span>
                <span class="user-role">${escapeHtml(user.role)}</span>
              </span>
              <i data-lucide="chevron-down" style="width:14px;height:14px;color:var(--text-secondary)"></i>
            </button>
            <div class="user-dropdown hidden" id="user-dropdown">
              <button type="button" class="dropdown-item" id="btn-change-password">
                <i data-lucide="key-round" style="width:14px;height:14px"></i> Change Password
              </button>
              <a href="/pages/settings.html" class="dropdown-item">
                <i data-lucide="settings" style="width:14px;height:14px"></i> Settings
              </a>
              <button type="button" class="dropdown-item text-danger" id="btn-logout">
                <i data-lucide="log-out" style="width:14px;height:14px"></i> Sign Out
              </button>
            </div>
          </div>
        </div>
      </header>
      <main class="page-content" id="page-content">${contentHtml}</main>
    </div>
  `;

  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Mobile sidebar toggle
  const sidebar = document.getElementById("sidebar");
  document.getElementById("mobile-menu-btn")?.addEventListener("click", () => {
    sidebar.classList.toggle("open");
  });

  // User dropdown toggle
  const userDropdown = document.getElementById("user-dropdown");
  document.getElementById("user-menu-btn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    userDropdown.classList.toggle("hidden");
  });
  document.addEventListener("click", () => userDropdown.classList.add("hidden"));
  document.getElementById("btn-logout")?.addEventListener("click", logout);
  document.getElementById("btn-change-password")?.addEventListener("click", openChangePasswordModal);

  // Global search
  setupGlobalSearch();

  // Disable write controls notice helper
  if (!hasRole(user, "ADMIN", "STOCK_MANAGER")) {
    document.querySelectorAll("[data-requires-manager]").forEach((el) => el.classList.add("hidden"));
  }
}

function openChangePasswordModal() {
  openModal({
    title: "Change Password",
    bodyHtml: `
      <form id="change-pw-form" class="form-grid">
        <div class="form-group full">
          <label class="form-label">Current Password</label>
          <input type="password" class="form-control" name="current_password" required />
        </div>
        <div class="form-group full">
          <label class="form-label">New Password (min 8 characters)</label>
          <input type="password" class="form-control" name="new_password" minlength="8" required />
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="change-pw-form" class="btn btn-primary">Update Password</button>
    `,
  });

  document.getElementById("change-pw-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await apiFetch("/auth/password", {
        method: "PUT",
        body: JSON.stringify(Object.fromEntries(fd)),
      });
      closeModal();
      showToast("Password updated successfully", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

function setupGlobalSearch() {
  const input = document.getElementById("global-search-input");
  const dropdown = document.getElementById("global-search-dropdown");
  if (!input || !dropdown) return;

  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    const q = input.value.trim();
    if (q.length < 2) {
      dropdown.classList.add("hidden");
      return;
    }
    timer = setTimeout(async () => {
      try {
        const res = await apiFetch(`/search?q=${encodeURIComponent(q)}`);
        let html = "";
        if (res.products?.length) {
          html += `<div class="search-group-title">Products</div>`;
          html += res.products
            .map((p) => `<a class="search-result-item" href="/pages/product-detail.html?id=${p.id}"><span><strong>${escapeHtml(p.sku)}</strong> — ${escapeHtml(p.name)}</span><span class="text-muted">${p.current_stock} ${escapeHtml(p.unit)}</span></a>`)
            .join("");
        }
        if (res.suppliers?.length) {
          html += `<div class="search-group-title">Suppliers</div>`;
          html += res.suppliers
            .map((s) => `<a class="search-result-item" href="/pages/suppliers.html?search=${encodeURIComponent(s.company_name)}"><span>${escapeHtml(s.company_name)}</span><span class="text-muted">${s.lead_time_days}d lead</span></a>`)
            .join("");
        }
        if (res.purchase_orders?.length) {
          html += `<div class="search-group-title">Purchase Orders</div>`;
          html += res.purchase_orders
            .map((po) => `<a class="search-result-item" href="/pages/orders.html?search=${encodeURIComponent(po.po_number)}"><span>${escapeHtml(po.po_number)}</span><span class="text-muted">${escapeHtml(po.status)}</span></a>`)
            .join("");
        }
        if (!html) {
          html = `<div class="search-result-item text-muted">No matching records found</div>`;
        }
        dropdown.innerHTML = html;
        dropdown.classList.remove("hidden");
      } catch {
        dropdown.classList.add("hidden");
      }
    }, 250);
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".global-search")) {
      dropdown.classList.add("hidden");
    }
  });
}
