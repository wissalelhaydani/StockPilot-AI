import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatDateTime, formatNumber, statusBadge, openModal, closeModal, showToast, renderPagination } from "../utils.js";

let warehouses = [];
let products = [];
let currentPage = 1;

async function loadMovements(page = 1) {
  currentPage = page;
  const wh = document.getElementById("mov-warehouse").value;
  const mt = document.getElementById("mov-type").value;
  const reason = document.getElementById("mov-reason").value;
  const params = new URLSearchParams({ page, per_page: 25 });
  if (wh) params.set("warehouse_id", wh);
  if (mt) params.set("movement_type", mt);
  if (reason) params.set("reason", reason);

  const tbody = document.getElementById("movements-tbody");
  tbody.innerHTML = `<tr><td colspan="9" class="loading-state">Loading movements...</td></tr>`;

  try {
    const res = await apiFetch(`/movements?${params.toString()}`);
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No stock movements found.</td></tr>`;
    } else {
      tbody.innerHTML = res.items
        .map(
          (m) => `
          <tr>
            <td>${formatDateTime(m.movement_date)}</td>
            <td><a href="/pages/product-detail.html?id=${m.product_id}" class="font-mono">${escapeHtml(m.sku)}</a> — ${escapeHtml(m.product_name)}</td>
            <td>${escapeHtml(m.warehouse_name)}${m.target_warehouse_name ? ` &harr; ${escapeHtml(m.target_warehouse_name)}` : ""}</td>
            <td>${statusBadge(m.movement_type)}</td>
            <td>${escapeHtml(m.reason)}</td>
            <td class="text-right"><strong>${formatNumber(m.quantity)}</strong></td>
            <td class="text-right text-muted">${m.quantity_before} &rarr; ${m.quantity_after}</td>
            <td class="font-mono">${escapeHtml(m.reference || "—")}</td>
            <td>${escapeHtml(m.username || "system")}</td>
          </tr>`
        )
        .join("");
    }
    renderPagination(document.getElementById("movements-pagination"), res.meta, loadMovements);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

function openNewMovementModal() {
  const prodOpts = products.map((p) => `<option value="${p.id}">${escapeHtml(p.sku)} — ${escapeHtml(p.name)}</option>`).join("");
  const whOpts = warehouses.map((w) => `<option value="${w.id}">${escapeHtml(w.name)}</option>`).join("");

  openModal({
    title: "Record Stock Movement",
    bodyHtml: `
      <form id="mov2-form" class="form-grid">
        <div class="form-group full"><label class="form-label">Product *</label><select class="form-control" name="product_id" required>${prodOpts}</select></div>
        <div class="form-group"><label class="form-label">Type *</label>
          <select class="form-control" name="movement_type" id="mov2-type" required>
            <option value="STOCK_IN">Stock In</option>
            <option value="STOCK_OUT">Stock Out</option>
            <option value="ADJUSTMENT">Adjustment</option>
            <option value="TRANSFER">Transfer</option>
          </select>
        </div>
        <div class="form-group"><label class="form-label">Quantity *</label><input type="number" min="1" class="form-control" name="quantity" required /></div>
        <div class="form-group"><label class="form-label">Warehouse *</label><select class="form-control" name="warehouse_id" required>${whOpts}</select></div>
        <div class="form-group hidden" id="mov2-target-wrap"><label class="form-label">Target Warehouse</label><select class="form-control" name="target_warehouse_id">${whOpts}</select></div>
        <div class="form-group"><label class="form-label">Reason</label>
          <select class="form-control" name="reason">
            <option value="SALE">Sale</option><option value="CONSUMPTION">Consumption</option>
            <option value="PURCHASE_RECEIPT">Purchase Receipt</option><option value="CYCLE_COUNT">Cycle Count</option>
            <option value="RETURN">Return</option><option value="DAMAGE">Damage</option><option value="OTHER">Other</option>
          </select>
        </div>
        <div class="form-group"><label class="form-label">Reference</label><input class="form-control" name="reference" /></div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="mov2-form" class="btn btn-primary">Record</button>
    `,
  });

  document.getElementById("mov2-type").addEventListener("change", (e) => {
    document.getElementById("mov2-target-wrap").classList.toggle("hidden", e.target.value !== "TRANSFER");
  });

  document.getElementById("mov2-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target));
    const payload = {
      product_id: Number(raw.product_id),
      warehouse_id: Number(raw.warehouse_id),
      movement_type: raw.movement_type,
      quantity: Number(raw.quantity),
      reason: raw.movement_type === "TRANSFER" ? "TRANSFER" : raw.reason,
      reference: raw.reference || null,
    };
    if (raw.movement_type === "TRANSFER") payload.target_warehouse_id = Number(raw.target_warehouse_id);
    try {
      await apiFetch("/movements", { method: "POST", body: JSON.stringify(payload) });
      closeModal();
      showToast("Stock movement saved", "success");
      await loadMovements(1);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

(async function init() {
  const user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "movements", breadcrumb: "Stock Movements" });

  const [whRes, prodRes] = await Promise.all([apiFetch("/warehouses"), apiFetch("/products?per_page=100&status=ACTIVE")]);
  warehouses = whRes.items;
  products = prodRes.items;
  document.getElementById("mov-warehouse").innerHTML = `<option value="">All Warehouses</option>` + warehouses.map((w) => `<option value="${w.id}">${escapeHtml(w.name)}</option>`).join("");

  await loadMovements(1);
  document.getElementById("btn-new-movement")?.addEventListener("click", openNewMovementModal);
  ["mov-warehouse", "mov-type", "mov-reason"].forEach((id) =>
    document.getElementById(id).addEventListener("change", () => loadMovements(1))
  );
})();
