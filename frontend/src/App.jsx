import { useState } from "react";
import "./App.css";

export default function App() {
  const [channelInput, setChannelInput] = useState("");
  const [channelData, setChannelData] = useState(null);
  const [videos, setVideos] = useState([]);
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [claims, setClaims] = useState([]);

const fetchJSON = async (url) => {
  const res = await fetch(url);

  if (!res.ok) {
    throw new Error(`Request failed: ${res.status}`);
  }

  const contentType = res.headers.get("content-type");

  if (!contentType || !contentType.includes("application/json")) {
    throw new Error("Response was not JSON");
  }

  return res.json();
};  

const handleAnalyze = async () => {
  try {
    setLoading(true);

    // ---- MOCK DATA (Frontend Demo Mode) ----
    const channels = [
      { channel_id: "1", name: "TechTruth", subscriber_count: 125000 },
      { channel_id: "2", name: "DailyNews", subscriber_count: 98000 },
      { channel_id: "3", name: "GamingLeaks", subscriber_count: 210000 },
    ];

    const videos = [
      { video_id: "v1", title: "AI is Taking Over", channel_id: "1" },
      { video_id: "v2", title: "Breaking News Today", channel_id: "2" },
      { video_id: "v3", title: "Top 10 Gaming Rumors", channel_id: "3" },
      { video_id: "v4", title: "Future of Tech", channel_id: "1" },
    ];

    const claims = [
      {
        claim_id: "c1",
        video_id: "v1",
        text: "AI will replace 80% of jobs by 2030",
        confidence: 0.72,
        status: "Unverified",
        category: "Technology"
      },
      {
        claim_id: "c2",
        video_id: "v1",
        text: "ChatGPT passed the bar exam",
        confidence: 0.91,
        status: "Likely True",
        category: "AI"
      },
      {
        claim_id: "c3",
        video_id: "v4",
        text: "Quantum computing will break encryption soon",
        confidence: 0.63,
        status: "Speculative",
        category: "Security"
      }
    ];
      // -----------------------------------------

    const matchedChannel = channels.find(c =>
      c.name.toLowerCase().includes(channelInput.toLowerCase())
    );

    setChannelData(matchedChannel || null);

    if (matchedChannel) {
      const channelVideos = videos.filter(
        v => v.channel_id === matchedChannel.channel_id
      );
      setVideos(channelVideos);
      const videoClaims = claims.filter(
        c => channelVideos.some(v => v.video_id === c.video_id)
      );
      setClaims(videoClaims);
    }

  } catch (error) {
    console.error("Error loading data:", error);
    alert("Error loading demo data.");
  } finally {
    setLoading(false);
  }
};

  return (
    <div className="app">

      {/* SEARCH */}
      <div className="search-container">
        <input
          type="text"
          placeholder="Enter YouTube channel name or URL..."
          value={channelInput}
          onChange={(e) => setChannelInput(e.target.value)}
          className="search-input"
        />
        <button onClick={handleAnalyze} className="search-button">
          Analyze
        </button>
      </div>

      {loading && <p>Fetching metadata & analyzing...</p>}

      {/* CHANNEL SUMMARY */}
      {channelData && (
        <div className="channel-card">
          <h2>{channelData.name}</h2>
          <div className="channel-stats">
            <div>
              <strong>{channelData.subscriber_count.toLocaleString()}</strong>
              <p>Subscribers</p>
            </div>
            <div>
              <strong>{videos.length}</strong>
              <p>Videos Analyzed</p>
            </div>
            <div>
              <strong>
                {claims.length}
              </strong>
              <p>Total Claims Found</p>
            </div>
          </div>
        </div>
      )}

      {/* VIDEO + CLAIMS SECTION */}
      {videos.length > 0 && (
        <div className="video-section">
          <h3>Recent Videos</h3>

          <div className="video-list">
            {videos.map((video) => {
              const videoSpecificClaims = claims.filter(
                (c) => c.video_id === video.video_id
              );

              return (
                <div key={video.video_id} className="video-card">
                  <div>
                    <h4>{video.title}</h4>

                    {videoSpecificClaims.length === 0 && (
                      <p>No claims detected.</p>
                    )}

                    {videoSpecificClaims.map((claim) => (
                      <div key={claim.claim_id} className="claim-card">
                        <p><strong>Claim:</strong> {claim.text}</p>
                        <p><strong>Category:</strong> {claim.category}</p>
                        <p>
                          <strong>Status:</strong> {claim.status} |{" "}
                          <strong>Confidence:</strong>{" "}
                          {(claim.confidence * 100).toFixed(0)}%
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}