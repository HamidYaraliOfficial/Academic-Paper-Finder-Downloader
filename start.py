#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Academic Paper Finder & Downloader - ONE-CLICK START (Python launcher)
Author / Creator: Hamid Yarali (حمید یارعلی)

HOW TO USE (Windows / Linux / macOS - works the same everywhere):
    1. Open a terminal / Command Prompt window yourself:
         - Windows: press Win+R, type "cmd", press Enter.
         - macOS: open the "Terminal" app.
         - Linux: open your terminal application.
    2. In that window, go to the project folder, for example:
         cd C:\\Users\\you\\Downloads\\academic-paper-finder      (Windows)
         cd ~/Downloads/academic-paper-finder                    (macOS/Linux)
    3. Run:
         python start.py
       (On some systems the command is "python3" instead of "python".)

Because YOU open the terminal window yourself (instead of double-clicking a
script that opens its own window), the window can never "flash and close" -
it stays open under your control the whole time, and you can read every
message, including any error, directly in it.

What this script does:
    1. The FIRST time you run it: checks Python/Node, creates a virtual
       environment, installs backend dependencies, installs and builds the
       frontend, creates the data folders, and initializes the database.
    2. EVERY time (including the first): starts the backend server and
       opens your default browser automatically.

Nothing else needs to be run - this single file does both install and run.
"""
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
IS_WINDOWS = platform.system() == "Windows"
VENV_DIR = os.path.join(BACKEND_DIR, ".venv")
VENV_PY = os.path.join(VENV_DIR, "Scripts" if IS_WINDOWS else "bin", "python.exe" if IS_WINDOWS else "python")
DATA_DIR = os.path.join(ROOT_DIR, "data")
DEFAULT_PORT = 8765


def line(char="="):
    print(char * 64)


def header():
    line()
    print(" Academic Paper Finder & Downloader")
    print(" Created by Hamid Yarali (حمید یارعلی)")
    line()
    print()


def die(message):
    print()
    line()
    print(" FAILED:", message)
    line()
    pause_and_exit(1)


def pause_and_exit(code):
    try:
        input("\nPress Enter to close this window...")
    except Exception:
        pass
    sys.exit(code)


def run(cmd, cwd=None, env=None):
    """Run a command, streaming its output live, raising on failure."""
    print(">", " ".join(cmd) if isinstance(cmd, list) else cmd)
    result = subprocess.run(cmd, cwd=cwd, env=env, shell=isinstance(cmd, str))
    if result.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {result.returncode}: {cmd}")


def find_python_launcher():
    for candidate in ("python3", "python"):
        if shutil.which(candidate):
            return candidate
    return None


def check_prerequisites():
    print("[1/7] Checking Python...")
    print(f"      Using: {sys.executable} (version {platform.python_version()})")
    if sys.version_info < (3, 11):
        print("      WARNING: Python 3.11+ is recommended. Continuing anyway...")
    print("[OK] Python is available.")
    print()

    print("[2/7] Checking Node.js...")
    if not shutil.which("node") or not shutil.which("npm"):
        die(
            "Node.js (and npm) was not found on your PATH.\n"
            "         Install Node.js 18+ from https://nodejs.org/ and run this again."
        )
    node_ver = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()
    print(f"      Found Node.js {node_ver}")
    print("[OK] Node.js is available.")
    print()


def needs_install():
    return not os.path.exists(VENV_PY) or not os.path.exists(os.path.join(FRONTEND_DIR, "dist", "index.html"))


def install():
    print("[SETUP] First run detected - installing everything now.")
    print("        This happens only once and may take a few minutes.")
    print()

    check_prerequisites()

    print("[3/7] Creating Python virtual environment...")
    if not os.path.exists(VENV_PY):
        py_launcher = find_python_launcher() or sys.executable
        run([py_launcher, "-m", "venv", VENV_DIR])
    print("[OK] Virtual environment ready.")
    print()

    print("[4/7] Installing backend dependencies...")
    run([VENV_PY, "-m", "pip", "install", "--upgrade", "pip"])
    req = os.path.join(BACKEND_DIR, "requirements.txt")
    if not os.path.exists(req):
        die(f"backend/requirements.txt was not found at {req}")
    run([VENV_PY, "-m", "pip", "install", "-r", req])
    print("[OK] Backend dependencies installed.")
    print()

    print("[5/7] Installing and building the frontend...")
    npm = "npm.cmd" if IS_WINDOWS else "npm"
    run([npm, "install"], cwd=FRONTEND_DIR)
    run([npm, "run", "build"], cwd=FRONTEND_DIR)
    print("[OK] Frontend built.")
    print()

    print("[6/7] Preparing data folders and configuration...")
    for sub in ("database", "projects", "downloads", "reports", "logs", "cache"):
        os.makedirs(os.path.join(DATA_DIR, sub), exist_ok=True)
    env_file = os.path.join(ROOT_DIR, ".env")
    env_example = os.path.join(ROOT_DIR, ".env.example")
    if not os.path.exists(env_file) and os.path.exists(env_example):
        shutil.copy(env_example, env_file)
    print("[OK] Data folders ready.")
    print()

    print("[7/7] Initializing database...")
    try:
        subprocess.run(
            [VENV_PY, "-c", "from app.database.session import init_db; init_db()"],
            cwd=BACKEND_DIR,
            capture_output=True,
            text=True,
        )
    except Exception:
        pass
    print("[OK] Setup complete.")
    print()


def find_free_port(start_port):
    port = start_port
    for _ in range(10):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
        port += 1
    die("Could not find a free port after 10 attempts.")


def wait_for_health(port, timeout_seconds=60):
    deadline = time.time() + timeout_seconds
    url = f"http://127.0.0.1:{port}/api/health"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except Exception:
            time.sleep(2)
    return False


def start_server():
    port = find_free_port(DEFAULT_PORT)
    if port != DEFAULT_PORT:
        print(f"[NOTE] Default port {DEFAULT_PORT} was busy. Using {port} instead.")
    print(f"[INFO] Starting the server on http://127.0.0.1:{port} ...")

    os.makedirs(os.path.join(DATA_DIR, "logs"), exist_ok=True)
    log_path = os.path.join(DATA_DIR, "logs", "server.log")
    log_file = open(log_path, "w", encoding="utf-8")

    env = os.environ.copy()
    env["APP_PORT"] = str(port)

    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0
    process = subprocess.Popen(
        [VENV_PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=BACKEND_DIR,
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=creationflags,
    )

    with open(os.path.join(ROOT_DIR, ".run.pid"), "w", encoding="utf-8") as f:
        f.write(str(process.pid))

    print("[INFO] Waiting for the server to respond...")
    if not wait_for_health(port):
        print(f"[FAILED] Server did not respond within 60 seconds. Check {log_path}")
        print("         Last log lines:")
        try:
            log_file.flush()
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
                for l in lines[-25:]:
                    print("   ", l.rstrip())
        except Exception:
            pass
        die("the backend server did not start correctly.")

    print("[OK] Server is running.")
    print()
    webbrowser.open(f"http://127.0.0.1:{port}")

    line()
    print(" Academic Paper Finder & Downloader is running.")
    print(f" URL:  http://127.0.0.1:{port}")
    print(f" PID:  {process.pid} (saved to .run.pid)")
    print(" Keep THIS window open while you use the app.")
    print(" Press Ctrl+C here (or close this window) to stop the server.")
    print(" Created by Hamid Yarali (حمید یارعلی)")
    line()
    print()
    print("Showing live server logs below:")
    print()

    try:
        log_file.close()
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(0, os.SEEK_END)
            while True:
                chunk = f.readline()
                if chunk:
                    print(chunk.rstrip())
                else:
                    time.sleep(0.5)
    except KeyboardInterrupt:
        print()
        print("[INFO] Stopping the server...")
        try:
            process.terminate()
        except Exception:
            pass
        print("[OK] Stopped. Goodbye!")


def main():
    header()
    try:
        if needs_install():
            install()
        else:
            print("[OK] Already installed - skipping setup.")
            print()
        start_server()
    except RuntimeError as e:
        die(str(e))
    except Exception as e:
        die(f"Unexpected error: {e!r}")


if __name__ == "__main__":
    main()
