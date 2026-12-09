import { apiFetch } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatCurrency, statusBadge, openModal, closeModal, showToast, renderPagination } from "../utils.js";

let user = null;
let currentPage = 1;

async function loadSuppliers(page = 1) {
  currentPage = page;
  const search = document.getElementById("sup-search").value.trim();
  const status = document.getElementById("sup-status").value;
  const params = new URLSearchParams({ page, per_page: 20 });
  if (search) params.set("search", search);
  if (status) params.set("status", status);

  const tbody = document.getElementById("suppliers-tbody");
  tbody.innerHTML = `<tr><td colspan="9" class="loading-state">Loading suppliers...</td></tr>`;

  try {
    const res = await apiFetch(`/suppliers?${params.toString()}`);
    const canEdit = hasRole(user, "ADMIN", "STOCK_MANAGER");
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No suppliers found.</td></tr>`;
    } else {
      tbody.innerHTML = res.items
        .map(
          (s) => `
          <tr>
            <td><strong>${escapeHtml(s.company_name)}</strong><div class="text-muted" style="font-size:0.75rem;">${escapeHtml(s.address)}</div></td>
            <td>${escapeHtml(s.contact_person)}</td>
            <td><div>${escapeHtml(s.email)}</div><div class="text-muted" style="font-size:0.75rem;">${escapeHtml(s.phone)}</div></td>
            <td class="text-right">${s.lead_time_days} d</td>
            <td class="text-right">${s.product_count}</td>
            <td class="text-right">${formatCurrency(s.total_spend)}</td>
            <td class="text-right">${s.on_time_delivery_rate !== null ? `${s.on_time_delivery_rate}%` : "N/A"}</td>
            <td>${statusBadge(s.status)}</td>
            <td class="text-right">
              <button type="button" class="btn btn-ghost btn-sm btn-view-sup" data-id="${s.id}">Details</button>
              ${canEdit ? `<button type="button" class="btn btn-ghost btn-sm btn-edit-sup" data-id="${s.id}">Edit</button>` : ""}
            </td>
          </tr>`
        )
        .join("");

      tbody.querySelectorAll(".btn-view-sup").forEach((b) =>
        b.addEventListener("click", () => viewSupplierDetail(Number(b.dataset.id)))
      );
      tbody.querySelectorAll(".btn-edit-sup").forEach((b) =>
        b.addEventListener("click", () => openSupplierModal(Number(b.dataset.id)))
      );
    }
    renderPagination(document.getElementById("suppliers-pagination"), res.meta, loadSuppliers);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

async function viewSupplierDetail(id) {
  const res = await apiFetch(`/suppliers/${id}`);
  const s = res.supplier;
  openModal({
    title: `${s.company_name} — Performance & Catalog`,
    large: true,
    bodyHtml: `
      <div class="kpi-grid" style="margin-bottom:16px;">
        <div class="kpi-card"><div class="kpi-top"><span>Total Spend</span></div><div class="kpi-value">${formatCurrency(s.total_spend)}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Avg Delivery</span></div><div class="kpi-value">${s.avg_delivery_days} days</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>On-Time Rate</span></div><div class="kpi-value">${s.on_time_delivery_rate !== null ? `${s.on_time_delivery_rate}%` : "N/A"}</div></div>
      </div>
      <h3 style="margin-bottom:8px;">Supplied Products (${s.products.length})</h3>
      <div style="max-height:180px;overflow-y:auto;margin-bottom:14px;">
        <table class="data-table">
          <thead><tr><th>SKU</th><th>Name</th><th class="text-right">Cost</th><th class="text-right">Stock</th></tr></thead>
          <tbody>
            ${s.products.map((p) => `<tr><td class="font-mono">${escapeHtml(p.sku)}</td><td>${escapeHtml(p.name)}</td><td class="text-right">${formatCurrency(p.purchase_price)}</td><td class="text-right">${p.current_stock}</td></tr>`).join("") || `<tr><td colspan="4" class="empty-state">None</td></tr>`}
          </tbody>
        </table>
      </div>
      <h3 style="margin-bottom:8px;">Recent Purchase Orders (${s.purchase_orders.length})</h3>
      <div style="max-height:160px;overflow-y:auto;">
        <table class="data-table">
          <thead><tr><th>PO #</th><th>Date</th><th>Status</th><th class="text-right">Amount</th></tr></thead>
          <tbody>
            ${s.purchase_orders.map((po) => `<tr><td class="font-mono">${escapeHtml(po.po_number)}</td><td>${po.order_date}</td><td>${statusBadge(po.status)}</td><td class="text-right">${formatCurrency(po.total_amount)}</td></tr>`).join("") || `<tr><td colspan="4" class="empty-state">No POs</td></tr>`}
          </tbody>
        </table>
      </div>
    `,
  });
}

async function openSupplierModal(id = null) {
  let sup = null;
  if (id) {
    const res = await apiFetch(`/suppliers/${id}`);
    sup = res.supplier;
  }
  openModal({
    title: sup ? `Edit Supplier — ${sup.company_name}` : "Add New Supplier",
    bodyHtml: `
      <form id="sup-form" class="form-grid">
        <div class="form-group full"><label class="form-label">Company Name *</label><input class="form-control" name="company_name" value="${escapeHtml(sup?.company_name || "")}" required /></div>
        <div class="form-group"><label class="form-label">Contact Person *</label><input class="form-control" name="contact_person" value="${escapeHtml(sup?.contact_person || "")}" required /></div>
        <div class="form-group"><label class="form-label">Email *</label><input type="email" class="form-control" name="email" value="${escapeHtml(sup?.email || "")}" required /></div>
        <div class="form-group"><label class="form-label">Phone *</label><input class="form-control" name="phone" value="${escapeHtml(sup?.phone || "")}" required /></div>
        <div class="form-group"><label class="form-label">Lead Time (Days) *</label><input type="number" min="1" class="form-control" name="lead_time_days" value="${sup?.lead_time_days ?? 7}" required /></div>
        <div class="form-group full"><label class="form-label">Address *</label><input class="form-control" name="address" value="${escapeHtml(sup?.address || "")}" required /></div>
        <div class="form-group"><label class="form-label">Status</label>
          <select class="form-control" name="status">
            <option value="ACTIVE" ${sup?.status !== "INACTIVE" ? "selected" : ""}>ACTIVE</option>
            <option value="INACTIVE" ${sup?.status === "INACTIVE" ? "selected" : ""}>INACTIVE</option>
          </select>
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="sup-form" class="btn btn-primary">${sup ? "Save Changes" : "Create Supplier"}</button>
    `,
  });

  document.getElementById("sup-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target));
    raw.lead_time_days = Number(raw.lead_time_days);
    try {
      if (sup) {
        await apiFetch(`/suppliers/${sup.id}`, { method: "PUT", body: JSON.stringify(raw) });
        showToast("Supplier updated", "success");
      } else {
        await apiFetch("/suppliers", { method: "POST", body: JSON.stringify(raw) });
        showToast("Supplier created", "success");
      }
      closeModal();
      await loadSuppliers(currentPage);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

(async function init() {
  user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "suppliers", breadcrumb: "Suppliers" });

  const urlSearch = new URLSearchParams(window.location.search).get("search");
  if (urlSearch) document.getElementById("sup-search").value = urlSearch;

  await loadSuppliers(1);
  document.getElementById("btn-new-supplier")?.addEventListener("click", () => openSupplierModal(null));
  let t = null;
  document.getElementById("sup-search").addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(() => loadSuppliers(1), 250);
  });
  document.getElementById("sup-status").addEventListener("change", () => loadSuppliers(1));
})();
