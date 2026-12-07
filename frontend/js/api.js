// Fetch client for the FastAPI backend. The frontend is served by FastAPI
// from the same origin, so relative /api paths always resolve correctly.

const API_BASE = '/api';

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) {
    const errorBody = await res.text();
    throw new Error(`Health check failed (${res.status}): ${errorBody}`);
  }
  return res.json();
}

export async function fetchProducts(query, limit = 100) {
  const params = new URLSearchParams();
  if (query && query.trim()) params.append('q', query.trim());
  params.append('limit', limit.toString());

  const res = await fetch(`${API_BASE}/products?${params.toString()}`);
  if (!res.ok) {
    const errorBody = await res.text();
    throw new Error(`Failed to load product catalog (${res.status}): ${errorBody}`);
  }
  return res.json();
}

export async function fetchProductHistory(stockCode) {
  const res = await fetch(`${API_BASE}/products/${encodeURIComponent(stockCode)}/history`);
  if (!res.ok) {
    const errorBody = await res.text();
    throw new Error(`Failed to load history for ${stockCode} (${res.status}): ${errorBody}`);
  }
  return res.json();
}

export async function predictDemand(payload) {
  const res = await fetch(`${API_BASE}/predict`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    let message = `Prediction failed with status ${res.status}`;
    try {
      const errJson = await res.json();
      if (errJson.detail) message = errJson.detail;
    } catch {
      message = await res.text();
    }
    throw new Error(message);
  }
  return res.json();
}

export async function fetchPredictionHistory(page = 1, pageSize = 10) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });

  const res = await fetch(`${API_BASE}/history?${params.toString()}`);
  if (!res.ok) {
    let message = `Failed to load prediction history (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) message = errJson.detail;
    } catch {
      // Keep the status-based message when the body is not JSON.
    }
    throw new Error(message);
  }
  return res.json();
}

export async function fetchPredictionHistoryDetail(predictionId) {
  const res = await fetch(`${API_BASE}/history/${encodeURIComponent(predictionId)}`);
  if (!res.ok) {
    let message = `Failed to load prediction #${predictionId} (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) message = errJson.detail;
    } catch {
      // Keep the status-based message when the body is not JSON.
    }
    throw new Error(message);
  }
  return res.json();
}
