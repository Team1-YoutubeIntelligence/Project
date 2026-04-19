import { useState, useRef, useEffect, useCallback } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { streamAIPrompt } from "./services/api";
import "./AIPromptPage.css";

/* ================================================================
   CONSTANTS
   ================================================================ */
const LOADING_PHASES = [
  { id: "parsing",     label: "Parsing entities",         icon: "◎" },
  { id: "fetching",    label: "Retrieving narratives",    icon: "⟳" },
  { id: "synthesizing",label: "Synthesizing answer",      icon: "◆" },
];

const EXAMPLE_PROMPTS = [
  "What does Marques Brownlee think of Nothing phones?",
  "What does Linus Tech Tips think about the 9800 X3Ds in relation to the 9850X3D?",
  "What are common narratives across The Prime Time's channel?",
  "Is Second Thought's tone more often negative or positive?",
];

const STORAGE_KEY = "yip-ai-chat-history";
const MAX_HISTORY_ITEMS = 50;

/* ================================================================
   SESSION STORAGE HELPERS
   Chat history lives in sessionStorage so it clears automatically
   when the browser tab or window is closed.
   ================================================================ */
function loadChatHistory() {
  try {
    // Clear any history that was previously persisted in localStorage
    localStorage.removeItem(STORAGE_KEY);
    const stored = sessionStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : [];
  } catch {
    return [];
  }
}

function saveChatHistory(history) {
  try {
    // Keep only the most recent items
    const trimmed = history.slice(0, MAX_HISTORY_ITEMS);
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // sessionStorage might be full or disabled
  }
}

function generateChatId() {
  return `chat-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

/* ================================================================
   HELPERS
   ================================================================ */
/* Markdown wrapper component for consistent styling */
function MarkdownContent({ children }) {
  if (!children) return null;
  return (
    <div className="aip-markdown">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  );
}

function CitationBadge({ citation, onGoToNarratives, onGoToChannel }) {
  const isNarrative = citation.type === "narrative";
  const label = citation.text || (isNarrative
    ? `Narrative #${citation.id}`
    : `Video #${citation.id}`);

  const handleClick = () => {
    if (isNarrative && onGoToNarratives) onGoToNarratives(label);
    else if (!isNarrative && onGoToChannel) onGoToChannel(label);
  };

  return (
    <button
      className={`aip-citation-badge ${isNarrative ? "narrative" : "video"}`}
      onClick={handleClick}
      title={citation.text || label}
    >
      <span className="aip-citation-icon">{isNarrative ? "🧭" : "▶"}</span>
      {label}
    </button>
  );
}

/* ================================================================
   STRUCTURED RESPONSE DISPLAY
   ================================================================ */
