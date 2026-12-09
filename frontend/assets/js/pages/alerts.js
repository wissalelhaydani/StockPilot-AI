import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatDateTime, statusBadge, showToast, renderPagination } from "../utils.js";

let currentPage = 1;

async function loadAlerts(page = 1) {
  currentPage = page;
  const severity = document.getElementById("al-severity").value;
  const alert_type = document.getElementById("al-type").value;
  const include_resolved = document.getElementById("al-resolved").checked;

  const params = new URLSearchParams({ page, per_page: 25, include_resolved: include_resolved ? "true" : "false" });
  if (severity) params.set("severity", severity);
  if (alert_type) params.set("alert_type", alert_type);

  const tbody = document.getElementById("alerts-tbody");
  tbody.innerHTML = `<tr><td colspan="6" class="loading-state">Loading alerts...</td></tr>`;

  try {
    const res = await apiFetch(`/alerts?${params.toString()}`);
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="empty-state">No alerts matching filters.</td></tr>`;
    } else {
      tbody.innerHTML = res.items
        .map(
          (a) => `
          <tr style="${a.is_read ? "opacity:0.72;" : "font-weight:500;"}">
            <td>${statusBadge(a.severity)}</td>
            <td><span class="badge badge-neutral">${escapeHtml(a.alert_type.replace(/_/g, " "))}</span></td>
            <td>
              <div>${a.product_id ? `<a href="/pages/product-detail.html?id=${a.product_id}"><strong>${escapeHtml(a.title)}</strong></a>` : `<strong>${escapeHtml(a.title)}</strong>`}</div>
              <div class="text-muted" style="font-size:0.78rem;">${escapeHtml(a.message)}</div>
            </td>
            <td>${formatDateTime(a.created_at)}</td>
            <td>${a.is_resolved ? `<span class="badge badge-success">Resolved</span>` : a.is_read ? `<span class="badge badge-neutral">Read</span>` : `<span class="badge badge-plum">Unread</span>`}</td>
            <td class="text-right">
              ${!a.is_read ? `<button type="button" class="btn btn-secondary btn-sm btn-mark-read" data-id="${a.id}">Mark Read</button>` : "—"}
            </td>
          </tr>`
        )
        .join("");

      tbody.querySelectorAll(".btn-mark-read").forEach((b) =>
        b.addEventListener("click", async () => {
          await apiFetch(`/alerts/${b.dataset.id}/read`, { method: "PATCH" });
          await loadAlerts(currentPage);
        })
      );
    }
    renderPagination(document.getElementById("alerts-pagination"), res.meta, loadAlerts);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

(async function init() {
  const user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "alerts", breadcrumb: "Alerts" });
  await loadAlerts(1);

  ["al-severity", "al-type", "al-resolved"].forEach((id) =>
    document.getElementById(id).addEventListener("change", () => loadAlerts(1))
  );

  document.getElementById("btn-read-all").addEventListener("click", async () => {
    await apiFetch("/alerts/read-all", { method: "POST" });
    showToast("All alerts marked as read", "success");
    await loadAlerts(1);
  });

  document.getElementById("btn-scan-alerts").addEventListener("click", async () => {
    try {
      await apiFetch("/alerts/scan", { method: "POST" });
      showToast("Delayed purchase order scan completed", "success");
      await loadAlerts(1);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
})();
