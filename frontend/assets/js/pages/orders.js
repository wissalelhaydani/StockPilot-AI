import { apiFetch } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatCurrency, formatDate, statusBadge, openModal, closeModal, showToast, renderPagination } from "../utils.js";

let user = null;
let suppliers = [];
let warehouses = [];
let products = [];
let currentPage = 1;

async function loadLookups() {
  const [sRes, wRes, pRes] = await Promise.all([
    apiFetch("/suppliers?per_page=100&status=ACTIVE"),
    apiFetch("/warehouses"),
    apiFetch("/products?per_page=100&status=ACTIVE"),
  ]);
  suppliers = sRes.items;
  warehouses = wRes.items;
  products = pRes.items;
}

async function loadOrders(page = 1) {
  currentPage = page;
  const search = document.getElementById("po-search").value.trim();
  const status = document.getElementById("po-status").value;
  const params = new URLSearchParams({ page, per_page: 20 });
  if (search) params.set("search", search);
  if (status) params.set("status", status);

  const tbody = document.getElementById("orders-tbody");
  tbody.innerHTML = `<tr><td colspan="8" class="loading-state">Loading purchase orders...</td></tr>`;

  try {
    const res = await apiFetch(`/purchase-orders?${params.toString()}`);
    const canManage = hasRole(user, "ADMIN", "STOCK_MANAGER");
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No purchase orders found.</td></tr>`;
    } else {
      tbody.innerHTML = res.items
        .map((po) => {
          const canReceive = canManage && ["APPROVED", "ORDERED", "PARTIALLY_RECEIVED"].includes(po.status);
          return `
            <tr>
              <td class="font-mono"><strong>${escapeHtml(po.po_number)}</strong></td>
              <td>${escapeHtml(po.supplier_name)}</td>
              <td>${escapeHtml(po.warehouse_name)}</td>
              <td>${formatDate(po.order_date)}</td>
              <td>${formatDate(po.expected_delivery_date)}</td>
              <td class="text-right"><strong>${formatCurrency(po.total_amount)}</strong></td>
              <td>${statusBadge(po.status)}</td>
              <td class="text-right">
                <button type="button" class="btn btn-ghost btn-sm btn-view-po" data-id="${po.id}">Details</button>
                ${canReceive ? `<button type="button" class="btn btn-primary btn-sm btn-receive-po" data-id="${po.id}">Receive</button>` : ""}
              </td>
            </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".btn-view-po").forEach((b) =>
        b.addEventListener("click", () => openOrderDetailModal(Number(b.dataset.id)))
      );
      tbody.querySelectorAll(".btn-receive-po").forEach((b) =>
        b.addEventListener("click", () => openReceiveModal(Number(b.dataset.id)))
      );
    }
    renderPagination(document.getElementById("orders-pagination"), res.meta, loadOrders);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

