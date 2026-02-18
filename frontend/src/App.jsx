import React, { useEffect, useRef, useState } from "react";

export default function App() {
  const canvasRef = useRef(null);
  const [apiMessage, setApiMessage] = useState("Loading...");

  // For video metadata fetching
  const [videoId, setVideoId] = useState("VID001");
  const [videoMeta, setVideoMeta] = useState(null);
  const [videoError, setVideoError] = useState("");



  useEffect(() => {
    fetch("/api/hello")
      .then((r) => r.json())
      .then((data) => setApiMessage(data.message))
      .catch(() => setApiMessage("Failed to reach Flask API"));
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.font = "20px sans-serif";
    ctx.fillText("Team 1!! Lets Go!", 20, 40);
    ctx.font = "16px sans-serif";
    ctx.fillText(apiMessage, 20, 80);
  }, [apiMessage]);

  // Function to fetch video metadata
  const handleFetchMetadata = () => {
    setVideoError("");
    setVideoMeta(null);

    fetch(`http://localhost:31337/api/video/${videoId}`)
      .then((r) => {
        if (!r.ok) {
          throw new Error("Failed to fetch video metadata");
        }
        return r.json();
      })
      .then((data) => {
        setVideoMeta(data);
      })
      .catch((err) => {
        console.error(err);
        setVideoError("Could not load video metadata. Check the ID or backend.");
      });
  };


  return (
    <div style={{ padding: 16, fontFamily: "sans-serif" }}>
      <h1>Youtube Intelligence Platform - BRANDSAFE</h1>
      <p><b>API says:</b> {apiMessage}</p>

      <canvas
        ref={canvasRef}
        width={640}
        height={180}
        style={{ border: "1px solid #ccc", display: "block", marginTop: 12 }}
      />
      {/* --- Video Metadata Lookup UI --- */}
      <hr style={{ marginTop: 24, marginBottom: 16 }} />

      <h2>Video Metadata Lookup</h2>

      <div style={{ marginBottom: 8 }}>
        <label>
          Enter Video ID:{" "}
          <input value={videoId} onChange={(e) => setVideoId(e.target.value)}
            style={{ padding: 4, marginRight: 8 }}
          />
        </label>
        <button onClick={handleFetchMetadata}>Fetch Metadata</button>
      </div>

      {videoError && (
        <p style={{ color: "red" }}>{videoError}</p>
      )}

      {videoMeta && (
        <div style={{ marginTop: 12 }}>
          <h3>{videoMeta.title}</h3>
          <p><b>Description:</b> {videoMeta.description}</p>
          <p>
            <b>Channel:</b> {videoMeta.channel.name} (
            {videoMeta.channel.subscriber_count} subscribers)
          </p>
          <p>
            <b>Views:</b> {videoMeta.view_count} | <b>Likes:</b>{" "}
            {videoMeta.like_count} | <b>Comments:</b>{" "}
            {videoMeta.comment_count}
          </p>
        </div>
      )}
    </div>
  );
}
