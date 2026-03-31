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

// ---------------------------------------------------------------------------
// Auth API
// ---------------------------------------------------------------------------

const TOKEN_KEY = "yip_auth_token";

/** Get stored auth token */
export function getAuthToken() {
  return localStorage.getItem(TOKEN_KEY);
}

/** Store auth token */
export function setAuthToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

/** Clear auth token */
export function clearAuthToken() {
  localStorage.removeItem(TOKEN_KEY);
}

/** Get auth headers for authenticated requests */
function getAuthHeaders() {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * POST /api/auth/register
 * Returns: { token, user: { id, username } }
 */
export async function register(username, password) {
  const response = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });

  const data = await handleResponse(response);
  
  // Auto-store token on successful registration
  if (data.token) {
    setAuthToken(data.token);
  }
  
  return data;
}

/**
 * POST /api/auth/login
 * Returns: { token, user: { id, username } }
 */
export async function login(username, password) {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });

  const data = await handleResponse(response);
  
  // Auto-store token on successful login
  if (data.token) {
    setAuthToken(data.token);
  }
  
  return data;
}

/**
 * POST /api/auth/logout
 */
export async function logout() {
  try {
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      headers: { 
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
    });
  } finally {
    // Always clear local token
    clearAuthToken();
  }
}

/**
 * GET /api/auth/me
 * Returns: { user: { id, username, created_at } }
 */
export async function getCurrentUser() {
  const token = getAuthToken();
  if (!token) {
    return null;
  }

  try {
    const response = await fetch(`${API_BASE}/auth/me`, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
    });

    const data = await handleResponse(response);
    return data.user;
  } catch (err) {
    // Token invalid or expired
    if (err.status === 401) {
      clearAuthToken();
    }
    return null;
  }
}

export { ApiError };