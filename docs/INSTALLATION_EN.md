# Installation Guide (English) — Academic Paper Finder & Downloader

**Created by Hamid Yarali (حمید یارعلی)**

## Prerequisites (all platforms)

- **Python 3.11 or newer** — https://www.python.org/downloads/
- **Node.js 18 or newer** (includes npm) — https://nodejs.org/
- Internet access (needed to query academic provider APIs and to install dependencies the first
  time)
- At least ~500 MB free disk space for dependencies, plus space for any PDFs you download

## Windows 10 / 11

1. Download or clone the project folder, e.g. to `C:\Users\<you>\academic-paper-finder`.
2. Open the `scripts` folder and double-click **`install_windows.bat`** (or run it from a
   Command Prompt). It will check Python/Node.js, create `backend\.venv`, install all
   dependencies, build the frontend, and initialize the database. Watch for `[OK]`/`[FAILED]`
   messages at each step.
3. Edit the `.env` file created at the project root (see the main README's Configuration section).
4. Double-click **`run_windows.bat`**. It activates the virtual environment, checks that
   `frontend\dist` exists, starts the backend, waits for it to respond, and opens your browser at
   `http://127.0.0.1:8765` (or the next free port if 8765 is busy).
5. To stop the application later, double-click **`stop_windows.bat`**.
6. To update dependencies after pulling new code, double-click **`update_windows.bat`**.

### Windows troubleshooting

- **"Python was not found"**: install Python 3.11+ and make sure "Add Python to PATH" was checked
  during installation, then open a new Command Prompt.
- **"node was not found"**: install Node.js from nodejs.org and reopen your terminal.
- **Port already in use**: `run_windows.bat` automatically tries the next few ports and tells you
  which one it used — just use the URL shown in the terminal/browser.
- **Antivirus/firewall prompt**: allow the Python process to listen on localhost; the app only
  binds to `127.0.0.1`, not your network.

## Linux

1. Download or clone the project, e.g. to `~/academic-paper-finder`.
2. Make the scripts executable if needed: `chmod +x scripts/*.sh`.
3. Run: `bash scripts/install_linux.sh`. It checks `python3`/`node`, creates
   `backend/.venv`, installs dependencies, builds the frontend, creates the `data/` folders, and
   initializes the database.
4. Edit the generated `.env` file.
5. Run: `bash scripts/run_linux.sh`. It activates the virtual environment, starts the backend with
   `nohup` in the background, waits for the health check to pass, and opens your default browser
   via `xdg-open` (or prints the URL if `xdg-open` is unavailable, e.g. on a headless server).
6. Stop with: `bash scripts/stop_linux.sh` (reads the PID from `.run.pid` and stops only that
   process).
7. Update with: `bash scripts/update_linux.sh`.

### Linux troubleshooting

- **`python3: command not found`**: install Python 3.11+ via your distribution's package manager
  (e.g. `sudo apt install python3.11 python3.11-venv` on Debian/Ubuntu).
- **`node: command not found`**: install Node.js 18+, e.g. via your distro's package manager or
  https://nodejs.org/.
- **Permission denied running `.sh` files**: run `chmod +x scripts/*.sh` once.
- **Port conflict**: `run_linux.sh` automatically probes for a free port starting at the configured
  default and reports the one actually used.
- **No browser opens on a headless/server install**: that's expected — read the printed URL from
  the terminal and open it from your own machine/browser (or set up port forwarding/SSH tunneling).

## macOS (Intel and Apple Silicon)

1. Download or clone the project, e.g. to `~/academic-paper-finder`.
2. Open Terminal, `cd` into the project's `scripts` folder, and run once:
   ```bash
   chmod +x *.command
   ```
3. Double-click **`install_macos.command`** in Finder (or run it from Terminal). If macOS
   Gatekeeper blocks it the first time, right-click the file and choose **Open**, or allow it from
   **System Settings → Privacy & Security → Open Anyway**.
4. Edit the generated `.env` file.
5. Double-click **`run_macos.command`**. It activates the virtual environment, starts the backend
   in the background, waits for the health check, and opens your default browser with `open`.
6. Double-click **`stop_macos.command`** to stop the server.
7. Double-click **`update_macos.command`** to update dependencies and rebuild the frontend.

### macOS troubleshooting

- **"python3: command not found"**: install Python 3.11+ from python.org or via Homebrew
  (`brew install python@3.11`).
- **"node: command not found"**: install Node.js via Homebrew (`brew install node`) or nodejs.org.
- **"cannot be opened because it is from an unidentified developer"**: right-click the `.command`
  file and choose Open, or allow it in System Settings → Privacy & Security.
- **Port conflict**: `run_macos.command` automatically tries the next few ports and reports which
  one is actually used.

## Verifying your installation

After installation, you should have:

- `backend/.venv/` containing a Python virtual environment.
- `frontend/dist/index.html` (the built frontend).
- `data/database/`, `data/projects/`, `data/downloads/`, `data/reports/`, `data/logs/`,
  `data/cache/` directories.
- A `.env` file at the project root (copied from `.env.example`).

If any of these are missing, re-run the install script for your platform and read the `[FAILED]`
message, if any, to see which step did not complete.
