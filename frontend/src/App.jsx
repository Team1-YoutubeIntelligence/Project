import { useState } from "react";
import "./App.css";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

export default function App() {
  const [channelInput, setChannelInput] = useState("");
  const [channelData, setChannelData] = useState(null);
  const [claims, setClaims] = useState([]);
  const [narratives, setNarratives] = useState([]);
  const [riskScore, setRiskScore] = useState(null);
  const [trendData, setTrendData] = useState([]);
  const [trendMeta, setTrendMeta] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleAnalyze = async () => {
    try {
      setLoading(true);

      // MOCK CHANNEL
      const channel = {
        name: "TechTruth",
        subscribers: "125,000",
        video_count: 12,
        active_since: "2018",
      };

      const mockClaims = [
        {
          text: "AI will replace 80% of jobs by 2030",
          video_title: "AI is Taking Over",
          timestamp: "12:34",
          date: "2026-02-01",
          sentiment: "Negative",
          status: "Unverified",
        },
        {
          text: "Quantum computing will break encryption soon",
          video_title: "Future of Tech",
          timestamp: "05:22",
          date: "2026-02-10",
          sentiment: "Negative",
          status: "Speculative",
        },
      ];

      const mockNarratives = [
        {
          title: "AI & Job Displacement",
          description: "Automation and workforce disruption discussion.",
          claims: 2,
          videos: 2,
          activeRange: "Jan 2026 - Feb 2026",
          prominence: 78,
          level: "High",
        },
      ];

      const mockTrendData = [
        { date: "Jan 1", mentions: 4 },
        { date: "Jan 5", mentions: 7 },
        { date: "Jan 10", mentions: 15 },
        { date: "Jan 15", mentions: 30 },
        { date: "Jan 20", mentions: 22 },
        { date: "Jan 25", mentions: 18 },
        { date: "Feb 1", mentions: 10 },
      ];

      setChannelData(channel);
      setClaims(mockClaims);
      setNarratives(mockNarratives);
      setRiskScore(72);
      setTrendData(mockTrendData);

      setTrendMeta({
        peakDate: "Jan 15",
        trigger: "Viral discussion about AI layoffs",
        direction: "Declining",
      });

    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const getRiskLevel = () => {
    if (riskScore < 40) return "low";
    if (riskScore < 70) return "medium";
    return "high";
  };

  return (
    <div className="app">

      {/* SEARCH */}
      <div className="search-container">
        <input
          type="text"
          placeholder="Enter YouTube channel name..."
          value={channelInput}
          onChange={(e) => setChannelInput(e.target.value)}
          className="search-input"
        />
        <button onClick={handleAnalyze} className="search-button">
          Analyze
        </button>
      </div>

      {!channelData && !loading && (
        <div className="hero-info">
          <p className="powered-text">
            Powered by advanced AI to detect claims, narratives, and brand risk factors
          </p>

          <div className="logo-placeholder" />

          <h2 className="hero-title">Analyze YouTube Channel Risk</h2>

          <p className="hero-subtext">
            Enter a YouTube channel name to assess brand safety risks,
            analyze claims, narratives, and trending topics.
          </p>
          <div className="features-grid">

          <div className="feature-card">
            <div className="feature-icon warning">⚠</div>
            <h3>Claims Analysis</h3>
            <p>
              Identify specific factual statements and opinions
            </p>
          </div>

          <div className="feature-card">
            <div className="feature-icon trend">🧭</div>
            <h3>Narrative Mapping</h3>
            <p>
                Discover high-level themes and topics
            </p>
          </div>

          <div className="feature-card">
            <div className="feature-icon chart">📈</div>
            <h3>Trend Detection</h3>
            <p>
              Track temporal patterns and discussion peaks
            </p>
          </div>

        </div>
        </div>
      )}

      {loading && <p>Analyzing channel...</p>}

      {channelData && !loading && (
        <div className="results-container">

          {/* CHANNEL HEADER */}
          <div className="channel-card">
            <div className="channel-left">
              <div className="channel-logo">
                {channelData.name.charAt(0)}
              </div>
              <div>
                <h2>{channelData.name}</h2>
                <p className="channel-subtitle">YouTube Channel</p>
                <div className="channel-stats">
                  <StatBox label="Subscribers" value={channelData.subscribers} />
                  <StatBox label="Videos Analyzed" value={channelData.video_count} />
                  <StatBox label="Active Since" value={channelData.active_since} />
                </div>
              </div>
            </div>
          </div>

          {/* RISK ASSESSMENT */}
          <div className="risk-card">
            <div className="risk-header">
              <h3>Risk Assessment</h3>
              <div className={`risk-score ${getRiskLevel()}`}>
                {riskScore}/100
              </div>
            </div>

            <div className="risk-bar">
              <div
                className="risk-fill"
                style={{ width: `${riskScore}%` }}
              />
            </div>
          </div>

          {/* CLAIMS */}
          <div className="claims-card">
            <div className="claims-header">
              <div>
                <h3>Claims Analysis</h3>
                <p>Extracted factual statements</p>
              </div>
              <div className="claims-total">
                {claims.length}
                <span>Total Claims</span>
              </div>
            </div>

            {claims.map((claim, i) => (
              <ClaimItem key={i} claim={claim} />
            ))}
          </div>

          {/* NARRATIVES */}
          <div className="narratives-card">
            <div className="narratives-header">
              <div>
                <h3>Narrative Mapping</h3>
                <p>High-level themes across claims</p>
              </div>
              <div className="narratives-total">
                {narratives.length}
                <span>Active Narratives</span>
              </div>
            </div>

            {narratives.map((n, i) => (
              <NarrativeItem key={i} narrative={n} />
            ))}
          </div>

          {/* TREND DETECTION */}
          <div className="narratives-card">
            <div className="narratives-header">
              <div>
                <h3>Trend Detection</h3>
                <p>Temporal discussion intensity</p>
              </div>
              <div className={`narrative-badge ${trendMeta.direction.toLowerCase()}`}>
                {trendMeta.direction}
              </div>
            </div>

            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={trendData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Line type="monotone" dataKey="mentions" stroke="#4f46e5" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer>

            <div className="narrative-meta" style={{ marginTop: 20 }}>
              <strong>Peak Date:</strong> {trendMeta.peakDate} <br />
              <strong>Trigger:</strong> {trendMeta.trigger}
            </div>
          </div>

        </div>
      )}
    </div>
  );
}

/* COMPONENTS */

const StatBox = ({ label, value }) => (
  <div className="stat-box">
    <div className="stat-value">{value}</div>
    <div className="stat-label">{label}</div>
  </div>
);

const ClaimItem = ({ claim }) => (
  <div className="claim-item">
    <p className="claim-text">"{claim.text}"</p>
    <div className="claim-meta">
      {claim.video_title} • {claim.timestamp} • {claim.date}
    </div>
    <span className={`sentiment ${claim.sentiment.toLowerCase()}`}>
      {claim.sentiment}
    </span>
    <div className={`verification ${claim.status.toLowerCase().replace(" ", "-")}`}>
      {claim.status}
    </div>
  </div>
);

const NarrativeItem = ({ narrative }) => (
  <div className="narrative-item">
    <div className="narrative-header-row">
      <h4>{narrative.title}</h4>
      <div className={`narrative-badge ${narrative.level.toLowerCase()}`}>
        {narrative.level}
      </div>
    </div>

    <p className="narrative-description">{narrative.description}</p>

    <div className="narrative-meta">
      {narrative.claims} claims • {narrative.videos} videos • {narrative.activeRange}
    </div>

    <div className="prominence-bar">
      <div
        className="prominence-fill"
        style={{ width: `${narrative.prominence}%` }}
      />
    </div>
  </div>
);