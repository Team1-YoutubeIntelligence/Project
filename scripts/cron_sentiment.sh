#!/bin/bash
# =============================================================================
# cron_sentiment.sh — Daily comment sentiment analysis
#
# Install cron job:
#   crontab -e
#   0 2 * * * /data/apps/repo/backend/scripts/cron_sentiment.sh >> /data/logs/cron_sentiment.log 2>&1
#
# This processes 200 comments per API key per day.
# With 6 keys: 1,200 comments/day automatically.
# =============================================================================

set -euo pipefail

BACKEND_DIR="/data/apps/repo/backend"
VENV_PYTHON="$BACKEND_DIR/venv/bin/python3"
SCRIPT="/data/apps/repo/scripts/cron_sentiment.py"
LOG_DIR="/data/logs"

# Ensure log directory exists
mkdir -p "$LOG_DIR"

# Load environment variables
if [ -f "$BACKEND_DIR/.env" ]; then
    set -a
    source "$BACKEND_DIR/.env"
    set +a
fi

# Change to backend directory (required for imports)
cd "$BACKEND_DIR"

echo ""
echo "$(date '+%Y-%m-%d %H:%M:%S') ─── Starting daily sentiment analysis ───"

# Run with default 200 comments per key
PYTHONPATH="$BACKEND_DIR" $VENV_PYTHON "$SCRIPT" --per-key 200

echo "$(date '+%Y-%m-%d %H:%M:%S') ─── Finished ───"
echo ""
