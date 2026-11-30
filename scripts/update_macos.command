#!/usr/bin/env bash
# ============================================================================
#  Academic Paper Finder & Downloader - macOS Update Script
#  Author / Creator: Hamid Yarali (حمید یارعلی)
#  (Run 'chmod +x *.command' once in this folder before double-clicking.)
# ============================================================================
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

echo "============================================================"
echo " Academic Paper Finder & Downloader - Update"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo

fail() {
    echo
    echo "============================================================"
    echo " Update FAILED. Please review the messages above."
    echo "============================================================"
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
}

if [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "[FAILED] Virtual environment not found. Run scripts/install_macos.command first."
    fail
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "[1/4] Upgrading backend Python dependencies..."
pip install --upgrade pip >/dev/null
pip install -r "$BACKEND_DIR/requirements.txt" --upgrade || fail
echo "[OK] Backend dependencies updated."
echo

echo "[2/4] Updating frontend dependencies (npm install)..."
(cd "$FRONTEND_DIR" && npm install) || fail
echo "[OK] Frontend dependencies updated."
echo

echo "[3/4] Rebuilding production frontend..."
(cd "$FRONTEND_DIR" && npm run build) || fail
echo "[OK] Frontend rebuilt."
echo

echo "[4/4] Re-running database initialization/migrations..."
(
    cd "$BACKEND_DIR" || exit 1
    python3 -c "from app.database.session import init_db; init_db()" 2>/dev/null
) && echo "        Database migrations applied." \
  || echo "        Database init module not available yet - skipping."
echo "[OK] Update step complete."
echo

echo "============================================================"
echo " Update completed successfully!"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
read -n 1 -s -r -p "Press any key to close this window..."
exit 0
