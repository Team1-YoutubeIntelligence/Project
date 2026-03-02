/**
 * Format large numbers in compact notation (e.g., 1.25M, 452K).
 */
export function compactNumber(n) {
  if (n == null) return "—";
  const num = typeof n === "string" ? parseInt(n, 10) : n;
  if (isNaN(num)) return "—";
  if (num >= 1_000_000)
    return (num / 1_000_000).toFixed(2).replace(/\.?0+$/, "") + "M";
  if (num >= 1_000)
    return (num / 1_000).toFixed(1).replace(/\.0$/, "") + "K";
  return num.toLocaleString();
}

/**
 * Format an ISO 8601 date string into a readable format.
 * "2025-12-01T14:30:00Z" -> "Dec 1, 2025"
 */
export function formatDate(iso) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    return d.toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return iso;
  }
}

/**
 * Return a sentiment descriptor and CSS class based on score.
 */
export function sentimentInfo(score) {
  if (score == null) return { label: "Unknown", cls: "neutral" };
  const s = parseFloat(score);
  if (s >= 0.5) return { label: "Positive", cls: "positive" };
  if (s >= 0.2) return { label: "Mixed", cls: "mixed" };
  if (s >= -0.2) return { label: "Neutral", cls: "neutral" };
  return { label: "Negative", cls: "negative" };
}

/**
 * Return a toxicity descriptor and CSS class based on score.
 */
export function toxicityInfo(score) {
  if (score == null) return { label: "Unknown", cls: "neutral" };
  const t = parseFloat(score);
  if (t >= 0.6) return { label: "High", cls: "high" };
  if (t >= 0.3) return { label: "Moderate", cls: "moderate" };
  return { label: "Low", cls: "low" };
}

export function clamp(val, min = 0, max = 100) {
  return Math.max(min, Math.min(max, val));
}
