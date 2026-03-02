import { useState, useMemo } from "react";
import "./App.css";
import { queryChannel, ApiError } from "./services/api";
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
} from "recharts";

/* ================================================================
   NAV SECTIONS
   ================================================================ */
const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "📊" },
  { id: "claims", label: "Claims", icon: "⚠" },
  { id: "narratives", label: "Narratives", icon: "🧭" },
  { id: "trends", label: "Trends", icon: "📈" },
  { id: "settings", label: "Settings", icon: "⚙" },
];

/* ================================================================
   MAIN APP
   ================================================================ */
export default function App() {
  const [activeSection, setActiveSection] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Shared query state — header search and page search both use this
  const [channelInput, setChannelInput] = useState("");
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

  const renderPage = () => {
    const shared = { channelInput, setChannelInput, result, loading, error, onAnalyze: handleAnalyze };
    switch (activeSection) {
      case "dashboard":
        return <DashboardPage {...shared} />;
      case "claims":
        return <ClaimsPage {...shared} />;
      case "narratives":
        return <PlaceholderPage title="Narrative Mapping" icon="🧭" desc="This section will visualize narrative clusters detected across channel content — grouping related claims into high-level themes with prominence scoring and temporal analysis." />;
      case "trends":
        return <PlaceholderPage title="Trend Detection" icon="📈" desc="This section will show temporal discussion patterns, claim frequency over time, and peak detection across analyzed channels." />;
      case "settings":
        return <PlaceholderPage title="Settings" icon="⚙" desc="Configuration options for API keys, analysis parameters, risk thresholds, and notification preferences." />;
      default:
        return null;
    }
  };

  return (
    <div className="app-shell">
      <Header
        onSearch={handleHeaderSearch}
        loading={loading}
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
      />

      <div className="app-body">
        <Sidebar
          activeSection={activeSection}
          onNavigate={(id) => { setActiveSection(id); setSidebarOpen(false); }}
          isOpen={sidebarOpen}
        />

        {sidebarOpen && <div className="sidebar-overlay" onClick={() => setSidebarOpen(false)} />}

        <main className="main-area">
          <div className="main-content">{renderPage()}</div>
          <Footer />
        </main>
      </div>
    </div>
  );
}

/* ================================================================
   HEADER
   ================================================================ */
function Header({ onSearch, loading, onToggleSidebar }) {
  const [localInput, setLocalInput] = useState("");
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
        <span className="brand-text">YIP</span>
        <span className="brand-sub">YouTube Intelligence Platform</span>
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
        <button className="profile-btn" title="User Profile">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
            <circle cx="12" cy="7" r="4" />
          </svg>
        </button>
      </div>
    </header>
  );
}

/* ================================================================
   SIDEBAR
   ================================================================ */
function Sidebar({ activeSection, onNavigate, isOpen }) {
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
        <div className="sidebar-version">YIP v0.1 · UTD Team 1</div>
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
        <span className="footer-brand">◆ YIP</span>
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
function DashboardPage({ channelInput, setChannelInput, result, loading, error, onAnalyze }) {
  const channel = result?.channel;
  const videos = result?.videos || [];

  const allClaims = useMemo(() => {
    const arr = [];
    for (const v of videos) {
      for (const c of v.claims || []) {
        arr.push({ ...c, video_title: v.title, video_id: v.video_id, published_at: v.published_at });
      }
    }
    return arr;
  }, [videos]);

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

  const riskScore = useMemo(() => {
    if (allClaims.length === 0) return null;
    const avgTox = allClaims.reduce((s, c) => s + (parseFloat(c.toxicity) || 0), 0) / allClaims.length;
    const avgSent = allClaims.reduce((s, c) => s + (parseFloat(c.sentiment) || 0), 0) / allClaims.length;
    return Math.round(clamp(avgTox * 80 + (1 - avgSent) * 20, 0, 100));
  }, [allClaims]);

  const getRiskLevel = () => {
    if (riskScore == null) return "";
    if (riskScore < 40) return "low";
    if (riskScore < 70) return "medium";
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

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingIndicator />}
      {!channel && !loading && !error && <HeroSection />}

      {channel && !loading && (
        <div className="results-container">
          {/* Channel Card */}
          <div className="channel-card">
            <div className="channel-left">
              <div className="channel-logo">{channel.name?.charAt(0).toUpperCase() || "?"}</div>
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

          {/* Risk */}
          {riskScore !== null && (
            <div className="risk-card">
              <div className="risk-header">
                <h3>Risk Assessment</h3>
                <div className={`risk-score ${getRiskLevel()}`}>{riskScore}/100</div>
              </div>
              <div className="risk-bar">
                <div className="risk-fill" style={{ width: `${riskScore}%` }} />
              </div>
            </div>
          )}

          {/* Claims */}
          <div className="claims-card">
            <div className="claims-header">
              <div><h3>Claims Analysis</h3><p>Extracted factual statements</p></div>
              <div className="claims-total">{allClaims.length}<span>Total Claims</span></div>
            </div>
            {allClaims.length === 0
              ? <p className="empty-state">No claims found for this channel.</p>
              : allClaims.map((claim, i) => <ClaimItem key={claim.id || i} claim={claim} />)
            }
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
        </div>
      )}
    </div>
  );
}

/* ================================================================
   CLAIMS TABLE PAGE
   ================================================================ */
function ClaimsPage({ channelInput, setChannelInput, result, loading, error, onAnalyze }) {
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
      <div className="page-intro"><h1>Claims Database</h1><p>Query claims by YouTube channel. Results displayed in a sortable table.</p></div>

      <SearchBar value={channelInput} onChange={setChannelInput} onSubmit={() => onAnalyze(channelInput)} loading={loading} />

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingIndicator />}

      {result && !loading && (
        <>
          {result.channel && (
            <div className="channel-card compact">
              <div className="channel-left">
                <div className="channel-logo small">{result.channel.name?.charAt(0).toUpperCase() || "?"}</div>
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
                    <th onClick={() => handleSort("status")}>Status <SortArrow col="status" /></th>
                    <th onClick={() => handleSort("created_at")}>Date <SortArrow col="created_at" /></th>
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
                        <td><span className={`badge status-${row.status.toLowerCase().replace(/\s/g, "-")}`}>{row.status}</span></td>
                        <td className="date-cell">{formatDate(row.created_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {!result && !loading && !error && (
        <div className="empty-state-box"><span className="empty-icon">🔍</span><p>Enter a channel name or ID above to view claims.</p></div>
      )}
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
      <div className="logo-placeholder" />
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
          {claim.narratives.map((n) => <span key={n.id} className="narrative-tag">{n.narrative_label}</span>)}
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
        <h4>{narrative.narrative_label}</h4>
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
