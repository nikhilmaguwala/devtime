export const API = (import.meta.env.VITE_API_URL || "http://localhost:8000").trim().replace(/\/+$/, "");

export const getToken = () => localStorage.getItem("dt_token");
export const setToken = (t) =>
  t ? localStorage.setItem("dt_token", t) : localStorage.removeItem("dt_token");

export async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  const r = await fetch(API + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (r.status === 401 && t) {
    setToken(null);
    location.reload();
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
  return data;
}
