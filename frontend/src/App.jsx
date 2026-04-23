import { useState, useMemo, useRef, useEffect } from "react";
import "./App.css";
import { queryChannel, narrativeSearch, fetchCreatorSummary, refreshCreatorSummary, fetchBrandSafetyReport, ApiError } from "./services/api";
import { useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";
import {
  compactNumber,
  formatDate,
  sentimentInfo,
  toxicityInfo,
  clamp,
} from "./services/formatters";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  Legend,
} from "recharts";
import AIPromptPage from "./AIPromptPage";

/* ================================================================
   NAV SECTIONS
   ================================================================ */
const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "📊" },
  { id: "claims", label: "Claims", icon: "⚠" },
  { id: "sentiment", label: "Sentiment", icon: "🎯" },
  { id: "narratives", label: "Narratives", icon: "🧭" },
  { id: "brand-safety", label: "Brand Safety", icon: "🛡" },
  { id: "ai-prompt",  label: "AI Insights", icon: "◆"  },
];

/* ================================================================
   MAIN APP
   ================================================================ */
export default function App() {
  const navigate = useNavigate();
  const [activeSection, setActiveSection] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("theme") === "dark");
  useEffect(() => { document.documentElement.setAttribute("data-theme", darkMode ? "dark" : "light"); }, [darkMode]);

    const toggleDark = () => {
      setDarkMode((prev) => {
        const next = !prev;
        localStorage.setItem("theme", next ? "dark" : "light");
        return next;
      });
    };

  // Auth state from context
  const { user, authLoading, logout } = useAuth();
  const [showAuthModal, setShowAuthModal] = useState(false);

  const handleLogout = async () => {
    await logout();
  };

  const handleAuthSuccess = () => {
    setShowAuthModal(false);
  };

  // Shared query state — header search and page search both use this
  const [channelInput, setChannelInput] = useState("");
  const [narrativeQuery, setNarrativeQuery] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleAnalyze = async (input) => {
    const query = (input || channelInput || "").trim();
    if (!query) return;

    setLoading(true);
    setError(null);
    setResult(null);
    setChannelInput(query);

    try {
      const data = await queryChannel(query);
      setResult(data);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 404)
          setError("No channel found. Check the name or ID and try again.");
        else if (err.status === 400)
          setError("Invalid input. Please enter a valid channel name, ID, or URL.");
        else
          setError("Something went wrong. Please try again later.");
      } else {
        setError("Unable to connect to the server. Is the backend running?");
      }
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleHeaderSearch = (val) => {
    setActiveSection("dashboard");
    handleAnalyze(val);
  };

  const handleReset = () => {
    setResult(null);
    setError(null);
    setChannelInput("");
  };

  const renderPage = () => {
    const shared = { channelInput, setChannelInput, result, loading, error, onAnalyze: handleAnalyze, onReset: handleReset };
    switch (activeSection) {
      case "dashboard":
        return <DashboardPage {...shared} />;
      case "claims":
        return <ClaimsPage {...shared} />;
      case "sentiment":
        return <SentimentAnalysisPage {...shared} />;
      case "narratives":
        return <NarrativesPage initialQuery={narrativeQuery} />;
      case "brand-safety":
        return <BrandSafetyPage {...shared} />;
      case "ai-prompt":
        return <AIPromptPage
          onGoToNarratives={(query) => { setNarrativeQuery(query); setActiveSection("narratives"); }}
          onGoToChannel={(channelName) => { setChannelInput(channelName); setActiveSection("sentiment"); handleAnalyze(channelName); }}
        />;
      default:
        return null;
    }
  };

  return (
      <div className="app-shell" data-theme={darkMode ? "dark" : "light"}>
        <Header
            onSearch={handleHeaderSearch}
            loading={loading}
            onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
            user={user}
            authLoading={authLoading}
            onLoginClick={() => setShowAuthModal(true)}
            onLogout={handleLogout}
            darkMode={darkMode}
            onToggleDark={toggleDark}
        />

        <div className="app-body">
          <Sidebar
              activeSection={activeSection}
              onNavigate={(id) => { setActiveSection(id); setSidebarOpen(false); }}
              isOpen={sidebarOpen}
              onHome={() => navigate("/")}
          />

          {sidebarOpen && <div className="sidebar-overlay" onClick={() => setSidebarOpen(false)} />}

          <main className="main-area">
            <div className="main-content">{renderPage()}</div>
            <Footer />
          </main>
        </div>

        {showAuthModal && (
            <AuthModal
                onClose={() => setShowAuthModal(false)}
                onSuccess={handleAuthSuccess}
            />
        )}
      </div>
  );
}

/* ================================================================
   HEADER
   ================================================================ */
function Header({ onSearch, loading, onToggleSidebar, user, authLoading, onLoginClick, onLogout, darkMode, onToggleDark }) {
  const [localInput, setLocalInput] = useState("");
  const [showUserMenu, setShowUserMenu] = useState(false);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (localInput.trim()) onSearch(localInput.trim());
  };

  return (
      <header className="yip-header">
        <button className="hamburger" onClick={onToggleSidebar} aria-label="Toggle menu">
          <span /><span /><span />
        </button>
        <div className="header-brand">
          <span className="brand-icon">◆</span>
          <span className="brand-text">BRANDSAFE</span>
        </div>
        <form className="header-search" onSubmit={handleSubmit}>
          <input
              type="text"
              placeholder="Quick search channels..."
              value={localInput}
              onChange={(e) => setLocalInput(e.target.value)}
              className="header-search-input"
              disabled={loading}
          />
          <button type="submit" className="header-search-btn" disabled={!localInput.trim() || loading}>
            Search
          </button>
        </form>
        <div className="header-right">
          {authLoading ? (
              <div className="auth-loading-spinner" />
          ) : user ? (
              <div className="user-menu-container">
                <button
                    className="profile-btn authenticated"
                    onClick={() => setShowUserMenu(!showUserMenu)}
                    title={user.username}
                >
                  <span className="user-avatar">{user.username.charAt(0).toUpperCase()}</span>
                </button>
                {showUserMenu && (
                    <div className="user-dropdown">
                      <div className="user-dropdown-header">
                        <span className="user-dropdown-name">{user.username}</span>
                      </div>
                      <div className="user-dropdown-divider" />
                      <button className="user-dropdown-item" onClick={() => { setShowUserMenu(false); onLogout(); }}>
                        <span>🚪</span> Logout
                      </button>
                    </div>
                )}
              </div>
          ) : (
              <button className="login-btn" onClick={onLoginClick}>
                Login
              </button>
          )}
           <button className="profile-btn" onClick={onToggleDark} title={darkMode ? "Switch to light mode" : "Switch to dark mode"}>
            {darkMode ? (
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
              </svg>
            ) : (
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
              </svg>
            )}
          </button>
        </div>
      </header>
  );
}

/* ================================================================
   SIDEBAR
   ================================================================ */
