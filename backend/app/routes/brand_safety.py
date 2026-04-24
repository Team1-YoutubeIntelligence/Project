"""
Brand Safety Report — computes actionable, data-driven brand safety
intelligence from claims, narratives, and comment data.

GET /api/channels/<channel_id>/brand_safety_report

All metrics are computed from stored data (no LLM calls), making this
endpoint fast and free to call.  Every number is traceable to specific
claims, narratives, or comments.

METRICS COMPUTED:
    content_risk_score      0-100 composite risk
    controversy_index       0-100 sentiment variance (high = polarizing)
    audience_health_score   0-100 from comment toxicity/sentiment
    content_consistency     0-100 how predictable the creator's stance is
    toxicity_ceiling        worst-case toxicity across all claims
    risk_factors            specific flagged items with evidence
    narrative_risks         per-narrative risk breakdown
    advertiser_suitability  categorical GO/CAUTION/AVOID
    verdict                 overall recommendation with reasoning
"""

import json
import math
import logging
import sqlite3
import time
from datetime import datetime, timezone
from flask import Blueprint, jsonify
from app.database import get_db

logger = logging.getLogger(__name__)

brand_safety_bp = Blueprint("brand_safety", __name__)

# ---------------------------------------------------------------------------
# Advertiser categories and their toxicity/controversy thresholds
# Lower threshold = more conservative buyer = flags at lower scores
# ---------------------------------------------------------------------------
ADVERTISER_CATEGORIES = {
    "Family & Children":       {"tox_thresh": 0.10, "controversy_thresh": 25, "icon": "👨‍👩‍👧‍👦"},
    "Health & Wellness":       {"tox_thresh": 0.15, "controversy_thresh": 30, "icon": "💊"},
    "Financial Services":      {"tox_thresh": 0.20, "controversy_thresh": 35, "icon": "🏦"},
    "Luxury & Fashion":        {"tox_thresh": 0.20, "controversy_thresh": 40, "icon": "👜"},
    "Consumer Electronics":    {"tox_thresh": 0.25, "controversy_thresh": 45, "icon": "📱"},
    "Gaming & Entertainment":  {"tox_thresh": 0.35, "controversy_thresh": 55, "icon": "🎮"},
    "News & Current Affairs":  {"tox_thresh": 0.40, "controversy_thresh": 65, "icon": "📰"},
    "Edgy / Direct-to-Consumer": {"tox_thresh": 0.50, "controversy_thresh": 75, "icon": "🔥"},
}


# ---------------------------------------------------------------------------
# Core computation helpers
# ---------------------------------------------------------------------------

def _std_dev(values: list[float]) -> float:
    """Population standard deviation."""
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return math.sqrt(variance)


