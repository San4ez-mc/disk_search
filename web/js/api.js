const API_BASE = window.location.origin.includes("localhost:3000")
  ? "http://localhost:8000"
  : window.location.origin;

async function apiFetch(path, options = {}) {
  const res = await fetch(API_BASE + path, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (res.status === 401) {
    window.location.href = "/";
    return null;
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

const api = {
  // Auth
  logout: () => apiFetch("/api/auth/logout", { method: "POST" }),

  // Search
  search: (query, top_k = 5) =>
    apiFetch("/api/search", { method: "POST", body: JSON.stringify({ query, top_k }) }),
  rateResult: (logId, rating) =>
    apiFetch(`/api/search/${logId}/rate`, { method: "POST", body: JSON.stringify({ rating }) }),

  // Index
  startIndex: () => apiFetch("/api/index/start", { method: "POST" }),
  getIndexStatus: () => apiFetch("/api/index/status"),
  getIndexFiles: () => apiFetch("/api/index/files"),
  togglePrivacy: (fileId, excluded) =>
    apiFetch(`/api/index/files/${fileId}/privacy`, {
      method: "PATCH",
      body: JSON.stringify({ privacy_excluded: excluded }),
    }),

  // Workspace
  getWorkspace: () => apiFetch("/api/workspace/me"),
  getMembers: () => apiFetch("/api/workspace/members"),
  inviteMember: (email, role) =>
    apiFetch("/api/workspace/invite", { method: "POST", body: JSON.stringify({ email, role }) }),
  updateMemberRole: (memberId, role) =>
    apiFetch(`/api/workspace/members/${memberId}/role?role=${role}`, { method: "PATCH" }),
  removeMember: (memberId) =>
    apiFetch(`/api/workspace/members/${memberId}`, { method: "DELETE" }),

  // Analytics
  getAnalyticsStats: () => apiFetch("/api/analytics/stats"),
  getQueryLogs: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiFetch(`/api/analytics/queries${qs ? "?" + qs : ""}`);
  },

  // Structure
  getTemplate: () => apiFetch("/api/structure/template"),
  saveTemplate: (json) =>
    apiFetch("/api/structure/template", { method: "POST", body: JSON.stringify({ template_json: json }) }),
  getDriveTree: () => apiFetch("/api/structure/drive-tree"),
};
