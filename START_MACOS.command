#!/usr/bin/env bash
# ============================================================================
#  Academic Paper Finder & Downloader - ONE-CLICK START (macOS)
#  Author / Creator: Hamid Yarali (حمید یارعلی)
#
#  Just double-click this file in Finder (or run ./START_MACOS.command
#  from Terminal). It will install everything the FIRST time (Python venv,
#  backend deps, frontend deps + build, database, data folders), then
#  start the server and open your browser automatically on every run.
#  No separate "install" step is needed - this single file does both.
#
#  NOTE: the first time, macOS may require:  chmod +x START_MACOS.command
#  and/or right-click -> Open (to bypass Gatekeeper for an unsigned script).
# ============================================================================
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
DATA_DIR="$ROOT_DIR/data"
PID_FILE="$ROOT_DIR/.run.pid"
DEFAULT_PORT=8765
PORT=$DEFAULT_PORT

echo "============================================================"
echo " Academic Paper Finder & Downloader"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo

fail() {
    echo
    echo "============================================================"
    echo " Setup/start FAILED: $1"
    echo "============================================================"
    read -r -p "Press Enter to close..." _
    exit 1
}

if [ ! -x "$VENV_DIR/bin/python" ] || [ ! -f "$FRONTEND_DIR/dist/index.html" ]; then
    echo "[SETUP] First run detected - installing everything now."
    echo "        This happens only once and may take a few minutes."
    echo

    echo "[1/7] Checking Python 3..."
    if ! command -v python3 >/dev/null 2>&1; then
        fail "Python 3.11+ was not found. Install it from https://www.python.org/downloads/ and try again."
    fi
    PY_VER=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
    echo "[OK] Found Python $PY_VER"
    echo

    echo "[2/7] Checking Node.js..."
    if ! command -v node >/dev/null 2>&1; then
        fail "Node.js 18+ was not found. Install it from https://nodejs.org/ and try again."
    fi
    echo "[OK] Found Node.js $(node --version)"
    echo

    echo "[3/7] Creating Python virtual environment..."
    if [ ! -x "$VENV_DIR/bin/python" ]; then
        python3 -m venv "$VENV_DIR" || fail "Could not create the virtual environment."
    fi
    echo "[OK] Virtual environment ready."
    echo

    echo "[4/7] Installing backend dependencies..."
    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"
    pip install --upgrade pip >/dev/null
    pip install -r "$BACKEND_DIR/requirements.txt" || fail "Failed to install backend Python dependencies."
    echo "[OK] Backend dependencies installed."
    echo

    echo "[5/7] Installing and building the frontend..."
    (cd "$FRONTEND_DIR" && npm install) || fail "npm install failed."
    (cd "$FRONTEND_DIR" && npm run build) || fail "Frontend build failed."
    echo "[OK] Frontend built."
    echo

    echo "[6/7] Preparing data folders and configuration..."
    mkdir -p "$DATA_DIR/database" "$DATA_DIR/projects" "$DATA_DIR/downloads" "$DATA_DIR/reports" "$DATA_DIR/logs" "$DATA_DIR/cache"
    if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
        cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    fi
    echo "[OK] Data folders ready."
    echo

    echo "[7/7] Initializing database..."
    (cd "$BACKEND_DIR" && python -c "from app.database.session import init_db; init_db()" 2>/dev/null) || true
    echo "[OK] Setup complete."
    echo
else
    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"
    echo "[OK] Already installed - skipping setup."
    echo
fi

echo "[INFO] Checking if port $PORT is available..."
TRY_COUNT=0
while lsof -i ":$PORT" -sTCP:LISTEN >/dev/null 2>&1; do
    PORT=$((PORT + 1))
    TRY_COUNT=$((TRY_COUNT + 1))
    if [ "$TRY_COUNT" -ge 10 ]; then
        fail "Could not find a free port after 10 attempts."
    fi
done
if [ "$PORT" -ne "$DEFAULT_PORT" ]; then
    echo "[NOTE] Default port $DEFAULT_PORT was busy. Using $PORT instead."
fi
echo "[OK] Using port $PORT."
echo

echo "[INFO] Starting the server on http://127.0.0.1:$PORT ..."
cd "$BACKEND_DIR"
APP_PORT="$PORT" nohup python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" > "$DATA_DIR/logs/server.log" 2>&1 &
SERVER_PID=$!
echo "$SERVER_PID" > "$PID_FILE"
cd "$ROOT_DIR"

echo "[INFO] Waiting for the server to respond..."
WAIT_COUNT=0
until curl -sf "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; do
    WAIT_COUNT=$((WAIT_COUNT + 1))
    if [ "$WAIT_COUNT" -ge 30 ]; then
        fail "Server did not respond within 60 seconds. Check data/logs/server.log"
    fi
    sleep 2
done
echo "[OK] Server is running."
echo

open "http://127.0.0.1:$PORT" >/dev/null 2>&1 &

echo "============================================================"
echo " Academic Paper Finder & Downloader is running."
echo " URL: http://127.0.0.1:$PORT"
echo " PID: $SERVER_PID (saved to .run.pid)"
echo " Run scripts/stop_macos.command to stop it."
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo
echo "Tailing server log (Ctrl+C stops watching, server keeps running)..."
tail -n 20 -f "$DATA_DIR/logs/server.log" 2>/dev/null
