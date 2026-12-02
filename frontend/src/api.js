const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";

export async function api(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const err = new Error(
      typeof data?.detail === "string" ? data.detail : res.statusText
    );
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}
