import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatCurrency, formatNumber, formatDateTime, statusBadge } from "../utils.js";

(async function init() {
  const user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "products", breadcrumb: "Product Details" });

  const id = new URLSearchParams(window.location.search).get("id");
  const container = document.getElementById("product-detail-container");
  if (!id) {
    container.innerHTML = `<div class="empty-state">Missing product ID. <a href="/pages/products.html">Back to Products</a></div>`;
    return;
  }

  try {
    const res = await apiFetch(`/products/${id}`);
    const p = res.product;

    container.className = "";
    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1>${escapeHtml(p.name)}</h1>
          <p class="page-header-subtitle">SKU: <span class="font-mono">${escapeHtml(p.sku)}</span> &middot; ${escapeHtml(p.category_name)} &middot; Supplier: ${escapeHtml(p.supplier_name)}</p>
        </div>
        <div class="page-actions">
          <a href="/pages/forecasting.html?product_id=${p.id}" class="btn btn-primary">Forecast Demand</a>
          <a href="/pages/products.html" class="btn btn-secondary">Back to Catalog</a>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span>Current Total Stock</span></div><div class="kpi-value">${formatNumber(p.current_stock)} ${escapeHtml(p.unit)}</div><div class="kpi-meta">${statusBadge(p.stock_health)}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Inventory Value</span></div><div class="kpi-value">${formatCurrency(p.inventory_value)}</div><div class="kpi-meta">Cost: ${formatCurrency(p.purchase_price)} | Sell: ${formatCurrency(p.selling_price)}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Thresholds (Min / Safety / Max)</span></div><div class="kpi-value">${p.minimum_stock} / ${p.safety_stock} / ${p.maximum_stock}</div><div class="kpi-meta">Lead time: ${p.lead_time_days} days</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Lifetime Volume</span></div><div class="kpi-value">${formatNumber(p.stats.total_out)} out</div><div class="kpi-meta">${formatNumber(p.stats.total_in)} inbound (${p.stats.movement_count} events)</div></div>
      </section>

      <section class="grid-2">
        <div class="card">
          <div class="card-header"><span class="card-title">Stock by Warehouse</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Warehouse</th><th class="text-right">On Hand</th><th class="text-right">Reserved</th><th class="text-right">Available</th><th class="text-right">Value</th></tr></thead>
              <tbody>
                ${
                  p.warehouse_stocks.length
                    ? p.warehouse_stocks.map((w) => `<tr><td>${escapeHtml(w.warehouse_name)}</td><td class="text-right">${w.quantity_on_hand}</td><td class="text-right">${w.reserved_quantity}</td><td class="text-right"><strong>${w.available_quantity}</strong></td><td class="text-right">${formatCurrency(w.stock_value)}</td></tr>`).join("")
                    : `<tr><td colspan="5" class="empty-state">No warehouse inventory records</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><span class="card-title">Recent Stock Movements</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Date</th><th>Warehouse</th><th>Type</th><th class="text-right">Qty</th><th>Reason</th></tr></thead>
              <tbody>
                ${
                  p.recent_movements.length
                    ? p.recent_movements.map((m) => `<tr><td>${formatDateTime(m.movement_date)}</td><td>${escapeHtml(m.warehouse_name)}</td><td>${statusBadge(m.movement_type)}</td><td class="text-right">${m.quantity}</td><td>${escapeHtml(m.reason)}</td></tr>`).join("")
                    : `<tr><td colspan="5" class="empty-state">No movements recorded yet</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </section>
    `;
  } catch (err) {
    container.innerHTML = `<div class="empty-state text-danger">${escapeHtml(err.message)}</div>`;
  }
})();
