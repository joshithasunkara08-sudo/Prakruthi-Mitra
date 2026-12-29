const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

export function getToken() {
  return localStorage.getItem("pm_token") || "";
}

export function setToken(token) {
  if (token) localStorage.setItem("pm_token", token);
  else localStorage.removeItem("pm_token");
}

async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const text = await resp.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!resp.ok) {
    throw new Error(data.detail || `HTTP ${resp.status}`);
  }
  return data;
}

export const authApi = {
  register: (payload) =>
    apiFetch("/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    apiFetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  me: () => apiFetch("/auth/me"),
};

export const voiceApi = {
  sendAudio: (blob) => {
    const form = new FormData();
    form.append("audio", blob, "live_query.webm");
    return apiFetch("/voice-query", { method: "POST", body: form });
  },
  reminders: () => apiFetch("/reminders"),
  audioUrl: (pathOrUrl) => {
    if (!pathOrUrl) return "";
    const cleaned = pathOrUrl.replace(/\\/g, "/").replace(/^\/+/, "");
    return `${API_BASE}/${cleaned}`;
  },
};