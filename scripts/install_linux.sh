#!/usr/bin/env bash
# ============================================================================
#  Academic Paper Finder & Downloader - Linux Installer
#  Author / Creator: Hamid Yarali (حمید یارعلی)
# ============================================================================
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
DATA_DIR="$ROOT_DIR/data"

echo "============================================================"
echo " Academic Paper Finder & Downloader - Linux Installation"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo

fail() {
    echo
    echo "============================================================"
    echo " Installation FAILED. Please review the messages above."
    echo "============================================================"
    exit 1
}

# ---------------------------------------------------------------
# Step 1: Check Python
# ---------------------------------------------------------------
echo "[1/10] Checking Python installation..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "[FAILED] python3 was not found on PATH."
    echo "         Install Python 3.11+ using your distribution's package manager."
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

# ---------------------------------------------------------------
# Step 2: Check Node.js
# ---------------------------------------------------------------
echo "[2/10] Checking Node.js installation..."
if ! command -v node >/dev/null 2>&1; then
    echo "[FAILED] node was not found on PATH."
    echo "         Install Node.js 18+ from https://nodejs.org/ or your package manager."
    fail
fi
NODE_VER="$(node --version)"
echo "        Found Node.js $NODE_VER"
echo "[OK] Node.js is available."
echo

# ---------------------------------------------------------------
# Step 3: Create virtual environment
# ---------------------------------------------------------------
echo "[3/10] Creating Python virtual environment in backend/.venv ..."
if [ -f "$VENV_DIR/bin/python" ]; then
    echo "        Virtual environment already exists, skipping creation."
else
    python3 -m venv "$VENV_DIR" || fail
fi
echo "[OK] Virtual environment ready."
echo

# ---------------------------------------------------------------
# Step 4: Install backend dependencies
# ---------------------------------------------------------------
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

# ---------------------------------------------------------------
# Step 5: Install frontend dependencies
# ---------------------------------------------------------------
echo "[5/10] Installing frontend dependencies (npm install)..."
if [ ! -f "$FRONTEND_DIR/package.json" ]; then
    echo "[FAILED] frontend/package.json was not found."
    fail
fi
(cd "$FRONTEND_DIR" && npm install) || fail
echo "[OK] Frontend dependencies installed."
echo

# ---------------------------------------------------------------
# Step 6: Build production frontend
# ---------------------------------------------------------------
echo "[6/10] Building production frontend (npm run build)..."
(cd "$FRONTEND_DIR" && npm run build) || fail
echo "[OK] Frontend built to frontend/dist."
echo

# ---------------------------------------------------------------
# Step 7: Create data directories
# ---------------------------------------------------------------
echo "[7/10] Creating data directories..."
for d in database projects downloads reports logs cache; do
    mkdir -p "$DATA_DIR/$d"
done
echo "[OK] Data directories ready under data/."
echo

# ---------------------------------------------------------------
# Step 8: Create .env from example if missing
# ---------------------------------------------------------------
echo "[8/10] Checking .env configuration file..."
if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo "        Created .env from .env.example. Please review and edit it."
elif [ -f "$ROOT_DIR/.env" ]; then
    echo "        .env already exists, leaving it untouched."
fi
echo "[OK] Configuration checked."
echo

# ---------------------------------------------------------------
# Step 9: Initialize the SQLite database
# ---------------------------------------------------------------
echo "[9/10] Initializing the SQLite database..."
(
    cd "$BACKEND_DIR" || exit 1
    python3 -c "from app.database.session import init_db; init_db()" 2>/dev/null
) && echo "        Database initialized successfully." \
  || echo "        Database init module not available yet - it will be created on first backend start."
echo "[OK] Database step complete."
echo

# ---------------------------------------------------------------
# Step 10: Verify installation
# ---------------------------------------------------------------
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
echo " Run scripts/run_linux.sh to start Academic Paper Finder & Downloader."
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
exit 0
