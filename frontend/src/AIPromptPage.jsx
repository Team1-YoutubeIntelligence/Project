import { useState, useRef, useEffect, useCallback } from "react";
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
  "Would a tech hardware brand be a good fit for a creator focused on AI and software reviews?",
  "Compare the stances of two gaming creators on PC vs console debates.",
  "What brand safety risks exist for a children's toy company sponsoring a commentary channel?",
  "Which creators in the database discuss climate change most positively?",
];

/* ================================================================
   HELPERS
   ================================================================ */
/* Simple inline markdown → JSX (handles **bold** and *italic* only) */
function renderMarkdown(text) {
  if (!text) return null;
  const parts = text.split(/(\*\*.*?\*\*|\*.*?\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**"))
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("*") && part.endsWith("*"))
      return <em key={i}>{part.slice(1, -1)}</em>;
    return part;
  });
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
            <p className="aip-section-body">{renderMarkdown(data.recommendation)}</p>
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
      <p>{streamText}</p>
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

  const abortRef   = useRef(null);
  const bottomRef  = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll as response streams in
  useEffect(() => {
    if (streamText) bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [streamText]);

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
          // Backend sent a structured JSON payload — use it
          if (finalData) {
            setParsedData(finalData);
          } else {
            // Try parsing the accumulated text as JSON
            try {
              const parsed = JSON.parse(accumulated);
              setParsedData(parsed);
            } catch {
              // Plain text response — keep as-is
            }
          }
          setIsStreaming(false);
          setLoadPhase(null);
        },
      });
    } catch (err) {
      if (err.name === "AbortError") return;
      setError(err.message || "Something went wrong. Is the backend running?");
      setIsStreaming(false);
      setLoadPhase(null);
    }
  }, []);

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

  const isIdle = !loadPhase && !isStreaming && !parsedData && !streamText && !error;

  return (
    <div className="aip-shell">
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
