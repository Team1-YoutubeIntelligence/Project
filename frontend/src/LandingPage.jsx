import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";
import "./Landing.css";

export default function LandingPage({ onEnter }) {
  const [showAuthModal, setShowAuthModal] = useState(false);
  const navigate = useNavigate();
  const { user, authLoading, logout } = useAuth();

  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("theme") === "dark");
  useEffect(() => { document.documentElement.setAttribute("data-theme", darkMode ? "dark" : "light"); }, [darkMode]);

//This is for the landing page stats, videos analyzed and claims extracted. It fetches from the backend /api/stats endpoint
  const [stats, setStats] = useState({ videos: '10K+', claims: '500K+' });
  useEffect(() => {
    fetch('/api/stats')
      .then(res => res.json())
      .then(data => {
        const fmt = n => n >= 1000000 ? (n/1000000).toFixed(1)+'M+' : n >= 1000 ? (n/1000).toFixed(1)+'K+' : n+'';
        setStats({ videos: fmt(data.videos), claims: fmt(data.claims) });
      })
      .catch(() => {});
  }, []);
//End here

  const toggleDark = () => {
    setDarkMode(prev => {
      const next = !prev;
      localStorage.setItem("theme", next ? "dark" : "light");
      return next;
    });
  };

  // Works whether called from App (onEnter prop) or AppRouter (navigate)
  const goToDashboard = () => {
    if (onEnter) {
      onEnter();
    } else {
      navigate("/dashboard");
    }
  };

  const scrollToTop = (e) => {
    e.preventDefault();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleAuthSuccess = () => {
    setShowAuthModal(false);
  };

  return (
    <div className="lp-root">

      {/* ── NAVBAR ─────────────────────────────────────────── */}
      <header className="lp-nav">
        <div className="lp-nav-inner">
          <div className="lp-brand" onClick={scrollToTop} style={{cursor:"pointer"}} title="Back to top">
            <span className="lp-brand-icon">◆</span>
            <span className="lp-brand-name">BRANDSAFE</span>
            <span className="lp-brand-sub">YouTube Intelligence Platform</span>
          </div>
          <nav className="lp-nav-links">
            <a href="#features">Features</a>
            <a href="#how-it-works">How It Works</a>
            <a href="#" onClick={(e) => { e.preventDefault(); goToDashboard(); }}>Dashboard</a>
          </nav>
          <div className="lp-nav-actions">
            <button className="lp-btn-ghost" onClick={toggleDark} title={darkMode ? "Switch to light mode" : "Switch to dark mode"}>
              {darkMode ? (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
                </svg>
              ) : (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
                </svg>
              )}
            </button>
            {authLoading ? (
              <div className="lp-auth-loading" />
            ) : user ? (
              <>
                <span className="lp-user-greeting">Welcome, {user.username}</span>
                <button className="lp-btn-ghost" onClick={logout}>Logout</button>
                <button className="lp-btn-primary" onClick={goToDashboard}>Dashboard</button>
              </>
            ) : (
              <>
                <button className="lp-btn-primary" onClick={() => setShowAuthModal(true)}>Sign In</button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* ── HERO ───────────────────────────────────────────── */}
      <section className="lp-hero">
        <div className="lp-hero-bg-dots" aria-hidden="true" />
        <div className="lp-hero-inner">
          <div className="lp-hero-badge">AI-Powered · Brand Safety · Real-time</div>
          <h1 className="lp-hero-title">
            Understand Video Content<br />
            <span className="lp-hero-accent">at Scale</span>
          </h1>
          <p className="lp-hero-sub">
            Extract claims, detect narratives, and analyze sentiment from YouTube channels instantly.
            Built for researchers, brand teams, and content strategists.
          </p>
          <div className="lp-hero-btns">
            <button className="lp-btn-primary lp-btn-lg" onClick={goToDashboard}>
              Go to Dashboard
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M5 12h14M12 5l7 7-7 7"/></svg>
            </button>
          </div>
          <div className="lp-hero-stats">
            <div className="lp-stat"><span className="lp-stat-num">{stats.videos}</span><span className="lp-stat-label">Videos Analyzed</span></div>
            <div className="lp-stat-divider"/>
            <div className="lp-stat"><span className="lp-stat-num">{stats.claims}</span><span className="lp-stat-label">Claims Extracted</span></div>
            <div className="lp-stat-divider"/>
            <div className="lp-stat"><span className="lp-stat-num">98%</span><span className="lp-stat-label">Accuracy Rate</span></div>
          </div>
        </div>
      </section>

      {/* ── FEATURED VIDEOS ────────────────────────────────── */}
      <section className="lp-section lp-videos" id="tutorials">
        <div className="lp-section-inner">
          <div className="lp-section-header">
            <p className="lp-section-label">Getting started</p>
            <h2 className="lp-section-title">See BRANDSAFE in action</h2>
            <p className="lp-section-desc">
              Watch these quick tutorials to learn how to navigate the dashboard, explore narratives, and leverage our AI insights.
            </p>
          </div>
          <div className="lp-video-grid">
            {[
              { 
                title: "Dashboard overview",
                desc: "Learn how to search for youtube channels, be greeted by the starting page and overlooking the features",
                videoSrc: "https://www.youtube.com/embed/ZFKRo6-WrP0",
                duration: "1:11"
              },
              { 
                title: "Narrative overview",
                desc: "Learn how to search for and find common narratives gathered from the clustered claims",
                videoSrc: "https://www.youtube.com/embed/BEndMY5UDCY",
                duration: "0:33"
              },
              { 
                title: "AI insight overview",
                desc: "Learn how to use our AI insight feature to ask questions about gathered narratives, claims, or a specific youtube chanelle and more",
                videoSrc: "https://www.youtube.com/embed/faIhUg49uxM",
                duration: "0:34"
              },
            ].map((v) => (
              <div className="lp-video-card" key={v.title}>
                <div className="lp-video-thumb" style={{ padding: 0, overflow: 'hidden' }}>
                  <iframe 
                    src ={v.videoSrc} 
                    title = {v.title} 
                    style = {{ width: '100%', height: '100%', border: 'none' }}
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  > 
                  </iframe>
                </div>
                <div className="lp-video-info">
                  <div className="lp-video-title-row">
                    <div>
                      <div className="lp-video-title">{v.title}</div>
                      <div className="lp-video-description">{v.desc}</div>
                    </div>
                  </div>
                  <div className="lp-video-chips">
                    <span className="lp-chip lp-chip-sent-neutral">{v.duration}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── HOW IT WORKS ───────────────────────────────────── */}
      <section className="lp-section lp-how" id="how-it-works">
        <div className="lp-section-inner">
          <div className="lp-section-header">
            <p className="lp-section-label">The Intelligence Layer</p>
            <h2 className="lp-section-title">Three powerful insights, one platform</h2>
          </div>
          <div className="lp-features-grid">
            {[
              {
                icon: "⚠",
                color: "yellow",
                title: "Claims Extraction",
                desc: "Our AI identifies and extracts factual claims, strong opinions, and debatable assertions from video transcripts — scored for sentiment and toxicity.",
                tags: ["Brand Safety", "Fact-check Ready", "Scored"],
              },
              {
                icon: "🧭",
                color: "blue",
                title: "Narrative Detection",
                desc: "Claims are semantically clustered into coherent narratives using vector search and LLM synthesis — revealing the bigger story across videos.",
                tags: ["Semantic Search", "Cross-video", "AI Synthesis"],
              },
              {
                icon: "🎯",
                color: "green",
                title: "Sentiment Analysis",
                desc: "Every comment and claim is scored for sentiment, toxicity, emotional intensity, and brand safety — with per-video aggregate breakdowns.",
                tags: ["Comment Analysis", "Toxicity Score", "Aggregated"],
              },
            ].map((f) => (
              <div className={`lp-feature-card lp-feature-${f.color}`} key={f.title}>
                <div className="lp-feature-icon">{f.icon}</div>
                <h3 className="lp-feature-title">{f.title}</h3>
                <p className="lp-feature-desc">{f.desc}</p>
                <div className="lp-feature-tags">
                  {f.tags.map(t => <span className="lp-feature-tag" key={t}>{t}</span>)}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── DASHBOARD CTA ──────────────────────────────────── */}
      <section className="lp-section lp-dashboard-cta" id="dashboard">
        <div className="lp-section-inner">
          <div className="lp-cta-card">
            <div className="lp-cta-text">
              <p className="lp-section-label lp-label-light">Live Dashboard</p>
              <h2 className="lp-cta-title">Your intelligence hub is ready</h2>
              <p className="lp-cta-desc">
                Search any YouTube channel by name, handle, or URL. Get a full breakdown of claims,
                narratives, sentiment, and risk — in seconds.
              </p>
              <div className="lp-cta-btns">
                <button className="lp-btn-white lp-btn-lg" onClick={goToDashboard}>
                  Open Dashboard
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M5 12h14M12 5l7 7-7 7"/></svg>
                </button>
              </div>
            </div>
            <div className="lp-cta-visual">
              <div className="lp-mini-dash">
                <div className="lp-mini-dash-header">
                  <div className="lp-mini-dot red"/><div className="lp-mini-dot yellow"/><div className="lp-mini-dot green"/>
                  <span className="lp-mini-dash-title">BRANDSAFE Dashboard</span>
                </div>
                <div className="lp-mini-stats">
                  <div className="lp-mini-stat"><div className="lp-mini-stat-val">247</div><div className="lp-mini-stat-lbl">Claims</div></div>
                  <div className="lp-mini-stat"><div className="lp-mini-stat-val">12</div><div className="lp-mini-stat-lbl">Narratives</div></div>
                  <div className="lp-mini-stat"><div className="lp-mini-stat-val">38</div><div className="lp-mini-stat-lbl">Risk Score</div></div>
                </div>
                <div className="lp-mini-bar-row">
                  <span>Positive</span><div className="lp-mini-bar"><div className="lp-mini-fill" style={{width:"62%", background:"#16a34a"}}/></div><span>62%</span>
                </div>
                <div className="lp-mini-bar-row">
                  <span>Neutral</span><div className="lp-mini-bar"><div className="lp-mini-fill" style={{width:"28%", background:"#6b7280"}}/></div><span>28%</span>
                </div>
                <div className="lp-mini-bar-row">
                  <span>Negative</span><div className="lp-mini-bar"><div className="lp-mini-fill" style={{width:"10%", background:"#dc2626"}}/></div><span>10%</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── FOOTER ─────────────────────────────────────────── */}
      <footer className="lp-footer">
        <div className="lp-footer-inner">
          <div className="lp-footer-brand">
            <div className="lp-footer-logo">
              <span className="lp-brand-icon">◆</span>
              <span className="lp-brand-name">BRANDSAFE</span>
            </div>
            <p className="lp-footer-tagline">AI-powered YouTube intelligence.<br/>Built at UT Dallas.</p>
          </div>
          <div className="lp-footer-cols">
            <div className="lp-footer-col">
              <div className="lp-footer-col-title">Product</div>
              <a href="#features">Features</a>
              <a href="#how-it-works">How It Works</a>
              <a href="#" onClick={(e) => { e.preventDefault(); goToDashboard(); }}>Dashboard</a>
            </div>


          </div>
        </div>
        <div className="lp-footer-bottom">
          <span>© {new Date().getFullYear()} BRANDSAFE · Team 1, UT Dallas. All rights reserved.</span>
          <div className="lp-footer-legal">
            <a href="#">Privacy</a>
            <a href="#">Terms</a>
          </div>
        </div>
      </footer>

      {/* ── AUTH MODAL ──────────────────────────────────── */}
      {showAuthModal && (
        <LandingAuthModal
          onClose={() => setShowAuthModal(false)}
          onSuccess={handleAuthSuccess}
          goToDashboard={goToDashboard}
        />
      )}

    </div>
  );
}

/* ================================================================
   AUTH MODAL FOR LANDING PAGE
   ================================================================ */
function LandingAuthModal({ onClose, onSuccess, goToDashboard }) {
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
    <div className="lp-modal-overlay" onClick={onClose}>
      <div className="lp-modal" onClick={e => e.stopPropagation()}>
        <button className="lp-modal-close" onClick={onClose}>✕</button>
        
        <div className="lp-modal-header">
          <span className="lp-brand-icon" style={{fontSize:"22px"}}>◆</span>
          <h3>{mode === "login" ? "Welcome Back" : "Create Account"}</h3>
          <p>{mode === "login" ? "Sign in to your BRANDSAFE account" : "Join BRANDSAFE"}</p>
        </div>

        <form className="lp-modal-form" onSubmit={handleSubmit}>
          {error && (
            <div className="lp-auth-error">
              <span>⚠</span> {error}
            </div>
          )}

          <div className="lp-field">
            <label>Username</label>
            <input
              type="text"
              placeholder="Enter your username"
              value={username}
              onChange={e => setUsername(e.target.value)}
              disabled={loading}
              required
            />
          </div>

          <div className="lp-field">
            <label>Password</label>
            <input
              type="password"
              placeholder="Enter your password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              disabled={loading}
              required
            />
          </div>

          {mode === "register" && (
            <div className="lp-field">
              <label>Confirm Password</label>
              <input
                type="password"
                placeholder="Confirm your password"
                value={confirmPassword}
                onChange={e => setConfirmPassword(e.target.value)}
                disabled={loading}
                required
              />
            </div>
          )}

          <button 
            type="submit" 
            className="lp-btn-primary lp-btn-lg" 
            style={{width:"100%"}}
            disabled={loading}
          >
            {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>

        <div className="lp-auth-switch">
          {mode === "login" ? (
            <>Don't have an account? <button type="button" onClick={switchMode}>Sign up</button></>
          ) : (
            <>Already have an account? <button type="button" onClick={switchMode}>Sign in</button></>
          )}
        </div>

        <div className="lp-modal-divider"><span>or</span></div>
        
        <button
          className="lp-btn-outline lp-btn-lg"
          style={{width:"100%"}}
          onClick={() => { onClose(); goToDashboard(); }}
        >
          Continue without account
        </button>
      </div>
    </div>
  );
}
