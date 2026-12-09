import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { renderChart, PALETTE } from "../charts.js";
import { escapeHtml, formatCurrency, formatNumber, formatDateTime, statusBadge, showToast } from "../utils.js";

let user = null;

async function loadFilters() {
  const [cats, whs] = await Promise.all([apiFetch("/categories"), apiFetch("/warehouses")]);
  const catSel = document.getElementById("filter-category");
  cats.items.forEach((c) => {
    catSel.insertAdjacentHTML("beforeend", `<option value="${c.id}">${escapeHtml(c.name)}</option>`);
  });
  const whSel = document.getElementById("filter-warehouse");
  whs.items.forEach((w) => {
    whSel.insertAdjacentHTML("beforeend", `<option value="${w.id}">${escapeHtml(w.name)}</option>`);
  });
}

async function refreshDashboard() {
  const days = document.getElementById("filter-period").value;
  const cat = document.getElementById("filter-category").value;
  const wh = document.getElementById("filter-warehouse").value;
  const params = new URLSearchParams({ days });
  if (cat) params.set("category_id", cat);
  if (wh) params.set("warehouse_id", wh);

  try {
    const [kpis, charts] = await Promise.all([
      apiFetch(`/dashboard/kpis?${params.toString()}`),
      apiFetch(`/dashboard/charts?${params.toString()}`),
    ]);

    renderKpis(kpis);
    renderCharts(charts);
    renderLists(charts);
  } catch (err) {
    showToast(err.message || "Failed to load dashboard", "error");
  }
}

function renderKpis(k) {
  const cards = [
    { label: "Total Active Products", value: formatNumber(k.total_products), meta: "Catalog SKUs", icon: "package" },
    { label: "Total Stock Units", value: formatNumber(k.total_stock_units), meta: "On-hand across scope", icon: "boxes" },
    { label: "Inventory Value", value: formatCurrency(k.inventory_value), meta: "At purchase cost", icon: "wallet" },
    { label: "Low Stock Products", value: formatNumber(k.low_stock_products), meta: "At or below minimum", icon: "alert-triangle" },
    { label: "Out of Stock", value: formatNumber(k.out_of_stock_products), meta: "Requires urgent action", icon: "x-octagon" },
    { label: "Pending Purchase Orders", value: formatNumber(k.pending_purchase_orders), meta: "Open inbound pipeline", icon: "clipboard-list" },
    { label: "Estimated Stockout Risk", value: `${k.estimated_stockout_risk_pct}%`, meta: "SKUs at or below safety", icon: "shield-alert" },
    {
      label: "Inventory Turnover",
      value: k.inventory_turnover !== null ? `${k.inventory_turnover}x` : "N/A",
      meta: "Annualized COGS / Value",
      icon: "refresh-cw",
    },
  ];

  document.getElementById("kpi-grid").innerHTML = cards
    .map(
      (c) => `
      <div class="kpi-card">
        <div class="kpi-top">
          <span>${escapeHtml(c.label)}</span>
          <span class="kpi-icon"><i data-lucide="${c.icon}" style="width:16px;height:16px"></i></span>
        </div>
        <div class="kpi-value">${escapeHtml(c.value)}</div>
        <div class="kpi-meta">${escapeHtml(c.meta)}</div>
      </div>`
    )
    .join("");

  if (window.lucide) window.lucide.createIcons();
}