def _percentile(values: list[float], p: float) -> float:
    """Compute p-th percentile (0-100)."""
    if not values:
        return 0.0
    sorted_v = sorted(values)
    k = (len(sorted_v) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_v[int(k)]
    return sorted_v[f] * (c - k) + sorted_v[c] * (k - f)


def _clamp(v, lo=0, hi=100):
    return max(lo, min(hi, v))


# ---------------------------------------------------------------------------
# Data fetchers
# ---------------------------------------------------------------------------

def _fetch_claims_data(channel_id: str, conn) -> list[dict]:
    """All claims for this channel with their narrative associations."""
    cur = conn.cursor()
    cur.execute("""
        SELECT
            c.id AS claim_id,
            c.claim_text,
            c.sentiment,
            c.toxicity,
            c.timestamp AS claim_date,
            v.video_id,
            v.title AS video_title,
            v.view_count,
            v.published_at
        FROM claims c
        JOIN videos v ON c.video_id = v.video_id
        WHERE v.channel_id = ?
        ORDER BY v.published_at DESC
    """, (channel_id,))
    claims = [dict(r) for r in cur.fetchall()]

    # Attach narrative labels
    for claim in claims:
        cur.execute("""
            SELECT n.id, n.narrative_label, n.description
            FROM narratives n
            JOIN claim_narrative_map cnm ON n.id = cnm.narrative_id
            WHERE cnm.claim_id = ?
        """, (claim["claim_id"],))
        claim["narratives"] = [dict(r) for r in cur.fetchall()]

    return claims


def _fetch_comment_aggregates(channel_id: str, conn) -> dict:
    """Aggregate comment metrics across all videos for this channel."""
    cur = conn.cursor()
    cur.execute("""
        SELECT
            COUNT(*)                            AS total_comments,
            AVG(cm.sentiment_score)             AS avg_sentiment,
            AVG(cm.toxicity_score)              AS avg_toxicity,
            SUM(CASE WHEN cm.brand_safety_flag = 1 THEN 1 ELSE 0 END) AS brand_flags,
            SUM(CASE WHEN cm.sentiment_label = 'positive' THEN 1 ELSE 0 END) AS positive_count,
            SUM(CASE WHEN cm.sentiment_label = 'negative' THEN 1 ELSE 0 END) AS negative_count,
            SUM(CASE WHEN cm.sentiment_label = 'neutral' THEN 1 ELSE 0 END)  AS neutral_count,
            SUM(CASE WHEN cm.sentiment_label = 'mixed' THEN 1 ELSE 0 END)    AS mixed_count,
            SUM(CASE WHEN cm.toxicity_score > 0.5 THEN 1 ELSE 0 END)         AS high_tox_comments
        FROM comments cm
        JOIN videos v ON cm.video_id = v.video_id
        WHERE v.channel_id = ?
          AND cm.sentiment_status = 'analyzed'
    """, (channel_id,))
    row = cur.fetchone()
    return dict(row) if row else {}


def _fetch_video_sentiment_aggs(channel_id: str, conn) -> list[dict]:
    """Per-video comment sentiment aggregates."""
    cur = conn.cursor()
    cur.execute("""
        SELECT
            vcs.*,
            v.title,
            v.view_count
        FROM video_comment_sentiment vcs
        JOIN videos v ON vcs.video_id = v.video_id
        WHERE v.channel_id = ?
    """, (channel_id,))
    return [dict(r) for r in cur.fetchall()]


# ---------------------------------------------------------------------------
# Metric computations
# ---------------------------------------------------------------------------

def _compute_controversy_index(claims: list[dict]) -> dict:
    """
    Controversy = sentiment polarization.
    High std dev in sentiment = audience/creator takes extreme positions.
    Pure averages hide this: a creator with 50% very positive and 50% very
    negative claims averages to 'neutral' but is actually highly controversial.

    Returns 0-100 score + the most controversial claims as evidence.
    """
    sentiments = [float(c.get("sentiment") or 0) for c in claims]
    if len(sentiments) < 3:
        return {"score": 0, "evidence": [], "label": "Insufficient Data"}

    std = _std_dev(sentiments)
    # Map std dev (0 to ~0.5 range) to 0-100
    # std of 0.3+ is extremely polarizing
    raw = _clamp(std * 250, 0, 100)

    # Find the most polarizing claims (furthest from mean)
    mean_sent = sum(sentiments) / len(sentiments)
    claim_deviations = []
    for c in claims:
        s = float(c.get("sentiment") or 0)
        claim_deviations.append({
            "claim_text": c["claim_text"],
            "sentiment": round(s, 3),
            "deviation": round(abs(s - mean_sent), 3),
            "video_title": c.get("video_title", ""),
        })
    claim_deviations.sort(key=lambda x: x["deviation"], reverse=True)

    label = "Low" if raw < 30 else "Moderate" if raw < 60 else "High"
    return {
        "score": round(raw),
        "label": label,
        "sentiment_std_dev": round(std, 4),
        "sentiment_mean": round(mean_sent, 4),
        "most_polarizing_claims": claim_deviations[:5],
    }


def _compute_audience_health(comment_agg: dict, video_sents: list[dict]) -> dict:
    """
    Audience Health = how safe/engaged is the audience.
    High toxicity in comments, lots of brand safety flags, negative skew
    = unhealthy audience for advertisers.
    """
    total = comment_agg.get("total_comments") or 0
    if total == 0:
        return {"score": None, "label": "No Comment Data", "details": {}}

    avg_tox = float(comment_agg.get("avg_toxicity") or 0)
    high_tox_pct = (comment_agg.get("high_tox_comments") or 0) / total
    flag_pct = (comment_agg.get("brand_flags") or 0) / total
    neg_pct = (comment_agg.get("negative_count") or 0) / total
    pos_pct = (comment_agg.get("positive_count") or 0) / total

    # Score: 100 = perfectly healthy audience, 0 = toxic cesspool
    # Weighted: toxicity is strongest signal, then negativity, then flags
    penalty = (
        avg_tox * 40 +           # avg toxicity (0-1) * 40
        high_tox_pct * 25 +      # % highly toxic comments * 25
        flag_pct * 20 +          # % brand-flagged * 20
        neg_pct * 15             # % negative sentiment * 15
    )
    score = _clamp(100 - penalty, 0, 100)

    label = "Healthy" if score >= 70 else "Mixed" if score >= 40 else "Toxic"

    # Find worst video by audience toxicity
    worst_video = None
    if video_sents:
        worst = max(video_sents, key=lambda v: float(v.get("avg_toxicity") or 0))
        if float(worst.get("avg_toxicity") or 0) > 0.2:
            worst_video = {
                "title": worst.get("title", ""),
                "avg_toxicity": round(float(worst.get("avg_toxicity") or 0), 3),
                "brand_safety_flags": worst.get("brand_safety_flags", 0),
            }

    return {
        "score": round(score),
        "label": label,
        "details": {
            "total_comments_analyzed": total,
            "avg_toxicity": round(avg_tox, 4),
            "high_toxicity_comment_pct": round(high_tox_pct * 100, 1),
            "brand_safety_flag_pct": round(flag_pct * 100, 1),
            "positive_pct": round(pos_pct * 100, 1),
            "negative_pct": round(neg_pct * 100, 1),
        },
        "worst_video": worst_video,
    }


def _compute_content_consistency(claims: list[dict]) -> dict:
    """
    Content Consistency = how predictable is this creator's stance.
    Advertisers prefer creators whose content stays in a narrow band;
    wild swings signal unpredictability.

    Uses coefficient of variation on toxicity and inter-quartile range
    on sentiment.
    """
    toxicities = [float(c.get("toxicity") or 0) for c in claims]
    sentiments = [float(c.get("sentiment") or 0) for c in claims]

    if len(claims) < 3:
        return {"score": None, "label": "Insufficient Data"}

    # IQR of sentiment (measures spread of the middle 50%)
    q25 = _percentile(sentiments, 25)
    q75 = _percentile(sentiments, 75)
    iqr = q75 - q25  # range 0 to ~1

    # Toxicity range (P95 - P5)
    tox_p5 = _percentile(toxicities, 5)
    tox_p95 = _percentile(toxicities, 95)
    tox_range = tox_p95 - tox_p5

    # Score: 100 = very consistent, 0 = wildly variable
    inconsistency = (iqr * 60) + (tox_range * 40)
    score = _clamp(100 - inconsistency * 100, 0, 100)

    label = "Stable" if score >= 70 else "Variable" if score >= 40 else "Unpredictable"
    return {
        "score": round(score),
        "label": label,
        "sentiment_iqr": round(iqr, 4),
        "toxicity_range_p5_p95": round(tox_range, 4),
    }


def _compute_narrative_risks(claims: list[dict]) -> list[dict]:
    """
    Per-narrative risk assessment.  Each narrative gets its own
    toxicity score, sentiment profile, and risk classification.
    """
    nar_map = {}
    for c in claims:
        for n in c.get("narratives", []):
            nid = n["id"]
            if nid not in nar_map:
                nar_map[nid] = {
                    "id": nid,
                    "label": n.get("narrative_label", f"Narrative #{nid}"),
                    "description": n.get("description", ""),
                    "sentiments": [],
                    "toxicities": [],
                    "claim_count": 0,
                    "claim_samples": [],
                }
            entry = nar_map[nid]
            entry["sentiments"].append(float(c.get("sentiment") or 0))
            entry["toxicities"].append(float(c.get("toxicity") or 0))
            entry["claim_count"] += 1
            if len(entry["claim_samples"]) < 3:
                entry["claim_samples"].append(c["claim_text"][:120])

    results = []
    for entry in nar_map.values():
        avg_tox = sum(entry["toxicities"]) / len(entry["toxicities"])
        avg_sent = sum(entry["sentiments"]) / len(entry["sentiments"])
        max_tox = max(entry["toxicities"])
        sent_std = _std_dev(entry["sentiments"])

        # Risk classification
        if avg_tox > 0.35 or max_tox > 0.6:
            risk = "High"
        elif avg_tox > 0.20 or sent_std > 0.3:
            risk = "Moderate"
        else:
            risk = "Low"

        results.append({
            "id": entry["id"],
            "label": entry["label"],
            "description": entry["description"],
            "claim_count": entry["claim_count"],
            "avg_toxicity": round(avg_tox, 4),
            "max_toxicity": round(max_tox, 4),
            "avg_sentiment": round(avg_sent, 4),
            "sentiment_volatility": round(sent_std, 4),
            "risk_level": risk,
            "claim_samples": entry["claim_samples"],
        })

    results.sort(key=lambda x: ({"High": 0, "Moderate": 1, "Low": 2}[x["risk_level"]], -x["claim_count"]))
    return results


def _compute_risk_factors(claims, controversy, audience, narrative_risks, comment_agg) -> list[dict]:
    """
    Extract specific, evidence-backed risk factors that a brand buyer
    can act on.  Each factor has a severity, description, and evidence.
    """
    factors = []
    toxicities = [float(c.get("toxicity") or 0) for c in claims]

    # 1. Toxicity ceiling
    if toxicities:
        p95_tox = _percentile(toxicities, 95)
        if p95_tox > 0.3:
            worst_claims = sorted(claims, key=lambda c: float(c.get("toxicity") or 0), reverse=True)[:3]
            factors.append({
                "severity": "high" if p95_tox > 0.5 else "medium",
                "category": "Content Toxicity",
                "description": f"95th percentile toxicity is {p95_tox:.0%} — some content exceeds safe thresholds",
                "evidence": [c["claim_text"][:100] for c in worst_claims],
            })

    # 2. Controversy
    if controversy.get("score", 0) >= 50:
        factors.append({
            "severity": "high" if controversy["score"] >= 70 else "medium",
            "category": "Content Polarization",
            "description": f"Controversy index of {controversy['score']}/100 — creator takes strongly opposing stances across content",
            "evidence": [p["claim_text"][:100] for p in controversy.get("most_polarizing_claims", [])[:2]],
        })

    # 3. Audience toxicity
    if audience.get("score") is not None and audience["score"] < 50:
        det = audience.get("details", {})
        factors.append({
            "severity": "high" if audience["score"] < 30 else "medium",
            "category": "Audience Toxicity",
            "description": f"Audience health score {audience['score']}/100 — {det.get('high_toxicity_comment_pct', 0):.0f}% of comments are high-toxicity",
            "evidence": [],
        })

    # 4. Brand safety flags in comments
    flags = comment_agg.get("brand_flags") or 0
    total = comment_agg.get("total_comments") or 0
    if flags > 0 and total > 0:
        pct = flags / total * 100
        factors.append({
            "severity": "high" if pct > 5 else "medium" if pct > 1 else "low",
            "category": "Brand Safety Flags",
            "description": f"{flags} comments ({pct:.1f}%) flagged for brand safety concerns",
            "evidence": [],
        })

    # 5. High-risk narratives
    high_risk_nars = [n for n in narrative_risks if n["risk_level"] == "High"]
    if high_risk_nars:
        factors.append({
            "severity": "high",
            "category": "High-Risk Narratives",
            "description": f"{len(high_risk_nars)} narrative(s) classified as high-risk",
            "evidence": [f"{n['label']} (toxicity: {n['avg_toxicity']:.0%})" for n in high_risk_nars[:3]],
        })

    # 6. Negative claim concentration
    if claims:
        neg_claims = [c for c in claims if float(c.get("sentiment") or 0) < -0.2]
        neg_pct = len(neg_claims) / len(claims) * 100
        if neg_pct > 25:
            factors.append({
                "severity": "medium" if neg_pct < 50 else "high",
                "category": "Negative Content Skew",
                "description": f"{neg_pct:.0f}% of claims have negative sentiment — content leans critical/negative",
                "evidence": [c["claim_text"][:100] for c in neg_claims[:2]],
            })

    factors.sort(key=lambda f: {"high": 0, "medium": 1, "low": 2}[f["severity"]])
    return factors


def _compute_advertiser_suitability(avg_tox, controversy_score, audience_score) -> list[dict]:
    """
    For each advertiser category, compute a GO / CAUTION / AVOID verdict
    based on that category's specific thresholds.
    """
    results = []
    for category, thresholds in ADVERTISER_CATEGORIES.items():
        tox_ok = avg_tox <= thresholds["tox_thresh"]
        cont_ok = controversy_score <= thresholds["controversy_thresh"]

        if tox_ok and cont_ok:
            verdict = "Safe"
        elif not tox_ok and not cont_ok:
            verdict = "Avoid"
        else:
            verdict = "Caution"

        reason_parts = []
        if not tox_ok:
            reason_parts.append(f"toxicity ({avg_tox:.0%}) exceeds {thresholds['tox_thresh']:.0%} limit")
        if not cont_ok:
            reason_parts.append(f"controversy ({controversy_score}) exceeds {thresholds['controversy_thresh']} limit")

        results.append({
            "category": category,
            "icon": thresholds["icon"],
            "verdict": verdict,
            "reason": "; ".join(reason_parts) if reason_parts else "Within acceptable thresholds",
        })
    return results


def _compute_composite_risk(avg_tox, controversy_score, audience_score,
                            consistency_score, toxicity_ceiling) -> dict:
    """
    Composite content risk score: 0 (safest) to 100 (most dangerous).

    Weights reflect what brand buyers actually care about:
    - Toxicity ceiling (P95) is weighted highest because one viral toxic
      clip can sink a sponsorship
    - Controversy matters because polarizing creators attract boycotts
    - Audience health matters because toxic audiences reflect on sponsors
    - Consistency matters because unpredictable creators are risky bets
    """
    # Handle missing scores
    aud = audience_score if audience_score is not None else 50
    cons = consistency_score if consistency_score is not None else 50

    risk = (
        toxicity_ceiling * 100 * 0.30 +   # 30% weight: worst-case toxicity
        controversy_score * 0.25 +          # 25% weight: polarization
        (100 - aud) * 0.25 +               # 25% weight: audience toxicity (inverted)
        (100 - cons) * 0.20                 # 20% weight: unpredictability (inverted)
    )
    score = round(_clamp(risk, 0, 100))

    if score < 25:
        verdict, color = "LOW RISK — Safe for most advertisers", "green"
    elif score < 50:
        verdict, color = "MODERATE RISK — Suitable with category restrictions", "yellow"
    elif score < 75:
        verdict, color = "ELEVATED RISK — Caution advised, review risk factors", "orange"
    else:
        verdict, color = "HIGH RISK — Significant brand safety concerns", "red"

    return {
        "score": score,
        "verdict": verdict,
        "color": color,
        "weights": {
            "toxicity_ceiling": 0.30,
            "controversy": 0.25,
            "audience_health": 0.25,
            "consistency": 0.20,
        },
    }


# ---------------------------------------------------------------------------
# Snapshot storage for historical trends & benchmarking
# ---------------------------------------------------------------------------

def _ensure_snapshot_table(conn):
    """Create the snapshots table if it doesn't exist."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS brand_safety_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            assessed_at TEXT NOT NULL,
            composite_score INTEGER NOT NULL,
            controversy_score INTEGER NOT NULL,
            audience_health_score INTEGER,
            consistency_score INTEGER,
            toxicity_ceiling REAL NOT NULL,
            avg_toxicity REAL NOT NULL,
            total_claims INTEGER NOT NULL,
            UNIQUE(channel_id, assessed_at)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_bss_channel
        ON brand_safety_snapshots(channel_id, assessed_at DESC)
    """)
    conn.commit()


