import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { renderChart, PALETTE } from "../charts.js";
import { escapeHtml, formatNumber, showToast } from "../utils.js";

function renderForecastResult(res) {
  const kpis = [
    { label: "Current Stock", value: `${formatNumber(res.current_stock)} ${res.product.unit}`, meta: res.product.sku },
    { label: `Predicted Demand (${res.horizon_days}d)`, value: `${formatNumber(res.total_predicted_demand)} units`, meta: `Model: ${res.model_name}` },
    {
      label: "Model WAPE / MAE",
      value: res.metrics?.wape != null ? `${res.metrics.wape}% / ${res.metrics.mae}` : "Fallback",
      meta: res.used_fallback ? res.fallback_reason : `Version ${res.model_version}`,
    },
    {
      label: "Estimated Stockout Date",
      value: res.estimated_stockout_date || "None in horizon",
      meta: res.days_until_stockout ? `In ${res.days_until_stockout} day(s)` : "Stock covers horizon",
    },
  ];

  document.getElementById("fc-kpis").innerHTML = kpis
    .map((k) => `<div class="kpi-card"><div class="kpi-top"><span>${escapeHtml(k.label)}</span></div><div class="kpi-value">${escapeHtml(k.value)}</div><div class="kpi-meta">${escapeHtml(k.meta)}</div></div>`)
    .join("");

  document.getElementById("fc-model-badge").textContent = `${res.model_name} (${res.model_version})`;

  const histDates = res.history.map((h) => h.date);
  const fcDates = res.forecasts.map((f) => f.forecast_date);
  const allDates = [...histDates, ...fcDates];

  const histSeries = [...res.history.map((h) => h.demand), ...fcDates.map(() => null)];
  const predSeries = [...histDates.map(() => null), ...res.forecasts.map((f) => f.predicted_quantity)];
  const upperSeries = [...histDates.map(() => null), ...res.forecasts.map((f) => f.upper_bound)];
  const lowerSeries = [...histDates.map(() => null), ...res.forecasts.map((f) => f.lower_bound)];

  renderChart("chart-forecast", {
    type: "line",
    data: {
      labels: allDates.map((d) => d.slice(5)),
      datasets: [
        { label: "Historical Demand", data: histSeries, borderColor: PALETTE.plum, tension: 0.25, pointRadius: 1.5 },
        { label: "Predicted Demand", data: predSeries, borderColor: PALETTE.success, borderDash: [5, 3], tension: 0.25 },
        { label: "Upper Bound", data: upperSeries, borderColor: PALETTE.dustyRose, borderWidth: 1, pointRadius: 0, fill: false },
        { label: "Lower Bound", data: lowerSeries, borderColor: PALETTE.dustyRose, borderWidth: 1, pointRadius: 0, fill: "-1", backgroundColor: "rgba(212, 166, 178, 0.16)" },
      ],
    },
    options: { scales: { y: { beginAtZero: true } } },
  });

  document.getElementById("fc-tbody").innerHTML = res.forecasts
    .map(
      (f) => `
      <tr>
        <td>${escapeHtml(f.forecast_date)}</td>
        <td class="text-right"><strong>${f.predicted_quantity}</strong></td>
        <td class="text-right text-muted">${f.lower_bound ?? "—"}</td>
        <td class="text-right text-muted">${f.upper_bound ?? "—"}</td>
        <td><span class="badge badge-plum">${escapeHtml(f.model_name)}</span></td>
      </tr>`
    )
    .join("");
}

(async function init() {
  const user = await requireAuth(["ADMIN", "STOCK_MANAGER", "ANALYST"]);
  if (!user) return;
  await initShell({ user, activeNav: "forecasting", breadcrumb: "Demand Forecasting" });

  const [prodRes, whRes] = await Promise.all([apiFetch("/products?per_page=100&status=ACTIVE"), apiFetch("/warehouses")]);
  const prodSel = document.getElementById("fc-product");
  prodSel.innerHTML = prodRes.items.map((p) => `<option value="${p.id}">${escapeHtml(p.sku)} — ${escapeHtml(p.name)}</option>`).join("");

  const whSel = document.getElementById("fc-warehouse");
  whRes.items.forEach((w) => whSel.insertAdjacentHTML("beforeend", `<option value="${w.id}">${escapeHtml(w.name)}</option>`));

  const paramPid = new URLSearchParams(window.location.search).get("product_id");
  if (paramPid) prodSel.value = paramPid;

  async function runForecast() {
    const btn = document.getElementById("btn-run-forecast");
    btn.disabled = true;
    btn.textContent = "Forecasting...";
    try {
      const payload = {
        product_id: Number(prodSel.value),
        warehouse_id: whSel.value ? Number(whSel.value) : null,
        horizon_days: Number(document.getElementById("fc-horizon").value),
      };
      const res = await apiFetch("/forecasts/generate", { method: "POST", body: JSON.stringify(payload) });
      renderForecastResult(res);
      showToast("Demand forecast generated", "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.innerHTML = `<i data-lucide="sparkles"></i> Generate Forecast`;
      if (window.lucide) window.lucide.createIcons();
    }
  }

  document.getElementById("forecast-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runForecast();
  });

  if (prodSel.value) {
    await runForecast();
  }
})();
