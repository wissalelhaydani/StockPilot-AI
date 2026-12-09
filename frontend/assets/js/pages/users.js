import { apiFetch } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { escapeHtml, formatDateTime, statusBadge, openModal, closeModal, showToast } from "../utils.js";

async function loadUsers() {
  const res = await apiFetch("/users?per_page=100");
  document.getElementById("users-tbody").innerHTML = res.items
    .map(
      (u) => `
      <tr>
        <td class="font-mono"><strong>${escapeHtml(u.username)}</strong></td>
        <td>${escapeHtml(u.full_name)}</td>
        <td>${escapeHtml(u.email)}</td>
        <td><span class="badge badge-plum">${escapeHtml(u.role)}</span></td>
        <td>${formatDateTime(u.last_login_at)}</td>
        <td>${statusBadge(u.is_active ? "ACTIVE" : "INACTIVE")}</td>
        <td class="text-right">
          <button type="button" class="btn btn-ghost btn-sm btn-edit-user" data-user='${escapeHtml(JSON.stringify(u))}'>Edit</button>
        </td>
      </tr>`
    )
    .join("");

  document.querySelectorAll(".btn-edit-user").forEach((b) =>
    b.addEventListener("click", () => openUserModal(JSON.parse(b.dataset.user)))
  );
}

function openUserModal(u = null) {
  openModal({
    title: u ? `Edit User — ${u.username}` : "Create User",
    bodyHtml: `
      <form id="user-form" class="form-grid">
        <div class="form-group"><label class="form-label">Username *</label><input class="form-control" name="username" value="${escapeHtml(u?.username || "")}" ${u ? "disabled" : "required"} /></div>
        <div class="form-group"><label class="form-label">Full Name *</label><input class="form-control" name="full_name" value="${escapeHtml(u?.full_name || "")}" required /></div>
        <div class="form-group"><label class="form-label">Email *</label><input type="email" class="form-control" name="email" value="${escapeHtml(u?.email || "")}" required /></div>
        <div class="form-group"><label class="form-label">Role *</label>
          <select class="form-control" name="role">
            <option value="ADMIN" ${u?.role === "ADMIN" ? "selected" : ""}>ADMIN</option>
            <option value="STOCK_MANAGER" ${u?.role === "STOCK_MANAGER" ? "selected" : ""}>STOCK_MANAGER</option>
            <option value="ANALYST" ${u?.role === "ANALYST" ? "selected" : ""}>ANALYST</option>
            <option value="VIEWER" ${u?.role === "VIEWER" ? "selected" : ""}>VIEWER</option>
          </select>
        </div>
        <div class="form-group"><label class="form-label">${u ? "Reset Password (Optional)" : "Password (min 8 chars) *"}</label><input type="password" minlength="8" class="form-control" name="password" ${u ? "" : "required"} /></div>
        <div class="form-group"><label class="form-label">Status</label>
          <select class="form-control" name="is_active">
            <option value="true" ${u?.is_active !== false ? "selected" : ""}>Active</option>
            <option value="false" ${u?.is_active === false ? "selected" : ""}>Disabled</option>
          </select>
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-secondary" onclick="document.getElementById('sp-modal-close').click()">Cancel</button>
      <button type="submit" form="user-form" class="btn btn-primary">${u ? "Save" : "Create User"}</button>
    `,
  });

  document.getElementById("user-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target));
    raw.is_active = raw.is_active === "true";
    if (!raw.password) delete raw.password;
    try {
      if (u) {
        delete raw.username;
        await apiFetch(`/users/${u.id}`, { method: "PUT", body: JSON.stringify(raw) });
        showToast("User updated", "success");
      } else {
        await apiFetch("/users", { method: "POST", body: JSON.stringify(raw) });
        showToast("User created", "success");
      }
      closeModal();
      await loadUsers();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

(async function init() {
  const user = await requireAuth(["ADMIN"]);
  if (!user) return;
  await initShell({ user, activeNav: "users", breadcrumb: "Users" });
  await loadUsers();
  document.getElementById("btn-new-user").addEventListener("click", () => openUserModal(null));
})();
