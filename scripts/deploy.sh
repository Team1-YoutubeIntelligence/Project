#!/usr/bin/env bash
# ============================================================================
# BRANDSAFE — Server-Side Deploy Script
# ============================================================================
# Location: /data/apps/scripts/deploy.sh
# Usage:    deploy [backend|frontend|all|rollback]
#
# This script handles deployments directly on the dev server.
# It can be run manually by any developer or triggered by GitHub Actions.
# ============================================================================

set -euo pipefail

# ── Configuration ──────────────────────────────────────────────────────────
REPO_DIR="/data/apps/repo"
BACKEND_DIR="/data/apps/backend"
FRONTEND_DIR="/data/apps/frontend"
LOG_DIR="/data/logs"
DEPLOY_LOG="$LOG_DIR/deploy.log"
BACKUP_DIR="/data/backups/deploys"
FLASK_SERVICE="flask-app"
FLASK_PORT=31337
HEALTH_ENDPOINT="http://127.0.0.1:${FLASK_PORT}/api/health"
CHROMA_ENDPOINT="http://127.0.0.1:8000/api/v1/heartbeat"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
GIT_REMOTE="origin"
GIT_BRANCH="main"

# ── Colors ─────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

log()   { echo -e "${BLUE}[$(date +%H:%M:%S)]${NC} $1" | tee -a "$DEPLOY_LOG"; }
ok()    { echo -e "${GREEN}  ✅ $1${NC}" | tee -a "$DEPLOY_LOG"; }
warn()  { echo -e "${YELLOW}  ⚠️  $1${NC}" | tee -a "$DEPLOY_LOG"; }
fail()  { echo -e "${RED}  ❌ $1${NC}" | tee -a "$DEPLOY_LOG"; exit 1; }
info()  { echo -e "${CYAN}  ℹ️  $1${NC}" | tee -a "$DEPLOY_LOG"; }

# ── Pre-flight Checks ─────────────────────────────────────────────────────
preflight() {
    log "Running pre-flight checks..."

    # Ensure we're on the dev server
    if [ ! -d "$REPO_DIR" ]; then
        fail "Repo directory $REPO_DIR not found. Are you on the dev server?"
    fi

    # Ensure required directories exist
    mkdir -p "$BACKUP_DIR" "$LOG_DIR"

    # Check services are reachable
    if ! systemctl is-active --quiet "$FLASK_SERVICE" 2>/dev/null; then
        warn "Flask service is not running — will attempt to start after deploy"
    fi

    if ! systemctl is-active --quiet nginx 2>/dev/null; then
        warn "Nginx is not running — will attempt to reload after deploy"
    fi

    ok "Pre-flight checks passed"
}

# ── Git Pull ───────────────────────────────────────────────────────────────
pull_latest() {
    log "Pulling latest from $GIT_REMOTE/$GIT_BRANCH..."
    cd "$REPO_DIR"

    # Stash any local changes (shouldn't be any on server)
    git stash --quiet 2>/dev/null || true

    # Fetch and reset to remote
    git fetch "$GIT_REMOTE" "$GIT_BRANCH"
    git reset --hard "$GIT_REMOTE/$GIT_BRANCH"

    CURRENT_COMMIT=$(git rev-parse --short HEAD)
    COMMIT_MSG=$(git log -1 --pretty=format:"%s" HEAD)
    COMMIT_AUTHOR=$(git log -1 --pretty=format:"%an" HEAD)

    ok "Updated to $CURRENT_COMMIT — \"$COMMIT_MSG\" by $COMMIT_AUTHOR"
}

# ── Backup ─────────────────────────────────────────────────────────────────
backup() {
    local target=$1
    log "Backing up $target..."

    if [ "$target" = "backend" ] || [ "$target" = "all" ]; then
        tar czf "$BACKUP_DIR/backend_${TIMESTAMP}.tar.gz" \
            --exclude='venv' --exclude='__pycache__' --exclude='.env' \
            -C "$(dirname $BACKEND_DIR)" "$(basename $BACKEND_DIR)" 2>/dev/null
        ok "Backend backed up → $BACKUP_DIR/backend_${TIMESTAMP}.tar.gz"
    fi

    if [ "$target" = "frontend" ] || [ "$target" = "all" ]; then
        if [ -d "$FRONTEND_DIR/dist" ]; then
            tar czf "$BACKUP_DIR/frontend_${TIMESTAMP}.tar.gz" \
                -C "$FRONTEND_DIR" dist 2>/dev/null
            ok "Frontend backed up → $BACKUP_DIR/frontend_${TIMESTAMP}.tar.gz"
        fi
    fi

    # Cleanup old backups (keep last 10)
    ls -t "$BACKUP_DIR"/backend_*.tar.gz 2>/dev/null | tail -n +11 | xargs rm -f 2>/dev/null || true
    ls -t "$BACKUP_DIR"/frontend_*.tar.gz 2>/dev/null | tail -n +11 | xargs rm -f 2>/dev/null || true
}

