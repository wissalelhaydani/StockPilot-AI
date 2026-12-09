import { apiFetch } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import {
  escapeHtml, formatCurrency, formatNumber, openModal, closeModal, showToast, renderPagination,
} from "../utils.js";

let user = null;
let warehouses = [];
let products = [];
let currentPage = 1;

async function loadLookups() {
  const [whRes, prodRes] = await Promise.all([apiFetch("/warehouses"), apiFetch("/products?per_page=100&status=ACTIVE")]);
  warehouses = whRes.items;
  products = prodRes.items;
  const whSel = document.getElementById("inv-warehouse");
  whSel.innerHTML = `<option value="">All Warehouses</option>` + warehouses.map((w) => `<option value="${w.id}">${escapeHtml(w.name)}</option>`).join("");
}

async function loadInventory(page = 1) {
  currentPage = page;
  const search = document.getElementById("inv-search").value.trim();
  const wh = document.getElementById("inv-warehouse").value;
  const params = new URLSearchParams({ page, per_page: 20 });
  if (search) params.set("search", search);
  if (wh) params.set("warehouse_id", wh);

  const tbody = document.getElementById("inventory-tbody");
  tbody.innerHTML = `<tr><td colspan="9" class="loading-state">Loading inventory...</td></tr>`;

  try {
    const res = await apiFetch(`/inventory?${params.toString()}`);
    const canEdit = hasRole(user, "ADMIN", "STOCK_MANAGER");
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No inventory rows found.</td></tr>`;
    } else {
      tbody.innerHTML = res.items
        .map(
          (i) => `
          <tr>
            <td class="font-mono"><a href="/pages/product-detail.html?id=${i.product_id}">${escapeHtml(i.sku)}</a></td>
            <td>${escapeHtml(i.product_name)}</td>
            <td>${escapeHtml(i.category_name || "")}</td>
            <td>${escapeHtml(i.warehouse_name)}</td>
            <td class="text-right"><strong>${formatNumber(i.quantity_on_hand)}</strong></td>
            <td class="text-right text-muted">${formatNumber(i.reserved_quantity)}</td>
            <td class="text-right">${formatNumber(i.available_quantity)}</td>
            <td class="text-right">${formatCurrency(i.stock_value)}</td>
            <td class="text-right">
              ${
                canEdit
                  ? `<button type="button" class="btn btn-secondary btn-sm btn-quick-mov" data-pid="${i.product_id}" data-wid="${i.warehouse_id}">Move Stock</button>`
                  : `<a href="/pages/product-detail.html?id=${i.product_id}" class="btn btn-ghost btn-sm">Details</a>`
              }
            </td>
          </tr>`
        )
        .join("");

      tbody.querySelectorAll(".btn-quick-mov").forEach((b) =>
        b.addEventListener("click", () => openMovementModal(Number(b.dataset.pid), Number(b.dataset.wid)))
      );
    }
    renderPagination(document.getElementById("inventory-pagination"), res.meta, loadInventory);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

export function openMovementModal(defaultProductId = null, defaultWarehouseId = null, onSuccess = null) {
  const prodOpts = products.map((p) => `<option value="${p.id}" ${p.id === defaultProductId ? "selected" : ""}>${escapeHtml(p.sku)} — ${escapeHtml(p.name)}</option>`).join("");
  const whOpts = warehouses.map((w) => `<option value="${w.id}" ${w.id === defaultWarehouseId ? "selected" : ""}>${escapeHtml(w.name)}</option>`).join("");

  openModal({
    title: "Record Transactional Stock Movement",
    bodyHtml: `
      <form id="mov-form" class="form-grid">
        <div class="form-group full">
          <label class="form-label">Product *</label>
          <select class="form-control" name="product_id" required>${prodOpts}</select>
        </div>
        <div class="form-group">
          <label class="form-label">Movement Type *</label>
          <select class="form-control" name="movement_type" id="mov-type-select" required>
            <option value="STOCK_IN">Stock In (+)</option>
            <option value="STOCK_OUT">Stock Out (-)</option>
            <option value="ADJUSTMENT">Adjustment (+/-)</option>
            <option value="TRANSFER">Warehouse Transfer</option>
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Quantity (> 0) *</label>
          <input type="number" min="1" class="form-control" name="quantity" required />
        </div>
        <div class="form-group">
          <label class="form-label">Source / Primary Warehouse *</label>
          <select class="form-control" name="warehouse_id" required>${whOpts}</select>
        </div>
        <div class="form-group hidden" id="mov-target-wh-group">
          <label class="form-label">Target Warehouse *</label>
          <select class="form-control" name="target_warehouse_id">${whOpts}</select>
        </div>
        <div class="form-group hidden" id="mov-adj-dir-group">
          <label class="form-label">Adjustment Direction</label>
          <select class="form-control" name="adjustment_direction">
            <option value="INCREASE">Increase (+)</option>
            <option value="DECREASE">Decrease (-)</option>
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Reason</label>
          <select class="form-control" name="reason">
            <option value="SALE">Sale</option>
            <option value="CONSUMPTION">Consumption</option>
            <option value="PURCHASE_RECEIPT">Purchase Receipt</option>
            <option value="CYCLE_COUNT">Cycle Count</option>
            <option value="RETURN">Return</option>
            <option value="DAMAGE">Damage</option>
            <option value="TRANSFER">Transfer</option>
            <option value="OTHER">Other</option>
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Reference</label>
          <input class="form-control" name="reference" placeholder="e.g. DOC-2026-01" />
        </div>
        <div class="form-group full">
          <label class="form-label">Notes</label>
          <textarea class="form-control" name="notes" rows="2"></textarea>
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="mov-form" class="btn btn-primary">Execute Movement</button>
    `,
  });

  const typeSel = document.getElementById("mov-type-select");
  typeSel.addEventListener("change", () => {
    document.getElementById("mov-target-wh-group").classList.toggle("hidden", typeSel.value !== "TRANSFER");
    document.getElementById("mov-adj-dir-group").classList.toggle("hidden", typeSel.value !== "ADJUSTMENT");
  });

  document.getElementById("mov-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target));
    const payload = {
      product_id: Number(raw.product_id),
      warehouse_id: Number(raw.warehouse_id),
      movement_type: raw.movement_type,
      quantity: Number(raw.quantity),
      reason: raw.reason,
      reference: raw.reference || null,
      notes: raw.notes || null,
    };
    if (raw.movement_type === "TRANSFER") {
      payload.target_warehouse_id = Number(raw.target_warehouse_id);
      payload.reason = "TRANSFER";
    }
    if (raw.movement_type === "ADJUSTMENT") {
      payload.adjustment_direction = raw.adjustment_direction;
    }

    try {
      await apiFetch("/movements", { method: "POST", body: JSON.stringify(payload) });
      closeModal();
      showToast("Stock movement recorded atomically", "success");
      if (onSuccess) onSuccess();
      else await loadInventory(currentPage);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

if (document.getElementById("inventory-tbody")) {
  (async function init() {
    user = await requireAuth();
    if (!user) return;
    await initShell({ user, activeNav: "inventory", breadcrumb: "Inventory" });
    await loadLookups();
    await loadInventory(1);

    document.getElementById("btn-record-movement")?.addEventListener("click", () => openMovementModal());
    let t = null;
    document.getElementById("inv-search").addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => loadInventory(1), 250);
    });
    document.getElementById("inv-warehouse").addEventListener("change", () => loadInventory(1));
  })();
}
