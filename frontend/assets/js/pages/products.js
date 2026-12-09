import { apiFetch, apiDownload } from "../api.js";
import { requireAuth, hasRole } from "../auth.js";
import { initShell } from "../layout.js";
import {
  escapeHtml, formatCurrency, formatNumber, statusBadge,
  openModal, closeModal, showToast, renderPagination,
} from "../utils.js";

let user = null;
let categories = [];
let suppliers = [];
let warehouses = [];
let currentPage = 1;

async function loadLookups() {
  const [catRes, supRes, whRes] = await Promise.all([
    apiFetch("/categories"),
    apiFetch("/suppliers?per_page=100"),
    apiFetch("/warehouses"),
  ]);
  categories = catRes.items;
  suppliers = supRes.items;
  warehouses = whRes.items;

  const catSel = document.getElementById("prod-category");
  catSel.innerHTML = `<option value="">All Categories</option>` + categories.map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join("");
  const supSel = document.getElementById("prod-supplier");
  supSel.innerHTML = `<option value="">All Suppliers</option>` + suppliers.map((s) => `<option value="${s.id}">${escapeHtml(s.company_name)}</option>`).join("");
}

async function loadProducts(page = 1) {
  currentPage = page;
  const search = document.getElementById("prod-search").value.trim();
  const cat = document.getElementById("prod-category").value;
  const sup = document.getElementById("prod-supplier").value;
  const health = document.getElementById("prod-health").value;
  const status = document.getElementById("prod-status").value;
  const [sort_by, sort_dir] = document.getElementById("prod-sort").value.split(":");

  const params = new URLSearchParams({ page, per_page: 15, sort_by, sort_dir });
  if (search) params.set("search", search);
  if (cat) params.set("category_id", cat);
  if (sup) params.set("supplier_id", sup);
  if (health) params.set("health", health);
  if (status) params.set("status", status);

  const tbody = document.getElementById("products-tbody");
  tbody.innerHTML = `<tr><td colspan="10" class="loading-state">Loading products...</td></tr>`;

  try {
    const res = await apiFetch(`/products?${params.toString()}`);
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="10" class="empty-state">No products match the selected filters.</td></tr>`;
    } else {
      const canEdit = hasRole(user, "ADMIN", "STOCK_MANAGER");
      tbody.innerHTML = res.items
        .map(
          (p) => `
          <tr>
            <td class="font-mono"><a href="/pages/product-detail.html?id=${p.id}">${escapeHtml(p.sku)}</a></td>
            <td><a href="/pages/product-detail.html?id=${p.id}" style="font-weight:600;">${escapeHtml(p.name)}</a></td>
            <td>${escapeHtml(p.category_name || "")}</td>
            <td>${escapeHtml(p.supplier_name || "")}</td>
            <td class="text-right">${formatCurrency(p.purchase_price)}</td>
            <td class="text-right">${formatCurrency(p.selling_price)}</td>
            <td class="text-right"><strong>${formatNumber(p.current_stock)}</strong> ${escapeHtml(p.unit)}</td>
            <td class="text-right text-muted">${p.minimum_stock} / ${p.safety_stock}</td>
            <td>${statusBadge(p.stock_health)}</td>
            <td class="text-right">
              <a href="/pages/product-detail.html?id=${p.id}" class="btn btn-ghost btn-sm">View</a>
              ${
                canEdit
                  ? `<button type="button" class="btn btn-ghost btn-sm btn-edit-prod" data-id="${p.id}">Edit</button>
                     <button type="button" class="btn btn-ghost btn-sm text-danger btn-del-prod" data-id="${p.id}" data-sku="${escapeHtml(p.sku)}">Delete</button>`
                  : ""
              }
            </td>
          </tr>`
        )
        .join("");

      tbody.querySelectorAll(".btn-edit-prod").forEach((b) =>
        b.addEventListener("click", () => openProductModal(Number(b.dataset.id)))
      );
      tbody.querySelectorAll(".btn-del-prod").forEach((b) =>
        b.addEventListener("click", () => handleDeleteProduct(Number(b.dataset.id), b.dataset.sku))
      );
    }
    renderPagination(document.getElementById("products-pagination"), res.meta, loadProducts);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="10" class="empty-state text-danger">${escapeHtml(err.message)}</td></tr>`;
  }
}

