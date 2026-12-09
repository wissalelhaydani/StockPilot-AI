import { apiFetch } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatCurrency, formatNumber, statusBadge, showToast } from "../utils.js";

let user = null;

async function loadRecommendations(refresh = true) {
  const urgency = document.getElementById("rec-urgency").value;
  const wh = document.getElementById("rec-warehouse").value;
  const params = new URLSearchParams({ refresh: refresh ? "true" : "false" });
  if (urgency) params.set("urgency", urgency);
  if (wh) params.set("warehouse_id", wh);

  const tbody = document.getElementById("rec-tbody");
  tbody.innerHTML = `<tr><td colspan="9" class="loading-state">Computing AI replenishment recommendations...</td></tr>`;

  try {
    const res = await apiFetch(`/recommendations?${params.toString()}`);
    const items = res.items;

    const critical = items.filter((i) => i.urgency === "CRITICAL").length;
    const high = items.filter((i) => i.urgency === "HIGH").length;
    const actionItems = items.filter((i) => i.recommended_order_qty > 0);
    const totalEstCost = actionItems.reduce((acc, i) => acc + i.estimated_cost, 0);

    document.getElementById("rec-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-top"><span>SKUs Analyzed</span></div><div class="kpi-value">${items.length}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Critical Urgency</span></div><div class="kpi-value text-danger">${critical}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>High Urgency</span></div><div class="kpi-value text-warning">${high}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Recommended PO Budget</span></div><div class="kpi-value">${formatCurrency(totalEstCost)}</div><div class="kpi-meta">${actionItems.length} SKUs need reorder</div></div>
    `;

    const canOrder = hasRole(user, "ADMIN", "STOCK_MANAGER");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No recommendations match this filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = items
      .slice(0, 80)
      .map(
        (r) => `
        <tr>
          <td><a href="/pages/product-detail.html?id=${r.product_id}" class="font-mono"><strong>${escapeHtml(r.sku)}</strong></a><div style="font-size:0.78rem;">${escapeHtml(r.product_name)}</div></td>
          <td class="text-right"><strong>${formatNumber(r.current_stock)}</strong> <span class="text-muted">/ +${r.incoming_stock}</span></td>
          <td class="text-right">${Number(r.avg_daily_demand).toFixed(2)}/d</td>
          <td class="text-right">${Number(r.reorder_point).toFixed(1)}</td>
          <td class="text-right">${r.expected_days_of_stock !== null ? `${r.expected_days_of_stock}d` : "∞"}</td>
          <td class="text-right"><strong>${r.recommended_order_qty > 0 ? formatNumber(r.recommended_order_qty) : "—"}</strong></td>
          <td>${statusBadge(r.urgency)}<div class="text-muted" style="font-size:0.72rem;">Risk: ${r.stockout_risk_pct}%</div></td>
          <td style="max-width:300px;font-size:0.78rem;">${escapeHtml(r.explanation)}</td>
          <td class="text-right">
            ${
              canOrder && r.recommended_order_qty > 0 && r.status === "OPEN"
                ? `<button type="button" class="btn btn-primary btn-sm btn-convert-po" data-id="${r.id}">Draft PO</button>`
                : r.status === "CONVERTED_TO_PO"
                ? `<span class="badge badge-success">Drafted</span>`
                : "—"
            }
          </td>
        </tr>`
      )
      .join("");

    tbody.querySelectorAll(".btn-convert-po").forEach((b) =>
      b.addEventListener("click", async () => {
        b.disabled = true;
        try {
          const out = await apiFetch(`/recommendations/${b.dataset.id}/convert-to-po`, { method: "POST", body: JSON.stringify({}) });
          showToast(`Created Draft ${out.purchase_order.po_number} for review`, "success");
          await loadRecommendations(false);
        } catch (err) {
          showToast(err.message, "error");
          b.disabled = false;
        }
      })
    );
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

(async function init() {
  user = await requireAuth(["ADMIN", "STOCK_MANAGER", "ANALYST"]);
  if (!user) return;
  await initShell({ user, activeNav: "recommendations", breadcrumb: "AI Recommendations" });

  const whRes = await apiFetch("/warehouses");
  const whSel = document.getElementById("rec-warehouse");
  whRes.items.forEach((w) => whSel.insertAdjacentHTML("beforeend", `<option value="${w.id}">${escapeHtml(w.name)}</option>`));

  await loadRecommendations(true);
  document.getElementById("btn-recompute-recs").addEventListener("click", () => loadRecommendations(true));
  document.getElementById("rec-urgency").addEventListener("change", () => loadRecommendations(false));
  document.getElementById("rec-warehouse").addEventListener("change", () => loadRecommendations(true));
})();
