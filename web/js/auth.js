const API_BASE = window.location.origin.includes("localhost:3000")
  ? "http://localhost:8000"
  : window.location.origin;

const auth = {
  login() {
    window.location.href = `${API_BASE}/api/auth/login`;
  },

  async logout() {
    await fetch(`${API_BASE}/api/auth/logout`, { method: "POST", credentials: "include" });
    window.location.href = "/";
  },

  async isAuthenticated() {
    try {
      const res = await fetch(`${API_BASE}/api/workspace/me`, { credentials: "include" });
      return res.ok;
    } catch {
      return false;
    }
  },

  async requireAuth() {
    const ok = await this.isAuthenticated();
    if (!ok) window.location.href = "/";
  },
};
