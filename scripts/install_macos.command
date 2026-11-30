#!/usr/bin/env bash
# ============================================================================
#  Academic Paper Finder & Downloader - macOS Installer
#  Author / Creator: Hamid Yarali (حمید یارعلی)
#
#  HOW TO RUN FROM FINDER (first time only):
#    1. Open Terminal, cd into the "scripts" folder of this project, and run:
#         chmod +x *.command
#    2. After that, you can double-click any .command file in Finder to run it.
#       (If macOS Gatekeeper blocks it: System Settings > Privacy & Security >
#        "Open Anyway", or right-click the file and choose "Open".)
# ============================================================================
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
DATA_DIR="$ROOT_DIR/data"

echo "============================================================"
echo " Academic Paper Finder & Downloader - macOS Installation"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo

fail() {
    echo
    echo "============================================================"
    echo " Installation FAILED. Please review the messages above."
    echo "============================================================"
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
}

echo "[1/10] Checking Python installation..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "[FAILED] python3 was not found on PATH."
    echo "         Install Python 3.11+ from https://www.python.org/downloads/ or 'brew install python@3.11'."
    fail
fi
PY_VER="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
PY_MAJOR="$(echo "$PY_VER" | cut -d. -f1)"
PY_MINOR="$(echo "$PY_VER" | cut -d. -f2)"
echo "        Found Python $PY_VER"
if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 11 ]; }; then
    echo "[FAILED] Python 3.11+ is required. Found $PY_VER."
    fail
fi
echo "[OK] Python version is compatible."
echo

echo "[2/10] Checking Node.js installation..."
if ! command -v node >/dev/null 2>&1; then
    echo "[FAILED] node was not found on PATH."
    echo "         Install Node.js 18+ from https://nodejs.org/ or 'brew install node'."
    fail
fi
echo "        Found Node.js $(node --version)"
echo "[OK] Node.js is available."
echo

echo "[3/10] Creating Python virtual environment in backend/.venv ..."
if [ -f "$VENV_DIR/bin/python" ]; then
    echo "        Virtual environment already exists, skipping creation."
else
    python3 -m venv "$VENV_DIR" || fail
fi
echo "[OK] Virtual environment ready."
echo

echo "[4/10] Installing backend Python dependencies..."
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
pip install --upgrade pip >/dev/null
if [ ! -f "$BACKEND_DIR/requirements.txt" ]; then
    echo "[FAILED] backend/requirements.txt was not found."
    fail
fi
pip install -r "$BACKEND_DIR/requirements.txt" || fail
echo "[OK] Backend dependencies installed."
echo

echo "[5/10] Installing frontend dependencies (npm install)..."
if [ ! -f "$FRONTEND_DIR/package.json" ]; then
    echo "[FAILED] frontend/package.json was not found."
    fail
fi
(cd "$FRONTEND_DIR" && npm install) || fail
echo "[OK] Frontend dependencies installed."
echo

echo "[6/10] Building production frontend (npm run build)..."
(cd "$FRONTEND_DIR" && npm run build) || fail
echo "[OK] Frontend built to frontend/dist."
echo

echo "[7/10] Creating data directories..."
for d in database projects downloads reports logs cache; do
    mkdir -p "$DATA_DIR/$d"
done
echo "[OK] Data directories ready under data/."
echo

echo "[8/10] Checking .env configuration file..."
if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo "        Created .env from .env.example. Please review and edit it."
elif [ -f "$ROOT_DIR/.env" ]; then
    echo "        .env already exists, leaving it untouched."
fi
echo "[OK] Configuration checked."
echo

echo "[9/10] Initializing the SQLite database..."
(
    cd "$BACKEND_DIR" || exit 1
    python3 -c "from app.database.session import init_db; init_db()" 2>/dev/null
) && echo "        Database initialized successfully." \
  || echo "        Database init module not available yet - it will be created on first backend start."
echo "[OK] Database step complete."
echo

echo "[10/10] Verifying installation..."
VERIFY_OK=1
[ -f "$VENV_DIR/bin/python" ] || VERIFY_OK=0
[ -d "$FRONTEND_DIR/dist" ] || VERIFY_OK=0
if [ "$VERIFY_OK" -eq 0 ]; then
    echo "[FAILED] Installation could not be fully verified."
    fail
fi
echo "[OK] Installation verified."
echo
echo "============================================================"
echo " Installation completed successfully!"
echo " Double-click scripts/run_macos.command to start the app."
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
read -n 1 -s -r -p "Press any key to close this window..."
exit 0
