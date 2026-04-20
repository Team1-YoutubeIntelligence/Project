import { useState, useEffect, useCallback } from "react";
import "./Admin.css";
import {
  login as apiLogin,
  getAuthToken,
  setAuthToken,
  clearAuthToken,
  getAdminPipelineStatus,
  getAdminPendingClaims,
  getAdminPendingNarratives,
  getAdminRecentClaims,
  getAdminCollectionLogs,
  getAdminStats,
  startCollectionJob,
  cancelCollectionJob,
  getCollectionStatus,
} from "./services/api";

/* ================================================================
   ADMIN LOGIN SCREEN
   ================================================================ */
function AdminLogin({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    
    if (!username.trim() || !password.trim()) {
      setError("Please enter both username and password");
      return;
    }

    setLoading(true);
    
    try {
      const response = await apiLogin(username, password);
      if (response.token && response.user) {
        onLogin({ 
          username: response.user.username, 
          id: response.user.id,
          token: response.token
        });
      }
    } catch (err) {
      setError(err.message || "Invalid credentials");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="admin-login-wrapper">
      <div className="admin-login-card">
        <div className="admin-login-header">
          <span className="admin-login-icon">◆</span>
          <h1>BRANDSAFE Admin</h1>
          <p>Data Collection Control Panel</p>
        </div>

        <form className="admin-login-form" onSubmit={handleSubmit}>
          {error && <div className="admin-login-error">{error}</div>}
          
          <div className="admin-input-group">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter username"
              disabled={loading}
              autoFocus
            />
          </div>

          <div className="admin-input-group">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              disabled={loading}
            />
          </div>

          <button type="submit" className="admin-login-btn" disabled={loading}>
            {loading ? <span className="btn-spinner" /> : "Sign In"}
          </button>
        </form>

        <div className="admin-login-footer">
          <span>BRANDSAFE v0.1 · Admin Panel</span>
        </div>
      </div>
    </div>
  );
}

/* ================================================================
   ADMIN DASHBOARD
   ================================================================ */
function AdminDashboard({ user, onLogout }) {
  const [activeTab, setActiveTab] = useState("overview");
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("admin-theme") === "dark");
  const [autoRefresh, setAutoRefresh] = useState(false);
  
  // Data state
  const [pipelineStatus, setPipelineStatus] = useState(null);
  const [pendingClaims, setPendingClaims] = useState([]);
  const [pendingNarratives, setPendingNarratives] = useState([]);
  const [recentClaims, setRecentClaims] = useState([]);
  const [collectionLogs, setCollectionLogs] = useState([]);
  const [stats, setStats] = useState(null);
  const [collectionStatus, setCollectionStatus] = useState({ status: "idle", job: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastRefresh, setLastRefresh] = useState(new Date());

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", darkMode ? "dark" : "light");
    localStorage.setItem("admin-theme", darkMode ? "dark" : "light");
  }, [darkMode]);

  // Fetch all data
  const fetchAllData = useCallback(async () => {
    setLoading(true);
    setError(null);
    
    try {
      const [
        pipelineRes,
        pendingClaimsRes,
        pendingNarrativesRes,
        recentClaimsRes,
        logsRes,
        statsRes,
        collectionStatusRes,
      ] = await Promise.all([
        getAdminPipelineStatus().catch(e => ({ error: e.message })),
        getAdminPendingClaims(50).catch(e => ({ error: e.message })),
        getAdminPendingNarratives(50).catch(e => ({ error: e.message })),
        getAdminRecentClaims(20).catch(e => ({ error: e.message })),
        getAdminCollectionLogs(100).catch(e => ({ error: e.message })),
        getAdminStats().catch(e => ({ error: e.message })),
        getCollectionStatus().catch(e => ({ error: e.message, status: "idle", job: null })),
      ]);
      
      if (pipelineRes.pipeline) setPipelineStatus(pipelineRes.pipeline);
      if (pendingClaimsRes.pending_claims) setPendingClaims(pendingClaimsRes.pending_claims);
      if (pendingNarrativesRes.pending_narratives) setPendingNarratives(pendingNarrativesRes.pending_narratives);
      if (recentClaimsRes.claims) setRecentClaims(recentClaimsRes.claims);
      if (logsRes.logs) setCollectionLogs(logsRes.logs);
      if (!statsRes.error) setStats(statsRes);
      if (!collectionStatusRes.error) setCollectionStatus(collectionStatusRes);
      
      setLastRefresh(new Date());
    } catch (err) {
      setError(err.message || "Failed to fetch data");
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial fetch
  useEffect(() => {
    fetchAllData();
  }, [fetchAllData]);

  // Auto-refresh
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(() => {
      fetchAllData();
    }, 30000);
    return () => clearInterval(interval);
  }, [autoRefresh, fetchAllData]);

  const handleManualRefresh = () => {
    fetchAllData();
  };

  // Default pipeline status if not loaded yet
  const pipeline = pipelineStatus || {
    channels: { processed: 0, pending: 0, failed: 0, total: 0 },
    videos: { processed: 0, pending: 0, failed: 0, total: 0 },
    transcripts: { processed: 0, pending: 0, failed: 0, total: 0 },
    claims: { processed: 0, pending: 0, failed: 0, total: 0 },
    narratives: { processed: 0, pending: 0, failed: 0, total: 0 },
  };

  return (
    <div className="admin-shell" data-theme={darkMode ? "dark" : "light"}>
      {/* Admin Header */}
      <header className="admin-header">
        <div className="admin-header-left">
          <span className="admin-brand-icon">◆</span>
          <span className="admin-brand-text">YIP Admin</span>
          <span className="admin-brand-badge">Control Panel</span>
        </div>

        <nav className="admin-nav">
          <button 
            className={`admin-nav-item ${activeTab === "overview" ? "active" : ""}`}
            onClick={() => setActiveTab("overview")}
          >
            Overview
          </button>
          <button 
            className={`admin-nav-item ${activeTab === "pipeline" ? "active" : ""}`}
            onClick={() => setActiveTab("pipeline")}
          >
            Pipeline
          </button>
          <button 
            className={`admin-nav-item ${activeTab === "pending" ? "active" : ""}`}
            onClick={() => setActiveTab("pending")}
          >
            Pending
            {(pendingClaims.length > 0 || pendingNarratives.length > 0) && (
              <span className="nav-badge">{pendingClaims.length + pendingNarratives.length}</span>
            )}
          </button>
          <button 
            className={`admin-nav-item ${activeTab === "logs" ? "active" : ""}`}
            onClick={() => setActiveTab("logs")}
          >
            Logs
          </button>
          <button 
            className={`admin-nav-item ${activeTab === "services" ? "active" : ""}`}
            onClick={() => setActiveTab("services")}
          >
            Services
          </button>
        </nav>

        <div className="admin-header-right">
          <button 
            className="admin-refresh-btn"
            onClick={handleManualRefresh}
            disabled={loading}
            title="Refresh data"
          >
            {loading ? "⏳" : "🔄"} Refresh
          </button>
          
          <div className="admin-refresh-indicator">
            <span className={`refresh-dot ${autoRefresh ? "active" : ""}`} />
            <span className="refresh-text">
              {autoRefresh ? "Auto" : "Manual"} · {lastRefresh.toLocaleTimeString()}
            </span>
            <button 
              className="refresh-toggle"
              onClick={() => setAutoRefresh(!autoRefresh)}
              title={autoRefresh ? "Disable auto-refresh" : "Enable auto-refresh (30s)"}
            >
              {autoRefresh ? "⏸" : "▶"}
            </button>
          </div>

          <button 
            className="admin-theme-btn" 
            onClick={() => setDarkMode(!darkMode)}
            title={darkMode ? "Switch to light mode" : "Switch to dark mode"}
          >
            {darkMode ? "☀" : "🌙"}
          </button>

          <div className="admin-user-menu">
            <span className="admin-user-avatar">{user.username.charAt(0).toUpperCase()}</span>
            <span className="admin-user-name">{user.username}</span>
            <button className="admin-logout-btn" onClick={onLogout}>Logout</button>
          </div>
        </div>
      </header>

      {/* Error Banner */}
      {error && (
        <div className="admin-error-banner">
          <span>⚠ {error}</span>
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      {/* Main Content */}
      <main className="admin-main">
        {activeTab === "overview" && (
          <OverviewTab 
            pipeline={pipeline} 
            recentClaims={recentClaims} 
            stats={stats}
            loading={loading}
          />
        )}
        {activeTab === "pipeline" && <PipelineTab pipeline={pipeline} />}
        {activeTab === "pending" && (
          <PendingTab 
            pendingClaims={pendingClaims} 
            pendingNarratives={pendingNarratives}
            loading={loading}
          />
        )}
        {activeTab === "logs" && (
          <LogsTab 
            logs={collectionLogs}
            loading={loading}
          />
        )}
        {activeTab === "services" && (
          <ServicesTab 
            stats={stats} 
            collectionStatus={collectionStatus}
            onRefresh={fetchAllData}
          />
        )}
      </main>
    </div>
  );
}

/* ================================================================
   OVERVIEW TAB
   ================================================================ */
function OverviewTab({ pipeline, recentClaims, stats, loading }) {
  const totalProcessed = Object.values(pipeline).reduce((sum, s) => sum + s.processed, 0);
  const totalPending = Object.values(pipeline).reduce((sum, s) => sum + s.pending, 0);
  const totalFailed = Object.values(pipeline).reduce((sum, s) => sum + s.failed, 0);
  
  const successRate = stats?.claim_extraction_rate || 0;

  return (
    <div className="admin-tab-content">
      <div className="admin-page-header">
        <h1>System Overview</h1>
        <p>Real-time status of the data collection pipeline</p>
      </div>

      {/* Quick Stats */}
      <div className="admin-stats-grid">
        <div className="admin-stat-card primary">
          <div className="stat-icon">📊</div>
          <div className="stat-info">
            <span className="stat-value">{totalProcessed.toLocaleString()}</span>
            <span className="stat-label">Total Processed</span>
          </div>
        </div>
        <div className="admin-stat-card warning">
          <div className="stat-icon">⏳</div>
          <div className="stat-info">
            <span className="stat-value">{totalPending.toLocaleString()}</span>
            <span className="stat-label">Pending Items</span>
          </div>
        </div>
        <div className="admin-stat-card danger">
          <div className="stat-icon">⚠</div>
          <div className="stat-info">
            <span className="stat-value">{totalFailed}</span>
            <span className="stat-label">Failed Items</span>
          </div>
        </div>
        <div className="admin-stat-card success">
          <div className="stat-icon">✓</div>
          <div className="stat-info">
            <span className="stat-value">{successRate}%</span>
            <span className="stat-label">Claim Extraction Rate</span>
          </div>
        </div>
      </div>

      {/* Database Stats */}
      {stats && (
        <div className="admin-card">
          <div className="admin-card-header">
            <h2>Database Summary</h2>
          </div>
          <div className="db-stats-grid">
            <div className="db-stat">
              <span className="db-stat-value">{stats.total_channels?.toLocaleString() || 0}</span>
              <span className="db-stat-label">Channels</span>
            </div>
            <div className="db-stat">
              <span className="db-stat-value">{stats.total_videos?.toLocaleString() || 0}</span>
              <span className="db-stat-label">Videos</span>
            </div>
            <div className="db-stat">
              <span className="db-stat-value">{stats.total_transcripts?.toLocaleString() || 0}</span>
              <span className="db-stat-label">Transcripts</span>
            </div>
            <div className="db-stat">
              <span className="db-stat-value">{stats.total_claims?.toLocaleString() || 0}</span>
              <span className="db-stat-label">Claims</span>
            </div>
            <div className="db-stat">
              <span className="db-stat-value">{stats.total_narratives?.toLocaleString() || 0}</span>
              <span className="db-stat-label">Narratives</span>
            </div>
            <div className="db-stat">
              <span className="db-stat-value">{stats.total_comments?.toLocaleString() || 0}</span>
              <span className="db-stat-label">Comments</span>
            </div>
          </div>
          {stats.avg_sentiment !== undefined && (
            <div className="sentiment-summary">
              <span>Avg Sentiment: <strong>{stats.avg_sentiment?.toFixed(2)}</strong></span>
              <span>Avg Toxicity: <strong>{stats.avg_toxicity?.toFixed(2)}</strong></span>
            </div>
          )}
        </div>
      )}

      {/* Pipeline Mini View */}
      <div className="admin-card">
        <div className="admin-card-header">
          <h2>Pipeline Status</h2>
          <span className="admin-card-badge running">
            {loading ? "Loading..." : "All Systems Operational"}
          </span>
        </div>
        <div className="pipeline-mini-grid">
          {Object.entries(pipeline).map(([stage, stats]) => (
            <PipelineMiniCard key={stage} stage={stage} stats={stats} />
          ))}
        </div>
      </div>

      {/* Recent Claims Preview */}
      <div className="admin-card">
        <div className="admin-card-header">
          <h2>Recent Claims Extracted</h2>
          <span className="admin-card-subtitle">Latest from ClaimService</span>
        </div>
        {recentClaims.length === 0 ? (
          <div className="empty-state">No claims extracted yet</div>
        ) : (
          <div className="claims-preview-list">
            {recentClaims.slice(0, 5).map(claim => (
              <div key={claim.id} className="claim-preview-item">
                <div className="claim-preview-text">"{claim.claim_text}"</div>
                <div className="claim-preview-meta">
                  <span className="claim-video">{claim.video_title || claim.video_id}</span>
                  <span className={`claim-sentiment ${claim.sentiment > 0 ? "positive" : claim.sentiment < -0.3 ? "negative" : "neutral"}`}>
                    Sentiment: {claim.sentiment?.toFixed(2)}
                  </span>
                  <span className={`claim-toxicity ${claim.toxicity > 0.5 ? "high" : claim.toxicity > 0.2 ? "medium" : "low"}`}>
                    Toxicity: {claim.toxicity?.toFixed(2)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function PipelineMiniCard({ stage, stats }) {
  const total = stats.total || 1;
  const progress = Math.round((stats.processed / total) * 100) || 0;
  const stageLabels = {
    channels: { label: "Channels", icon: "📺" },
    videos: { label: "Videos", icon: "🎬" },
    transcripts: { label: "Transcripts", icon: "📝" },
    claims: { label: "Claims", icon: "⚠" },
    narratives: { label: "Narratives", icon: "🧭" },
  };
  const { label, icon } = stageLabels[stage] || { label: stage, icon: "📦" };

  return (
    <div className="pipeline-mini-card">
      <div className="pipeline-mini-header">
        <span className="pipeline-mini-icon">{icon}</span>
        <span className="pipeline-mini-label">{label}</span>
      </div>
      <div className="pipeline-mini-progress">
        <div className="pipeline-mini-bar">
          <div className="pipeline-mini-fill" style={{ width: `${progress}%` }} />
        </div>
        <span className="pipeline-mini-pct">{progress}%</span>
      </div>
      <div className="pipeline-mini-stats">
        <span>{stats.processed} done</span>
        <span>{stats.pending} pending</span>
        {stats.failed > 0 && <span className="failed">{stats.failed} failed</span>}
      </div>
    </div>
  );
}

/* ================================================================
   PIPELINE TAB - Detailed View
   ================================================================ */
function PipelineTab({ pipeline }) {
  const stages = ["channels", "videos", "transcripts", "claims", "narratives"];
  
  const stageInfo = {
    channels: { 
      label: "Channel Collection", 
      icon: "📺", 
      description: "Fetches channel metadata and subscriber counts from YouTube API",
      service: "ChannelService.py"
    },
    videos: { 
      label: "Video Collection", 
      icon: "🎬", 
      description: "Retrieves video lists, metadata, and view counts for each channel",
      service: "VideosService.py"
    },
    transcripts: { 
      label: "Transcript Extraction", 
      icon: "📝", 
      description: "Downloads and stores video transcripts/captions for analysis",
      service: "TranscriptGetter.py"
    },
    claims: { 
      label: "Claim Extraction", 
      icon: "⚠", 
      description: "Uses LLM (Groq) to extract and score claims from transcripts",
      service: "ClaimService.py"
    },
    narratives: { 
      label: "Narrative Analysis", 
      icon: "🧭", 
      description: "Clusters related claims into coherent narrative themes",
      service: "NarrativeService.py"
    },
  };

  return (
    <div className="admin-tab-content">
      <div className="admin-page-header">
        <h1>Data Pipeline</h1>
        <p>Visualize the complete data collection and analysis workflow</p>
      </div>

      {/* Pipeline Flow Diagram */}
      <div className="admin-card pipeline-flow-card">
        <div className="admin-card-header">
          <h2>Pipeline Flow</h2>
          <div className="pipeline-legend">
            <span className="legend-item"><span className="legend-dot processed" /> Processed</span>
            <span className="legend-item"><span className="legend-dot pending" /> Pending</span>
            <span className="legend-item"><span className="legend-dot failed" /> Failed</span>
          </div>
        </div>
        
        <div className="pipeline-flow">
          {stages.map((stage, index) => {
            const stageStats = pipeline[stage] || { processed: 0, pending: 0, failed: 0, total: 0 };
            const info = stageInfo[stage];
            const total = stageStats.total || 1;
            const progress = Math.round((stageStats.processed / total) * 100) || 0;
            
            return (
              <div key={stage} className="pipeline-stage-wrapper">
                <div className="pipeline-stage">
                  <div className="pipeline-stage-icon">{info.icon}</div>
                  <div className="pipeline-stage-info">
                    <h3>{info.label}</h3>
                    <p className="pipeline-stage-desc">{info.description}</p>
                    <code className="pipeline-stage-service">{info.service}</code>
                  </div>
                  <div className="pipeline-stage-stats">
                    <div className="pipeline-stage-progress">
                      <div className="progress-ring">
                        <svg viewBox="0 0 36 36">
                          <path
                            className="progress-ring-bg"
                            d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                          />
                          <path
                            className="progress-ring-fill"
                            strokeDasharray={`${progress}, 100`}
                            d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                          />
                        </svg>
                        <span className="progress-ring-text">{progress}%</span>
                      </div>
                    </div>
                    <div className="pipeline-stage-counts">
                      <div className="count-row">
                        <span className="count-label">Processed</span>
                        <span className="count-value success">{stageStats.processed.toLocaleString()}</span>
                      </div>
                      <div className="count-row">
                        <span className="count-label">Pending</span>
                        <span className="count-value warning">{stageStats.pending.toLocaleString()}</span>
                      </div>
                      <div className="count-row">
                        <span className="count-label">Failed</span>
                        <span className="count-value danger">{stageStats.failed}</span>
                      </div>
                    </div>
                  </div>
                </div>
                {index < stages.length - 1 && (
                  <div className="pipeline-connector">
                    <div className="connector-line" />
                    <div className="connector-arrow">→</div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* ClaimService Deep Dive */}
      <div className="admin-card">
        <div className="admin-card-header">
          <h2>ClaimService.py — Process Flow</h2>
          <span className="admin-card-subtitle">Detailed extraction pipeline</span>
        </div>
        <div className="claim-service-flow">
          <div className="flow-step">
            <div className="flow-step-number">1</div>
            <div className="flow-step-content">
              <h4>Fetch Unprocessed Transcripts</h4>
              <p>Query database for transcripts where <code>are_claims_extracted = 0</code></p>
              <code className="flow-code">SELECT id, video_id, transcript_text FROM transcripts WHERE are_claims_extracted = 0</code>
            </div>
          </div>
          <div className="flow-arrow">↓</div>
          <div className="flow-step">
            <div className="flow-step-number">2</div>
            <div className="flow-step-content">
              <h4>Submit to Thread Pool</h4>
              <p>Dispatch transcripts to ThreadPoolExecutor (max 5 workers) with 3s delay between submissions</p>
              <code className="flow-code">ThreadPoolExecutor(max_workers=5)</code>
            </div>
          </div>
          <div className="flow-arrow">↓</div>
          <div className="flow-step">
            <div className="flow-step-number">3</div>
            <div className="flow-step-content">
              <h4>LLM Claim Extraction</h4>
              <p>Send transcript to Groq API with extraction prompt, receive JSON array of claims with sentiment/toxicity scores</p>
              <code className="flow-code">groq.send_prompt(CLAIM_EXTRACTION_PROMPT + transcript_text)</code>
            </div>
          </div>
          <div className="flow-arrow">↓</div>
          <div className="flow-step">
            <div className="flow-step-number">4</div>
            <div className="flow-step-content">
              <h4>Parse & Validate Response</h4>
              <p>Clean JSON response, validate structure, extract claim_text, sentiment (-1 to 1), toxicity (0 to 1)</p>
              <code className="flow-code">{"{ claim_text: string, sentiment: float, toxicity: float }"}</code>
            </div>
          </div>
          <div className="flow-arrow">↓</div>
          <div className="flow-step">
            <div className="flow-step-number">5</div>
            <div className="flow-step-content">
              <h4>Database Commit</h4>
              <p>Insert claims and mark transcript as processed in atomic transaction</p>
              <code className="flow-code">INSERT INTO claims (video_id, claim_text, sentiment, toxicity)</code>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ================================================================
   PENDING TAB - Items awaiting processing
   ================================================================ */
function PendingTab({ pendingClaims, pendingNarratives, loading }) {
  const [activeSubTab, setActiveSubTab] = useState("claims");

  return (
    <div className="admin-tab-content">
      <div className="admin-page-header">
        <h1>Pending Items</h1>
        <p>Transcripts awaiting claim extraction and narrative analysis</p>
      </div>

      {/* Sub-tabs */}
      <div className="admin-card">
        <div className="pending-tabs">
          <button 
            className={`pending-tab-btn ${activeSubTab === "claims" ? "active" : ""}`}
            onClick={() => setActiveSubTab("claims")}
          >
            Pending Claims
            <span className="pending-count">{pendingClaims.length}</span>
          </button>
          <button 
            className={`pending-tab-btn ${activeSubTab === "narratives" ? "active" : ""}`}
            onClick={() => setActiveSubTab("narratives")}
          >
            Pending Narratives
            <span className="pending-count">{pendingNarratives.length}</span>
          </button>
        </div>
      </div>

      {/* Pending Claims List */}
      {activeSubTab === "claims" && (
        <div className="admin-card">
          <div className="admin-card-header">
            <h2>Transcripts Awaiting Claim Extraction</h2>
            <span className="admin-card-subtitle">
              {pendingClaims.length} items · are_claims_extracted = 0
            </span>
          </div>
          {loading ? (
            <div className="loading-state">Loading...</div>
          ) : pendingClaims.length === 0 ? (
            <div className="empty-state">
              <span className="empty-icon">✓</span>
              <p>All transcripts have been processed for claims!</p>
            </div>
          ) : (
            <div className="pending-list">
              <div className="pending-list-header">
                <span>Transcript ID</span>
                <span>Video</span>
                <span>Channel</span>
                <span>Length</span>
              </div>
              {pendingClaims.map(item => (
                <div key={item.transcript_id} className="pending-list-row">
                  <span className="pending-id">#{item.transcript_id}</span>
                  <span className="pending-video" title={item.video_title}>
                    {item.video_title?.slice(0, 40) || item.video_id}
                    {item.video_title?.length > 40 ? "..." : ""}
                  </span>
                  <span className="pending-channel">{item.channel_name}</span>
                  <span className="pending-length">
                    {item.transcript_length?.toLocaleString() || 0} chars
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Pending Narratives List */}
      {activeSubTab === "narratives" && (
        <div className="admin-card">
          <div className="admin-card-header">
            <h2>Transcripts Awaiting Narrative Analysis</h2>
            <span className="admin-card-subtitle">
              {pendingNarratives.length} items · are_narratives_extracted = 0
            </span>
          </div>
          {loading ? (
            <div className="loading-state">Loading...</div>
          ) : pendingNarratives.length === 0 ? (
            <div className="empty-state">
              <span className="empty-icon">✓</span>
              <p>All transcripts have been processed for narratives!</p>
            </div>
          ) : (
            <div className="pending-list">
              <div className="pending-list-header">
                <span>Transcript ID</span>
                <span>Video</span>
                <span>Channel</span>
                <span>Has Claims</span>
              </div>
              {pendingNarratives.map(item => (
                <div key={item.transcript_id} className="pending-list-row">
                  <span className="pending-id">#{item.transcript_id}</span>
                  <span className="pending-video" title={item.video_title}>
                    {item.video_title?.slice(0, 40) || item.video_id}
                    {item.video_title?.length > 40 ? "..." : ""}
                  </span>
                  <span className="pending-channel">{item.channel_name}</span>
                  <span className={`pending-status ${item.has_claims ? "yes" : "no"}`}>
                    {item.has_claims ? "Yes" : "No"}
                  </span>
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
   LOGS TAB - Collection logs from Python logger
   ================================================================ */
function LogsTab({ logs, loading }) {
  const [levelFilter, setLevelFilter] = useState("all");
  
  const filteredLogs = levelFilter === "all" 
    ? logs 
    : logs.filter(log => log.level?.toLowerCase() === levelFilter.toLowerCase());

  const levelColors = {
    DEBUG: "debug",
    INFO: "info",
    WARNING: "warning",
    ERROR: "error",
    CRITICAL: "critical",
  };

  return (
    <div className="admin-tab-content">
      <div className="admin-page-header">
        <h1>Collection Logs</h1>
        <p>Recent entries from collection.log (Python logger output)</p>
      </div>

      {/* Filters */}
      <div className="admin-card">
        <div className="log-filters">
          <span className="filter-label">Filter by level:</span>
          <div className="filter-buttons">
            {["all", "DEBUG", "INFO", "WARNING", "ERROR"].map(level => (
              <button
                key={level}
                className={`filter-btn ${levelFilter === level ? "active" : ""} ${level !== "all" ? levelColors[level] : ""}`}
                onClick={() => setLevelFilter(level)}
              >
                {level === "all" ? "All Levels" : level}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Log entries */}
      <div className="admin-card logs-card">
        <div className="admin-card-header">
          <h2>Log Output</h2>
          <span className="admin-card-subtitle">
            Showing {filteredLogs.length} of {logs.length} entries
          </span>
        </div>
        
        {loading ? (
          <div className="loading-state">Loading logs...</div>
        ) : logs.length === 0 ? (
          <div className="empty-state">
            <span className="empty-icon">📄</span>
            <p>No log entries found. The collection.log file may be empty or not exist yet.</p>
          </div>
        ) : (
          <div className="log-entries">
            {filteredLogs.map((log, index) => (
              <div key={index} className={`log-entry ${levelColors[log.level] || "info"}`}>
                <span className="log-line-num">#{log.line_number || index + 1}</span>
                <span className={`log-level ${levelColors[log.level] || "info"}`}>
                  {log.level || "INFO"}
                </span>
                {log.timestamp && (
                  <span className="log-timestamp">{log.timestamp}</span>
                )}
                {log.module && (
                  <span className="log-module">{log.module}</span>
                )}
                <span className="log-message">{log.message}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/* ================================================================
   SERVICES TAB
   ================================================================ */
function ServicesTab({ stats, collectionStatus, onRefresh }) {
  const [startingJob, setStartingJob] = useState(null);
  const [cancellingJob, setCancellingJob] = useState(false);
  const [jobError, setJobError] = useState(null);
  const [videoLimit, setVideoLimit] = useState(1);

  // Collection job types
  const collectionJobs = [
    { type: "full", label: "Full Collection", icon: "🚀", description: "Run complete pipeline: channels, videos, claims, narratives, comments", hasLimit: true },
    { type: "claims", label: "Extract Claims", icon: "⚠", description: "Extract claims from unprocessed transcripts" },
    { type: "narratives", label: "Extract Narratives", icon: "🧭", description: "Cluster claims into narratives for unprocessed videos" },
    { type: "comments", label: "Fetch Comments", icon: "💬", description: "Fetch YouTube comments for videos without them" },
    { type: "analyze_comments", label: "Analyze Sentiment", icon: "📊", description: "Run sentiment analysis on pending comments" },
  ];

  const handleStartJob = async (jobType) => {
    setStartingJob(jobType);
    setJobError(null);
    
    try {
      const limit = jobType === "full" ? videoLimit : 1;
      const result = await startCollectionJob(jobType, limit);
      
      if (result.error) {
        setJobError(result.error);
      } else {
        // Refresh data to show new job status
        onRefresh();
      }
    } catch (err) {
      setJobError(err.message || "Failed to start job");
    } finally {
      setStartingJob(null);
    }
  };

  const handleCancelJob = async () => {
    setCancellingJob(true);
    setJobError(null);

    try {
      await cancelCollectionJob();
      onRefresh();
    } catch (err) {
      setJobError(err.message || "Failed to cancel job");
    } finally {
      setCancellingJob(false);
    }
  };

  const isJobRunning = collectionStatus?.status === "running";
  const currentJob = collectionStatus?.job;
  const cancelRequested = Boolean(currentJob?.cancel_requested);

  // Generate service stats from the real data
  const serviceData = [
    { 
      name: "ChannelService", 
      status: "running", 
      total: stats?.total_channels || 0,
      description: "Fetches YouTube channel metadata"
    },
    { 
      name: "VideosService", 
      status: "running", 
      total: stats?.total_videos || 0,
      description: "Collects video lists and metadata"
    },
    { 
      name: "TranscriptService", 
      status: "running", 
      total: stats?.total_transcripts || 0,
      pending: stats?.pending_claim_extraction || 0,
      description: "Downloads video transcripts"
    },
    { 
      name: "ClaimService", 
      status: "running", 
      total: stats?.total_claims || 0,
      rate: stats?.claim_extraction_rate || 0,
      description: "Extracts claims using LLM (Groq)"
    },
    { 
      name: "NarrativeService", 
      status: "idle", 
      total: stats?.total_narratives || 0,
      rate: stats?.narrative_extraction_rate || 0,
      description: "Clusters claims into narratives"
    },
    { 
      name: "CommentService", 
      status: stats?.pending_comment_scraping > 0 ? "running" : "idle", 
      total: stats?.total_comments || 0,
      pending: stats?.pending_comment_scraping || 0,
      description: "Scrapes video comments"
    },
  ];

  return (
    <div className="admin-tab-content">
      <div className="admin-page-header">
        <h1>Service Status</h1>
        <p>Monitor individual collection services and run manual data collection</p>
      </div>

      {/* Collection Controls Card */}
      <div className="admin-card collection-controls-card">
        <div className="admin-card-header">
          <h2>🎮 Manual Data Collection</h2>
          <span className={`collection-status-badge ${isJobRunning ? "running" : "idle"}`}>
            {isJobRunning ? (cancelRequested ? "Cancelling" : "Job Running") : "Ready"}
          </span>
        </div>

        {/* Current Job Status */}
        {currentJob && (
          <div className={`collection-job-status ${currentJob.status}`}>
            <div className="job-status-header">
              <span className="job-status-icon">
                {currentJob.status === "running" ? (cancelRequested ? "🛑" : "⏳") : currentJob.status === "completed" ? "✓" : currentJob.status === "cancelled" ? "🛑" : "⚠"}
              </span>
              <span className="job-status-type">{currentJob.type}</span>
              <span className={`job-status-state ${currentJob.status}`}>{currentJob.status}</span>
            </div>
            <div className="job-status-details">
              <span>Started by: <strong>{currentJob.started_by}</strong></span>
              <span>Started: <strong>{new Date(currentJob.started_at).toLocaleTimeString()}</strong></span>
              {currentJob.cancel_requested && currentJob.cancelled_by && (
                <span>Cancel requested by: <strong>{currentJob.cancelled_by}</strong></span>
              )}
              {currentJob.completed_at && (
                <span>Completed: <strong>{new Date(currentJob.completed_at).toLocaleTimeString()}</strong></span>
              )}
            </div>
            {currentJob.error && (
              <div className="job-status-error">
                Error: {currentJob.error}
              </div>
            )}
          </div>
        )}

        {/* Error display */}
        {jobError && (
          <div className="collection-error">
            <span>⚠ {jobError}</span>
            <button onClick={() => setJobError(null)}>✕</button>
          </div>
        )}

        {isJobRunning && (
          <div className="collection-cancel-row">
            <button
              className="collection-job-btn collection-cancel-btn"
              onClick={handleCancelJob}
              disabled={cancellingJob || cancelRequested}
            >
              {cancellingJob ? "Requesting cancel..." : cancelRequested ? "Cancellation Requested" : "Cancel Current Job"}
            </button>
          </div>
        )}

        {/* Collection Job Buttons */}
        <div className="collection-jobs-grid">
          {collectionJobs.map(job => (
            <div key={job.type} className={`collection-job-card ${isJobRunning && currentJob?.type !== job.type ? "disabled" : ""}`}>
              <div className="collection-job-header">
                <span className="collection-job-icon">{job.icon}</span>
                <span className="collection-job-label">{job.label}</span>
              </div>
              <p className="collection-job-description">{job.description}</p>
              
              {job.hasLimit && (
                <div className="collection-job-options">
                  <label htmlFor={`limit-${job.type}`}>Videos per channel:</label>
                  <input
                    id={`limit-${job.type}`}
                    type="number"
                    min="1"
                    max="50"
                    value={videoLimit}
                    onChange={(e) => setVideoLimit(Math.max(1, parseInt(e.target.value) || 1))}
                    disabled={isJobRunning}
                  />
                </div>
              )}
              
              <button
                className={`collection-job-btn ${startingJob === job.type ? "starting" : ""}`}
                onClick={() => handleStartJob(job.type)}
                disabled={isJobRunning || startingJob}
              >
                {startingJob === job.type ? (
                  <>
                    <span className="btn-spinner" /> Starting...
                  </>
                ) : isJobRunning && currentJob?.type === job.type ? (
                  cancelRequested ? "Cancelling..." : "Running..."
                ) : (
                  <>Run {job.label}</>
                )}
              </button>
            </div>
          ))}
        </div>

        <div className="collection-info">
          <p>
            <strong>Note:</strong> Only one collection job can run at a time. 
            Jobs run in the background — refresh to check status. 
            Check the <strong>Logs</strong> tab to monitor progress.
          </p>
        </div>
      </div>

      {/* Service Status Grid */}
      <div className="admin-card">
        <div className="admin-card-header">
          <h2>Service Overview</h2>
        </div>
        <div className="services-grid">
          {serviceData.map(service => (
            <ServiceCard key={service.name} service={service} />
          ))}
        </div>
      </div>
    </div>
  );
}

function ServiceCard({ service }) {
  const statusColors = {
    running: "success",
    idle: "info",
    paused: "warning",
    error: "danger",
  };

  return (
    <div className="service-card">
      <div className="service-card-header">
        <h3>{service.name}</h3>
        <span className={`service-status-badge ${statusColors[service.status]}`}>
          {service.status}
        </span>
      </div>
      <p className="service-description">{service.description}</p>
      <div className="service-card-stats">
        <div className="service-stat">
          <span className="service-stat-label">Total Items</span>
          <span className="service-stat-value">{service.total?.toLocaleString() || 0}</span>
        </div>
        {service.pending !== undefined && (
          <div className="service-stat">
            <span className="service-stat-label">Pending</span>
            <span className="service-stat-value warning">{service.pending?.toLocaleString() || 0}</span>
          </div>
        )}
        {service.rate !== undefined && (
          <div className="service-stat">
            <span className="service-stat-label">Completion</span>
            <span className={`service-stat-value ${service.rate >= 90 ? "success" : service.rate >= 50 ? "warning" : "danger"}`}>
              {service.rate}%
            </span>
          </div>
        )}
      </div>
    </div>
  );
}

/* ================================================================
   MAIN ADMIN COMPONENT
   ================================================================ */
export default function Admin() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);

  // Check for existing session via stored token
  useEffect(() => {
    const token = getAuthToken();
    const savedUser = localStorage.getItem("admin-user");
    
    if (token && savedUser) {
      try {
        setUser(JSON.parse(savedUser));
      } catch (e) {
        localStorage.removeItem("admin-user");
        clearAuthToken();
      }
    }
    setCheckingAuth(false);
  }, []);

  const handleLogin = (userData) => {
    setUser(userData);
    localStorage.setItem("admin-user", JSON.stringify(userData));
  };

  const handleLogout = () => {
    setUser(null);
    localStorage.removeItem("admin-user");
    clearAuthToken();
  };

  if (checkingAuth) {
    return (
      <div className="admin-loading">
        <span className="admin-loading-spinner" />
        <span>Checking authentication...</span>
      </div>
    );
  }

  if (!user) {
    return <AdminLogin onLogin={handleLogin} />;
  }

  return <AdminDashboard user={user} onLogout={handleLogout} />;
}
