import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { renderChart, PALETTE } from "../charts.js";
import { escapeHtml, formatCurrency, formatNumber, showToast } from "../utils.js";

async function loadAnalytics() {
  const days = document.getElementById("an-period").value;
  try {
    const data = await apiFetch(`/analytics?days=${days}`);
    const abc = data.abc_analysis;

    renderChart("chart-abc", {
      type: "bar",
      data: {
        labels: ["Class A (~80% Value)", "Class B (~15% Value)", "Class C (~5% Value)"],
        datasets: [
          {
            label: "Consumption Value",
            data: ["A", "B", "C"].map((k) => abc.summary[k].total_value),
            backgroundColor: [PALETTE.plum, PALETTE.mauve, PALETTE.dustyRose],
            borderRadius: 6,
          },
        ],
      },
    });

    const h = data.inventory_health;
    renderChart("chart-health", {
      type: "doughnut",
      data: {
        labels: ["Normal", "Low Stock", "Out of Stock", "Overstock"],
        datasets: [
          {
            data: [h.NORMAL, h.LOW_STOCK, h.OUT_OF_STOCK, h.OVERSTOCK],
            backgroundColor: [PALETTE.success, PALETTE.warning, PALETTE.danger, PALETTE.mauve],
          },
        ],
      },
    });

    const fp = data.forecast_performance;
    const mlBox = document.getElementById("ml-benchmark-container");
    if (fp.model_loaded && fp.model_comparison) {
      const rows = Object.entries(fp.model_comparison)
        .map(
          ([name, m]) => `
          <tr>
            <td><strong>${escapeHtml(name)}</strong> ${name === fp.model_name ? `<span class="badge badge-success">Selected</span>` : ""}</td>
            <td class="text-right">${m.validation.mae}</td>
            <td class="text-right">${m.validation.rmse}</td>
            <td class="text-right">${m.validation.wape ?? "N/A"}%</td>
            <td class="text-right">${m.test.mae}</td>
            <td class="text-right">${m.test.rmse}</td>
            <td class="text-right">${m.test.wape ?? "N/A"}%</td>
          </tr>`
        )
        .join("");
      mlBox.innerHTML = `
        <div class="text-muted" style="margin-bottom:10px;font-size:0.82rem;">
          Trained period: ${escapeHtml(fp.training_period.start_date)} to ${escapeHtml(fp.training_period.end_date)}
          (${formatNumber(fp.dataset_info.total_daily_rows)} chronological daily series rows)
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Model</th><th class="text-right">Val MAE</th><th class="text-right">Val RMSE</th><th class="text-right">Val WAPE</th><th class="text-right">Test MAE</th><th class="text-right">Test RMSE</th><th class="text-right">Test WAPE</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `;
    } else {
      mlBox.innerHTML = `<div class="empty-state">${escapeHtml(fp.message || "Statistical fallback active")}</div>`;
    }

    document.getElementById("abc-tbody").innerHTML = abc.items
      .slice(0, 40)
      .map(
        (r) => `
        <tr>
          <td class="font-mono"><a href="/pages/product-detail.html?id=${r.product_id}">${escapeHtml(r.sku)}</a></td>
          <td>${escapeHtml(r.name)}</td>
          <td>${escapeHtml(r.category_name)}</td>
          <td class="text-right">${formatNumber(r.units_consumed)}</td>
          <td class="text-right"><strong>${formatCurrency(r.consumption_value)}</strong></td>
          <td class="text-right">${r.value_share_pct}%</td>
          <td class="text-right">${r.cumulative_pct}%</td>
          <td><span class="badge ${r.abc_class === "A" ? "badge-plum" : r.abc_class === "B" ? "badge-info" : "badge-neutral"}">Class ${r.abc_class}</span></td>
        </tr>`
      )
      .join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

(async function init() {
  const user = await requireAuth(["ADMIN", "STOCK_MANAGER", "ANALYST"]);
  if (!user) return;
  await initShell({ user, activeNav: "analytics", breadcrumb: "Analytics" });
  await loadAnalytics();
  document.getElementById("an-period").addEventListener("change", loadAnalytics);
})();
