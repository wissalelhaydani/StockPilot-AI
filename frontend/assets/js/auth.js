import { apiFetch, clearSession, getToken, setSession } from "./api.js";

export function getStoredUser() {
  try {
    const raw = localStorage.getItem("sp_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export async function requireAuth(allowedRoles = null) {
  const token = getToken();
  if (!token) {
    window.location.href = "/pages/login.html";
    return null;
  }
  let user = getStoredUser();
  try {
    const me = await apiFetch("/auth/me");
    user = me.user;
    setSession(token, user);
  } catch {
    clearSession();
    window.location.href = "/pages/login.html";
    return null;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    window.location.href = "/pages/dashboard.html";
    return null;
  }
  return user;
}

export function hasRole(user, ...roles) {
  return Boolean(user && roles.includes(user.role));
}

export async function logout() {
  try {
    await apiFetch("/auth/logout", { method: "POST" });
  } catch {
    // ignore logout API error if token already expired
  }
  clearSession();
  window.location.href = "/pages/login.html";
}