async function openProductModal(productId = null) {
  let prod = null;
  if (productId) {
    const res = await apiFetch(`/products/${productId}`);
    prod = res.product;
  }

  const catOpts = categories.map((c) => `<option value="${c.id}" ${prod?.category_id === c.id ? "selected" : ""}>${escapeHtml(c.name)}</option>`).join("");
  const supOpts = suppliers.map((s) => `<option value="${s.id}" ${prod?.supplier_id === s.id ? "selected" : ""}>${escapeHtml(s.company_name)}</option>`).join("");
  const whOpts = warehouses.map((w) => `<option value="${w.id}">${escapeHtml(w.name)}</option>`).join("");

  openModal({
    title: prod ? `Edit Product — ${prod.sku}` : "Create New Product",
    large: true,
    bodyHtml: `
      <form id="product-form" class="form-grid">
        <div class="form-group">
          <label class="form-label">SKU *</label>
          <input class="form-control" name="sku" value="${escapeHtml(prod?.sku || "")}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Product Name *</label>
          <input class="form-control" name="name" value="${escapeHtml(prod?.name || "")}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Category *</label>
          <select class="form-control" name="category_id" required>${catOpts}</select>
        </div>
        <div class="form-group">
          <label class="form-label">Supplier *</label>
          <select class="form-control" name="supplier_id" required>${supOpts}</select>
        </div>
        <div class="form-group">
          <label class="form-label">Purchase Price *</label>
          <input type="number" step="0.01" min="0" class="form-control" name="purchase_price" value="${prod?.purchase_price ?? ""}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Selling Price *</label>
          <input type="number" step="0.01" min="0" class="form-control" name="selling_price" value="${prod?.selling_price ?? ""}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Minimum Stock</label>
          <input type="number" min="0" class="form-control" name="minimum_stock" value="${prod?.minimum_stock ?? 10}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Safety Stock</label>
          <input type="number" min="0" class="form-control" name="safety_stock" value="${prod?.safety_stock ?? 15}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Maximum Stock</label>
          <input type="number" min="1" class="form-control" name="maximum_stock" value="${prod?.maximum_stock ?? 500}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Lead Time (Days)</label>
          <input type="number" min="1" class="form-control" name="lead_time_days" value="${prod?.lead_time_days ?? 7}" required />
        </div>
        <div class="form-group">
          <label class="form-label">Unit</label>
          <input class="form-control" name="unit" value="${escapeHtml(prod?.unit || "UNIT")}" required />
        </div>
        ${
          prod
            ? `<div class="form-group">
                 <label class="form-label">Status</label>
                 <select class="form-control" name="status">
                   <option value="ACTIVE" ${prod.status === "ACTIVE" ? "selected" : ""}>ACTIVE</option>
                   <option value="ARCHIVED" ${prod.status === "ARCHIVED" ? "selected" : ""}>ARCHIVED</option>
                 </select>
               </div>`
            : `<div class="form-group">
                 <label class="form-label">Initial Stock (Optional)</label>
                 <input type="number" min="0" class="form-control" name="initial_stock" value="0" />
               </div>
               <div class="form-group">
                 <label class="form-label">Initial Warehouse</label>
                 <select class="form-control" name="warehouse_id">${whOpts}</select>
               </div>`
        }
        <div class="form-group full">
          <label class="form-label">Description</label>
          <textarea class="form-control" name="description" rows="2">${escapeHtml(prod?.description || "")}</textarea>
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="product-form" class="btn btn-primary">${prod ? "Save Changes" : "Create Product"}</button>
    `,
  });

  document.getElementById("product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target));
    const payload = {
      ...raw,
      category_id: Number(raw.category_id),
      supplier_id: Number(raw.supplier_id),
      purchase_price: Number(raw.purchase_price),
      selling_price: Number(raw.selling_price),
      minimum_stock: Number(raw.minimum_stock),
      safety_stock: Number(raw.safety_stock),
      maximum_stock: Number(raw.maximum_stock),
      lead_time_days: Number(raw.lead_time_days),
    };
    if (!prod) {
      payload.initial_stock = Number(raw.initial_stock || 0);
      payload.warehouse_id = raw.warehouse_id ? Number(raw.warehouse_id) : null;
    }
    try {
      if (prod) {
        await apiFetch(`/products/${prod.id}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Product updated", "success");
      } else {
        await apiFetch("/products", { method: "POST", body: JSON.stringify(payload) });
        showToast("Product created", "success");
      }
      closeModal();
      await loadProducts(currentPage);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

async function handleDeleteProduct(id, sku) {
  if (!confirm(`Delete product ${sku}?`)) return;
  try {
    await apiFetch(`/products/${id}`, { method: "DELETE" });
    showToast(`Product ${sku} deleted`, "success");
    await loadProducts(currentPage);
  } catch (err) {
    if (err.status === 409 && confirm(`${err.message}\n\nArchive product ${sku} instead?`)) {
      await apiFetch(`/products/${id}?archive=true`, { method: "DELETE" });
      showToast(`Product ${sku} archived`, "success");
      await loadProducts(currentPage);
    } else {
      showToast(err.message, "error");
    }
  }
}

function openCategoriesModal() {
  const renderList = () =>
    categories
      .map(
        (c) => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border-color);">
          <div><strong>${escapeHtml(c.code)}</strong> — ${escapeHtml(c.name)} <span class="text-muted">(${c.product_count} SKUs)</span></div>
          <button type="button" class="btn btn-ghost btn-sm text-danger btn-del-cat" data-id="${c.id}">Delete</button>
        </div>`
      )
      .join("");

  openModal({
    title: "Manage Categories",
    bodyHtml: `
      <form id="cat-form" style="display:flex;gap:8px;margin-bottom:14px;">
        <input class="form-control" name="code" placeholder="Code (e.g. ELEC)" style="width:120px;" required />
        <input class="form-control" name="name" placeholder="Category Name" style="flex:1;" required />
        <button type="submit" class="btn btn-primary">Add</button>
      </form>
      <div id="cat-list">${renderList()}</div>
    `,
  });

  document.getElementById("cat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    try {
      await apiFetch("/categories", { method: "POST", body: JSON.stringify(data) });
      showToast("Category added", "success");
      await loadLookups();
      openCategoriesModal();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.querySelectorAll(".btn-del-cat").forEach((b) =>
    b.addEventListener("click", async () => {
      try {
        await apiFetch(`/categories/${b.dataset.id}`, { method: "DELETE" });
        showToast("Category deleted", "success");
        await loadLookups();
        openCategoriesModal();
      } catch (err) {
        showToast(err.message, "error");
      }
    })
  );
}

function openImportCsvModal() {
  openModal({
    title: "Import Products from CSV",
    bodyHtml: `
      <p class="text-muted" style="margin-bottom:10px;font-size:0.82rem;">
        Required headers: <code>sku,name,category_id,supplier_id,purchase_price,selling_price</code>
      </p>
      <form id="csv-import-form">
        <input type="file" id="csv-file" accept=".csv" class="form-control" style="padding-top:6px;" required />
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="csv-import-form" class="btn btn-primary">Import</button>
    `,
  });

  document.getElementById("csv-import-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = document.getElementById("csv-file").files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await apiFetch("/products/import", { method: "POST", body: fd });
      closeModal();
      showToast(`Imported ${res.created} products (${res.errors.length} errors)`, res.errors.length ? "warning" : "success");
      await loadProducts(1);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

(async function init() {
  user = await requireAuth();
  if (!user) return;
  await initShell({ user, activeNav: "products", breadcrumb: "Products" });
  await loadLookups();
  await loadProducts(1);

  document.getElementById("btn-new-product")?.addEventListener("click", () => openProductModal(null));
  document.getElementById("btn-manage-categories")?.addEventListener("click", openCategoriesModal);
  document.getElementById("btn-import-csv")?.addEventListener("click", openImportCsvModal);
  document.getElementById("btn-export-csv")?.addEventListener("click", () =>
    apiDownload("/products/export", "stockpilot_products.csv").catch((e) => showToast(e.message, "error"))
  );

  let t = null;
  document.getElementById("prod-search").addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(() => loadProducts(1), 250);
  });
  ["prod-category", "prod-supplier", "prod-health", "prod-status", "prod-sort"].forEach((id) =>
    document.getElementById(id).addEventListener("change", () => loadProducts(1))
  );
})();