def _save_snapshot(channel_id, composite_score, controversy_score,
                   audience_score, consistency_score, tox_ceiling,
                   avg_tox, total_claims, conn):
    """Store a point-in-time snapshot for trending and benchmarking."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        conn.execute("""
            INSERT OR REPLACE INTO brand_safety_snapshots
                (channel_id, assessed_at, composite_score, controversy_score,
                 audience_health_score, consistency_score, toxicity_ceiling,
                 avg_toxicity, total_claims)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (channel_id, today, composite_score, controversy_score,
              audience_score, consistency_score, tox_ceiling, avg_tox,
              total_claims))
        conn.commit()
    except Exception:
        logger.debug("[BrandSafety] Snapshot save skipped (non-critical)")


def _fetch_trend(channel_id, conn, limit=10):
    """Return the last N snapshots for this channel, newest first."""
    cur = conn.cursor()
    cur.execute("""
        SELECT assessed_at, composite_score, controversy_score,
               audience_health_score, consistency_score, toxicity_ceiling
        FROM brand_safety_snapshots
        WHERE channel_id = ?
        ORDER BY assessed_at DESC
        LIMIT ?
    """, (channel_id, limit))
    return [dict(r) for r in cur.fetchall()]


def _compute_benchmarks(channel_id, composite_score, controversy_score,
                        audience_score, consistency_score, tox_ceiling, conn):
    """
    Compute percentile ranks for this channel vs all assessed channels.
    Returns percentile (0-100) for each metric: e.g. 78 means riskier
    than 78% of assessed creators.
    """
    cur = conn.cursor()
    # Get latest snapshot per channel (excluding this one, then we'll add it)
    cur.execute("""
        SELECT channel_id,
               composite_score, controversy_score,
               audience_health_score, consistency_score, toxicity_ceiling
        FROM brand_safety_snapshots s1
        WHERE assessed_at = (
            SELECT MAX(assessed_at) FROM brand_safety_snapshots s2
            WHERE s2.channel_id = s1.channel_id
        )
    """)
    rows = [dict(r) for r in cur.fetchall()]

    total = len(rows)
    if total < 2:
        return None  # Not enough data to benchmark

    def pct_rank(metric_key, this_val, higher_is_riskier=True):
        vals = [float(r.get(metric_key) or 0) for r in rows if r.get(metric_key) is not None]
        if not vals:
            return None
        if higher_is_riskier:
            below = sum(1 for v in vals if v < this_val)
        else:
            below = sum(1 for v in vals if v > this_val)
        return round(below / len(vals) * 100)

    return {
        "total_channels_assessed": total,
        "composite_percentile": pct_rank("composite_score", composite_score),
        "controversy_percentile": pct_rank("controversy_score", controversy_score),
        "audience_health_percentile": pct_rank("audience_health_score",
                                                audience_score if audience_score is not None else 50,
                                                higher_is_riskier=False),
        "consistency_percentile": pct_rank("consistency_score",
                                           consistency_score if consistency_score is not None else 50,
                                           higher_is_riskier=False),
        "toxicity_ceiling_percentile": pct_rank("toxicity_ceiling", tox_ceiling),
    }