# ── Deploy Backend ─────────────────────────────────────────────────────────
deploy_backend() {
    log "Deploying backend..."

    # Sync files (preserve venv, .env, and pycache)
    rsync -av --delete \
        --exclude='venv/' \
        --exclude='.env' \
        --exclude='__pycache__/' \
        --exclude='*.pyc' \
        --exclude='*.sqlite' \
        --exclude='*.db' \
        "$REPO_DIR/backend/" "$BACKEND_DIR/"

    # Install/update dependencies
    cd "$BACKEND_DIR"
    if [ -d "venv" ]; then
        source venv/bin/activate
    else
        warn "No venv found — creating one"
        python3 -m venv venv
        source venv/bin/activate
    fi

    pip install -r requirements.txt --quiet --disable-pip-version-check
    ok "Python dependencies installed"

    # Run database migrations if script exists
    if [ -f "migrate.py" ]; then
        python migrate.py
        ok "Database migrations applied"
    fi

    # Restart Flask/Gunicorn
    sudo systemctl restart "$FLASK_SERVICE"
    sleep 2

    # Verify Flask is up
    if systemctl is-active --quiet "$FLASK_SERVICE"; then
        ok "Flask service restarted"
    else
        fail "Flask service failed to start — check: sudo journalctl -u $FLASK_SERVICE -n 30"
    fi

    # Health check
    local status
    status=$(curl -s -o /dev/null -w '%{http_code}' "$HEALTH_ENDPOINT" 2>/dev/null || echo "000")
    if [ "$status" = "200" ]; then
        ok "Backend health check passed (HTTP $status)"
    else
        fail "Backend health check FAILED (HTTP $status)"
    fi
}

# ── Deploy Frontend ────────────────────────────────────────────────────────
deploy_frontend() {
    log "Deploying frontend..."

    cd "$REPO_DIR/frontend"

    # Install dependencies
    npm ci --production=false --silent 2>&1 | tail -1
    ok "Node dependencies installed"

    # Build
    npm run build
    if [ ! -d "dist" ]; then
        fail "Frontend build failed — no dist/ directory"
    fi
    ok "Frontend built ($(du -sh dist/ | cut -f1))"

    # Sync to Nginx root
    rsync -av --delete "$REPO_DIR/frontend/dist/" "$FRONTEND_DIR/dist/"

    # Reload Nginx (no downtime)
    sudo systemctl reload nginx
    ok "Nginx reloaded"

    # Verify
    local status
    status=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1/ 2>/dev/null || echo "000")
    if [ "$status" = "200" ] || [ "$status" = "301" ] || [ "$status" = "302" ]; then
        ok "Frontend health check passed (HTTP $status)"
    else
        warn "Frontend returned HTTP $status (might need HTTPS)"
    fi
}

# ── Rollback ───────────────────────────────────────────────────────────────
rollback() {
    log "Rolling back to previous version..."

    # Find latest backend backup
    local latest_backend
    latest_backend=$(ls -t "$BACKUP_DIR"/backend_*.tar.gz 2>/dev/null | head -1)

    # Find latest frontend backup
    local latest_frontend
    latest_frontend=$(ls -t "$BACKUP_DIR"/frontend_*.tar.gz 2>/dev/null | head -1)

    if [ -z "$latest_backend" ] && [ -z "$latest_frontend" ]; then
        fail "No backups found in $BACKUP_DIR"
    fi

    if [ -n "$latest_backend" ]; then
        info "Restoring backend from $latest_backend"
        cd "$(dirname $BACKEND_DIR)"
        # Preserve venv and .env
        tar xzf "$latest_backend" --exclude='venv' --exclude='.env'
        cd "$BACKEND_DIR"
        source venv/bin/activate
        pip install -r requirements.txt --quiet --disable-pip-version-check
        sudo systemctl restart "$FLASK_SERVICE"
        ok "Backend rolled back"
    fi

    if [ -n "$latest_frontend" ]; then
        info "Restoring frontend from $latest_frontend"
        cd "$FRONTEND_DIR"
        tar xzf "$latest_frontend"
        sudo systemctl reload nginx
        ok "Frontend rolled back"
    fi

    sleep 2
    local status
    status=$(curl -s -o /dev/null -w '%{http_code}' "$HEALTH_ENDPOINT" 2>/dev/null || echo "000")
    if [ "$status" = "200" ]; then
        ok "Rollback complete — health check passed"
    else
        fail "Rollback complete but health check failed (HTTP $status)"
    fi
}