function Sidebar({ activeSection, onNavigate, isOpen, onHome }) {
  return (
      <aside className={`yip-sidebar ${isOpen ? "open" : ""}`}>
        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => (
              <button
                  key={item.id}
                  className={`sidebar-item ${activeSection === item.id ? "active" : ""}`}
                  onClick={() => onNavigate(item.id)}
              >
                <span className="sidebar-icon">{item.icon}</span>
                <span className="sidebar-label">{item.label}</span>
              </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className="sidebar-home-btn" onClick={onHome} title="Back to landing page">
            <span className="sidebar-icon">🏠</span>
            <span className="sidebar-label">Home</span>
          </button>
          <div className="sidebar-version">BRANDSAFE v0.1 · UTD Team 1</div>
        </div>
      </aside>
  );
}

/* ================================================================
   FOOTER
   ================================================================ */
function Footer() {
  return (
      <footer className="yip-footer">
        <div className="footer-left">
          <span className="footer-brand">◆ BRANDSAFE</span>
          <span className="footer-copy">© {new Date().getFullYear()} Team 1 — UT Dallas</span>
        </div>
        <div className="footer-links">
          <a href="#privacy">Privacy Policy</a>
          <a href="#terms">Terms of Service</a>
          <a href="#contact">Contact</a>
        </div>
      </footer>
  );
}

/* ================================================================
   DASHBOARD PAGE
   ================================================================ */
function DashboardPage({ channelInput, setChannelInput, result, loading, error, onAnalyze, onReset }) {
  const channel = result?.channel;
  const videos = result?.videos || [];

  const CLAIMS_PAGE_SIZE = 20;
  const [claimsSearch, setClaimsSearch] = useState("");
  const [claimsVisible, setClaimsVisible] = useState(CLAIMS_PAGE_SIZE);

  const allClaims = useMemo(() => {
    const arr = [];
    for (const v of videos) {
      for (const c of v.claims || []) {
        arr.push({ ...c, video_title: v.title, video_id: v.video_id, published_at: v.published_at });
      }
    }
    return arr;
  }, [videos]);

  const filteredClaims = useMemo(() => {
    const q = claimsSearch.trim().toLowerCase();
    if (!q) return allClaims;
    return allClaims.filter(c =>
      (c.video_title || "").toLowerCase().includes(q)
    );
  }, [allClaims, claimsSearch]);

  useEffect(() => { setClaimsVisible(CLAIMS_PAGE_SIZE); }, [claimsSearch, result]);

  const visibleClaims = filteredClaims.slice(0, claimsVisible);
  const hasMoreClaims = claimsVisible < filteredClaims.length;

  const allNarratives = useMemo(() => {
    const map = new Map();
    for (const claim of allClaims) {
      for (const n of claim.narratives || []) {
        if (!map.has(n.id)) {
          map.set(n.id, { ...n, claimCount: 0, videoIds: new Set() });
        }
        const entry = map.get(n.id);
        entry.claimCount++;
        entry.videoIds.add(claim.video_id);
      }
    }
    return [...map.values()].map((n) => ({ ...n, videoCount: n.videoIds.size }));
  }, [allClaims]);

  /* --- Brand Safety Report (powers the Risk card) --- */
  const [bsReport, setBsReport] = useState(null);
  useEffect(() => {
    if (!channel?.channel_id) { setBsReport(null); return; }
    let cancelled = false;
    fetchBrandSafetyReport(channel.channel_id)
      .then(data => { if (!cancelled) setBsReport(data.report); })
      .catch(() => { if (!cancelled) setBsReport(null); });
    return () => { cancelled = true; };
  }, [channel?.channel_id]);

  const riskScore = bsReport?.composite_risk?.score ?? null;
  const riskVerdict = bsReport?.composite_risk?.verdict ?? "";
  const riskColor = bsReport?.composite_risk?.color ?? "green";
  const getRiskLevel = () => {
    if (riskScore == null) return "";
    if (riskScore < 25) return "low";
    if (riskScore < 50) return "low";
    if (riskScore < 75) return "medium";
    return "high";
  };

  const trendData = useMemo(() => {
    if (allClaims.length === 0) return [];
    const counts = {};
    for (const c of allClaims) {
      const date = (c.created_at || c.published_at || "").split("T")[0].split(" ")[0];
      if (date) counts[date] = (counts[date] || 0) + 1;
    }
    return Object.entries(counts)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([date, mentions]) => ({ date: formatDate(date), mentions }));
  }, [allClaims]);

  return (
      <div className="page">
        <SearchBar value={channelInput} onChange={setChannelInput} onSubmit={() => onAnalyze(channelInput)} loading={loading} />
        {result && !loading && (
          <div className="reset-search-row">
            <button className="reset-search-btn" onClick={onReset}>← New Search</button>
          </div>
        )}

        {error && <ErrorBanner message={error} />}
        {loading && <LoadingIndicator />}
        {!channel && !loading && !error && <HeroSection />}

        {channel && !loading && (
            <div className="results-container">
              {/* Channel Card */}
              <div className="channel-card">
                <div className="channel-left">
                  <div className="channel-logo">{channel.profile_picture_url? <img src={channel.profile_picture_url} alt={channel.name} className="channel-logo-img" referrerPolicy="no-referrer"/>: channel.name?.charAt(0).toUpperCase() || "?"}</div>
                  <div>
                    <h2>{channel.name}</h2>
                    <p className="channel-subtitle">YouTube Channel</p>
                    <div className="channel-stats">
                      <StatBox label="Subscribers" value={compactNumber(channel.subscriber_count)} />
                      <StatBox label="Videos Analyzed" value={videos.length} />
                      <StatBox label="Created" value={formatDate(channel.created_at)} />
                    </div>
                  </div>
                </div>
              </div>

              {/* AI Creator Summary */}
              <CreatorSummaryCard channelId={channel.channel_id} />

              {/* Risk */}
              {riskScore !== null && (
                  <div className="risk-card">
                    <div className="risk-header">
                      <div>
                        <h3>Risk Assessment</h3>
                        {riskVerdict && <p className="risk-verdict-text">{riskVerdict}</p>}
                      </div>
                      <div className={`risk-score ${getRiskLevel()}`}>{riskScore}/100</div>
                    </div>
                    <div className="risk-bar">
                      <div className="risk-fill" style={{ width: `${riskScore}%` }} />
                    </div>
                    {bsReport && bsReport.risk_factors && bsReport.risk_factors.length > 0 && (
                      <div className="risk-factors-preview">
                        {bsReport.risk_factors.slice(0, 3).map((f, i) => (
                          <span key={i} className={`risk-factor-pill ${f.severity}`}>
                            {f.severity === "high" ? "🔴" : f.severity === "medium" ? "🟡" : "⚪"} {f.category}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
              )}

              {/* Claims */}
              <div className="claims-card">
                <div className="claims-header">
                  <div><h3>Claims Analysis</h3><p>Extracted factual statements</p></div>
                  <div className="claims-total">{allClaims.length}<span>Total Claims</span></div>
                </div>
                <div className="claims-search-row">
                  <input
                    className="claims-search-input"
                    type="text"
                    placeholder="Search by video title..."
                    value={claimsSearch}
                    onChange={e => setClaimsSearch(e.target.value)}
                  />
                  {claimsSearch && (
                    <span className="claims-search-count">
                      {filteredClaims.length} result{filteredClaims.length !== 1 ? "s" : ""}
                    </span>
                  )}
                </div>
                {filteredClaims.length === 0
                    ? <p className="empty-state">{claimsSearch ? "No claims match that video." : "No claims found for this channel."}</p>
                    : visibleClaims.map((claim, i) => <ClaimItem key={claim.id || i} claim={claim} />)
                }
                {hasMoreClaims && (
                  <div className="claims-load-more-row">
                    <button
                      className="claims-load-more-btn"
                      onClick={() => setClaimsVisible(v => v + CLAIMS_PAGE_SIZE)}
                    >
                      Load more ({filteredClaims.length - claimsVisible} remaining)
                    </button>
                  </div>
                )}
              </div>

              {/* Narratives */}
              <div className="narratives-card">
                <div className="narratives-header">
                  <div><h3>Narrative Mapping</h3><p>High-level themes across claims</p></div>
                  <div className="narratives-total">{allNarratives.length}<span>Active Narratives</span></div>
                </div>
                {allNarratives.length === 0
                    ? <p className="empty-state">No narratives detected.</p>
                    : allNarratives.map((n, i) => <NarrativeItem key={n.id || i} narrative={n} />)
                }
              </div>

              {/* Trends Chart */}
              {trendData.length > 0 && (
                  <div className="narratives-card">
                    <div className="narratives-header">
                      <div><h3>Trend Detection</h3><p>Temporal discussion intensity</p></div>
                    </div>
                    <ResponsiveContainer width="100%" height={300}>
                      <LineChart data={trendData}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="date" />
                        <YAxis />
                        <Tooltip />
                        <Line type="monotone" dataKey="mentions" stroke="#4f46e5" strokeWidth={3} dot={{ r: 4 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
              )}

              {/* Audience Comments by Video */}
              {videos.some(v => v.comments && v.comments.length > 0) && (
                  <div className="claims-card">
                    <div className="claims-header">
                      <div><h3>Audience Insights</h3><p>Top comments and sentiment from viewers</p></div>
                      <div className="claims-total">
                        {videos.reduce((s, v) => s + (v.comments?.length || 0), 0)}
                        <span>Comments</span>
                      </div>
                    </div>
                    {videos.filter(v => v.comments && v.comments.length > 0).map((v) => (
                        <div key={v.video_id} className="cmt-video-group">
                          <div className="cmt-video-label">
                            <span className="cmt-video-title">{v.title}</span>
                            <span className="cmt-video-views">{compactNumber(v.view_count)} views</span>
                          </div>
                          <CommentPanel comments={v.comments} commentSentiment={v.comment_sentiment} />
                        </div>
                    ))}
                  </div>
              )}
            </div>
        )}
      </div>
  );
}

/* ================================================================
   CREATOR AI SUMMARY CARD
   ================================================================ */
function CreatorSummaryCard({ channelId }) {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showSources, setShowSources] = useState(false);

  useEffect(() => {
    if (!channelId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchCreatorSummary(channelId)
      .then((data) => { if (!cancelled) setSummary(data); })
      .catch((err) => { if (!cancelled) setError(err.message || "Failed to load summary"); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [channelId]);

  const handleRefresh = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await refreshCreatorSummary(channelId);
      setSummary(data);
    } catch (err) {
      setError(err.message || "Failed to refresh summary");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="creator-summary-card">
      <div className="creator-summary-header">
        <div className="creator-summary-title-row">
          <span className="creator-summary-icon">◆</span>
          <h3>AI Creator Insights</h3>
        </div>
        <button
          className="creator-summary-refresh"
          onClick={handleRefresh}
          disabled={loading}
          title="Regenerate summary"
        >
          {loading ? "⟳" : "↻"}
        </button>
      </div>

      {loading && !summary && (
        <div className="creator-summary-loading">
          <div className="creator-summary-shimmer" />
          <div className="creator-summary-shimmer short" />
        </div>
      )}

      {error && !summary && (
        <p className="creator-summary-error">{error}</p>
      )}

      {summary && (
        <>
          <p className="creator-summary-text">{summary.summary_text}</p>

          {summary.themes && summary.themes.length > 0 && (
            <div className="creator-summary-themes">
              {summary.themes.map((theme, i) => (
                <span key={i} className="creator-summary-theme-tag">{theme}</span>
              ))}
            </div>
          )}

          <div className="creator-summary-meta">
            {summary.last_updated && (
              <span className="creator-summary-timestamp">
                Updated {new Date(summary.last_updated + "Z").toLocaleDateString()}
              </span>
            )}
            {summary.narrative_ids && summary.narrative_ids.length > 0 && (
              <button
                className="creator-summary-sources-btn"
                onClick={() => setShowSources((v) => !v)}
              >
                {showSources ? "Hide Sources" : `See Sources (${summary.narrative_ids.length})`}
              </button>
            )}
          </div>

          {showSources && summary.narrative_ids && (
            <div className="creator-summary-source-list">
              {summary.narrative_ids.map((id) => (
                <span key={id} className="creator-summary-source-id">Narrative #{id}</span>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

/* ================================================================
   CLAIMS TABLE PAGE
   ================================================================ */
function ClaimsPage({ channelInput, setChannelInput, result, loading, error, onAnalyze, onReset }) {
  const videos = result?.videos || [];
  const [sortKey, setSortKey] = useState("id");
  const [sortDir, setSortDir] = useState("asc");

  const flatClaims = useMemo(() => {
    const rows = [];
    for (const video of videos) {
      for (const claim of video.claims || []) {
        rows.push({
          id: claim.id,
          video_title: video.title,
          video_id: video.video_id,
          claim_text: claim.claim_text,
          sentiment: claim.sentiment,
          toxicity: claim.toxicity,
          status: claim.status || deriveStatus(claim),
          created_at: claim.created_at,
          narratives: claim.narratives || [],
        });
      }
    }
    return rows;
  }, [videos]);

  const sorted = useMemo(() => {
    const arr = [...flatClaims];
    arr.sort((a, b) => {
      let aVal = a[sortKey] ?? "";
      let bVal = b[sortKey] ?? "";
      if (typeof aVal === "number" && typeof bVal === "number")
        return sortDir === "asc" ? aVal - bVal : bVal - aVal;
      aVal = String(aVal).toLowerCase();
      bVal = String(bVal).toLowerCase();
      return sortDir === "asc" ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
    });
    return arr;
  }, [flatClaims, sortKey, sortDir]);

  function handleSort(key) {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else { setSortKey(key); setSortDir("asc"); }
  }

  const SortArrow = ({ col }) => {
    if (sortKey !== col) return <span className="sort-arrow muted">↕</span>;
    return <span className="sort-arrow">{sortDir === "asc" ? "↑" : "↓"}</span>;
  };

  return (
      <div className="page">
        {result && <div className="page-intro"><h1>Claims Database</h1><p>Query claims by YouTube channel. Results displayed in a sortable table.</p></div>}

        <SearchBar value={channelInput} onChange={setChannelInput} onSubmit={() => onAnalyze(channelInput)} loading={loading} />
        {result && !loading && (
          <div className="reset-search-row">
            <button className="reset-search-btn" onClick={onReset}>← New Search</button>
          </div>
        )}

        {error && <ErrorBanner message={error} />}
        {loading && <LoadingIndicator />}

        {result && !loading && (
            <>
              {result.channel && (
                  <div className="channel-card compact">
                    <div className="channel-left">
                      <div className="channel-logo small">{result.channel.profile_picture_url? <img src={result.channel.profile_picture_url} alt={result.channel.name} className="channel-logo-img" referrerPolicy="no-referrer"/> : result.channel.name?.charAt(0).toUpperCase() || "?"}</div>
                      <div>
                        <h3>{result.channel.name}</h3>
                        <p className="channel-subtitle">{compactNumber(result.channel.subscriber_count)} subscribers</p>
                      </div>
                    </div>
                  </div>
              )}

              {flatClaims.length === 0 ? (
                  <div className="empty-state-box"><span className="empty-icon">⚠</span><p>No claims found for this channel.</p></div>
              ) : (
                  <div className="table-wrapper">
                    <table className="claims-table">
                      <thead>
                      <tr>
                        <th onClick={() => handleSort("id")}>Claim ID <SortArrow col="id" /></th>
                        <th onClick={() => handleSort("video_title")}>Video <SortArrow col="video_title" /></th>
                        <th>Claim Text</th>
                        <th onClick={() => handleSort("sentiment")}>Sentiment <SortArrow col="sentiment" /></th>
                        <th onClick={() => handleSort("toxicity")}>Toxicity <SortArrow col="toxicity" /></th>
                      </tr>
                      </thead>
                      <tbody>
                      {sorted.map((row) => {
                        const sent = sentimentInfo(row.sentiment);
                        const tox = toxicityInfo(row.toxicity);
                        return (
                            <tr key={row.id}>
                              <td className="mono-cell">#{row.id}</td>
                              <td className="truncate-cell" title={row.video_id}>{row.video_title}</td>
                              <td className="claim-cell">{row.claim_text}</td>
                              <td><span className={`badge sentiment-${sent.cls}`}>{sent.label}</span></td>
                              <td><span className={`badge toxicity-${tox.cls}`}>{tox.label}</span></td>
                            </tr>
                        );
                      })}
                      </tbody>
                    </table>
                  </div>
              )}
            </>
        )}

        {!result && !loading && !error && <ClaimsHeroSection />}
      </div>
  );
}

function deriveStatus(claim) {
  const tox = parseFloat(claim.toxicity ?? 0);
  if (tox >= 0.6) return "Disputed";
  if (tox >= 0.3) return "Under Review";
  return "Pending";
}

/* ================================================================
   HIGHLIGHT TEXT HELPER
   ================================================================ */
function HighlightText({ text, query }) {
  if (!query || !text) return <>{text}</>;
  const terms = query.trim().split(/\s+/).filter(Boolean);
  if (terms.length === 0) return <>{text}</>;
  // Build regex matching any of the search terms (case-insensitive)
  const escaped = terms.map(t => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);
  return (
      <>
        {parts.map((part, i) =>
            regex.test(part) ? (
                <mark key={i} className="search-highlight">{part}</mark>
            ) : (
                <span key={i}>{part}</span>
            )
        )}
      </>
  );
}


/* ================================================================
   STRIP MARKDOWN
   Removes **bold** and *italic* markers that the LLM sometimes
   writes into narrative_label strings stored in the database.
   ================================================================ */
function stripMarkdown(text) {
  if (!text) return text;
  return text.replace(/\*\*([^*]+)\*\*/g, "$1").replace(/\*([^*]+)\*/g, "$1");
}

/* ================================================================
   NARRATIVES SEARCH PAGE
   ================================================================ */
function NarrativesPage({ initialQuery = "" }) {
  const [searchInput, setSearchInput] = useState(initialQuery);
  const [narResults, setNarResults] = useState(null);
  const [narLoading, setNarLoading] = useState(false);
  const [narError, setNarError] = useState(null);
  const [expandedNar, setExpandedNar] = useState(null);

  // AbortController ref to cancel in-flight requests
  const abortControllerRef = useRef(null);

  // Auto-fire search if navigated here with an initial query
  useEffect(() => {
    if (initialQuery) handleNarrativeSearch(initialQuery);
  }, []);

  const handleNarrativeSearch = async (input) => {
    const query = (input || searchInput || "").trim();
    console.log("[NarrativeSearch] Starting search for:", query);
    if (!query) {
      console.log("[NarrativeSearch] Empty query, aborting");
      return;
    }

    // Cancel any in-flight request
    if (abortControllerRef.current) {
      console.log("[NarrativeSearch] Cancelling previous request");
      abortControllerRef.current.abort();
    }

    // Create new AbortController for this request
    const controller = new AbortController();
    abortControllerRef.current = controller;

    setNarLoading(true);
    setNarError(null);
    setNarResults(null);
    setSearchInput(query);

    try {
      console.log("[NarrativeSearch] Sending request...");
      const startTime = performance.now();
      const data = await narrativeSearch(query, 20, controller.signal);
      const elapsed = performance.now() - startTime;
      console.log(`[NarrativeSearch] Response received in ${elapsed.toFixed(0)}ms:`, data);
      setNarResults(data);
    } catch (err) {
      // Ignore aborted requests
      if (err.name === "AbortError") {
        console.log("[NarrativeSearch] Request was cancelled");
        return;
      }
      if (err instanceof ApiError) {
        if (err.status === 400)
          setNarError("Invalid search input. Please try a different query.");
        else
          setNarError("Something went wrong. Please try again later.");
      } else {
        setNarError("Unable to connect to the server. Is the backend running?");
      }
      console.error(err);
    } finally {
      // Only clear loading if this is still the active request
      if (abortControllerRef.current === controller) {
        setNarLoading(false);
      }
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (searchInput.trim()) handleNarrativeSearch(searchInput);
  };

  const handleNarrativeReset = () => {
    if (abortControllerRef.current) abortControllerRef.current.abort();
    setNarResults(null);
    setNarError(null);
    setNarLoading(false);
    setSearchInput("");
    setExpandedNar(null);
  };

  const results = narResults?.results || [];
  const searchMethod = narResults?.search_method;

  return (
      <div className="page">
        {narResults && <div className="page-intro">
          <h1>Narrative Search</h1>
          <p>Search for narratives across all analyzed channels. Supports partial matches and fuzzy search — try typing part of a topic, channel name, or claim.</p>
        </div>}

        {/* Search bar — always at top */}
        <form className="search-container" onSubmit={handleSubmit}>
          <input
              type="text"
              placeholder="Search narratives... e.g. &quot;AI jobs&quot;, &quot;climate&quot;, &quot;linus&quot;"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="search-input"
              disabled={narLoading}
          />
          <button
              type="submit"
              className="search-button"
              disabled={!searchInput.trim() || narLoading}
          >
            {narLoading ? "Searching..." : "Search Narratives"}
          </button>
        </form>

        {narResults && !narLoading && (
          <div className="reset-search-row">
            <button className="reset-search-btn" onClick={handleNarrativeReset}>← New Search</button>
          </div>
        )}

        {narError && <ErrorBanner message={narError} />}
        {narLoading && <LoadingIndicator />}

        {/* Results */}
        {narResults && !narLoading && (
            <>
              {/* Results summary bar */}
              <div className="nar-results-summary">
                <span>{results.length} narrative{results.length !== 1 ? "s" : ""} found</span>
                {searchMethod && (
                    <span className="nar-method-badge">
                {searchMethod === "chroma" ? "🧠 Semantic Search" : "🔍 Fuzzy Search"}
              </span>
                )}
              </div>

              {results.length === 0 ? (
                  <div className="empty-state-box">
                    <span className="empty-icon">🧭</span>
                    <p>No narratives found for "{searchInput}". Try a broader search term.</p>
                  </div>
              ) : (
                  <div className="nar-results-list">
                    {results.map((nar, i) => {
                      const isExpanded = expandedNar === i;
                      const score = nar.match_score ?? (1 - (nar.distance ?? 0));
                      const scorePercent = Math.round(score * 100);
                      const claims = nar.claims || [];
                      const sent = sentimentInfo(nar.avg_sentiment);

                      return (
                          <div key={nar.narrative_id || i} className={`nar-result-card ${isExpanded ? "expanded" : ""}`}>
                            <button className="nar-result-toggle" onClick={() => setExpandedNar(isExpanded ? null : i)}>
                              <div className="nar-result-main">
                                <div className="nar-result-top">
                                  <h3><HighlightText text={stripMarkdown(nar.narrative_label) || `Narrative #${nar.narrative_id}`} query={searchInput} /></h3>
                                  <div className="nar-result-badges">
                            <span className="nar-score-badge" style={{ opacity: 0.6 + score * 0.4 }}>
                              {scorePercent}% match
                            </span>
                                    {nar.claim_count > 0 && (
                                        <span className="nar-claim-badge">{nar.claim_count} claim{nar.claim_count !== 1 ? "s" : ""}</span>
                                    )}
                                    {nar.video_count > 0 && (
                                        <span className="nar-video-badge">{nar.video_count} video{nar.video_count !== 1 ? "s" : ""}</span>
                                    )}
                                  </div>
                                </div>
                                {nar.description && (
                                    <p className="nar-result-desc"><HighlightText text={nar.description} query={searchInput} /></p>
                                )}
                                <div className="nar-result-meta">
                                  {nar.avg_sentiment != null && (
                                      <span className={`sentiment ${sent.cls}`}>
                              {sent.cls === "positive" ? "😊" : sent.cls === "negative" ? "😟" : sent.cls === "mixed" ? "😐" : "😶"} {sent.label}
                            </span>
                                  )}
                                  {nar.created_at && <span className="nar-result-date">{formatDate(nar.created_at)}</span>}
                                </div>
                              </div>
                              <svg className={`sa-chevron ${isExpanded ? "open" : ""}`} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <polyline points="6 9 12 15 18 9" />
                              </svg>
                            </button>

                            {isExpanded && claims.length > 0 && (
                                <div className="nar-result-details">
                                  <h4>Associated Claims</h4>
                                  {claims.map((claim, j) => {
                                    const claimSent = sentimentInfo(claim.sentiment);
                                    const claimTox = toxicityInfo(claim.toxicity);
                                    return (
                                        <div key={claim.id || j} className="nar-claim-item">
                                          <p className="nar-claim-text">"<HighlightText text={claim.claim_text} query={searchInput} />"</p>
                                          <div className="nar-claim-meta">
                                            {claim.video_title && (
                                                <a
                                                    href={`https://www.youtube.com/watch?v=${claim.video_id}`}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="nar-claim-source"
                                                >
                                                  📺 <HighlightText text={claim.video_title} query={searchInput} />
                                                </a>
                                            )}
                                            <span className={`sentiment ${claimSent.cls}`}>{claimSent.label}</span>
                                            <span className={`verification ${claimTox.cls}`}>Tox: {claimTox.label}</span>
                                            {claim.view_count > 0 && (
                                                <span className="nar-claim-views">{compactNumber(claim.view_count)} views</span>
                                            )}
                                          </div>
                                        </div>
                                    );
                                  })}
                                </div>
                            )}

                            {isExpanded && claims.length === 0 && (
                                <div className="nar-result-details">
                                  <p className="empty-state">No individual claims linked to this narrative yet.</p>
                                </div>
                            )}
                          </div>
                      );
                    })}
                  </div>
              )}
            </>
        )}

        {!narResults && !narLoading && !narError && (
            <div className="hero-info">
              <p className="powered-text">Cross-channel theme detection powered by semantic search and fuzzy matching</p>
              <div className="hero-diamond">🧭</div>
              <h2 className="hero-title">Explore Narratives</h2>
              <p className="hero-subtext">Search across all narratives in the database — try a topic, a channel name, or part of a claim. Fuzzy matching handles typos and partial queries automatically.</p>
              <div className="features-grid">
                <div className="feature-card">
                  <div className="feature-icon warning">🔗</div>
                  <h3>Fuzzy Matching</h3>
                  <p>Finds relevant narratives even with typos or partial search terms</p>
                </div>
                <div className="feature-card">
                  <div className="feature-icon trend">🧠</div>
                  <h3>Semantic Search</h3>
                  <p>ChromaDB embeddings surface conceptually related narratives</p>
                </div>
                <div className="feature-card">
                  <div className="feature-icon chart">🌐</div>
                  <h3>Cross-Channel Themes</h3>
                  <p>Spot recurring narratives across multiple creators at once</p>
                </div>
              </div>
              <div className="nar-hero-examples" style={{ marginTop: "24px" }}>
                <span>Popular topics:</span>
                {["AI jobs", "climate", "tech", "health"].map((ex) => (
                    <button
                        key={ex}
                        className="nar-example-btn"
                        onClick={() => { setSearchInput(ex); handleNarrativeSearch(ex); }}
                    >
                      {ex}
                    </button>
                ))}
              </div>

              {/* Static preview teaser — matches real result card structure */}
              <div className="nar-preview-section">
                <p className="nar-preview-label">WHAT RESULTS LOOK LIKE</p>
                <div className="nar-preview-list">
                  {[
                    { label: "AI is replacing creative jobs", desc: "Multiple creators discuss the impact of generative AI on designers, writers, and artists.", match: 91, claims: 14, videos: 5, sentiment: "positive", sentLabel: "Positive", sentEmoji: "😊", date: "Mar 12, 2026" },
                    { label: "Climate policy hurts the economy", desc: "A recurring narrative linking environmental regulations to job losses and rising energy costs.", match: 74, claims: 9, videos: 3, sentiment: "mixed", sentLabel: "Mixed", sentEmoji: "😐", date: "Feb 28, 2026" },
                  ].map((item, i) => (
                    <div key={i} className="nar-result-card">
                      <div className="nar-result-toggle" style={{ cursor: "default" }}>
                        <div className="nar-result-main">
                          <div className="nar-result-top">
                            <h3>{item.label}</h3>
                            <div className="nar-result-badges">
                              <span className="nar-score-badge" style={{ opacity: 0.6 + item.match / 100 * 0.4 }}>{item.match}% match</span>
                              <span className="nar-claim-badge">{item.claims} claims</span>
                              <span className="nar-video-badge">{item.videos} videos</span>
                            </div>
                          </div>
                          <p className="nar-result-desc">{item.desc}</p>
                          <div className="nar-result-meta">
                            <span className={`sentiment ${item.sentiment}`}>{item.sentEmoji} {item.sentLabel}</span>
                            <span className="nar-result-date">{item.date}</span>
                          </div>
                        </div>
                        <svg className="sa-chevron" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <polyline points="6 9 12 15 18 9" />
                        </svg>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
        )}
      </div>
  );
}

/* ================================================================
   VIDEO CLAIMS & SENTIMENT ANALYSIS PAGE
   ================================================================ */
const SENTIMENT_COLORS = { positive: "#16a34a", mixed: "#d97706", neutral: "#9ca3af", negative: "#dc2626" };

function SentimentAnalysisPage({ channelInput, setChannelInput, result, loading, error, onAnalyze, onReset }) {
  const videos = result?.videos || [];

  /* Flatten all claims with video context */
  const allClaims = useMemo(() => {
    const arr = [];
    for (const v of videos) {
      for (const c of v.claims || []) {
        arr.push({
          ...c,
          video_title: v.title,
          video_id: v.video_id,
          published_at: v.published_at,
          view_count: v.view_count,
        });
      }
    }
    return arr;
  }, [videos]);

  /* Group claims by text and count occurrences (Most Discussed) */
  const groupedClaims = useMemo(() => {
    const map = new Map();
    for (const c of allClaims) {
      const key = (c.claim_text || "").trim().toLowerCase();
      if (!key) continue;
      if (!map.has(key)) {
        map.set(key, {
          claim_text: c.claim_text,
          count: 0,
          sentiments: [],
          toxicities: [],
          sources: [],
          narratives: new Map(),
        });
      }
      const entry = map.get(key);
      entry.count++;
      entry.sentiments.push(parseFloat(c.sentiment) || 0);
      entry.toxicities.push(parseFloat(c.toxicity) || 0);
      entry.sources.push({ video_title: c.video_title, video_id: c.video_id, date: c.created_at || c.published_at });
      for (const n of c.narratives || []) {
        if (!entry.narratives.has(n.id)) entry.narratives.set(n.id, { ...n, count: 0 });
        entry.narratives.get(n.id).count++;
      }
    }
    return [...map.values()]
        .map((g) => ({
          ...g,
          avgSentiment: g.sentiments.reduce((a, b) => a + b, 0) / g.sentiments.length,
          avgToxicity: g.toxicities.reduce((a, b) => a + b, 0) / g.toxicities.length,
          narratives: [...g.narratives.values()],
        }))
        .sort((a, b) => b.count - a.count);
  }, [allClaims]);

  /* Sentiment distribution for pie chart */
  const sentimentDist = useMemo(() => {
    let pos = 0, neg = 0, mix = 0, neu = 0;
    for (const c of allClaims) {
      const s = parseFloat(c.sentiment) || 0;
      if (s >= 0.5) pos++;
      else if (s >= 0.2) mix++;
      else if (s >= -0.2) neu++;
      else neg++;
    }
    return [
      { name: "Positive", value: pos, color: SENTIMENT_COLORS.positive },
      { name: "Mixed", value: mix, color: SENTIMENT_COLORS.mixed },
      { name: "Neutral", value: neu, color: SENTIMENT_COLORS.neutral },
      { name: "Negative", value: neg, color: SENTIMENT_COLORS.negative },
    ].filter((d) => d.value > 0);
  }, [allClaims]);

  /* Narrative development data — how many claims per narrative over time */
  const narrativeDev = useMemo(() => {
    const narMap = new Map();
    for (const c of allClaims) {
      for (const n of c.narratives || []) {
        if (!narMap.has(n.narrative_label)) narMap.set(n.narrative_label, []);
        narMap.get(n.narrative_label).push(c);
      }
    }
    return [...narMap.entries()].map(([label, claims]) => {
      const dateCounts = {};
      for (const c of claims) {
        const d = (c.created_at || c.published_at || "").split("T")[0].split(" ")[0];
        if (d) dateCounts[d] = (dateCounts[d] || 0) + 1;
      }
      const timeline = Object.entries(dateCounts)
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([date, count]) => ({ date: formatDate(date), count }));
      return { label, claimCount: claims.length, timeline };
    }).sort((a, b) => b.claimCount - a.claimCount);
  }, [allClaims]);

  /* Expanded claim state */
  const [expandedClaim, setExpandedClaim] = useState(null);
  const [expandedNarrative, setExpandedNarrative] = useState(null);

  /* All unique narratives with their claims, videos, and sentiment */
  const allNarratives = useMemo(() => {
    const map = new Map();
    for (const c of allClaims) {
      for (const n of c.narratives || []) {
        if (!map.has(n.id)) {
          map.set(n.id, {
            ...n,
            claims: [],
            videoIds: new Set(),
            sentiments: [],
            toxicities: [],
          });
        }
        const entry = map.get(n.id);
        entry.claims.push(c);
        entry.videoIds.add(c.video_id);
        entry.sentiments.push(parseFloat(c.sentiment) || 0);
        entry.toxicities.push(parseFloat(c.toxicity) || 0);
      }
    }
    return [...map.values()].map((n) => ({
      ...n,
      claimCount: n.claims.length,
      videoCount: n.videoIds.size,
      avgSentiment: n.sentiments.reduce((a, b) => a + b, 0) / (n.sentiments.length || 1),
      avgToxicity: n.toxicities.reduce((a, b) => a + b, 0) / (n.toxicities.length || 1),
    })).sort((a, b) => b.claimCount - a.claimCount);
  }, [allClaims]);

  return (
      <div className="page">
        {result && <div className="page-intro">
          <h1>Video Claims & Sentiment Analysis</h1>
          <p>Claims grouped by frequency with sentiment gauges, source links, and narrative development tracking.</p>
        </div>}

        <SearchBar value={channelInput} onChange={setChannelInput} onSubmit={() => onAnalyze(channelInput)} loading={loading} />
        {result && !loading && (
          <div className="reset-search-row">
            <button className="reset-search-btn" onClick={onReset}>← New Search</button>
          </div>
        )}

        {error && <ErrorBanner message={error} />}
        {loading && <LoadingIndicator />}

        {result && !loading && (
            <>
              {/* Channel mini-header */}
              {result.channel && (
                  <div className="channel-card compact">
                    <div className="channel-left">
                      <div className="channel-logo small">{result.channel.profile_picture_url? <img src={result.channel.profile_picture_url} alt={result.channel.name} className="channel-logo-img" referrerPolicy="no-referrer"/> : result.channel.name?.charAt(0).toUpperCase() || "?"}</div>
                      <div>
                        <h3>{result.channel.name}</h3>
                        <p className="channel-subtitle">{compactNumber(result.channel.subscriber_count)} subscribers · {videos.length} videos analyzed</p>
                      </div>
                    </div>
                  </div>
              )}

              {allClaims.length === 0 ? (
                  <div className="empty-state-box"><span className="empty-icon">🎯</span><p>No claims found. Analyze a channel with claims data to see sentiment analysis.</p></div>
              ) : (
                  <>
                    {/* === Sentiment Overview Row === */}
                    <div className="sa-overview-row">
                      {/* Pie Chart */}
                      <div className="sa-card sa-pie-card">
                        <h3>Sentiment Distribution</h3>
                        <p className="sa-card-sub">Overall sentiment across {allClaims.length} claims</p>
                        <div className="sa-pie-wrap">
                          <ResponsiveContainer width="100%" height={220}>
                            <PieChart>
                              <Pie
                                  data={sentimentDist}
                                  cx="50%"
                                  cy="50%"
                                  innerRadius={55}
                                  outerRadius={90}
                                  paddingAngle={3}
                                  dataKey="value"
                              >
                                {sentimentDist.map((entry, i) => (
                                    <Cell key={i} fill={entry.color} />
                                ))}
                              </Pie>
                              <Tooltip formatter={(val, name) => [`${val} claims`, name]} />
                            </PieChart>
                          </ResponsiveContainer>
                          <div className="sa-pie-legend">
                            {sentimentDist.map((d) => (
                                <div key={d.name} className="sa-legend-item">
                                  <span className="sa-legend-dot" style={{ background: d.color }} />
                                  <span>{d.name}</span>
                                  <strong>{d.value}</strong>
                                </div>
                            ))}
                          </div>
                        </div>
                      </div>

                      {/* Quick stats */}
                      <div className="sa-card sa-stats-card">
                        <h3>Claims Overview</h3>
                        <p className="sa-card-sub">Key metrics from analyzed content</p>
                        <div className="sa-quick-stats">
                          <div className="sa-qs-item">
                            <span className="sa-qs-value">{allClaims.length}</span>
                            <span className="sa-qs-label">Total Claims</span>
                          </div>
                          <div className="sa-qs-item">
                            <span className="sa-qs-value">{groupedClaims.length}</span>
                            <span className="sa-qs-label">Unique Claims</span>
                          </div>
                          <div className="sa-qs-item">
                            <span className="sa-qs-value">{narrativeDev.length}</span>
                            <span className="sa-qs-label">Narratives</span>
                          </div>
                          <div className="sa-qs-item">
                            <span className="sa-qs-value">{videos.length}</span>
                            <span className="sa-qs-label">Videos</span>
                          </div>
                          <div className="sa-qs-item">
                            <span className="sa-qs-value">{videos.reduce((s, v) => s + (v.comments?.length || 0), 0)}</span>
                            <span className="sa-qs-label">Comments</span>
                          </div>
                          <div className="sa-qs-item">
                            <span className="sa-qs-value">{videos.filter(v => v.comment_sentiment?.brand_safety_flags > 0).length}</span>
                            <span className="sa-qs-label">🚩 Flagged Videos</span>
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* === Most Discussed Claims === */}
                    <div className="sa-card">
                      <div className="sa-card-header">
                        <div>
                          <h3>Most Discussed Claims</h3>
                          <p className="sa-card-sub">Claims ranked by frequency across videos</p>
                        </div>
                        <div className="claims-total">{groupedClaims.length}<span>Unique Claims</span></div>
                      </div>

                      {groupedClaims.map((group, i) => {
                        const sent = sentimentInfo(group.avgSentiment);
                        const isExpanded = expandedClaim === i;

                        return (
                            <div key={i} className={`sa-claim-row ${isExpanded ? "expanded" : ""}`}>
                              <button className="sa-claim-toggle" onClick={() => setExpandedClaim(isExpanded ? null : i)}>
                                <div className="sa-claim-rank">#{i + 1}</div>
                                <div className="sa-claim-main">
                                  <p className="sa-claim-text">"{group.claim_text}"</p>
                                  <div className="sa-claim-meta-row">
                                    <span className="sa-mention-count">{group.count}× mentioned</span>
                                    <span className={`sentiment ${sent.cls}`}>
                              {sent.cls === "positive" ? "😊" : sent.cls === "negative" ? "😟" : sent.cls === "mixed" ? "😐" : "😶"} {sent.label}
                            </span>
                                    {group.narratives.length > 0 && group.narratives.map((n) => (
                                        <span key={n.id} className="narrative-tag">{n.narrative_label}</span>
                                    ))}
                                  </div>
                                </div>
                                <svg className={`sa-chevron ${isExpanded ? "open" : ""}`} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                  <polyline points="6 9 12 15 18 9" />
                                </svg>
                              </button>

                              {isExpanded && (
                                  <div className="sa-claim-details">
                                    {/* Sentiment meter */}
                                    <div className="sa-meter-section">
                                      <div className="sa-meter">
                                        <span className="sa-meter-label">Sentiment</span>
                                        <div className="sa-meter-track">
                                          <div className={`sa-meter-fill sentiment-fill-${sent.cls}`} style={{ width: `${clamp(group.avgSentiment * 100, 0, 100)}%` }} />
                                        </div>
                                        <span className="sa-meter-value">{(group.avgSentiment * 100).toFixed(0)}%</span>
                                      </div>
                                      <div className="sa-meter">
                                        <span className="sa-meter-label">Toxicity</span>
                                        <div className="sa-meter-track">
                                          <div className={`sa-meter-fill toxicity-fill-${toxicityInfo(group.avgToxicity).cls}`} style={{ width: `${clamp(group.avgToxicity * 100, 0, 100)}%` }} />
                                        </div>
                                        <span className="sa-meter-value">{(group.avgToxicity * 100).toFixed(0)}%</span>
                                      </div>
                                    </div>

                                    {/* Source videos */}
                                    <div className="sa-sources">
                                      <h4>Source Videos</h4>
                                      {group.sources.map((src, j) => (
                                          <div key={j} className="sa-source-item">
                                            <span className="sa-source-title">{src.video_title}</span>
                                            <span className="sa-source-date">{formatDate(src.date)}</span>
                                            <a
                                                href={`https://www.youtube.com/watch?v=${src.video_id}`}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                className="sa-source-link"
                                            >
                                              Watch ↗
                                            </a>
                                          </div>
                                      ))}
                                    </div>
                                  </div>
                              )}
                            </div>
                        );
                      })}
                    </div>

                    {/* === Narrative Development === */}
                    {narrativeDev.length > 0 && (
                        <div className="sa-card">
                          <div className="sa-card-header">
                            <div>
                              <h3>Narrative Development</h3>
                              <p className="sa-card-sub">How claims are developing into narratives over time</p>
                            </div>
                          </div>

                          {narrativeDev.map((nar, i) => (
                              <div key={i} className="sa-narrative-dev-item">
                                <div className="sa-nar-dev-header">
                                  <h4>{nar.label}</h4>
                                  <span className="sa-nar-dev-count">{nar.claimCount} claim{nar.claimCount !== 1 ? "s" : ""}</span>
                                </div>

                                {nar.timeline.length > 1 ? (
                                    <ResponsiveContainer width="100%" height={160}>
                                      <BarChart data={nar.timeline}>
                                        <CartesianGrid strokeDasharray="3 3" />
                                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                                        <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                                        <Tooltip />
                                        <Bar dataKey="count" fill="#7c3aed" radius={[4, 4, 0, 0]} />
                                      </BarChart>
                                    </ResponsiveContainer>
                                ) : (
                                    <div className="sa-nar-dev-single">
                                      <span>First appeared: {nar.timeline[0]?.date || "—"}</span>
                                      <div className="prominence-bar">
                                        <div className="prominence-fill" style={{ width: `${Math.min(100, nar.claimCount * 20)}%` }} />
                                      </div>
                                    </div>
                                )}
                              </div>
                          ))}
                        </div>
                    )}

                    {/* === Narratives Summary === */}
                    {allNarratives.length > 0 && (
                        <div className="sa-card">
                          <div className="sa-card-header">
                            <div>
                              <h3>Narratives Overview</h3>
                              <p className="sa-card-sub">All narratives detected across this channel's content with linked claims and source videos</p>
                            </div>
                            <div className="claims-total">{allNarratives.length}<span>Narratives</span></div>
                          </div>

                          {allNarratives.map((nar, i) => {
                            const narSent = sentimentInfo(nar.avgSentiment);
                            const narTox = toxicityInfo(nar.avgToxicity);
                            const isExpNar = expandedNarrative === i;
                            const prominence = Math.min(100, nar.claimCount * 20);
                            const level = prominence >= 60 ? "High" : prominence >= 30 ? "Medium" : "Low";

                            return (
                                <div key={nar.id || i} className={`sa-nar-summary-item ${isExpNar ? "expanded" : ""}`}>
                                  <button className="sa-nar-summary-toggle" onClick={() => setExpandedNarrative(isExpNar ? null : i)}>
                                    <div className="sa-nar-summary-main">
                                      <div className="sa-nar-summary-top">
                                        <h4>{stripMarkdown(nar.narrative_label) || `Narrative #${nar.id}`}</h4>
                                        <div className="sa-nar-summary-badges">
                                          <span className={`narrative-badge ${level.toLowerCase()}`}>{level}</span>
                                          <span className="nar-claim-badge">{nar.claimCount} claim{nar.claimCount !== 1 ? "s" : ""}</span>
                                          <span className="nar-video-badge">{nar.videoCount} video{nar.videoCount !== 1 ? "s" : ""}</span>
                                          <span className={`sentiment ${narSent.cls}`}>
                                  {narSent.cls === "positive" ? "😊" : narSent.cls === "negative" ? "😟" : narSent.cls === "mixed" ? "😐" : "😶"} {narSent.label}
                                </span>
                                        </div>
                                      </div>
                                      {nar.description && <p className="sa-nar-summary-desc">{nar.description}</p>}
                                      <div className="prominence-bar" style={{ marginTop: 10 }}>
                                        <div className="prominence-fill" style={{ width: `${prominence}%` }} />
                                      </div>
                                    </div>
                                    <svg className={`sa-chevron ${isExpNar ? "open" : ""}`} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                      <polyline points="6 9 12 15 18 9" />
                                    </svg>
                                  </button>

                                  {isExpNar && (
                                      <div className="sa-nar-summary-details">
                                        {/* Sentiment & toxicity meters */}
                                        <div className="sa-meter-section">
                                          <div className="sa-meter">
                                            <span className="sa-meter-label">Sentiment</span>
                                            <div className="sa-meter-track">
                                              <div className={`sa-meter-fill sentiment-fill-${narSent.cls}`} style={{ width: `${clamp(nar.avgSentiment * 100, 0, 100)}%` }} />
                                            </div>
                                            <span className="sa-meter-value">{(nar.avgSentiment * 100).toFixed(0)}%</span>
                                          </div>
                                          <div className="sa-meter">
                                            <span className="sa-meter-label">Toxicity</span>
                                            <div className="sa-meter-track">
                                              <div className={`sa-meter-fill toxicity-fill-${narTox.cls}`} style={{ width: `${clamp(nar.avgToxicity * 100, 0, 100)}%` }} />
                                            </div>
                                            <span className="sa-meter-value">{(nar.avgToxicity * 100).toFixed(0)}%</span>
                                          </div>
                                        </div>

                                        {/* Claims in this narrative */}
                                        <div className="sa-sources">
                                          <h4>Claims in this Narrative</h4>
                                          {nar.claims.map((claim, j) => {
                                            const cSent = sentimentInfo(claim.sentiment);
                                            return (
                                                <div key={claim.id || j} className="sa-source-item" style={{ flexDirection: "column", alignItems: "flex-start", gap: 6 }}>
                                                  <p style={{ fontWeight: 500, fontSize: "0.9rem", margin: 0 }}>"{claim.claim_text}"</p>
                                                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                                                    <a
                                                        href={`https://www.youtube.com/watch?v=${claim.video_id}`}
                                                        target="_blank"
                                                        rel="noopener noreferrer"
                                                        className="sa-source-link"
                                                    >
                                                      📺 {claim.video_title}
                                                    </a>
                                                    <span className={`sentiment ${cSent.cls}`} style={{ fontSize: "0.72rem" }}>{cSent.label}</span>
                                                    {claim.created_at && <span className="sa-source-date">{formatDate(claim.created_at)}</span>}
                                                  </div>
                                                </div>
                                            );
                                          })}
                                        </div>
                                      </div>
                                  )}
                                </div>
                            );
                          })}
                        </div>
                    )}

                    {/* === Audience Comments by Video === */}
                    {videos.some(v => v.comments && v.comments.length > 0) && (
                        <div className="sa-card">
                          <div className="sa-card-header">
                            <div>
                              <h3>Audience Comments</h3>
                              <p className="sa-card-sub">Top viewer comments per video with sentiment scoring — expand to see how audience reaction aligns with claims</p>
                            </div>
                            <div className="claims-total">
                              {videos.reduce((s, v) => s + (v.comments?.length || 0), 0)}
                              <span>Comments</span>
                            </div>
                          </div>

                          {videos.filter(v => v.comments && v.comments.length > 0).map((v) => (
                              <div key={v.video_id} className="cmt-video-group">
                                <div className="cmt-video-label">
                                  <span className="cmt-video-title">{v.title}</span>
                                  <span className="cmt-video-views">{compactNumber(v.view_count)} views</span>
                                </div>
                                <CommentPanel comments={v.comments} commentSentiment={v.comment_sentiment} />
                              </div>
                          ))}
                        </div>
                    )}
                  </>
              )}
            </>
        )}

        {!result && !loading && !error && <SentimentHeroSection />}
      </div>
  );
}

/* ================================================================
   BRAND SAFETY REPORT PAGE
   ================================================================ */
function BrandSafetyPage({ channelInput, setChannelInput, result, loading, error, onAnalyze, onReset }) {
  const channel = result?.channel;
  const [report, setReport] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState(null);

  useEffect(() => {
    if (!channel?.channel_id) { setReport(null); return; }
    let cancelled = false;
    setReportLoading(true);
    setReportError(null);
    fetchBrandSafetyReport(channel.channel_id)
      .then(data => { if (!cancelled) setReport(data.report); })
      .catch(err => { if (!cancelled) setReportError(err.message || "Failed to load report"); })
      .finally(() => { if (!cancelled) setReportLoading(false); });
    return () => { cancelled = true; };
  }, [channel?.channel_id]);

  const verdictColor = (color) => {
    const map = { green: "#22c55e", yellow: "#eab308", orange: "#f97316", red: "#ef4444" };
    return map[color] || "#6b7280";
  };

  const suitVerdictCls = (v) => v === "Safe" ? "bs-safe" : v === "Caution" ? "bs-caution" : "bs-avoid";
  const severityCls = (s) => s === "high" ? "bs-sev-high" : s === "medium" ? "bs-sev-med" : "bs-sev-low";

  return (
    <div className="page">
      {result && (
        <div className="page-intro">
          <h1>🛡 Brand Safety Report</h1>
          <p>Comprehensive, data-driven brand safety intelligence for advertiser decision-making. Every metric is computed from extracted claims, narratives, and audience comments — no guesswork.</p>
        </div>
      )}

      <SearchBar value={channelInput} onChange={setChannelInput} onSubmit={() => onAnalyze(channelInput)} loading={loading} />
      {result && !loading && (
        <div className="reset-search-row">
          <button className="reset-search-btn" onClick={onReset}>← New Search</button>
        </div>
      )}

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingIndicator />}

      {!channel && !loading && !error && <BrandSafetyHeroSection />}

      {channel && !loading && (
        <>
          {/* Channel mini-header */}
          <div className="channel-card compact">
            <div className="channel-left">
              <div className="channel-logo small">{channel.profile_picture_url ? <img src={channel.profile_picture_url} alt={channel.name} className="channel-logo-img" referrerPolicy="no-referrer" /> : channel.name?.charAt(0).toUpperCase() || "?"}</div>
              <div>
                <h3>{channel.name}</h3>
                <p className="channel-subtitle">{compactNumber(channel.subscriber_count)} subscribers</p>
              </div>
            </div>
          </div>

          {reportLoading && <LoadingIndicator />}
          {reportError && <ErrorBanner message={reportError} />}

          {!report && !reportLoading && !reportError && (
            <div className="empty-state-box"><span className="empty-icon">📊</span><p>No claims data available for this channel. Analyze videos first to generate a brand safety report.</p></div>
          )}

          {report && (
            <div className="bs-report">
              {/* === COMPOSITE SCORE HERO === */}
              <div className="bs-hero-card" style={{ borderColor: verdictColor(report.composite_risk.color) }}>
                <div className="bs-hero-top">
                  <div className="bs-hero-score-wrap">
                    <div className="bs-hero-score" style={{ color: verdictColor(report.composite_risk.color) }}>
                      {report.composite_risk.score}
                    </div>
                    <span className="bs-hero-of">/100 risk</span>
                  </div>
                  <div className="bs-hero-verdict">
                    <span className="bs-hero-verdict-text" style={{ color: verdictColor(report.composite_risk.color) }}>
                      {report.composite_risk.verdict}
                    </span>
                    <p className="bs-hero-sub">Based on {report.total_claims} claims across content and audience analysis</p>
                  </div>
                </div>
                <div className="bs-hero-bar">
                  <div className="bs-hero-bar-track">
                    <div className="bs-hero-bar-fill" style={{ width: `${report.composite_risk.score}%`, background: verdictColor(report.composite_risk.color) }} />
                    <div className="bs-hero-bar-marker" style={{ left: `${report.composite_risk.score}%` }} />
                  </div>
                  <div className="bs-hero-bar-labels">
                    <span>Safe</span><span>Moderate</span><span>Elevated</span><span>High Risk</span>
                  </div>
                </div>
              </div>

              {/* === 4-METRIC GRID === */}
              <div className="bs-metrics-grid">
                <BsMetricCard
                  title="Controversy Index"
                  score={report.controversy.score}
                  label={report.controversy.label}
                  desc="Measures sentiment polarization — high scores mean the creator takes strongly opposing stances that attract controversy."
                  detail={`Sentiment σ: ${report.controversy.sentiment_std_dev ?? "—"}`}
                  color={report.controversy.score >= 60 ? "#ef4444" : report.controversy.score >= 30 ? "#eab308" : "#22c55e"}
                />
                <BsMetricCard
                  title="Audience Health"
                  score={report.audience_health.score}
                  label={report.audience_health.label}
                  desc="How safe and engaged is the creator's audience, based on comment toxicity, sentiment, and brand safety flags."
                  detail={report.audience_health.details?.total_comments_analyzed ? `${report.audience_health.details.total_comments_analyzed} comments analyzed` : "No comment data"}
                  color={report.audience_health.score == null ? "#6b7280" : report.audience_health.score >= 70 ? "#22c55e" : report.audience_health.score >= 40 ? "#eab308" : "#ef4444"}
                  invert
                />
                <BsMetricCard
                  title="Content Consistency"
                  score={report.content_consistency.score}
                  label={report.content_consistency.label}
                  desc="How predictable is the creator's content stance. Unpredictable creators pose higher sponsorship risk."
                  detail={`Sentiment IQR: ${report.content_consistency.sentiment_iqr ?? "—"}`}
                  color={report.content_consistency.score == null ? "#6b7280" : report.content_consistency.score >= 70 ? "#22c55e" : report.content_consistency.score >= 40 ? "#eab308" : "#ef4444"}
                  invert
                />
                <BsMetricCard
                  title="Toxicity Ceiling"
                  score={Math.round((report.toxicity_ceiling ?? 0) * 100)}
                  label={report.toxicity_ceiling > 0.35 ? "Elevated" : report.toxicity_ceiling > 0.15 ? "Moderate" : "Low"}
                  desc="95th percentile toxicity — the worst-case content a brand might be adjacent to."
                  detail={`Average: ${((report.avg_toxicity ?? 0) * 100).toFixed(0)}%`}
                  color={report.toxicity_ceiling > 0.35 ? "#ef4444" : report.toxicity_ceiling > 0.15 ? "#eab308" : "#22c55e"}
                />
              </div>

              {/* === RISK FACTORS === */}
              {report.risk_factors && report.risk_factors.length > 0 && (
                <div className="bs-card">
                  <h3 className="bs-card-title">⚠ Risk Factors</h3>
                  <p className="bs-card-sub">Specific, evidence-backed concerns for advertiser review</p>
                  <div className="bs-risk-factors">
                    {report.risk_factors.map((f, i) => (
                      <div key={i} className={`bs-risk-factor ${severityCls(f.severity)}`}>
                        <div className="bs-rf-header">
                          <span className={`bs-rf-severity ${severityCls(f.severity)}`}>{f.severity.toUpperCase()}</span>
                          <span className="bs-rf-category">{f.category}</span>
                        </div>
                        <p className="bs-rf-desc">{f.description}</p>
                        {f.evidence && f.evidence.length > 0 && (
                          <div className="bs-rf-evidence">
                            {f.evidence.map((e, j) => (
                              <span key={j} className="bs-rf-evidence-item">"{e}"</span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {report.risk_factors && report.risk_factors.length === 0 && (
                <div className="bs-card bs-no-risks">
                  <h3 className="bs-card-title">✅ No Risk Factors Detected</h3>
                  <p className="bs-card-sub">This creator's content and audience are within safe thresholds across all metrics.</p>
                </div>
              )}

              {/* === ADVERTISER SUITABILITY === */}
              <div className="bs-card">
                <h3 className="bs-card-title">📊 Advertiser Category Suitability</h3>
                <p className="bs-card-sub">Go/Caution/Avoid verdicts calibrated to each industry's specific risk tolerance</p>
                <div className="bs-suit-grid">
                  {report.advertiser_suitability.map((s, i) => (
                    <div key={i} className={`bs-suit-item ${suitVerdictCls(s.verdict)}`}>
                      <div className="bs-suit-top">
                        <span className="bs-suit-icon">{s.icon}</span>
                        <span className="bs-suit-cat">{s.category}</span>
                      </div>
                      <span className={`bs-suit-verdict ${suitVerdictCls(s.verdict)}`}>{s.verdict}</span>
                      <p className="bs-suit-reason">{s.reason}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* === NARRATIVE RISK BREAKDOWN === */}
              {report.narrative_risks && report.narrative_risks.length > 0 && (
                <div className="bs-card">
                  <h3 className="bs-card-title">🧭 Narrative Risk Breakdown</h3>
                  <p className="bs-card-sub">Per-narrative risk classification with toxicity and sentiment data</p>
                  <div className="bs-nar-risks">
                    {report.narrative_risks.map((n, i) => (
                      <NarrativeRiskRow key={n.id || i} narrative={n} />
                    ))}
                  </div>
                </div>
              )}

              {/* === AUDIENCE HEALTH DETAIL === */}
              {report.audience_health.score != null && (
                <div className="bs-card">
                  <h3 className="bs-card-title">👥 Audience Health Details</h3>
                  <p className="bs-card-sub">Breakdown of audience comment behavior and toxicity patterns</p>
                  <div className="bs-aud-detail-grid">
                    <div className="bs-aud-stat">
                      <span className="bs-aud-stat-val">{report.audience_health.details.total_comments_analyzed}</span>
                      <span className="bs-aud-stat-label">Comments Analyzed</span>
                    </div>
                    <div className="bs-aud-stat">
                      <span className="bs-aud-stat-val bs-aud-positive">{report.audience_health.details.positive_pct}%</span>
                      <span className="bs-aud-stat-label">Positive</span>
                    </div>
                    <div className="bs-aud-stat">
                      <span className="bs-aud-stat-val bs-aud-negative">{report.audience_health.details.negative_pct}%</span>
                      <span className="bs-aud-stat-label">Negative</span>
                    </div>
                    <div className="bs-aud-stat">
                      <span className="bs-aud-stat-val" style={{ color: report.audience_health.details.high_toxicity_comment_pct > 10 ? "#ef4444" : "inherit" }}>
                        {report.audience_health.details.high_toxicity_comment_pct}%
                      </span>
                      <span className="bs-aud-stat-label">High-Toxicity Comments</span>
                    </div>
                    <div className="bs-aud-stat">
                      <span className="bs-aud-stat-val" style={{ color: report.audience_health.details.brand_safety_flag_pct > 2 ? "#ef4444" : "inherit" }}>
                        {report.audience_health.details.brand_safety_flag_pct}%
                      </span>
                      <span className="bs-aud-stat-label">Brand Safety Flagged</span>
                    </div>
                    <div className="bs-aud-stat">
                      <span className="bs-aud-stat-val">{((report.audience_health.details.avg_toxicity ?? 0) * 100).toFixed(0)}%</span>
                      <span className="bs-aud-stat-label">Avg Toxicity</span>
                    </div>
                  </div>
                  {report.audience_health.worst_video && (
                    <div className="bs-aud-worst">
                      <span className="bs-aud-worst-label">⚠ Highest audience toxicity:</span>
                      <span className="bs-aud-worst-title">{report.audience_health.worst_video.title}</span>
                      <span className="bs-aud-worst-val">({(report.audience_health.worst_video.avg_toxicity * 100).toFixed(0)}% avg toxicity, {report.audience_health.worst_video.brand_safety_flags} flags)</span>
                    </div>
                  )}
                </div>
              )}

              {/* === CONTROVERSY DETAIL === */}
              {report.controversy.most_polarizing_claims && report.controversy.most_polarizing_claims.length > 0 && (
                <div className="bs-card">
                  <h3 className="bs-card-title">🔥 Most Polarizing Claims</h3>
                  <p className="bs-card-sub">Claims that deviate most from the creator's average sentiment — signals for controversy risk</p>
                  <div className="bs-polar-list">
                    {report.controversy.most_polarizing_claims.map((c, i) => (
                      <div key={i} className="bs-polar-item">
                        <span className="bs-polar-rank">#{i + 1}</span>
                        <div className="bs-polar-main">
                          <p className="bs-polar-text">"{c.claim_text}"</p>
                          <div className="bs-polar-meta">
                            <span className="bs-polar-sent" style={{ color: c.sentiment >= 0.3 ? "#22c55e" : c.sentiment <= -0.2 ? "#ef4444" : "#eab308" }}>
                              Sentiment: {(c.sentiment * 100).toFixed(0)}%
                            </span>
                            <span className="bs-polar-dev">Deviation: {(c.deviation * 100).toFixed(0)}%</span>
                            {c.video_title && <span className="bs-polar-vid">📺 {c.video_title}</span>}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

/* --- Brand Safety sub-components --- */

function BsMetricCard({ title, score, label, desc, detail, color, invert }) {
  const displayScore = score ?? "—";
  const barWidth = score != null ? (invert ? 100 - score : score) : 0;
  return (
    <div className="bs-metric-card">
      <div className="bs-mc-header">
        <h4 className="bs-mc-title">{title}</h4>
        <span className="bs-mc-label" style={{ color }}>{label}</span>
      </div>
      <div className="bs-mc-score-row">
        <span className="bs-mc-score" style={{ color }}>{displayScore}</span>
        <span className="bs-mc-of">/100</span>
      </div>
      <div className="bs-mc-bar">
        <div className="bs-mc-bar-fill" style={{ width: `${barWidth}%`, background: color }} />
      </div>
      <p className="bs-mc-desc">{desc}</p>
      {detail && <span className="bs-mc-detail">{detail}</span>}
    </div>
  );
}

function NarrativeRiskRow({ narrative }) {
  const [expanded, setExpanded] = useState(false);
  const riskColor = narrative.risk_level === "High" ? "#ef4444" : narrative.risk_level === "Moderate" ? "#eab308" : "#22c55e";

  return (
    <div className={`bs-nar-risk-row ${expanded ? "expanded" : ""}`}>
      <button className="bs-nar-risk-toggle" onClick={() => setExpanded(!expanded)}>
        <div className="bs-nar-risk-left">
          <span className="bs-nar-risk-level" style={{ color: riskColor, borderColor: riskColor }}>{narrative.risk_level}</span>
          <span className="bs-nar-risk-label">{narrative.label}</span>
        </div>
        <div className="bs-nar-risk-right">
          <span className="bs-nar-risk-stat">Tox: {(narrative.avg_toxicity * 100).toFixed(0)}%</span>
          <span className="bs-nar-risk-stat">Sent: {(narrative.avg_sentiment * 100).toFixed(0)}%</span>
          <span className="bs-nar-risk-stat">{narrative.claim_count} claims</span>
          <svg className={`sa-chevron ${expanded ? "open" : ""}`} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="6 9 12 15 18 9" /></svg>
        </div>
      </button>
      {expanded && (
        <div className="bs-nar-risk-detail">
          {narrative.description && <p className="bs-nar-risk-desc">{narrative.description}</p>}
          <div className="bs-nar-risk-meters">
            <div className="bs-nar-meter">
              <span>Avg Toxicity</span>
              <div className="bs-nar-meter-track"><div className="bs-nar-meter-fill" style={{ width: `${narrative.avg_toxicity * 100}%`, background: narrative.avg_toxicity > 0.3 ? "#ef4444" : "#eab308" }} /></div>
              <span>{(narrative.avg_toxicity * 100).toFixed(0)}%</span>
            </div>
            <div className="bs-nar-meter">
              <span>Max Toxicity</span>
              <div className="bs-nar-meter-track"><div className="bs-nar-meter-fill" style={{ width: `${narrative.max_toxicity * 100}%`, background: narrative.max_toxicity > 0.5 ? "#ef4444" : "#eab308" }} /></div>
              <span>{(narrative.max_toxicity * 100).toFixed(0)}%</span>
            </div>
            <div className="bs-nar-meter">
              <span>Sentiment Volatility</span>
              <div className="bs-nar-meter-track"><div className="bs-nar-meter-fill" style={{ width: `${Math.min(narrative.sentiment_volatility * 300, 100)}%`, background: narrative.sentiment_volatility > 0.3 ? "#ef4444" : "#eab308" }} /></div>
              <span>{(narrative.sentiment_volatility * 100).toFixed(0)}%</span>
            </div>
          </div>
          {narrative.claim_samples && narrative.claim_samples.length > 0 && (
            <div className="bs-nar-risk-samples">
              <h5>Sample Claims</h5>
              {narrative.claim_samples.map((s, i) => <p key={i} className="bs-nar-sample">"{s}"</p>)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}


/* ================================================================
   PLACEHOLDER PAGE
   ================================================================ */
function PlaceholderPage({ title, icon, desc }) {
  return (
      <div className="page placeholder-page">
        <div className="placeholder-content">
          <span className="placeholder-icon">{icon}</span>
          <h1>{title}</h1>
          <p>{desc}</p>
          <span className="coming-soon-badge">Coming Soon</span>
        </div>
      </div>
  );
}

/* ================================================================
   SHARED UI COMPONENTS
   ================================================================ */

function SearchBar({ value, onChange, onSubmit, loading }) {
  const handleSubmit = (e) => { e.preventDefault(); if (value.trim()) onSubmit(); };
  return (
      <form className="search-container" onSubmit={handleSubmit}>
        <input
            type="text"
            placeholder="Enter YouTube channel name, ID, or URL..."
            value={value}
            onChange={(e) => onChange(e.target.value)}
            className="search-input"
            disabled={loading}
        />
        <button type="submit" className="search-button" disabled={!value.trim() || loading}>
          {loading ? "Processing..." : "Analyze"}
        </button>
      </form>
  );
}

function ErrorBanner({ message }) {
  return <div className="error-banner"><span className="error-icon">✕</span><span>{message}</span></div>;
}

function LoadingIndicator() {
  return <div className="loading-indicator"><div className="spinner" /><p>Analyzing channel...</p></div>;
}

function HeroSection() {
  return (
      <div className="hero-info">
        <p className="powered-text">Powered by advanced AI to detect claims, narratives, and brand risk factors</p>
        <div className="hero-diamond">◆</div>
        <h2 className="hero-title">Analyze YouTube Channel Risk</h2>
        <p className="hero-subtext">Enter a YouTube channel name to assess brand safety risks, analyze claims, narratives, and trending topics.</p>
        <div className="features-grid">
          <div className="feature-card">
            <div className="feature-icon warning">⚠</div>
            <h3>Claims Analysis</h3>
            <p>Identify specific factual statements and opinions</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon trend">🧭</div>
            <h3>Narrative Mapping</h3>
            <p>Discover high-level themes and topics</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon chart">📈</div>
            <h3>Trend Detection</h3>
            <p>Track temporal patterns and discussion peaks</p>
          </div>
        </div>

        {/* Mock result preview matching */}
        <div className="nar-preview-section" style={{ marginTop: "3rem", pointerEvents: "none", opacity: 0.95 }}>
          <p className="nar-preview-label">WHAT RESULTS LOOK LIKE</p>

          <div className="results-container">
            
            {/* 1. Channel Card */}
            <div className="channel-card">
              <div className="channel-left">
                <div className="channel-logo">
                  <img 
                    src="https://en.wikipedia.org/wiki/Special:FilePath/Marques_Brownlee_cropped.jpg?width=100" 
                    alt="Marques Brownlee" 
                    className="channel-logo-img" 
                  />
                </div>
                <div>
                  <h2 style={{ margin: "0 0 4px 0", fontSize: "1.5rem" }}>Marques Brownlee</h2>
                  <p className="channel-subtitle">YouTube Channel</p>
                  <div className="channel-stats">
                    <div className="stat-box"><div className="stat-value">20.8M</div><div className="stat-label">Subscribers</div></div>
                    <div className="stat-box"><div className="stat-value">1</div><div className="stat-label">Videos Analyzed</div></div>
                    <div className="stat-box"><div className="stat-value">Mar 21, 2008</div><div className="stat-label">Created</div></div>
                  </div>
                </div>
              </div>
            </div>

            {/* 2. AI Creator Summary */}
            <div className="creator-summary-card">
              <div className="creator-summary-header">
                <div className="creator-summary-title-row">
                  <span className="creator-summary-icon">◆</span>
                  <h3 style={{ margin: 0 }}>AI Creator Insights</h3>
                </div>
                <button className="creator-summary-refresh">↻</button>
              </div>
              <p className="creator-summary-text">The creator consistently evaluates smartphones with a focus on design aesthetics, performance smoothness, and camera capabilities. Their reviews highlight sleek, minimalist builds and buttery-smooth operation while noting shortcomings in imaging quality. The tone remains objective and moderately upbeat, praising style and speed but candidly pointing out average cameras and the brand's reluctance to push flagship specs.</p>
              <div className="creator-summary-themes">
                <span className="creator-summary-theme-tag">Design & Aesthetics</span>
                <span className="creator-summary-theme-tag">Performance & Smoothness</span>
                <span className="creator-summary-theme-tag">Camera Limitations</span>
              </div>
              <div className="creator-summary-meta">
                <span className="creator-summary-timestamp">Updated 4/20/2026</span>
                <button className="creator-summary-sources-btn">See Sources (1)</button>
              </div>
            </div>

            {/* 3. Risk Assessment */}
            <div className="risk-card">
              <div className="risk-header">
                <div>
                  <h3 style={{ margin: 0 }}>Risk Assessment</h3>
                  <p className="risk-verdict-text" style={{ color: "#8b949e", textTransform: "uppercase", fontSize: "0.8rem", letterSpacing: "0.5px", marginTop: "4px" }}>
                    ELEVATED RISK — Caution advised, review risk factors
                  </p>
                </div>
                <div className="risk-score medium" style={{ fontSize: "2.5rem", color: "#eab308" }}>58/100</div>
              </div>
              <div className="risk-bar">
                <div className="risk-fill" style={{ width: "58%", background: "linear-gradient(90deg, #22c55e, #eab308, #ef4444)" }} />
              </div>
              <div className="risk-factors-preview">
                <span className="risk-factor-pill high">🔴 Content Polarization</span>
                <span className="risk-factor-pill medium">🟡 Negative Content Skew</span>
              </div>
            </div>

            {/* 4. Claims Analysis */}
            <div className="claims-card">
              <div className="claims-header">
                <div>
                  <h3 style={{ margin: 0 }}>Claims Analysis</h3>
                  <p style={{ margin: 0, color: "var(--text-3)", fontSize: "0.9rem" }}>Extracted factual statements</p>
                </div>
                <div className="claims-total">7<span>Total Claims</span></div>
              </div>
              
              <div className="claim-item">
                <p className="claim-text">"These are good phones."</p>
                <div className="claim-meta">
                  <span style={{ color: "var(--text-3)" }}>Nothing Phone 4A/Pro Review: I Have a Theory</span>
                </div>
                <div className="claim-badges">
                  <span className="badge sentiment-positive">Positive</span>
                  <span className="badge toxicity-low">Toxicity: Low</span>
                </div>
                <div className="claim-narrative-tags">
                  <span className="narrative-tag">Nothing Too Fancy: Sleek Design & Smooth Performance, but Average Cameras</span>
                </div>
              </div>
              
              <div className="claim-item">
                <p className="claim-text">"I happen to think they're the two best looking Nothing phones of all time."</p>
                <div className="claim-meta">
                  <span style={{ color: "var(--text-3)" }}>Nothing Phone 4A/Pro Review: I Have a Theory</span>
                </div>
                <div className="claim-badges">
                  <span className="badge sentiment-positive">Positive</span>
                  <span className="badge toxicity-low">Toxicity: Low</span>
                </div>
                <div className="claim-narrative-tags">
                  <span className="narrative-tag">Nothing Too Fancy: Sleek Design & Smooth Performance, but Average Cameras</span>
                </div>
              </div>
            </div>

            {/* 5. Narrative Mapping */}
            <div className="narratives-card">
              <div className="narratives-header">
                <div>
                  <h3 style={{ margin: 0 }}>Narrative Mapping</h3>
                  <p style={{ margin: 0, color: "var(--text-3)", fontSize: "0.9rem" }}>High-level themes across claims</p>
                </div>
                <div className="narratives-total">1<span>Active Narratives</span></div>
              </div>
              <div className="narrative-item">
                <div className="narrative-header-row">
                  <h4 style={{ margin: 0 }}>Nothing Too Fancy: Sleek Design & Smooth Performance, but Average Cameras</h4>
                  <div className="narrative-badge high">High</div>
                </div>
                <p className="narrative-description">These phones are undeniably good, boasting the best-looking Nothing designs and buttery-smooth, snappy performance, yet their cameras remain average and the brand isn't pursuing a high-end flagship with top-tier specs.</p>
                <div className="narrative-meta">7 claims · 1 video</div>
                <div className="prominence-bar">
                  <div className="prominence-fill" style={{ width: `95%` }} />
                </div>
              </div>
            </div>

            {/* 6. Trend Detection */}
            <div className="narratives-card">
              <div className="narratives-header">
                <div>
                  <h3 style={{ margin: 0 }}>Trend Detection</h3>
                  <p style={{ margin: 0, color: "var(--text-3)", fontSize: "0.9rem" }}>Temporal discussion intensity</p>
                </div>
              </div>
              <div style={{ height: 260, width: "100%", marginTop: "16px" }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={[{ date: "Mar 18, 2026", mentions: 7 }]}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                    <XAxis dataKey="date" stroke="#9ca3af" tick={{ fontSize: 12 }} />
                    <YAxis stroke="#9ca3af" domain={[0, 8]} allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#1f2937', borderColor: '#374151', color: '#f3f4f6', borderRadius: "8px" }} />
                    <Line type="monotone" dataKey="mentions" stroke="#8b5cf6" strokeWidth={3} dot={{ r: 5, fill: "#1f2937", stroke: "#8b5cf6", strokeWidth: 2 }} activeDot={{ r: 7 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* 7. Audience Insights */}
            <div className="claims-card">
              <div className="claims-header">
                <div>
                  <h3 style={{ margin: 0 }}>Audience Insights</h3>
                  <p style={{ margin: 0, color: "var(--text-3)", fontSize: "0.9rem" }}>Top comments and sentiment from viewers</p>
                </div>
                <div className="claims-total">50<span>Comments</span></div>
              </div>
              <div className="cmt-video-group">
                <div className="cmt-video-label">
                  <span className="cmt-video-title">Nothing Phone 4A/Pro Review: I Have a Theory</span>
                  <span className="cmt-video-views">2.16M views</span>
                </div>
                <div className="cmt-panel">
                  <button className="cmt-toggle">
                    <div className="cmt-toggle-left">
                      <span className="cmt-toggle-icon">💬</span>
                      <span className="cmt-toggle-label">
                        Audience Comments
                        <span className="cmt-toggle-count">50</span>
                      </span>
                    </div>
                    <svg className="cmt-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <polyline points="6 9 12 15 18 9" />
                    </svg>
                  </button>
                </div>
              </div>
            </div>

          </div>
        </div>
        {/* Mock data ends here */}

      </div>
  );
}

function ClaimsHeroSection() {
  const mockClaims = [
    { id: 1, video: "Best Budget GPUs of 2026", claim: "The RTX 4060 remains the best bang-for-buck GPU you can buy under $300 right now.", sentiment: "positive", sentLabel: "Positive", tox: "low", toxLabel: "Low", status: "Pending", date: "Mar 15, 2026" },
    { id: 2, video: "Best Budget GPUs of 2026", claim: "AMD drivers have improved massively but Nvidia still has the edge in ray tracing performance.", sentiment: "mixed", sentLabel: "Mixed", tox: "low", toxLabel: "Low", status: "Pending", date: "Mar 15, 2026" },
    { id: 3, video: "Is PCIe 5.0 Worth It in 2026?", claim: "PCIe 5.0 SSDs offer real-world gains only for professional workloads — gamers will not notice a difference.", sentiment: "mixed", sentLabel: "Mixed", tox: "low", toxLabel: "Low", status: "Under Review", date: "Feb 4, 2026" },
  ];
  return (
    <div className="hero-info">
      <p className="powered-text">AI-powered extraction of factual statements, opinions, and risk signals</p>
      <div className="hero-diamond">⚠</div>
      <h2 className="hero-title">Claims Database</h2>
      <p className="hero-subtext">Enter a YouTube channel name to surface every claim made across its videos — sortable by sentiment, toxicity, and date.</p>
      <div className="features-grid">
        <div className="feature-card">
          <div className="feature-icon warning">📋</div>
          <h3>Factual Claims</h3>
          <p>Extract specific statements and assertions made across all videos</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon trend">💬</div>
          <h3>Opinion Detection</h3>
          <p>Distinguish subjective opinions from objective claims automatically</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon chart">☣</div>
          <h3>Toxicity Scoring</h3>
          <p>Flag high-risk content with per-claim toxicity and sentiment scores</p>
        </div>
      </div>

      {/* Mock result preview */}
      <div className="nar-preview-section">
        <p className="nar-preview-label">WHAT RESULTS LOOK LIKE</p>
        <div className="mock-channel-card">
          <div className="mock-avatar">T</div>
          <div>
            <div className="mock-channel-name">TechyExpert</div>
            <div className="mock-channel-sub">2.4M subscribers</div>
          </div>
        </div>
        <div className="mock-table-wrapper">
          <table className="claims-table">
            <thead>
              <tr>
                <th>CLAIM ID</th>
                <th>VIDEO</th>
                <th>CLAIM TEXT</th>
                <th>SENTIMENT</th>
                <th>TOXICITY</th>
              </tr>
            </thead>
            <tbody>
              {mockClaims.map(row => (
                <tr key={row.id}>
                  <td className="mono-cell">#{row.id}</td>
                  <td className="truncate-cell">{row.video}</td>
                  <td className="claim-cell">{row.claim}</td>
                  <td><span className={`badge sentiment-${row.sentiment}`}>{row.sentLabel}</span></td>
                  <td><span className={`badge toxicity-${row.tox}`}>{row.toxLabel}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function SentimentHeroSection() {
  const mockTopClaims = [
    { rank: 1, text: "DDR5 RAM is now the obvious choice for any new build.", count: 3, sentiment: "positive", sentLabel: "Positive", sentEmoji: "😊", narrative: "Memory Technology Shifts in PC Building" },
    { rank: 2, text: "The new Noctua cooler is overkill for most builds, but nothing else comes close in silence.", count: 2, sentiment: "neutral", sentLabel: "Neutral", sentEmoji: "😶", narrative: "PC Cooling Value Proposition" },
  ];
  return (
    <div className="hero-info">
      <p className="powered-text">Deep audience analysis across comments, claims, and narrative arcs</p>
      <div className="hero-diamond">🎯</div>
      <h2 className="hero-title">Video Claims & Sentiment Analysis</h2>
      <p className="hero-subtext">Enter a YouTube channel name to analyze how audiences respond — claim by claim, video by video.</p>
      <div className="features-grid">
        <div className="feature-card">
          <div className="feature-icon warning">💬</div>
          <h3>Comment Sentiment</h3>
          <p>LLM-scored audience reactions across top comments per video</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon trend">📊</div>
          <h3>Per-Video Aggregates</h3>
          <p>Rolled-up positive, neutral, and negative scores for every video</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon chart">📈</div>
          <h3>Narrative Tracking</h3>
          <p>See how claims cluster into narratives and develop over time</p>
        </div>
      </div>

      {/* Mock result preview */}
      <div className="nar-preview-section">
        <p className="nar-preview-label">WHAT RESULTS LOOK LIKE</p>

        {/* Mock channel card */}
        <div className="mock-channel-card">
          <div className="mock-avatar">T</div>
          <div>
            <div className="mock-channel-name">TechyExpert</div>
            <div className="mock-channel-sub">2.4M subscribers · 8 videos analyzed</div>
          </div>
        </div>

        {/* Sentiment distribution + claims overview side-by-side */}
        <div className="mock-sent-row">
          <div className="mock-sent-dist-card sa-card sa-pie-card" style={{marginBottom:0}}>
            <h3>Sentiment Distribution</h3>
            <p className="sa-card-sub">Overall sentiment across 42 claims</p>
            <div className="sa-pie-wrap">
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie
                    data={[
                      { name: "Positive", value: 25, color: "#16a34a" },
                      { name: "Mixed",    value: 4,  color: "#d97706" },
                      { name: "Neutral",  value: 8,  color: "#6b7280" },
                      { name: "Negative", value: 5,  color: "#dc2626" },
                    ]}
                    cx="50%" cy="50%"
                    innerRadius={55} outerRadius={90}
                    paddingAngle={3} dataKey="value"
                  >
                    {[
                      { name: "Positive", value: 25, color: "#16a34a" },
                      { name: "Mixed",    value: 4,  color: "#d97706" },
                      { name: "Neutral",  value: 8,  color: "#6b7280" },
                      { name: "Negative", value: 5,  color: "#dc2626" },
                    ].map((entry, i) => <Cell key={i} fill={entry.color} />)}
                  </Pie>
                  <Tooltip formatter={(val, name) => [`${val} claims`, name]} />
                </PieChart>
              </ResponsiveContainer>
              <div className="sa-pie-legend">
                {[
                  { name: "Positive", value: 25, color: "#16a34a" },
                  { name: "Mixed",    value: 4,  color: "#d97706" },
                  { name: "Neutral",  value: 8,  color: "#6b7280" },
                  { name: "Negative", value: 5,  color: "#dc2626" },
                ].map(d => (
                  <div key={d.name} className="sa-legend-item">
                    <span className="sa-legend-dot" style={{ background: d.color }} />
                    <span>{d.name}</span>
                    <strong>{d.value}</strong>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="mock-claims-overview-card sa-card" style={{marginBottom:0}}>
            <h3>Claims Overview</h3>
            <p className="sa-card-sub">Key metrics from analyzed content</p>
            <div className="mock-overview-grid">
              {[["42","TOTAL CLAIMS"],["38","UNIQUE CLAIMS"],["6","NARRATIVES"],["8","VIDEOS"],["250","COMMENTS"],["1","🚩 FLAGGED VIDEOS"]].map(([val,lbl]) => (
                <div key={lbl} className="mock-overview-cell">
                  <div className="mock-overview-val">{val}</div>
                  <div className="mock-overview-lbl">{lbl}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Most discussed claims */}
        <div className="mock-top-claims-card">
          <div className="mock-top-claims-header">
            <div>
              <div className="mock-sent-dist-title">Most Discussed Claims</div>
              <div className="mock-sent-dist-sub">Claims ranked by frequency across videos</div>
            </div>
            <div style={{textAlign:"right"}}>
              <div style={{fontSize:"1.5rem",fontWeight:800,color:"var(--text)"}}>38</div>
              <div style={{fontSize:"0.72rem",color:"var(--text-3)"}}>Unique Claims</div>
            </div>
          </div>
          {mockTopClaims.map(row => (
            <div key={row.rank} className="mock-claim-row">
              <div className={`mock-claim-rank${row.rank === 1 ? " active" : ""}`}>#{row.rank}</div>
              <div className="mock-claim-body">
                <div className="mock-claim-text">"{row.text}"</div>
                <div className="mock-claim-meta">
                  <span className="mock-mention-tag">{row.count}× mentioned</span>
                  <span className={`sentiment ${row.sentiment}`}>{row.sentEmoji} {row.sentLabel}</span>
                  <span className="narrative-tag">{row.narrative}</span>
                </div>
              </div>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{flexShrink:0,opacity:0.4}}>
                <polyline points="6 9 12 15 18 9"/>
              </svg>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function StatBox({ label, value }) {
  return <div className="stat-box"><div className="stat-value">{value}</div><div className="stat-label">{label}</div></div>;
}

function ClaimItem({ claim }) {
  const sent = sentimentInfo(claim.sentiment);
  const tox = toxicityInfo(claim.toxicity);
  return (
      <div className="claim-item">
        <p className="claim-text">"{claim.claim_text}"</p>
        <div className="claim-meta">
          {claim.video_title && <span>{claim.video_title}</span>}
          {claim.created_at && <><span> · </span><span>{formatDate(claim.created_at)}</span></>}
        </div>
        <div className="claim-badges">
          <span className={`sentiment ${sent.cls}`}>{sent.label}</span>
          <span className={`verification ${tox.cls}`}>Toxicity: {tox.label}</span>
        </div>
        {claim.narratives && claim.narratives.length > 0 && (
            <div className="claim-narrative-tags">
              {claim.narratives.map((n) => <span key={n.id} className="narrative-tag">{stripMarkdown(n.narrative_label)}</span>)}
            </div>
        )}
      </div>
  );
}

function NarrativeItem({ narrative }) {
  const prominence = Math.min(100, (narrative.claimCount || 0) * 25);
  const level = prominence >= 60 ? "High" : prominence >= 30 ? "Medium" : "Low";
  return (
      <div className="narrative-item">
        <div className="narrative-header-row">
          <h4>{stripMarkdown(narrative.narrative_label)}</h4>
          <div className={`narrative-badge ${level.toLowerCase()}`}>{level}</div>
        </div>
        <p className="narrative-description">{narrative.description || "No description available."}</p>
        <div className="narrative-meta">
          {narrative.claimCount} claim{narrative.claimCount !== 1 ? "s" : ""} · {narrative.videoCount} video{narrative.videoCount !== 1 ? "s" : ""}
        </div>
        <div className="prominence-bar">
          <div className="prominence-fill" style={{ width: `${prominence}%` }} />
        </div>
      </div>
  );
}

/* ================================================================
   COMMENT COMPONENTS
   ================================================================ */

/**
 * Collapsible comment panel — shows top comments for a video with sentiment indicators.
 * Designed to be nested inside video cards without cluttering the layout.
 */
function CommentPanel({ comments, commentSentiment }) {
  const [isOpen, setIsOpen] = useState(false);

  if (!comments || comments.length === 0) return null;

  const flaggedCount = comments.filter(c => c.brand_safety_flag).length;

  return (
      <div className="cmt-panel">
        <button className="cmt-toggle" onClick={() => setIsOpen(!isOpen)}>
          <div className="cmt-toggle-left">
            <span className="cmt-toggle-icon">💬</span>
            <span className="cmt-toggle-label">
            Audience Comments
            <span className="cmt-toggle-count">{comments.length}</span>
          </span>
            {flaggedCount > 0 && (
                <span className="cmt-flag-badge">🚩 {flaggedCount} flagged</span>
            )}
          </div>
          {commentSentiment && (
              <CommentSentimentMini data={commentSentiment} />
          )}
          <svg className={`cmt-chevron ${isOpen ? "open" : ""}`} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </button>

        {isOpen && (
            <div className="cmt-body">
              {/* Aggregate sentiment bar if available */}
              {commentSentiment && (
                  <CommentSentimentBar data={commentSentiment} />
              )}

              {/* Comment list */}
              <div className="cmt-list">
                {comments.map((c, i) => (
                    <CommentBubble key={i} comment={c} />
                ))}
              </div>
            </div>
        )}
      </div>
  );
}

/** Mini sentiment indicator shown in the collapsed comment toggle */
function CommentSentimentMini({ data }) {
  if (!data || !data.analyzed_comments) return null;

  const mainLabel =
      data.positive_pct >= data.negative_pct && data.positive_pct >= data.neutral_pct ? "positive"
          : data.negative_pct >= data.positive_pct && data.negative_pct >= data.neutral_pct ? "negative"
              : "neutral";

  const emoji = mainLabel === "positive" ? "😊" : mainLabel === "negative" ? "😟" : "😐";

  return (
      <span className={`cmt-mini-sent ${mainLabel}`}>
      {emoji} {Math.round(data.positive_pct)}% positive
    </span>
  );
}

/** Expanded sentiment breakdown bar with distribution */
function CommentSentimentBar({ data }) {
  const total = data.analyzed_comments || 0;
  if (total === 0) return null;

  const segments = [
    { label: "Positive", pct: data.positive_pct || 0, cls: "positive" },
    { label: "Neutral", pct: data.neutral_pct || 0, cls: "neutral" },
    { label: "Mixed", pct: data.mixed_pct || 0, cls: "mixed" },
    { label: "Negative", pct: data.negative_pct || 0, cls: "negative" },
  ].filter(s => s.pct > 0);

  return (
      <div className="cmt-sent-bar-section">
        <div className="cmt-sent-bar-header">
          <span className="cmt-sent-bar-title">Comment Sentiment</span>
          <span className="cmt-sent-bar-analyzed">{total} analyzed</span>
        </div>

        {/* Stacked bar */}
        <div className="cmt-sent-stacked">
          {segments.map(s => (
              <div
                  key={s.cls}
                  className={`cmt-sent-segment ${s.cls}`}
                  style={{ width: `${s.pct}%` }}
                  title={`${s.label}: ${Math.round(s.pct)}%`}
              />
          ))}
        </div>

        {/* Legend */}
        <div className="cmt-sent-legend">
          {segments.map(s => (
              <div key={s.cls} className="cmt-sent-legend-item">
                <span className={`cmt-sent-dot ${s.cls}`} />
                <span>{s.label}</span>
                <strong>{Math.round(s.pct)}%</strong>
              </div>
          ))}
        </div>

        {/* Toxicity & brand safety row */}
        <div className="cmt-sent-metrics">
          {data.avg_toxicity != null && (
              <div className="cmt-metric">
                <span className="cmt-metric-label">Avg Toxicity</span>
                <div className="cmt-metric-bar">
                  <div className={`cmt-metric-fill ${data.avg_toxicity > 0.3 ? "warn" : "safe"}`} style={{ width: `${clamp(data.avg_toxicity * 100)}%` }} />
                </div>
                <span className="cmt-metric-val">{(data.avg_toxicity * 100).toFixed(0)}%</span>
              </div>
          )}
          {data.brand_safety_flags > 0 && (
              <div className="cmt-metric">
                <span className="cmt-metric-label">🚩 Brand Safety Flags</span>
                <strong className="cmt-metric-flag-count">{data.brand_safety_flags}</strong>
              </div>
          )}
        </div>
      </div>
  );
}

/** Individual comment bubble */
function CommentBubble({ comment }) {
  const sent = comment.sentiment_label;
  const sentCls = sent === "positive" ? "positive" : sent === "negative" ? "negative" : sent === "mixed" ? "mixed" : "neutral";
  const sentEmoji = sentCls === "positive" ? "😊" : sentCls === "negative" ? "😟" : sentCls === "mixed" ? "😐" : "😶";

  return (
      <div className={`cmt-bubble ${comment.brand_safety_flag ? "flagged" : ""}`}>
        <div className="cmt-bubble-header">
          <span className="cmt-author">{comment.author_name || "Anonymous"}</span>
          <div className="cmt-bubble-right">
            {comment.like_count > 0 && (
                <span className="cmt-likes">👍 {compactNumber(comment.like_count)}</span>
            )}
            {sent && (
                <span className={`cmt-sent-pill ${sentCls}`}>{sentEmoji} {sent}</span>
            )}
          </div>
        </div>
        <p className="cmt-text">{comment.comment_text}</p>
        {comment.brand_safety_flag === 1 && (
            <span className="cmt-flag-tag">🚩 Brand safety concern</span>
        )}
        {comment.toxicity_score != null && comment.toxicity_score > 0.3 && (
            <div className="cmt-tox-bar">
              <span className="cmt-tox-label">Toxicity</span>
              <div className="cmt-tox-track">
                <div className="cmt-tox-fill" style={{ width: `${clamp(comment.toxicity_score * 100)}%` }} />
              </div>
              <span className="cmt-tox-val">{(comment.toxicity_score * 100).toFixed(0)}%</span>
            </div>
        )}
      </div>
  );
}

/* ================================================================
   AUTH MODAL
   ================================================================ */
function AuthModal({ onClose, onSuccess }) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login"); // "login" or "register"
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (!username.trim() || !password) {
      setError("Username and password are required");
      return;
    }

    if (mode === "register") {
      if (username.trim().length < 3) {
        setError("Username must be at least 3 characters");
        return;
      }
      if (password.length < 6) {
        setError("Password must be at least 6 characters");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match");
        return;
      }
    }

    setLoading(true);

    try {
      if (mode === "login") {
        await login(username.trim(), password);
      } else {
        await register(username.trim(), password);
      }
      onSuccess();
    } catch (err) {
      if (err.status === 401) {
        setError("Invalid username or password");
      } else if (err.status === 409) {
        setError("Username already taken");
      } else if (err.message) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const switchMode = () => {
    setMode(mode === "login" ? "register" : "login");
    setError(null);
    setPassword("");
    setConfirmPassword("");
  };

  return (
      <div className="auth-modal-overlay" onClick={onClose}>
        <div className="auth-modal" onClick={(e) => e.stopPropagation()}>
          <button className="auth-modal-close" onClick={onClose}>×</button>
          
          <div className="auth-modal-header">
            <span className="auth-modal-icon">◆</span>
            <h2>{mode === "login" ? "Welcome Back" : "Create Account"}</h2>
            <p>{mode === "login" ? "Sign in to your BRANDSAFE account" : "Join the YouTube Intelligence Platform"}</p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit}>
            {error && (
                <div className="auth-error">
                  <span>⚠</span> {error}
                </div>
            )}

            <div className="auth-field">
              <label htmlFor="auth-username">Username</label>
              <input
                  id="auth-username"
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter your username"
                  disabled={loading}
                  autoComplete="username"
              />
            </div>

            <div className="auth-field">
              <label htmlFor="auth-password">Password</label>
              <input
                  id="auth-password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  disabled={loading}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
              />
            </div>

            {mode === "register" && (
                <div className="auth-field">
                  <label htmlFor="auth-confirm-password">Confirm Password</label>
                  <input
                      id="auth-confirm-password"
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Confirm your password"
                      disabled={loading}
                      autoComplete="new-password"
                  />
                </div>
            )}

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
            </button>
          </form>

          <div className="auth-switch">
            {mode === "login" ? (
                <>Don't have an account? <button onClick={switchMode}>Sign up</button></>
            ) : (
                <>Already have an account? <button onClick={switchMode}>Sign in</button></>
            )}
          </div>
        </div>
      </div>
  );
}
/* ================================================================
   BRAND SAFETY HERO SECTION (MOCK PREVIEW)
   ================================================================ */
function BrandSafetyHeroSection() {
  return (
    <div className="hero-info" style={{ marginTop: "2rem" }}>
      <p className="powered-text">Granular risk profiling powered by semantic narrative and comment analysis</p>
      <div className="hero-diamond">🛡</div>
      <h2 className="hero-title">Brand Safety Report</h2>
      <p className="hero-subtext">Enter a YouTube channel name to instantly generate an advertiser-grade safety report. We map content against key risk vectors to protect your brand.</p>
      
      <div className="features-grid">
        <div className="feature-card">
          <div className="feature-icon warning">⚖</div>
          <h3>Controversy Index</h3>
          <p>Detect polarizing stances and high-variance sentiment</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon trend">👥</div>
          <h3>Audience Health</h3>
          <p>Score viewer toxicity and brand-safety flag rates</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon chart">🎯</div>
          <h3>Advertiser Suitability</h3>
          <p>Match creator risk profiles to specific industry tolerances</p>
        </div>
      </div>

      {/* Mock result preview for Brand Safety matching the actual UI */}
      <div className="nar-preview-section" style={{ marginTop: "3rem" }}>
        <p className="nar-preview-label">WHAT RESULTS LOOK LIKE</p>

        <div className="bs-report" style={{ marginTop: "16px", pointerEvents: "none", opacity: 0.95 }}>

          {/* Mock Channel Header */}
          <div className="channel-card compact" style={{ background: "var(--bg-2)", border: "1px solid var(--border)", padding: "16px", borderRadius: "12px", marginBottom: "16px" }}>
            <div className="channel-left">
              <img 
                src="https://en.wikipedia.org/wiki/Special:FilePath/Marques_Brownlee_cropped.jpg?width=100" 
                alt="Marques Brownlee" 
                style={{ width: "48px", height: "48px", borderRadius: "50%", objectFit: "cover" }} 
              />
              <div>
                <h3 style={{ margin: 0, fontSize: "1.2rem" }}>Marques Brownlee</h3>
                <p className="channel-subtitle" style={{ margin: 0, color: "var(--text-3)", fontSize: "0.9rem" }}>20.8M subscribers</p>
              </div>
            </div>
          </div>

          {/* Mock Composite Score */}
          <div className="bs-hero-card" style={{ borderColor: "#f97316", marginBottom: "16px", background: "var(--bg-2)" }}>
            <div className="bs-hero-top">
              <div className="bs-hero-score-wrap">
                <div className="bs-hero-score" style={{ color: "#f97316", fontSize: "3rem" }}>58</div>
                <span className="bs-hero-of">/100 risk</span>
              </div>
              <div className="bs-hero-verdict">
                <span className="bs-hero-verdict-text" style={{ color: "#f97316", fontWeight: "bold", fontSize: "1.1rem" }}>ELEVATED RISK — Caution advised, review risk factors</span>
                <p className="bs-hero-sub" style={{ color: "var(--text-3)" }}>Based on 7 claims across content and audience analysis</p>
              </div>
            </div>
            <div className="bs-hero-bar" style={{ marginTop: "16px" }}>
              <div className="bs-hero-bar-track" style={{ background: "var(--bg-3)", height: "8px", borderRadius: "4px", position: "relative" }}>
                <div className="bs-hero-bar-fill" style={{ width: `58%`, background: "#f97316", height: "100%", borderRadius: "4px" }} />
              </div>
              <div className="bs-hero-bar-labels" style={{ display: "flex", justifyContent: "space-between", fontSize: "0.7rem", color: "var(--text-3)", marginTop: "8px" }}>
                <span>Safe</span><span>Moderate</span><span>Elevated</span><span>High Risk</span>
              </div>
            </div>
          </div>

          {/* Mock 4-Metric Grid */}
          <div className="bs-metrics-grid" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px", marginBottom: "16px" }}>
            
            <div className="bs-metric-card" style={{ background: "var(--bg-2)", padding: "20px", borderRadius: "12px", border: "1px solid var(--border)" }}>
              <div className="bs-mc-header" style={{ display: "flex", justifyContent: "space-between", marginBottom: "12px" }}>
                <h4 className="bs-mc-title" style={{ margin: 0 }}>Controversy Index</h4>
                <span className="bs-mc-label" style={{ color: "#ef4444", fontSize: "0.75rem", fontWeight: "bold" }}>HIGH</span>
              </div>
              <div className="bs-mc-score-row" style={{ display: "flex", alignItems: "baseline", gap: "4px", marginBottom: "12px" }}>
                <span className="bs-mc-score" style={{ color: "#ef4444", fontSize: "2rem", fontWeight: "bold" }}>100</span>
                <span className="bs-mc-of" style={{ color: "var(--text-3)", fontSize: "0.9rem" }}>/100</span>
              </div>
              <div className="bs-mc-bar" style={{ height: "4px", background: "var(--bg-3)", borderRadius: "2px", overflow: "hidden", marginBottom: "16px" }}>
                <div className="bs-mc-bar-fill" style={{ width: `100%`, background: "#ef4444", height: "100%" }} />
              </div>
              <p className="bs-mc-desc" style={{ fontSize: "0.85rem", color: "var(--text-2)", margin: "0 0 8px 0" }}>Measures sentiment polarization — high scores mean the creator takes strongly opposing stances that attract controversy.</p>
              <span className="bs-mc-detail" style={{ fontSize: "0.75rem", color: "var(--text-3)" }}>Sentiment σ: 0.4435</span>
            </div>

            <div className="bs-metric-card" style={{ background: "var(--bg-2)", padding: "20px", borderRadius: "12px", border: "1px solid var(--border)" }}>
              <div className="bs-mc-header" style={{ display: "flex", justifyContent: "space-between", marginBottom: "12px" }}>
                <h4 className="bs-mc-title" style={{ margin: 0 }}>Audience Health</h4>
                <span className="bs-mc-label" style={{ color: "#6b7280", fontSize: "0.75rem", fontWeight: "bold", textAlign: "right" }}>NO COMMENT DATA</span>
              </div>
              <div className="bs-mc-score-row" style={{ display: "flex", alignItems: "baseline", gap: "4px", marginBottom: "12px" }}>
                <span className="bs-mc-score" style={{ color: "#6b7280", fontSize: "2rem", fontWeight: "bold" }}>—</span>
                <span className="bs-mc-of" style={{ color: "var(--text-3)", fontSize: "0.9rem" }}>/100</span>
              </div>
              <div className="bs-mc-bar" style={{ height: "4px", background: "var(--bg-3)", borderRadius: "2px", overflow: "hidden", marginBottom: "16px" }}>
                <div className="bs-mc-bar-fill" style={{ width: `0%`, background: "#6b7280", height: "100%" }} />
              </div>
              <p className="bs-mc-desc" style={{ fontSize: "0.85rem", color: "var(--text-2)", margin: "0 0 8px 0" }}>How safe and engaged is the creator's audience, based on comment toxicity, sentiment, and brand safety flags.</p>
              <span className="bs-mc-detail" style={{ fontSize: "0.75rem", color: "var(--text-3)" }}>No comment data</span>
            </div>

            <div className="bs-metric-card" style={{ background: "var(--bg-2)", padding: "20px", borderRadius: "12px", border: "1px solid var(--border)" }}>
              <div className="bs-mc-header" style={{ display: "flex", justifyContent: "space-between", marginBottom: "12px" }}>
                <h4 className="bs-mc-title" style={{ margin: 0 }}>Content Consistency</h4>
                <span className="bs-mc-label" style={{ color: "#ef4444", fontSize: "0.75rem", fontWeight: "bold" }}>UNPREDICTABLE</span>
              </div>
              <div className="bs-mc-score-row" style={{ display: "flex", alignItems: "baseline", gap: "4px", marginBottom: "12px" }}>
                <span className="bs-mc-score" style={{ color: "#ef4444", fontSize: "2rem", fontWeight: "bold" }}>0</span>
                <span className="bs-mc-of" style={{ color: "var(--text-3)", fontSize: "0.9rem" }}>/100</span>
              </div>
              <div className="bs-mc-bar" style={{ height: "4px", background: "var(--bg-3)", borderRadius: "2px", overflow: "hidden", marginBottom: "16px" }}>
                <div className="bs-mc-bar-fill" style={{ width: `100%`, background: "#ef4444", height: "100%" }} />
              </div>
              <p className="bs-mc-desc" style={{ fontSize: "0.85rem", color: "var(--text-2)", margin: "0 0 8px 0" }}>How predictable is the creator's content stance. Unpredictable creators pose higher sponsorship risk.</p>
              <span className="bs-mc-detail" style={{ fontSize: "0.75rem", color: "var(--text-3)" }}>Sentiment IQR: 0.85</span>
            </div>

            <div className="bs-metric-card" style={{ background: "var(--bg-2)", padding: "20px", borderRadius: "12px", border: "1px solid var(--border)" }}>
              <div className="bs-mc-header" style={{ display: "flex", justifyContent: "space-between", marginBottom: "12px" }}>
                <h4 className="bs-mc-title" style={{ margin: 0 }}>Toxicity Ceiling</h4>
                <span className="bs-mc-label" style={{ color: "#22c55e", fontSize: "0.75rem", fontWeight: "bold" }}>LOW</span>
              </div>
              <div className="bs-mc-score-row" style={{ display: "flex", alignItems: "baseline", gap: "4px", marginBottom: "12px" }}>
                <span className="bs-mc-score" style={{ color: "#22c55e", fontSize: "2rem", fontWeight: "bold" }}>0</span>
                <span className="bs-mc-of" style={{ color: "var(--text-3)", fontSize: "0.9rem" }}>/100</span>
              </div>
              <div className="bs-mc-bar" style={{ height: "4px", background: "var(--bg-3)", borderRadius: "2px", overflow: "hidden", marginBottom: "16px" }}>
                <div className="bs-mc-bar-fill" style={{ width: `0%`, background: "#22c55e", height: "100%" }} />
              </div>
              <p className="bs-mc-desc" style={{ fontSize: "0.85rem", color: "var(--text-2)", margin: "0 0 8px 0" }}>95th percentile toxicity — the worst-case content a brand might be adjacent to.</p>
              <span className="bs-mc-detail" style={{ fontSize: "0.75rem", color: "var(--text-3)" }}>Average: 0%</span>
            </div>
          </div>

          {/* Mock Risk Factors */}
          <div className="bs-card" style={{ background: "var(--bg-2)", padding: "24px", borderRadius: "12px", border: "1px solid var(--border)", marginBottom: "16px" }}>
            <h3 className="bs-card-title" style={{ margin: "0 0 8px 0", borderBottom: "none" }}>⚠ Risk Factors</h3>
            <p className="bs-card-sub" style={{ color: "var(--text-3)", fontSize: "0.9rem", marginBottom: "20px" }}>Specific, evidence-backed concerns for advertiser review</p>
            
            <div className="bs-risk-factors" style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
              <div className="bs-risk-factor" style={{ background: "var(--bg-1)", padding: "16px", borderRadius: "8px", borderLeft: "4px solid #ef4444" }}>
                <div className="bs-rf-header" style={{ display: "flex", gap: "8px", alignItems: "center", marginBottom: "8px" }}>
                  <span className="bs-rf-severity" style={{ background: "rgba(239, 68, 68, 0.1)", color: "#ef4444", padding: "2px 6px", borderRadius: "4px", fontSize: "0.7rem", fontWeight: "bold" }}>HIGH</span>
                  <span className="bs-rf-category" style={{ fontWeight: "bold" }}>Content Polarization</span>
                </div>
                <p className="bs-rf-desc" style={{ fontSize: "0.9rem", margin: "0 0 12px 0", color: "var(--text-2)" }}>Controversy index of 100/100 — creator takes strongly opposing stances across content</p>
                <div className="bs-rf-evidence" style={{ display: "flex", flexDirection: "column", gap: "6px", borderLeft: "2px solid var(--border)", paddingLeft: "12px" }}>
                  <span className="bs-rf-evidence-item" style={{ fontSize: "0.85rem", fontStyle: "italic", color: "var(--text-3)" }}>"They can't make a competitive super high-end flagship phone right now because they can't."</span>
                  <span className="bs-rf-evidence-item" style={{ fontSize: "0.85rem", fontStyle: "italic", color: "var(--text-3)" }}>"Nothing is clearly not going to do a full-on flagship phone with a Snapdragon 8 Elite Gen 5 and 16 g"</span>
                </div>
              </div>

              <div className="bs-risk-factor" style={{ background: "var(--bg-1)", padding: "16px", borderRadius: "8px", borderLeft: "4px solid #eab308" }}>
                <div className="bs-rf-header" style={{ display: "flex", gap: "8px", alignItems: "center", marginBottom: "8px" }}>
                  <span className="bs-rf-severity" style={{ background: "rgba(234, 179, 8, 0.1)", color: "#eab308", padding: "2px 6px", borderRadius: "4px", fontSize: "0.7rem", fontWeight: "bold" }}>MEDIUM</span>
                  <span className="bs-rf-category" style={{ fontWeight: "bold" }}>Negative Content Skew</span>
                </div>
                <p className="bs-rf-desc" style={{ fontSize: "0.9rem", margin: "0 0 12px 0", color: "var(--text-2)" }}>29% of claims have negative sentiment — content leans critical/negative</p>
                <div className="bs-rf-evidence" style={{ display: "flex", flexDirection: "column", gap: "6px", borderLeft: "2px solid var(--border)", paddingLeft: "12px" }}>
                  <span className="bs-rf-evidence-item" style={{ fontSize: "0.85rem", fontStyle: "italic", color: "var(--text-3)" }}>"They can't make a competitive super high-end flagship phone right now because they can't."</span>
                </div>
              </div>
            </div>
          </div>

          {/* Mock Suitability */}
          <div className="bs-card" style={{ background: "var(--bg-2)", padding: "24px", borderRadius: "12px", border: "1px solid var(--border)", marginBottom: "16px" }}>
            <h3 className="bs-card-title" style={{ margin: "0 0 8px 0", borderBottom: "none" }}>📊 Advertiser Category Suitability</h3>
            <p className="bs-card-sub" style={{ color: "var(--text-3)", fontSize: "0.9rem", marginBottom: "20px" }}>Go/Caution/Avoid verdicts calibrated to each industry's specific risk tolerance</p>
            
            <div className="bs-suit-grid" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(250px, 1fr))", gap: "12px" }}>
              {["Family & Children", "Health & Wellness", "Financial Services", "Luxury & Fashion", "Consumer Electronics", "Gaming & Entertainment", "News & Current Affairs", "Edgy / Direct-to-Consumer"].map(cat => (
                <div key={cat} className="bs-suit-item" style={{ background: "var(--bg-1)", padding: "16px", borderRadius: "8px", border: "1px solid #eab308" }}>
                  <div className="bs-suit-top" style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" }}>
                    <span className="bs-suit-cat" style={{ fontWeight: "bold" }}>{cat}</span>
                  </div>
                  <span className="bs-suit-verdict" style={{ display: "inline-block", background: "rgba(234, 179, 8, 0.1)", color: "#eab308", padding: "2px 6px", borderRadius: "4px", fontSize: "0.75rem", fontWeight: "bold", marginBottom: "8px" }}>CAUTION</span>
                  <p className="bs-suit-reason" style={{ fontSize: "0.8rem", color: "var(--text-3)", margin: 0 }}>controversy (100) exceeds limit</p>
                </div>
              ))}
            </div>
          </div>

          {/* Mock Narrative Risk Breakdown */}
          <div className="bs-card" style={{ background: "var(--bg-2)", padding: "24px", borderRadius: "12px", border: "1px solid var(--border)", marginBottom: "16px" }}>
            <h3 className="bs-card-title" style={{ margin: "0 0 8px 0", borderBottom: "none" }}>🧭 Narrative Risk Breakdown</h3>
            <p className="bs-card-sub" style={{ color: "var(--text-3)", fontSize: "0.9rem", marginBottom: "20px" }}>Per-narrative risk classification with toxicity and sentiment data</p>
            <div className="bs-nar-risks">
              <div className="bs-nar-risk-row" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "16px", background: "var(--bg-1)", borderRadius: "8px", border: "1px solid var(--border)" }}>
                <div className="bs-nar-risk-left" style={{ display: "flex", gap: "12px", alignItems: "center" }}>
                  <span className="bs-nar-risk-level" style={{ color: "#eab308", border: "1px solid #eab308", padding: "2px 8px", borderRadius: "4px", fontSize: "0.75rem", fontWeight: "bold" }}>Moderate</span>
                  <span className="bs-nar-risk-label" style={{ fontWeight: 600 }}>**Nothing Too Fancy: Sleek Design & Smooth Performance, but A...</span>
                </div>
                <div className="bs-nar-risk-right" style={{ display: "flex", gap: "16px", alignItems: "center", fontSize: "0.85rem", color: "var(--text-3)" }}>
                  <span className="bs-nar-risk-stat">Tox: 0%</span>
                  <span className="bs-nar-risk-stat">Sent: 24%</span>
                  <span className="bs-nar-risk-stat">7 claims</span>
                  <svg className="sa-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="6 9 12 15 18 9" /></svg>
                </div>
              </div>
            </div>
          </div>

          {/* Mock Polarizing Claims */}
          <div className="bs-card" style={{ background: "var(--bg-2)", padding: "24px", borderRadius: "12px", border: "1px solid var(--border)", marginBottom: "16px" }}>
            <h3 className="bs-card-title" style={{ margin: "0 0 8px 0", borderBottom: "none" }}>🔥 Most Polarizing Claims</h3>
            <p className="bs-card-sub" style={{ color: "var(--text-3)", fontSize: "0.9rem", marginBottom: "20px" }}>Claims that deviate most from the creator's average sentiment — signals for controversy risk</p>
            <div className="bs-polar-list" style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
              
              <div className="bs-polar-item" style={{ display: "flex", gap: "16px", padding: "16px", background: "var(--bg-1)", borderRadius: "8px", border: "1px solid var(--border)" }}>
                <span className="bs-polar-rank" style={{ color: "var(--text-3)", fontWeight: "bold" }}>#1</span>
                <div className="bs-polar-main">
                  <p className="bs-polar-text" style={{ fontStyle: "italic", margin: "0 0 8px 0" }}>"They can't make a competitive super high-end flagship phone right now because they can't."</p>
                  <div className="bs-polar-meta" style={{ display: "flex", gap: "16px", fontSize: "0.85rem", color: "var(--text-3)" }}>
                    <span className="bs-polar-sent" style={{ color: "#ef4444", fontWeight: "bold" }}>Sentiment: -30%</span>
                    <span className="bs-polar-dev">Deviation: 54%</span>
                    <span className="bs-polar-vid">📺 Nothing Phone 4A/Pro Review: I Have a Theory</span>
                  </div>
                </div>
              </div>

              <div className="bs-polar-item" style={{ display: "flex", gap: "16px", padding: "16px", background: "var(--bg-1)", borderRadius: "8px", border: "1px solid var(--border)" }}>
                <span className="bs-polar-rank" style={{ color: "var(--text-3)", fontWeight: "bold" }}>#2</span>
                <div className="bs-polar-main">
                  <p className="bs-polar-text" style={{ fontStyle: "italic", margin: "0 0 8px 0" }}>"Nothing is clearly not going to do a full-on flagship phone with a Snapdragon 8 Elite Gen 5 and 16 gigs of RAM and a 7,000 mAh silicon carbon battery."</p>
                  <div className="bs-polar-meta" style={{ display: "flex", gap: "16px", fontSize: "0.85rem", color: "var(--text-3)" }}>
                    <span className="bs-polar-sent" style={{ color: "#ef4444", fontWeight: "bold" }}>Sentiment: -30%</span>
                    <span className="bs-polar-dev">Deviation: 54%</span>
                    <span className="bs-polar-vid">📺 Nothing Phone 4A/Pro Review: I Have a Theory</span>
                  </div>
                </div>
              </div>

              <div className="bs-polar-item" style={{ display: "flex", gap: "16px", padding: "16px", background: "var(--bg-1)", borderRadius: "8px", border: "1px solid var(--border)" }}>
                <span className="bs-polar-rank" style={{ color: "var(--text-3)", fontWeight: "bold" }}>#3</span>
                <div className="bs-polar-main">
                  <p className="bs-polar-text" style={{ fontStyle: "italic", margin: "0 0 8px 0" }}>"I happen to think they're the two best looking Nothing phones of all time."</p>
                  <div className="bs-polar-meta" style={{ display: "flex", gap: "16px", fontSize: "0.85rem", color: "var(--text-3)" }}>
                    <span className="bs-polar-sent" style={{ color: "#22c55e", fontWeight: "bold" }}>Sentiment: 70%</span>
                    <span className="bs-polar-dev">Deviation: 46%</span>
                    <span className="bs-polar-vid">📺 Nothing Phone 4A/Pro Review: I Have a Theory</span>
                  </div>
                </div>
              </div>

              <div className="bs-polar-item" style={{ display: "flex", gap: "16px", padding: "16px", background: "var(--bg-1)", borderRadius: "8px", border: "1px solid var(--border)" }}>
                <span className="bs-polar-rank" style={{ color: "var(--text-3)", fontWeight: "bold" }}>#4</span>
                <div className="bs-polar-main">
                  <p className="bs-polar-text" style={{ fontStyle: "italic", margin: "0 0 8px 0" }}>"I don't think anybody should be buying these phones expecting anything other than perfectly average cameras."</p>
                  <div className="bs-polar-meta" style={{ display: "flex", gap: "16px", fontSize: "0.85rem", color: "var(--text-3)" }}>
                    <span className="bs-polar-sent" style={{ color: "#ef4444", fontWeight: "bold" }}>Sentiment: -20%</span>
                    <span className="bs-polar-dev">Deviation: 44%</span>
                    <span className="bs-polar-vid">📺 Nothing Phone 4A/Pro Review: I Have a Theory</span>
                  </div>
                </div>
              </div>

              <div className="bs-polar-item" style={{ display: "flex", gap: "16px", padding: "16px", background: "var(--bg-1)", borderRadius: "8px", border: "1px solid var(--border)" }}>
                <span className="bs-polar-rank" style={{ color: "var(--text-3)", fontWeight: "bold" }}>#5</span>
                <div className="bs-polar-main">
                  <p className="bs-polar-text" style={{ fontStyle: "italic", margin: "0 0 8px 0" }}>"These are good phones."</p>
                  <div className="bs-polar-meta" style={{ display: "flex", gap: "16px", fontSize: "0.85rem", color: "var(--text-3)" }}>
                    <span className="bs-polar-sent" style={{ color: "#22c55e", fontWeight: "bold" }}>Sentiment: 60%</span>
                    <span className="bs-polar-dev">Deviation: 36%</span>
                    <span className="bs-polar-vid">📺 Nothing Phone 4A/Pro Review: I Have a Theory</span>
                  </div>
                </div>
              </div>

            </div>
          </div>

        </div>
      </div>
    </div>
  );
}