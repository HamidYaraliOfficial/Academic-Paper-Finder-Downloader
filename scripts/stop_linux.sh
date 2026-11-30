#!/usr/bin/env bash
# ============================================================================
#  Academic Paper Finder & Downloader - Linux Stop Script
#  Author / Creator: Hamid Yarali (حمید یارعلی)
# ============================================================================
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PID_FILE="$ROOT_DIR/.run.pid"

echo "============================================================"
echo " Academic Paper Finder & Downloader - Stop"
echo " Created by Hamid Yarali (حمید یارعلی)"
echo "============================================================"
echo

if [ ! -f "$PID_FILE" ]; then
    echo "[INFO] No .run.pid file found. The application may not be running"
    echo "       (or was started outside of run_linux.sh)."
    exit 0
fi

TARGET_PID="$(cat "$PID_FILE" 2>/dev/null || true)"

if [ -z "$TARGET_PID" ]; then
    echo "[WARN] .run.pid file is empty. Nothing to stop."
    rm -f "$PID_FILE"
    exit 0
fi

if ! kill -0 "$TARGET_PID" 2>/dev/null; then
    echo "[INFO] Process $TARGET_PID is not running. Cleaning up stale PID file."
    rm -f "$PID_FILE"
    exit 0
fi

echo "[INFO] Stopping process $TARGET_PID ..."
kill "$TARGET_PID" 2>/dev/null
for _ in 1 2 3 4 5; do
    if ! kill -0 "$TARGET_PID" 2>/dev/null; then
        break
    fi
    sleep 1
done
if kill -0 "$TARGET_PID" 2>/dev/null; then
    echo "[WARN] Process did not stop gracefully, forcing..."
    kill -9 "$TARGET_PID" 2>/dev/null
fi

rm -f "$PID_FILE"
echo "[OK] Application stopped."
echo
echo "============================================================"
echo " Done."
echo "============================================================"
exit 0
