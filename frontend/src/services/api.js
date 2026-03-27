/**
 * API service for communicating with the Flask backend.
 * All fetch calls go through here for consistent error handling.
 */

const API_BASE = "/api";

class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function handleResponse(response) {
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const message =
        data?.error || `Request failed with status ${response.status}`;
    throw new ApiError(message, response.status, data?.detail);
  }

  return data;
}

/**
 * POST /api/query
 * Sends a channel identifier and returns the full nested
 * channel > videos > claims > narratives structure.
 */
export async function queryChannel(channelInput) {
  const response = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: channelInput }),
  });

  return handleResponse(response);
}

/** GET /api/channels */
export async function fetchChannels() {
  const response = await fetch(`${API_BASE}/channels`);
  return handleResponse(response);
}

/** GET /api/claims */
export async function fetchAllClaims() {
  const response = await fetch(`${API_BASE}/claims`);
  return handleResponse(response);
}

/** GET /api/videos */
export async function fetchVideos() {
  const response = await fetch(`${API_BASE}/videos`);
  return handleResponse(response);
}

/** GET /api/narratives */
export async function fetchNarratives() {
  const response = await fetch(`${API_BASE}/narratives`);
  return handleResponse(response);
}

/** GET /api/health */
export async function checkHealth() {
  const response = await fetch(`${API_BASE}/health`);
  return handleResponse(response);
}

/** POST /api/query/narrative_search */
export async function narrativeSearch(queryText, limit = 10, signal = null) {
  const response = await fetch(`${API_BASE}/query/narrative_search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query_text: queryText, limit }),
    signal,  // Pass AbortSignal to cancel the request
  });

  return handleResponse(response);
}

export { ApiError };