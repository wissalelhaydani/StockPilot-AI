export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function getCurrency() {
  return localStorage.getItem("sp_currency") || "MAD";
}

export function setCurrency(cur) {
  if (cur) localStorage.setItem("sp_currency", cur);
}

export function formatCurrency(amount) {
  const num = Number(amount || 0);
  return `${num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${getCurrency()}`;
}

export function formatNumber(num) {
  return Number(num || 0).toLocaleString("en-US");
}

export function formatDate(isoStr) {
  if (!isoStr) return "—";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  return d.toLocaleDateString("en-GB", { year: "numeric", month: "short", day: "2-digit" });
}

export function formatDateTime(isoStr) {
  if (!isoStr) return "—";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  return d.toLocaleString("en-GB", {
    year: "numeric", month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit",
  });
}

export function statusBadge(status) {
  const s = String(status || "").toUpperCase();
  const map = {
    ACTIVE: "badge-success",
    NORMAL: "badge-success",
    RECEIVED: "badge-success",
    APPROVED: "badge-info",
    ORDERED: "badge-plum",
    PARTIALLY_RECEIVED: "badge-warning",
    LOW_STOCK: "badge-warning",
    MEDIUM: "badge-warning",
    PENDING: "badge-warning",
    HIGH: "badge-danger",
    CRITICAL: "badge-danger",
    OUT_OF_STOCK: "badge-danger",
    CANCELLED: "badge-neutral",
    ARCHIVED: "badge-neutral",
    INACTIVE: "badge-neutral",
    DRAFT: "badge-neutral",
    LOW: "badge-info",
    OVERSTOCK: "badge-plum",
    STOCK_IN: "badge-success",
    TRANSFER_IN: "badge-success",
    STOCK_OUT: "badge-danger",
    TRANSFER_OUT: "badge-warning",
    ADJUSTMENT: "badge-info",
  };
  const cls = map[s] || "badge-neutral";
  return `<span class="badge ${cls}">${escapeHtml(s.replace(/_/g, " "))}</span>`;
}

export function showToast(message, type = "info") {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4000);
}

export function openModal({ title, bodyHtml, footerHtml = "", large = false }) {
  closeModal();
  const backdrop = document.createElement("div");
  backdrop.id = "sp-modal-backdrop";
  backdrop.className = "modal-backdrop";
  backdrop.innerHTML = `
    <div class="modal-card ${large ? "modal-lg" : ""}" role="dialog" aria-modal="true">
      <div class="modal-header">
        <h3>${escapeHtml(title)}</h3>
        <button type="button" class="btn btn-ghost btn-sm" id="sp-modal-close" aria-label="Close modal">✕</button>
      </div>
      <div class="modal-body">${bodyHtml}</div>
      ${footerHtml ? `<div class="modal-footer">${footerHtml}</div>` : ""}
    </div>
  `;
  document.body.appendChild(backdrop);
  backdrop.querySelector("#sp-modal-close").addEventListener("click", closeModal);
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) closeModal();
  });
  return backdrop;
}

export function closeModal() {
  const existing = document.getElementById("sp-modal-backdrop");
  if (existing) existing.remove();
}

export function renderPagination(containerEl, meta, onPageChange) {
  if (!containerEl || !meta) return;
  containerEl.innerHTML = `
    <div>Showing page <strong>${meta.page}</strong> of <strong>${meta.pages}</strong> (${formatNumber(meta.total)} records)</div>
    <div class="pagination">
      <button class="btn btn-secondary btn-sm" ${meta.has_prev ? "" : "disabled"} data-page="${meta.page - 1}">Previous</button>
      <button class="btn btn-secondary btn-sm" ${meta.has_next ? "" : "disabled"} data-page="${meta.page + 1}">Next</button>
    </div>
  `;
  containerEl.querySelectorAll("button[data-page]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = Number(btn.dataset.page);
      if (target >= 1) onPageChange(target);
    });
  });
}