# ---------------------------------------------------------------------------
# Per-video risk breakdown
# ---------------------------------------------------------------------------

def _compute_per_video_risk(claims: list[dict]) -> list[dict]:
    """
    Aggregate claims by video to show which specific videos are safest
    vs riskiest for sponsorship placement.
    """
    video_map = {}
    for c in claims:
        vid = c.get("video_id", "")
        if vid not in video_map:
            video_map[vid] = {
                "video_id": vid,
                "title": c.get("video_title", "Unknown"),
                "view_count": c.get("view_count", 0),
                "published_at": c.get("published_at", ""),
                "toxicities": [],
                "sentiments": [],
                "claim_count": 0,
            }
        entry = video_map[vid]
        entry["toxicities"].append(float(c.get("toxicity") or 0))
        entry["sentiments"].append(float(c.get("sentiment") or 0))
        entry["claim_count"] += 1

    results = []
    for entry in video_map.values():
        avg_tox = sum(entry["toxicities"]) / len(entry["toxicities"])
        max_tox = max(entry["toxicities"])
        avg_sent = sum(entry["sentiments"]) / len(entry["sentiments"])
        sent_std = _std_dev(entry["sentiments"]) if len(entry["sentiments"]) >= 2 else 0

        # Risk classification per video
        if avg_tox > 0.35 or max_tox > 0.6:
            risk_level = "High"
            verdict = "Avoid"
        elif avg_tox > 0.20 or sent_std > 0.3:
            risk_level = "Moderate"
            verdict = "Caution"
        else:
            risk_level = "Low"
            verdict = "Safe"

        results.append({
            "video_id": entry["video_id"],
            "title": entry["title"],
            "view_count": entry["view_count"],
            "published_at": entry["published_at"],
            "claim_count": entry["claim_count"],
            "avg_toxicity": round(avg_tox, 4),
            "max_toxicity": round(max_tox, 4),
            "avg_sentiment": round(avg_sent, 4),
            "sentiment_volatility": round(sent_std, 4),
            "risk_level": risk_level,
            "verdict": verdict,
        })

    # Sort: high risk first, then by view count descending
    results.sort(key=lambda x: (
        {"High": 0, "Moderate": 1, "Low": 2}[x["risk_level"]],
        -(x["view_count"] or 0)
    ))
    return results


