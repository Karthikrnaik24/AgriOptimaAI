const RAW_API_BASE = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

export function buildApiUrl(path) {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${RAW_API_BASE}${normalized}`;
}

async function requestJson(path, options = {}) {
  const response = await fetch(buildApiUrl(path), {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      throw new Error(`Invalid JSON response from server (HTTP ${response.status})`);
    }
  }

  if (!response.ok) {
    const detail =
      data?.detail && typeof data.detail === 'string'
        ? data.detail
        : data?.message || `Request failed with HTTP ${response.status}`;
    throw new Error(detail);
  }

  return data;
}

export const apiClient = {
  getHealth(signal) {
    return requestJson('/api/v1/health', { method: 'GET', signal });
  },

  getScenarios(signal) {
    return requestJson('/api/v1/scenarios', { method: 'GET', signal });
  },

  getScenarioDetail(scenarioId, signal) {
    return requestJson(`/api/v1/scenarios/${encodeURIComponent(scenarioId)}`, {
      method: 'GET',
      signal,
    });
  },

  validateScenario(scenario, signal) {
    return requestJson('/api/v1/scenarios/validate', {
      method: 'POST',
      body: JSON.stringify({ scenario }),
      signal,
    });
  },

  simulateBfo(payload, signal) {
    return requestJson('/api/v1/simulate/bfo', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    });
  },

  simulateGa(payload, signal) {
    return requestJson('/api/v1/simulate/ga', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    });
  },

  compareSingle(payload, signal) {
    return requestJson('/api/v1/compare/single', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    });
  },

  compareBatch(payload, signal) {
    return requestJson('/api/v1/compare/batch', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    });
  },
};
