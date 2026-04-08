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
export async function streamAIPrompt(promptText, { signal, onPhase, onChunk, onDone } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}/query/ai_prompt`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ prompt: promptText }),
      signal,
    });
  } catch (networkErr) {
    // Backend unreachable — fall back to mock for development
    if (networkErr.name === "AbortError") throw networkErr;
    return _mockStream(promptText, { signal, onPhase, onChunk, onDone });
  }

  // 404 / not-yet-implemented → mock
  if (response.status === 404) {
    return _mockStream(promptText, { signal, onPhase, onChunk, onDone });
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      body?.error || `Request failed with status ${response.status}`,
      response.status,
    );
  }

  // Read the NDJSON stream
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // keep incomplete last line

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) continue;
      try {
        const event = JSON.parse(trimmed);
        if (event.phase)  onPhase?.(event.phase);
        if (event.chunk)  onChunk?.(event.chunk);
        if (event.done)   onDone?.(event.data ?? null);
      } catch {
        // malformed line — skip
      }
    }
  }

  // Handle any remaining data
  if (buffer.trim()) {
    try {
      const event = JSON.parse(buffer.trim());
      if (event.done) onDone?.(event.data ?? null);
    } catch { /* ignore */ }
  }
}

/* ------------------------------------------------------------------ */
/* DEVELOPMENT MOCK — remove or gate behind an env flag in production  */
/* ------------------------------------------------------------------ */
async function _mockStream(prompt, { signal, onPhase, onChunk, onDone }) {
  const delay = (ms) =>
    new Promise((res, rej) => {
      const t = setTimeout(res, ms);
      signal?.addEventListener("abort", () => { clearTimeout(t); rej(new DOMException("", "AbortError")); }, { once: true });
    });

  onPhase?.("parsing");
  await delay(800);
  onPhase?.("fetching");
  await delay(1000);
  onPhase?.("synthesizing");
  await delay(700);

  // Build a mock structured response based on the prompt
  const mockData = {
    recommendation:
      `Based on the narratives in the database, this is a mock response for: "${prompt}". ` +
      "Once the /api/query/ai_prompt backend endpoint is implemented, real grounded answers will appear here.",
    key_strengths: [
      "Strong topical alignment with audience interests in tech and software",
      "Positive sentiment scores across recent videos (avg 0.72)",
      "Low toxicity profile — suitable for family-friendly brand adjacency",
    ],
    potential_risks: [
      "Occasional controversy in comment sections around competitive products",
      "Some claims flagged with toxicity scores above 0.4 in Q1 videos",
    ],
    citations: [
      { id: 12, type: "narrative", text: "AI tools replace creative workflows — narrative cluster" },
      { id: 7,  type: "narrative", text: "Open source vs proprietary software debate" },
      { id: "dQw4w9WgXcQ", type: "video", text: "Video: Deep dive into LLM benchmarks" },
    ],
  };

  // Stream the recommendation text word-by-word for the typewriter effect
  const words = mockData.recommendation.split(" ");
  for (const word of words) {
    await delay(40);
    onChunk?.(" " + word);
  }

  await delay(300);
  onDone?.(mockData);
}

export { ApiError };
