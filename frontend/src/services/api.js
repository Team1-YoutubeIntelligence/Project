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

/** GET /api/channels/:channelId/summary */
export async function fetchCreatorSummary(channelId) {
  const response = await fetch(`${API_BASE}/channels/${encodeURIComponent(channelId)}/summary`);
  return handleResponse(response);
}

/** POST /api/channels/:channelId/summary/refresh */
export async function refreshCreatorSummary(channelId) {
  const response = await fetch(`${API_BASE}/channels/${encodeURIComponent(channelId)}/summary/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  return handleResponse(response);
}

/** GET /api/channels/:channelId/brand_safety_report */
export async function fetchBrandSafetyReport(channelId) {
  const response = await fetch(`${API_BASE}/channels/${encodeURIComponent(channelId)}/brand_safety_report`);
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

// ---------------------------------------------------------------------------
// Admin API (Protected Routes)
// ---------------------------------------------------------------------------

/**
 * GET /api/admin/pipeline-status
 * Returns pipeline processing status for all stages.
 */
export async function getAdminPipelineStatus() {
  const response = await fetch(`${API_BASE}/admin/pipeline-status`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * GET /api/admin/pending-claims
 * Returns transcripts that need claim extraction.
 */
export async function getAdminPendingClaims(limit = 50) {
  const response = await fetch(`${API_BASE}/admin/pending-claims?limit=${limit}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * GET /api/admin/pending-narratives
 * Returns transcripts that need narrative extraction.
 */
export async function getAdminPendingNarratives(limit = 50) {
  const response = await fetch(`${API_BASE}/admin/pending-narratives?limit=${limit}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * GET /api/admin/recent-claims
 * Returns the most recently extracted claims.
 */
export async function getAdminRecentClaims(limit = 20) {
  const response = await fetch(`${API_BASE}/admin/recent-claims?limit=${limit}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * GET /api/admin/collection-logs
 * Returns recent entries from the collection.log file.
 */
export async function getAdminCollectionLogs(lines = 100) {
  const response = await fetch(`${API_BASE}/admin/collection-logs?lines=${lines}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * GET /api/admin/stats
 * Returns aggregated statistics for the admin dashboard.
 */
export async function getAdminStats() {
  const response = await fetch(`${API_BASE}/admin/stats`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * POST /api/admin/collection/start
 * Start a data collection job.
 * @param {string} type - Job type: "full", "claims", "narratives", "comments", "analyze_comments"
 * @param {number} limit - Video limit for full collection (default 1)
 */
export async function startCollectionJob(type, limit = 1) {
  const response = await fetch(`${API_BASE}/admin/collection/start`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ type, limit }),
  });
  return handleResponse(response);
}

/**
 * GET /api/admin/collection/status
 * Get the current collection job status.
 */
export async function getCollectionStatus() {
  const response = await fetch(`${API_BASE}/admin/collection/status`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

/**
 * POST /api/admin/collection/cancel
 * Request cancellation for the current collection job.
 */
export async function cancelCollectionJob() {
  const response = await fetch(`${API_BASE}/admin/collection/cancel`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  });
  return handleResponse(response);
}

// ---------------------------------------------------------------------------
// AI Prompt Streaming API
// ---------------------------------------------------------------------------

/**
 * POST /api/query/ai_prompt  (Server-Sent Events streaming)
 *
 * The backend streams newline-delimited JSON events:
 *   {"phase": "parsing"}
 *   {"phase": "fetching"}
 *   {"phase": "synthesizing"}
 *   {"chunk": "...text..."}        ← repeated as the LLM streams
 *   {"done": true, "data": {...}}  ← final structured payload (optional)
 *
 * Callbacks:
 *   onPhase(phase)      — called when the backend moves to a new loading phase
 *   onChunk(text)       — called with each streamed text chunk
 *   onDone(finalData)   — called when streaming is complete; finalData may be null
 *
 * To cancel the request pass an AbortSignal via options.signal.
 *
 * DEVELOPMENT MOCK: if the backend returns 404 or is unreachable, falls
 * back to a simulated streaming response so the UI can be developed
 * without the backend endpoint.
 */
/**
 * POST /api/prompt
 *
 * Calls the real backend RAG endpoint. Simulates loading phases since the
 * backend returns a single JSON response rather than a stream.
 *
 * Backend returns: { answer, creators: { matched, not_found }, query }
 * Frontend expects onDone({ recommendation, citations })
 */
export async function streamAIPrompt(promptText, { signal, onPhase, onChunk, onDone } = {}) {
  const delay = (ms) =>
    new Promise((res, rej) => {
      const t = setTimeout(res, ms);
      signal?.addEventListener("abort", () => { clearTimeout(t); rej(new DOMException("", "AbortError")); }, { once: true });
    });

  // Simulate parsing phase while the request is in flight
  onPhase?.("parsing");
  await delay(600);
  onPhase?.("fetching");

  let response;
  try {
    response = await fetch(`${API_BASE}/prompt`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ query: promptText }),
      signal,
    });
  } catch (networkErr) {
    if (networkErr.name === "AbortError") throw networkErr;
    throw new ApiError("Unable to reach the backend. Is the server running?", 0);
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      body?.error || `Request failed with status ${response.status}`,
      response.status,
    );
  }

  const data = await response.json();

  onPhase?.("synthesizing");
  await delay(400);

  // Map backend response shape → frontend StructuredResponse shape
  const matched = data.creators?.matched || [];
  const notFound = data.creators?.not_found || [];

  const citations = matched.map((c) => ({
    id: c.channel_id,
    type: "narrative",
    text: c.channel_name,
  }));

  // Append a note about unrecognised creators if any
  const notFoundNote = notFound.length > 0
    ? `\n\nNote: The following creators were not found in the database: ${notFound.join(", ")}.`
    : "";

  const finalData = {
    recommendation: (data.answer || "") + notFoundNote,
    citations,
  };

  // Stream the recommendation text word-by-word for the typewriter effect
  const words = finalData.recommendation.split(" ");
  for (const word of words) {
    await delay(40);
    onChunk?.(" " + word);
  }

  await delay(300);
  onDone?.(finalData);
}

export { ApiError };
