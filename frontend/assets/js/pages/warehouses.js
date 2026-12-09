import { apiFetch } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatCurrency, formatNumber, statusBadge, openModal, closeModal, showToast } from "../utils.js";

let user = null;

async function loadWarehouses() {
  const res = await apiFetch("/warehouses");
  const canEdit = hasRole(user, "ADMIN", "STOCK_MANAGER");
  const grid = document.getElementById("warehouses-grid");

  grid.innerHTML = res.items
    .map(
      (w) => `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">${escapeHtml(w.name)}</div>
            <div class="text-muted font-mono" style="font-size:0.75rem;">${escapeHtml(w.code)} &middot; ${escapeHtml(w.city)}</div>
          </div>
          ${statusBadge(w.is_active ? "ACTIVE" : "INACTIVE")}
        </div>
        <div class="card-body">
          <div style="font-size:0.82rem;color:var(--text-secondary);margin-bottom:12px;">${escapeHtml(w.location)}</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:12px;">
            <div><div class="text-muted" style="font-size:0.74rem;">Units Stored</div><strong>${formatNumber(w.total_units)} / ${formatNumber(w.capacity)}</strong></div>
            <div><div class="text-muted" style="font-size:0.74rem;">Stock Value</div><strong>${formatCurrency(w.inventory_value)}</strong></div>
            <div><div class="text-muted" style="font-size:0.74rem;">Active SKUs</div><strong>${w.sku_count}</strong></div>
            <div><div class="text-muted" style="font-size:0.74rem;">Utilization</div><strong>${w.utilization_pct}%</strong></div>
          </div>
          <div style="height:6px;background:var(--bg-canvas);border-radius:999px;overflow:hidden;margin-bottom:12px;">
            <div style="width:${w.utilization_pct}%;height:100%;background:var(--color-plum-primary);"></div>
          </div>
          ${
            canEdit
              ? `<button type="button" class="btn btn-secondary btn-sm btn-edit-wh" data-wh='${escapeHtml(JSON.stringify(w))}'>Edit Warehouse</button>`
              : ""
          }
        </div>
      </div>`
    )
    .join("");

  grid.querySelectorAll(".btn-edit-wh").forEach((b) =>
    b.addEventListener("click", () => openWarehouseModal(JSON.parse(b.dataset.wh)))
  );
}

function openWarehouseModal(wh = null) {
  openModal({
    title: wh ? `Edit Warehouse — ${wh.code}` : "Add Warehouse",
    bodyHtml: `
      <form id="wh-form" class="form-grid">
        <div class="form-group"><label class="form-label">Code *</label><input class="form-control" name="code" value="${escapeHtml(wh?.code || "")}" required /></div>
        <div class="form-group"><label class="form-label">Name *</label><input class="form-control" name="name" value="${escapeHtml(wh?.name || "")}" required /></div>
        <div class="form-group"><label class="form-label">City *</label><input class="form-control" name="city" value="${escapeHtml(wh?.city || "")}" required /></div>
        <div class="form-group"><label class="form-label">Capacity (Units) *</label><input type="number" min="1" class="form-control" name="capacity" value="${wh?.capacity ?? 15000}" required /></div>
        <div class="form-group full"><label class="form-label">Address / Location *</label><input class="form-control" name="location" value="${escapeHtml(wh?.location || "")}" required /></div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="wh-form" class="btn btn-primary">${wh ? "Save" : "Create"}</button>
    `,
  });

  document.getElementById("wh-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target));
    payload.capacity = Number(payload.capacity);
    try {
      if (wh) {
        await apiFetch(`/warehouses/${wh.id}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Warehouse updated", "success");
      } else {
        await apiFetch("/warehouses", { method: "POST", body: JSON.stringify(payload) });
        showToast("Warehouse created", "success");
      }
      closeModal();
      await loadWarehouses();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

(async function init() {
  user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "warehouses", breadcrumb: "Warehouses" });
  await loadWarehouses();
  document.getElementById("btn-new-warehouse")?.addEventListener("click", () => openWarehouseModal(null));
})();