# ---------------------------------------------------------------------------
# Financial risk estimation
# ---------------------------------------------------------------------------

def _estimate_financial_risk(subscriber_count, composite_score, avg_tox,
                             controversy_score, total_claims):
    """
    Simple financial risk model for advertiser context.
    Estimates negative impression exposure based on audience size and risk.

    This is a directional model, not actuarial — the point is to translate
    percentages into numbers a CFO/CMO can act on.
    """
    subs = subscriber_count or 0
    if subs == 0:
        return None

    # Estimate avg views per video (~5-15% of subscribers for active channels)
    est_views_per_video = subs * 0.08

    # Estimate negative-sentiment impression share
    neg_impression_rate = (composite_score / 100) * 0.3  # 30% of risk becomes neg impressions
    est_negative_impressions = round(est_views_per_video * neg_impression_rate)

    # Estimate brand-adjacent controversy probability over a 6-month deal
    # Higher controversy = higher chance one video goes viral negatively
    controversy_event_probability = min(controversy_score / 100, 0.95)

    # CPM-based cost estimate for a brand safety incident
    # Industry average: a controversy costs ~3-10x the sponsorship CPM in damage
    incident_cpm_multiplier = 5
    est_cpm = 12.0  # average YouTube CPM in dollars
    est_incident_cost_per_1k = est_cpm * incident_cpm_multiplier
    est_max_exposure = round(est_negative_impressions / 1000 * est_incident_cost_per_1k)

    # Risk tier
    if composite_score < 25:
        risk_tier = "Minimal"
    elif composite_score < 50:
        risk_tier = "Manageable"
    elif composite_score < 75:
        risk_tier = "Significant"
    else:
        risk_tier = "Critical"

    return {
        "risk_tier": risk_tier,
        "estimated_views_per_video": round(est_views_per_video),
        "estimated_negative_impressions": est_negative_impressions,
        "controversy_event_probability": round(controversy_event_probability * 100),
        "estimated_max_exposure_usd": est_max_exposure,
        "model_note": "Directional estimate based on subscriber count, composite risk score, and industry CPM averages. Not a financial guarantee.",
    }


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------