# ── Docker Services Check ─────────────────────────────────────────────────
check_docker() {
    log "Checking Docker services..."

    cd /data/apps/docker

    # Ensure containers are running
    if ! docker compose ps --status running | grep -q "chroma"; then
        warn "ChromaDB container not running — starting..."
        docker compose up -d chromadb
        sleep 3
    fi

    local chroma_status
    chroma_status=$(curl -s -o /dev/null -w '%{http_code}' "$CHROMA_ENDPOINT" 2>/dev/null || echo "000")
    if [ "$chroma_status" = "200" ]; then
        ok "ChromaDB is healthy (HTTP $chroma_status)"
    else
        warn "ChromaDB returned HTTP $chroma_status"
    fi
}

# ── Status ─────────────────────────────────────────────────────────────────
status() {
    echo ""
    echo -e "${CYAN}══════════════════════════════════════════════════${NC}"
    echo -e "${CYAN}  BRANDSAFE — Server Status${NC}"
    echo -e "${CYAN}══════════════════════════════════════════════════${NC}"

    # Git info
    cd "$REPO_DIR" 2>/dev/null && {
        local commit=$(git rev-parse --short HEAD 2>/dev/null || echo "unknown")
        local msg=$(git log -1 --pretty=format:"%s" HEAD 2>/dev/null || echo "unknown")
        local when=$(git log -1 --pretty=format:"%ar" HEAD 2>/dev/null || echo "unknown")
        echo -e "  📋 Commit:  $commit — \"$msg\" ($when)"
    }

    # Services
    echo ""
    for svc in flask-app nginx docker; do
        if systemctl is-active --quiet "$svc" 2>/dev/null; then
            echo -e "  ${GREEN}●${NC} $svc is running"
        else
            echo -e "  ${RED}●${NC} $svc is stopped"
        fi
    done

    # HTTP checks
    echo ""
    local flask_status=$(curl -s -o /dev/null -w '%{http_code}' "$HEALTH_ENDPOINT" 2>/dev/null || echo "000")
    local nginx_status=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1/ 2>/dev/null || echo "000")
    local chroma_status=$(curl -s -o /dev/null -w '%{http_code}' "$CHROMA_ENDPOINT" 2>/dev/null || echo "000")

    echo -e "  Flask API:  HTTP $flask_status"
    echo -e "  Nginx:      HTTP $nginx_status"
    echo -e "  ChromaDB:   HTTP $chroma_status"

    # Backups
    echo ""
    local backup_count=$(ls "$BACKUP_DIR"/*.tar.gz 2>/dev/null | wc -l)
    echo -e "  📦 Backups: $backup_count in $BACKUP_DIR"

    echo -e "${CYAN}══════════════════════════════════════════════════${NC}"
    echo ""
}

# ── Main ───────────────────────────────────────────────────────────────────
main() {
    local command="${1:-all}"

    echo ""
    echo -e "${CYAN}══════════════════════════════════════════════════${NC}"
    echo -e "${CYAN}  BRANDSAFE Deploy — $(date '+%Y-%m-%d %H:%M:%S')${NC}"
    echo -e "${CYAN}══════════════════════════════════════════════════${NC}"
    echo ""

    case "$command" in
        backend)
            preflight
            pull_latest
            backup "backend"
            deploy_backend
            check_docker
            ;;
        frontend)
            preflight
            pull_latest
            backup "frontend"
            deploy_frontend
            ;;
        all)
            preflight
            pull_latest
            backup "all"
            deploy_backend
            deploy_frontend
            check_docker
            ;;
        rollback)
            preflight
            rollback
            ;;
        status)
            status
            ;;
        *)
            echo "Usage: deploy [backend|frontend|all|rollback|status]"
            echo ""
            echo "  all       — Full deploy: pull, backup, deploy backend + frontend (default)"
            echo "  backend   — Deploy backend only"
            echo "  frontend  — Deploy frontend only"
            echo "  rollback  — Restore from latest backup"
            echo "  status    — Show server status"
            exit 1
            ;;
    esac

    echo ""
    log "Done! 🎉"
    echo ""
}

main "$@"