async function openOrderDetailModal(poId) {
  const res = await apiFetch(`/purchase-orders/${poId}`);
  const po = res.purchase_order;
  const canManage = hasRole(user, "ADMIN", "STOCK_MANAGER");
  const canChangeStatus = canManage && !["RECEIVED", "CANCELLED", "PARTIALLY_RECEIVED"].includes(po.status);

  openModal({
    title: `Purchase Order ${po.po_number}`,
    large: true,
    bodyHtml: `
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
        <div>
          <div><strong>Supplier:</strong> ${escapeHtml(po.supplier_name)}</div>
          <div><strong>Warehouse:</strong> ${escapeHtml(po.warehouse_name)}</div>
          <div><strong>Order Date:</strong> ${formatDate(po.order_date)} | <strong>Expected:</strong> ${formatDate(po.expected_delivery_date)}</div>
        </div>
        <div style="text-align:right;">
          <div>${statusBadge(po.status)}</div>
          <div style="font-size:1.15rem;font-weight:700;margin-top:4px;">${formatCurrency(po.total_amount)}</div>
        </div>
      </div>

      <table class="data-table" style="margin-bottom:14px;">
        <thead><tr><th>SKU</th><th>Product</th><th class="text-right">Ordered</th><th class="text-right">Received</th><th class="text-right">Unit Cost</th><th class="text-right">Total</th></tr></thead>
        <tbody>
          ${po.items.map((it) => `<tr><td class="font-mono">${escapeHtml(it.sku)}</td><td>${escapeHtml(it.product_name)}</td><td class="text-right">${it.quantity_ordered}</td><td class="text-right">${it.quantity_received}</td><td class="text-right">${formatCurrency(it.unit_cost)}</td><td class="text-right">${formatCurrency(it.line_total)}</td></tr>`).join("")}
        </tbody>
      </table>

      ${
        canChangeStatus
          ? `<div style="display:flex;gap:8px;align-items:center;padding-top:10px;border-top:1px solid var(--border-color);">
               <label class="form-label">Update Status:</label>
               <select id="po-new-status" class="form-control" style="width:180px;">
                 <option value="DRAFT" ${po.status === "DRAFT" ? "selected" : ""}>DRAFT</option>
                 <option value="PENDING" ${po.status === "PENDING" ? "selected" : ""}>PENDING</option>
                 <option value="APPROVED" ${po.status === "APPROVED" ? "selected" : ""}>APPROVED</option>
                 <option value="ORDERED" ${po.status === "ORDERED" ? "selected" : ""}>ORDERED</option>
                 <option value="CANCELLED">CANCELLED</option>
               </select>
               <button type="button" class="btn btn-primary btn-sm" id="btn-save-po-status">Apply</button>
             </div>`
          : ""
      }
    `,
  });

  document.getElementById("btn-save-po-status")?.addEventListener("click", async () => {
    try {
      await apiFetch(`/purchase-orders/${po.id}`, {
        method: "PUT",
        body: JSON.stringify({ status: document.getElementById("po-new-status").value }),
      });
      closeModal();
      showToast("Purchase order status updated", "success");
      await loadOrders(currentPage);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

async function openReceiveModal(poId) {
  const res = await apiFetch(`/purchase-orders/${poId}`);
  const po = res.purchase_order;
  const remainingItems = po.items.filter((i) => i.quantity_remaining > 0);

  openModal({
    title: `Receive Goods — ${po.po_number}`,
    large: true,
    bodyHtml: `
      <form id="receive-po-form">
        <table class="data-table" style="margin-bottom:14px;">
          <thead><tr><th>Product</th><th class="text-right">Ordered</th><th class="text-right">Already Received</th><th class="text-right">Remaining</th><th class="text-right">Receive Now</th></tr></thead>
          <tbody>
            ${remainingItems
              .map(
                (it) => `
                <tr>
                  <td><span class="font-mono">${escapeHtml(it.sku)}</span> — ${escapeHtml(it.product_name)}</td>
                  <td class="text-right">${it.quantity_ordered}</td>
                  <td class="text-right">${it.quantity_received}</td>
                  <td class="text-right"><strong>${it.quantity_remaining}</strong></td>
                  <td class="text-right">
                    <input type="number" class="form-control recv-qty" data-item-id="${it.id}" min="0" max="${it.quantity_remaining}" value="${it.quantity_remaining}" style="width:90px;display:inline-block;" />
                  </td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
        <div class="form-group">
          <label class="form-label">Receiving Notes</label>
          <input class="form-control" name="notes" placeholder="Delivery note / carrier reference" />
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="receive-po-form" class="btn btn-primary">Confirm Receipt &amp; Update Stock</button>
    `,
  });

  document.getElementById("receive-po-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const items = [];
    document.querySelectorAll(".recv-qty").forEach((inp) => {
      const qty = Number(inp.value || 0);
      if (qty > 0) {
        items.push({ purchase_order_item_id: Number(inp.dataset.itemId), quantity_received: qty });
      }
    });
    if (!items.length) {
      showToast("Specify at least one quantity > 0", "warning");
      return;
    }
    const idempotency_key = `rcp-${po.id}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    try {
      await apiFetch(`/purchase-orders/${po.id}/receive`, {
        method: "POST",
        body: JSON.stringify({
          idempotency_key,
          notes: new FormData(e.target).get("notes"),
          items,
        }),
      });
      closeModal();
      showToast("Goods received and inventory updated", "success");
      await loadOrders(currentPage);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

function openCreateOrderModal() {
  const supOpts = suppliers.map((s) => `<option value="${s.id}">${escapeHtml(s.company_name)}</option>`).join("");
  const whOpts = warehouses.map((w) => `<option value="${w.id}">${escapeHtml(w.name)}</option>`).join("");
  const prodOpts = products.map((p) => `<option value="${p.id}" data-cost="${p.purchase_price}">${escapeHtml(p.sku)} — ${escapeHtml(p.name)}</option>`).join("");

  openModal({
    title: "Create Purchase Order",
    large: true,
    bodyHtml: `
      <form id="create-po-form" class="form-grid">
        <div class="form-group"><label class="form-label">Supplier *</label><select class="form-control" name="supplier_id" required>${supOpts}</select></div>
        <div class="form-group"><label class="form-label">Destination Warehouse *</label><select class="form-control" name="warehouse_id" required>${whOpts}</select></div>
        <div class="form-group"><label class="form-label">Initial Status</label>
          <select class="form-control" name="status">
            <option value="DRAFT">DRAFT</option>
            <option value="APPROVED">APPROVED</option>
            <option value="ORDERED" selected>ORDERED</option>
          </select>
        </div>
        <div class="form-group"><label class="form-label">Expected Delivery</label><input type="date" class="form-control" name="expected_delivery_date" /></div>
        <div class="form-group full">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <label class="form-label">Order Line Items *</label>
            <button type="button" class="btn btn-secondary btn-sm" id="btn-add-po-line">+ Add Product Line</button>
          </div>
          <div id="po-lines-container" style="display:flex;flex-direction:column;gap:8px;"></div>
        </div>
        <div class="form-group full"><label class="form-label">Notes</label><textarea class="form-control" name="notes" rows="2"></textarea></div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="create-po-form" class="btn btn-primary">Create Purchase Order</button>
    `,
  });

  const linesEl = document.getElementById("po-lines-container");
  const addLine = () => {
    const row = document.createElement("div");
    row.style.cssText = "display:flex;gap:8px;align-items:center;";
    row.innerHTML = `
      <select class="form-control po-line-prod" style="flex:2;" required>${prodOpts}</select>
      <input type="number" class="form-control po-line-qty" min="1" value="25" style="width:100px;" placeholder="Qty" required />
      <input type="number" step="0.01" class="form-control po-line-cost" min="0" style="width:120px;" placeholder="Unit Cost" />
      <button type="button" class="btn btn-ghost btn-sm text-danger" onclick="this.parentElement.remove()">✕</button>
    `;
    const sel = row.querySelector(".po-line-prod");
    const costInp = row.querySelector(".po-line-cost");
    costInp.value = sel.selectedOptions[0]?.dataset.cost || 0;
    sel.addEventListener("change", () => {
      costInp.value = sel.selectedOptions[0]?.dataset.cost || 0;
    });
    linesEl.appendChild(row);
  };
  addLine();
  document.getElementById("btn-add-po-line").addEventListener("click", addLine);

  document.getElementById("create-po-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target));
    const items = [];
    linesEl.querySelectorAll("div").forEach((row) => {
      items.push({
        product_id: Number(row.querySelector(".po-line-prod").value),
        quantity_ordered: Number(row.querySelector(".po-line-qty").value),
        unit_cost: Number(row.querySelector(".po-line-cost").value),
      });
    });
    const payload = {
      supplier_id: Number(raw.supplier_id),
      warehouse_id: Number(raw.warehouse_id),
      status: raw.status,
      expected_delivery_date: raw.expected_delivery_date || null,
      notes: raw.notes || null,
      items,
    };
    try {
      await apiFetch("/purchase-orders", { method: "POST", body: JSON.stringify(payload) });
      closeModal();
      showToast("Purchase order created", "success");
      await loadOrders(1);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

(async function init() {
  user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "orders", breadcrumb: "Purchase Orders" });

  const urlSearch = new URLSearchParams(window.location.search).get("search");
  if (urlSearch) document.getElementById("po-search").value = urlSearch;

  await loadLookups();
  await loadOrders(1);

  document.getElementById("btn-new-po")?.addEventListener("click", openCreateOrderModal);
  let t = null;
  document.getElementById("po-search").addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(() => loadOrders(1), 250);
  });
  document.getElementById("po-status").addEventListener("change", () => loadOrders(1));
})();
