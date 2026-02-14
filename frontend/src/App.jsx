import React, { useEffect, useRef, useState } from "react";

export default function App() {
  const canvasRef = useRef(null);
  const [apiMessage, setApiMessage] = useState("Loading...");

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
    </div>
  );
}
