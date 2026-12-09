const API_BASE = "/api/v1";

export function getToken() {
  return localStorage.getItem("sp_token");
}

export function setSession(token, user) {
  localStorage.setItem("sp_token", token);
  localStorage.setItem("sp_user", JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem("sp_token");
  localStorage.removeItem("sp_user");
}

export async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.headers || {}),
  };

  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const url = path.startsWith("/api") ? path : `${API_BASE}${path}`;
  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (response.status === 401 && !path.includes("/auth/login")) {
    clearSession();
    window.location.href = "/pages/login.html";
    throw new Error("Session expired");
  }

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("Content-Type") || "";
  if (contentType.includes("application/json")) {
    const data = await response.json();
    if (!response.ok) {
      const msg = data.message || data.error || "Request failed";
      const err = new Error(msg);
      err.status = response.status;
      err.details = data.details;
      throw err;
    }
    return data;
  }

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response;
}

export async function apiDownload(path, fallbackFilename) {
  const token = getToken();
  const url = path.startsWith("/api") ? path : `${API_BASE}${path}`;
  const res = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error("Download failed");
  }
  const blob = await res.blob();
  const disp = res.headers.get("Content-Disposition") || "";
  const match = disp.match(/filename=([^;]+)/i);
  const filename = match ? match[1].replace(/"/g, "").trim() : fallbackFilename;

  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(link.href);
}