@brand_safety_bp.get("/api/channels/<channel_id>/brand_safety_report")
def get_brand_safety_report(channel_id: str):
    conn = get_db()
    try:
        # Ensure snapshot table exists
        _ensure_snapshot_table(conn)

        cur = conn.cursor()
        cur.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
        channel_row = cur.fetchone()
        if not channel_row:
            return jsonify({"error": f"Channel '{channel_id}' not found."}), 404
        channel = dict(channel_row)

        # Gather data
        claims = _fetch_claims_data(channel_id, conn)
        comment_agg = _fetch_comment_aggregates(channel_id, conn)
        video_sents = _fetch_video_sentiment_aggs(channel_id, conn)

        if not claims:
            return jsonify({
                "channel": channel,
                "report": None,
                "message": "No claims data available for this channel. Analyze videos first.",
            }), 200

        # Compute all metrics
        toxicities = [float(c.get("toxicity") or 0) for c in claims]
        avg_tox = sum(toxicities) / len(toxicities)
        tox_ceiling = _percentile(toxicities, 95)

        controversy = _compute_controversy_index(claims)
        audience = _compute_audience_health(comment_agg, video_sents)
        consistency = _compute_content_consistency(claims)
        narrative_risks = _compute_narrative_risks(claims)
        risk_factors = _compute_risk_factors(claims, controversy, audience, narrative_risks, comment_agg)

        composite = _compute_composite_risk(
            avg_tox,
            controversy["score"],
            audience.get("score"),
            consistency.get("score"),
            tox_ceiling,
        )

        suitability = _compute_advertiser_suitability(
            avg_tox,
            controversy["score"],
            audience.get("score"),
        )

        # --- New: per-video risk breakdown ---
        video_risks = _compute_per_video_risk(claims)

        # --- New: financial risk estimation ---
        financial_risk = _estimate_financial_risk(
            channel.get("subscriber_count"),
            composite["score"],
            avg_tox,
            controversy["score"],
            len(claims),
        )

        # --- New: save snapshot for trending & benchmarking ---
        _save_snapshot(
            channel_id, composite["score"], controversy["score"],
            audience.get("score"), consistency.get("score"),
            tox_ceiling, avg_tox, len(claims), conn,
        )

        # --- New: benchmark percentiles ---
        benchmarks = _compute_benchmarks(
            channel_id, composite["score"], controversy["score"],
            audience.get("score"), consistency.get("score"),
            tox_ceiling, conn,
        )

        # --- New: historical trend ---
        trend = _fetch_trend(channel_id, conn)

        report = {
            "composite_risk": composite,
            "controversy": controversy,
            "audience_health": audience,
            "content_consistency": consistency,
            "toxicity_ceiling": round(tox_ceiling, 4),
            "avg_toxicity": round(avg_tox, 4),
            "total_claims": len(claims),
            "narrative_risks": narrative_risks,
            "risk_factors": risk_factors,
            "advertiser_suitability": suitability,
            # New fields
            "video_risks": video_risks,
            "financial_risk": financial_risk,
            "benchmarks": benchmarks,
            "trend": trend,
        }

        return jsonify({"channel": channel, "report": report}), 200

    except sqlite3.Error as exc:
        logger.exception("[BrandSafety] Database error")
        return jsonify({"error": "Internal database error.", "detail": str(exc)}), 500
    except Exception as exc:
        logger.exception("[BrandSafety] Unexpected error")
        return jsonify({"error": "An unexpected error occurred.", "detail": str(exc)}), 500
    finally:
        conn.close()