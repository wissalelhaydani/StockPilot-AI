import { apiFetch } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatDateTime, setCurrency, showToast } from "../utils.js";

(async function init() {
  const user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "settings", breadcrumb: "Settings" });

  const settingsRes = await apiFetch("/settings");
  const m = settingsRes.map || {};
  document.getElementById("set-currency").value = m.currency || "MAD";
  document.getElementById("set-horizon").value = m.default_forecast_horizon || "14";
  document.getElementById("set-coverage").value = m.replenishment_coverage_days || "30";
  document.getElementById("set-alerts").value = m.low_stock_alert_enabled || "true";

  const isAdmin = hasRole(user, "ADMIN");
  if (!isAdmin) {
    document.querySelectorAll("#settings-form input, #settings-form select").forEach((el) => (el.disabled = true));
    document.getElementById("settings-save-wrap").classList.add("hidden");
  } else {
    document.getElementById("settings-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target));
      try {
        await apiFetch("/settings", { method: "PUT", body: JSON.stringify(payload) });
        setCurrency(payload.currency);
        showToast("Settings saved", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  document.getElementById("profile-summary").innerHTML = `
    <div style="display:flex;flex-direction:column;gap:8px;font-size:0.88rem;">
      <div><strong>Full Name:</strong> ${escapeHtml(user.full_name)}</div>
      <div><strong>Username:</strong> <span class="font-mono">${escapeHtml(user.username)}</span></div>
      <div><strong>Email:</strong> ${escapeHtml(user.email)}</div>
      <div><strong>Role:</strong> <span class="badge badge-plum">${escapeHtml(user.role)}</span></div>
      <div><strong>Last Login:</strong> ${formatDateTime(user.last_login_at)}</div>
      <div style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border-color);">
        <a href="/api/docs" target="_blank" rel="noopener" class="btn btn-secondary btn-sm">Open Swagger / OpenAPI Docs</a>
      </div>
    </div>
  `;
})();
