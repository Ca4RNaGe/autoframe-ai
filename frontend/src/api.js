const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) detail = err.detail;
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request('/health'),
  crawl: (payload) =>
    request('/crawl', { method: 'POST', body: JSON.stringify(payload) }),
  generate: (payload) =>
    request('/generate', { method: 'POST', body: JSON.stringify(payload) }),
  listProjects: () => request('/projects'),
  getProject: (id) => request(`/projects/${id}`),
  updateFile: (projectId, path, content) =>
    request(`/projects/${projectId}/file`, {
      method: 'PUT',
      body: JSON.stringify({ path, content }),
    }),
  exportZipUrl: (projectId) => `${API_BASE}/projects/${projectId}/export`,
  heal: (payload) =>
    request('/heal', { method: 'POST', body: JSON.stringify(payload) }),
};