function renderCharts(c) {
  renderChart("chart-movements", {
    type: "line",
    data: {
      labels: c.movements_trend.map((d) => d.date.slice(5)),
      datasets: [
        {
          label: "Inbound",
          data: c.movements_trend.map((d) => d.inbound),
          borderColor: PALETTE.success,
          backgroundColor: "rgba(61, 128, 100, 0.12)",
          tension: 0.3,
          fill: true,
        },
        {
          label: "Outbound",
          data: c.movements_trend.map((d) => d.outbound),
          borderColor: PALETTE.plum,
          backgroundColor: "rgba(83, 53, 74, 0.10)",
          tension: 0.3,
          fill: true,
        },
      ],
    },
    options: { scales: { y: { beginAtZero: true } } },
  });

  const catSlice = c.stock_by_category.slice(0, 7);
  renderChart("chart-categories", {
    type: "doughnut",
    data: {
      labels: catSlice.map((x) => x.category),
      datasets: [
        {
          data: catSlice.map((x) => x.value),
          backgroundColor: [
            PALETTE.plum, PALETTE.mauve, PALETTE.dustyRose, PALETTE.warmBrown,
            PALETTE.success, PALETTE.warning, PALETTE.deepPlum,
          ],
          borderWidth: 1,
        },
      ],
    },
  });

  renderChart("chart-top-products", {
    type: "bar",
    data: {
      labels: c.top_demanded_products.map((p) => p.sku),
      datasets: [
        {
          label: "Units Demanded",
          data: c.top_demanded_products.map((p) => p.units_demanded),
          backgroundColor: PALETTE.mauve,
          borderRadius: 4,
        },
      ],
    },
    options: { indexAxis: "y", scales: { x: { beginAtZero: true } } },
  });

  renderChart("chart-value-trend", {
    type: "line",
    data: {
      labels: c.inventory_value_trend.map((d) => d.date.slice(5)),
      datasets: [
        {
          label: "Valuation",
          data: c.inventory_value_trend.map((d) => d.value),
          borderColor: PALETTE.warmBrown,
          backgroundColor: "rgba(118, 88, 77, 0.10)",
          tension: 0.25,
          fill: true,
        },
      ],
    },
  });

  renderChart("chart-actual-forecast", {
    type: "line",
    data: {
      labels: c.actual_vs_forecast.map((d) => d.date.slice(5)),
      datasets: [
        {
          label: "Actual Outbound Demand",
          data: c.actual_vs_forecast.map((d) => d.actual),
          borderColor: PALETTE.plum,
          tension: 0.25,
          spanGaps: false,
        },
        {
          label: "ML Predicted Demand",
          data: c.actual_vs_forecast.map((d) => d.forecast),
          borderColor: PALETTE.dustyRose,
          borderDash: [5, 4],
          tension: 0.25,
          spanGaps: true,
        },
      ],
    },
    options: { scales: { y: { beginAtZero: true } } },
  });
}

function renderLists(c) {
  const alertsEl = document.getElementById("recent-alerts-list");
  if (!c.recent_alerts.length) {
    alertsEl.innerHTML = `<div class="empty-state">No active alerts</div>`;
  } else {
    alertsEl.innerHTML = c.recent_alerts
      .map(
        (a) => `
        <div style="padding:10px 0;border-bottom:1px solid var(--border-color);display:flex;justify-content:space-between;gap:12px;">
          <div>
            <div style="font-weight:600;font-size:0.86rem;">${escapeHtml(a.title)}</div>
            <div class="text-muted" style="font-size:0.78rem;">${escapeHtml(a.message)}</div>
          </div>
          <div>${statusBadge(a.severity)}</div>
        </div>`
      )
      .join("");
  }

  const actEl = document.getElementById("recent-activity-list");
  if (!c.recent_activity.length) {
    actEl.innerHTML = `<div class="empty-state">No recent audit activity</div>`;
  } else {
    actEl.innerHTML = c.recent_activity
      .map(
        (l) => `
        <div style="padding:9px 0;border-bottom:1px solid var(--border-color);display:flex;justify-content:space-between;gap:10px;font-size:0.82rem;">
          <div><strong>${escapeHtml(l.username)}</strong> &middot; ${escapeHtml(l.action)} (${escapeHtml(l.entity_type)})</div>
          <div class="text-muted">${formatDateTime(l.created_at)}</div>
        </div>`
      )
      .join("");
  }
}

(async function init() {
  user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "dashboard", breadcrumb: "Dashboard" });
  await loadFilters();
  await refreshDashboard();

  ["filter-period", "filter-category", "filter-warehouse"].forEach((id) => {
    document.getElementById(id).addEventListener("change", refreshDashboard);
  });
})();
