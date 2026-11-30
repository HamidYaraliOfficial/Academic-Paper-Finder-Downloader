#!/usr/bin/env bash
# ============================================================================
#  Academic Paper Finder & Downloader - Linux Run Script
#  Author / Creator: Hamid Yarali (حمید یارعلی)
# ============================================================================
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
PID_FILE="$ROOT_DIR/.run.pid"
LOG_DIR="$ROOT_DIR/data/logs"
DEFAULT_PORT=8765
PORT=$DEFAULT_PORT

echo "============================================================"
echo " Academic Paper Finder & Downloader - Starting"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo

fail() {
    echo
    echo "============================================================"
    echo " Failed to start the application. See messages above."
    echo "============================================================"
    exit 1
}

# Step 1: Activate venv
if [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[FAILED] Virtual environment not found. Run scripts/install_linux.sh first."
    fail
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
echo "[OK] Virtual environment activated."

# Step 2: Verify frontend build
if [ ! -f "$FRONTEND_DIR/dist/index.html" ]; then
    echo "[WARN] frontend/dist was not found."
    echo "       Please run scripts/install_linux.sh or scripts/update_linux.sh first."
    fail
fi
echo "[OK] Frontend build found."

# Step 3: Port conflict detection
echo "[INFO] Checking if port $PORT is available..."
is_port_busy() {
    if command -v lsof >/dev/null 2>&1; then
        lsof -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
    elif command -v ss >/dev/null 2>&1; then
        ss -ltn 2>/dev/null | awk '{print $4}' | grep -q ":$1\$"
    else
        (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && { exec 3>&-; return 0; } || return 1
    fi
}
TRY_COUNT=0
while is_port_busy "$PORT"; do
    echo "[WARN] Port $PORT is already in use."
    PORT=$((PORT + 1))
    TRY_COUNT=$((TRY_COUNT + 1))
    if [ "$TRY_COUNT" -ge 10 ]; then
        echo "[FAILED] Could not find a free port after 10 attempts."
        fail
    fi
done
echo "[OK] Using port $PORT."
if [ "$PORT" -ne "$DEFAULT_PORT" ]; then
    echo "[NOTE] Default port $DEFAULT_PORT was busy. Using $PORT instead."
fi
echo

# Step 4: Start backend in background with nohup
mkdir -p "$LOG_DIR"
echo "[INFO] Starting backend server on http://127.0.0.1:$PORT ..."
(
    cd "$BACKEND_DIR" || exit 1
    APP_PORT="$PORT" nohup python3 -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" \
        > "$LOG_DIR/server.log" 2>&1 &
    echo $! > "$PID_FILE"
)
sleep 1
if [ -f "$PID_FILE" ]; then
    echo "[OK] Backend started with PID $(cat "$PID_FILE"). Written to .run.pid"
else
    echo "[WARN] Could not determine backend PID."
fi
echo

# Step 5: Wait for health endpoint
echo "[INFO] Waiting for the server to respond..."
WAIT_COUNT=0
until curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; do
    WAIT_COUNT=$((WAIT_COUNT + 1))
    if [ "$WAIT_COUNT" -ge 30 ]; then
        echo "[FAILED] Server did not respond within 60 seconds. Check data/logs/server.log"
        fail
    fi
    sleep 2
done
echo "[OK] Server is responding."
echo

# Step 6: Open browser
URL="http://127.0.0.1:$PORT"
echo "[INFO] Opening browser at $URL ..."
if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 &
else
    echo "[NOTE] xdg-open not found. Please open this URL manually: $URL"
fi
echo

echo "============================================================"
echo " Academic Paper Finder & Downloader is running."
echo " URL: $URL"
echo " Logs: data/logs/server.log"
echo " Run scripts/stop_linux.sh to stop the server."
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo
echo "Tailing server log (Ctrl+C stops watching, server keeps running) ..."
tail -n 20 -f "$LOG_DIR/server.log"