function StructuredResponse({ data, streamText, isStreaming, onGoToNarratives, onGoToChannel }) {
  if (data && !isStreaming) {
    return (
      <div className="aip-structured">
        {data.recommendation && (
          <div className="aip-section aip-section--recommendation">
            <div className="aip-section-header">
              <span className="aip-section-icon">◆</span>
              <h3 className="aip-section-title">Recommendation</h3>
            </div>
            <div className="aip-section-body"><MarkdownContent>{data.recommendation}</MarkdownContent></div>
          </div>
        )}

        {data.key_strengths?.length > 0 && (
          <div className="aip-section aip-section--strengths">
            <div className="aip-section-header">
              <span className="aip-section-icon">✓</span>
              <h3 className="aip-section-title">Key Strengths</h3>
            </div>
            <ul className="aip-list">
              {data.key_strengths.map((s, i) => (
                <li key={i} className="aip-list-item">{s}</li>
              ))}
            </ul>
          </div>
        )}

        {data.potential_risks?.length > 0 && (
          <div className="aip-section aip-section--risks">
            <div className="aip-section-header">
              <span className="aip-section-icon">⚠</span>
              <h3 className="aip-section-title">Potential Risks</h3>
            </div>
            <ul className="aip-list">
              {data.potential_risks.map((r, i) => (
                <li key={i} className="aip-list-item">{r}</li>
              ))}
            </ul>
          </div>
        )}

        {data.citations?.length > 0 && (
          <div className="aip-citations-block">
            <span className="aip-citations-label">Sources</span>
            <div className="aip-citations-row">
              {data.citations.map((c, i) => (
                <CitationBadge key={i} citation={c} onGoToNarratives={onGoToNarratives} onGoToChannel={onGoToChannel} />
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  // Streaming / raw text fallback — typewriter is handled by CSS animation on the cursor
  return (
    <div className="aip-stream-text">
      <MarkdownContent>{streamText}</MarkdownContent>
      {isStreaming && <span className="aip-cursor" aria-hidden="true" />}
    </div>
  );
}

/* ================================================================
   LOADING INDICATOR
   ================================================================ */
function LoadingIndicator({ phase }) {
  return (
    <div className="aip-loading">
      <div className="aip-loading-orb" aria-hidden="true">
        <span className="aip-orb-ring" />
        <span className="aip-orb-ring aip-orb-ring--2" />
        <span className="aip-orb-core">◆</span>
      </div>
      <div className="aip-loading-steps">
        {LOADING_PHASES.map((p, i) => {
          const currentIdx = LOADING_PHASES.findIndex((x) => x.id === phase);
          const state =
            i < currentIdx ? "done" : i === currentIdx ? "active" : "pending";
          return (
            <div key={p.id} className={`aip-loading-step aip-loading-step--${state}`}>
              <span className="aip-step-icon">
                {state === "done" ? "✓" : p.icon}
              </span>
              <span className="aip-step-label">{p.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ================================================================
   HERO (empty state)
   ================================================================ */
function Hero({ onExample }) {
  return (
    <div className="aip-hero">
      <div className="aip-hero-glyph" aria-hidden="true">◆</div>
      <h2 className="aip-hero-title">AI Insights</h2>
      <p className="aip-hero-desc">
        Ask anything about your data. The AI retrieves relevant narratives from
        the database and reasons across them to give grounded, cited answers.
      </p>
      <div className="aip-hero-examples">
        <p className="aip-examples-label">Try asking</p>
        <div className="aip-examples-grid">
          {EXAMPLE_PROMPTS.map((p, i) => (
            <button key={i} className="aip-example-btn" onClick={() => onExample(p)}>
              {p}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ================================================================
   HISTORY SIDEBAR
   ================================================================ */
function HistorySidebar({ history, activeId, onSelect, onNewChat, onDelete }) {
  const formatDate = (timestamp) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffDays = Math.floor((now - date) / (1000 * 60 * 60 * 24));
    
    if (diffDays === 0) return "Today";
    if (diffDays === 1) return "Yesterday";
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString();
  };

  const truncateQuery = (query, maxLen = 40) => {
    if (query.length <= maxLen) return query;
    return query.substring(0, maxLen).trim() + "…";
  };

  return (
    <div className="aip-history">
      <div className="aip-history-header">
        <h3 className="aip-history-title">Chat History</h3>
        <button className="aip-new-chat-btn" onClick={onNewChat} title="New chat">
          <span>+</span>
        </button>
      </div>
      
      {history.length === 0 ? (
        <div className="aip-history-empty">
          <span className="aip-history-empty-icon">◇</span>
          <p>No chats yet</p>
        </div>
      ) : (
        <div className="aip-history-list">
          {history.map((chat) => (
            <div
              key={chat.id}
              className={`aip-history-item ${activeId === chat.id ? "active" : ""}`}
              onClick={() => onSelect(chat)}
            >
              <div className="aip-history-item-content">
                <span className="aip-history-item-query">{truncateQuery(chat.query)}</span>
                <span className="aip-history-item-date">{formatDate(chat.timestamp)}</span>
              </div>
              <button
                className="aip-history-delete-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(chat.id);
                }}
                title="Delete chat"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ================================================================
   MAIN PAGE
   ================================================================ */
export default function AIPromptPage({ onGoToNarratives, onGoToChannel }) {
  const [prompt, setPrompt]           = useState("");
  const [activeQuery, setActiveQuery] = useState("");
  const [streamText, setStreamText]   = useState("");
  const [parsedData, setParsedData]   = useState(null);
  const [loadPhase, setLoadPhase]     = useState(null); // null | "parsing" | "fetching" | "synthesizing"
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError]             = useState(null);

  // Chat history state
  const [chatHistory, setChatHistory] = useState(() => loadChatHistory());
  const [activeChatId, setActiveChatId] = useState(null);

  const abortRef   = useRef(null);
  const bottomRef  = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll as response streams in
  useEffect(() => {
    if (streamText) bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [streamText]);

  // Save a completed chat to history
  const saveChat = useCallback((query, responseText, responseData) => {
    const newChat = {
      id: generateChatId(),
      query,
      responseText,
      responseData,
      timestamp: Date.now(),
    };
    setChatHistory((prev) => {
      const updated = [newChat, ...prev];
      saveChatHistory(updated);
      return updated;
    });
    setActiveChatId(newChat.id);
  }, []);

  const runQuery = useCallback(async (queryText) => {
    const q = queryText.trim();
    if (!q) return;

    // Cancel any in-flight request
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setActiveQuery(q);
    setStreamText("");
    setParsedData(null);
    setError(null);
    setIsStreaming(true);
    setLoadPhase("parsing");
    setActiveChatId(null); // Clear active history selection when starting new query

    try {
      let accumulated = "";

      await streamAIPrompt(q, {
        signal: controller.signal,

        onPhase(phase) {
          setLoadPhase(phase);
        },

        onChunk(chunk) {
          // First chunk means synthesizing has started
          setLoadPhase(null);
          accumulated += chunk;
          setStreamText(accumulated);
        },

        onDone(finalData) {
          let finalParsed = null;
          // Backend sent a structured JSON payload — use it
          if (finalData) {
            finalParsed = finalData;
            setParsedData(finalData);
          } else {
            // Try parsing the accumulated text as JSON
            try {
              const parsed = JSON.parse(accumulated);
              finalParsed = parsed;
              setParsedData(parsed);
            } catch {
              // Plain text response — keep as-is
            }
          }
          setIsStreaming(false);
          setLoadPhase(null);
          
          // Save to history
          saveChat(q, accumulated, finalParsed);
        },
      });
    } catch (err) {
      if (err.name === "AbortError") return;
      setError(err.message || "Something went wrong. Is the backend running?");
      setIsStreaming(false);
      setLoadPhase(null);
    }
  }, [saveChat]);

  const handleSubmit = () => {
    if (!prompt.trim() || loadPhase || isStreaming) return;
    runQuery(prompt);
    setPrompt("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleExample = (p) => {
    setPrompt(p);
    textareaRef.current?.focus();
  };

  // History handlers
  const handleSelectChat = (chat) => {
    setActiveChatId(chat.id);
    setActiveQuery(chat.query);
    setStreamText(chat.responseText || "");
    setParsedData(chat.responseData || null);
    setError(null);
    setLoadPhase(null);
    setIsStreaming(false);
  };

  const handleNewChat = () => {
    setActiveChatId(null);
    setActiveQuery("");
    setStreamText("");
    setParsedData(null);
    setError(null);
    setLoadPhase(null);
    setPrompt("");
    textareaRef.current?.focus();
  };

  const handleDeleteChat = (chatId) => {
    setChatHistory((prev) => {
      const updated = prev.filter((c) => c.id !== chatId);
      saveChatHistory(updated);
      return updated;
    });
    // If we deleted the active chat, reset the view
    if (activeChatId === chatId) {
      handleNewChat();
    }
  };

  const isIdle = !loadPhase && !isStreaming && !parsedData && !streamText && !error;

  return (
    <div className="aip-shell">
      {/* ── History sidebar ── */}
      <HistorySidebar
        history={chatHistory}
        activeId={activeChatId}
        onSelect={handleSelectChat}
        onNewChat={handleNewChat}
        onDelete={handleDeleteChat}
      />

      <div className="aip-main">
        {/* ── Response area ── */}
        <div className="aip-response-area">
          {isIdle && <Hero onExample={handleExample} />}

          {loadPhase && <LoadingIndicator phase={loadPhase} />}

          {(streamText || parsedData) && !loadPhase && (
            <div className="aip-response-card">
              <div className="aip-response-query">
                <span className="aip-response-query-icon">◎</span>
                <span className="aip-response-query-text">{activeQuery}</span>
                {!isStreaming && (
                  <button className="aip-new-search-btn" onClick={handleNewChat} title="Start a new search">
                    ← New Search
                  </button>
                )}
              </div>
              <StructuredResponse
                data={parsedData}
                streamText={streamText}
                isStreaming={isStreaming}
                onGoToNarratives={onGoToNarratives}
                onGoToChannel={onGoToChannel}
              />
            </div>
          )}

          {error && (
            <div className="aip-error">
              <span className="aip-error-icon">⚠</span>
              <div>
                <strong>Request failed</strong>
                <p>{error}</p>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* ── Input area ── */}
        <div className="aip-input-area">
          {activeQuery && (isStreaming || parsedData) && (
            <div className="aip-input-context">
              <span className="aip-context-dot" />
              {isStreaming ? "Generating response…" : "Response complete — ask a follow-up or new question"}
            </div>
          )}
          <div className="aip-input-row">
            <textarea
              ref={textareaRef}
              className="aip-textarea"
              placeholder="Ask anything about your data… (Enter to submit, Shift+Enter for new line)"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={3}
              disabled={!!(loadPhase || isStreaming)}
            />
            <button
              className="aip-send-btn"
              onClick={handleSubmit}
              disabled={!prompt.trim() || !!(loadPhase || isStreaming)}
              aria-label="Send prompt"
            >
              {loadPhase || isStreaming ? (
                <span className="aip-send-spinner" />
              ) : (
                <span className="aip-send-arrow">↑</span>
              )}
            </button>
          </div>
          <p className="aip-input-hint">
            Answers are grounded in your database — the AI will not invent data.
          </p>
        </div>
      </div>
    </div>
  );
}
