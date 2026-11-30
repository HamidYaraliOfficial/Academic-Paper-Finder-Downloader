# Troubleshooting — Academic Paper Finder & Downloader

**Created by Hamid Yarali (حمید یارعلی)**

## Port conflicts

**Symptom:** the run script reports the default port (8765) is busy.

**What happens automatically:** all run scripts (`run_windows.bat`, `run_linux.sh`,
`run_macos.command`) detect a busy port and automatically try the next few ports, printing which
one was actually used and opening the browser to that address. You never need to manually free the
port.

**If you want to force the default port back:** find and close whatever is using it (e.g. another
instance of this app you forgot was running — check for a leftover `.run.pid` and use the matching
`stop_*` script first), then start the app again.

## Provider rate limits / API key requirements

**Symptom:** a provider's search returns `API_LIMIT_REACHED` or fewer results than expected.

- Most providers (OpenAlex, Crossref, arXiv, Zenodo, DOAJ, Europe PMC, PubMed Central, OpenAIRE,
  DataCite) work without any key, but you get a higher "polite pool" rate limit by setting a
  contact email (`OPENALEX_EMAIL`, `CROSSREF_EMAIL`) in `.env`.
- **Unpaywall requires** `UNPAYWALL_EMAIL` to be set to a real email address — this is mandated by
  Unpaywall's own terms of use, not an application limitation.
- **CORE** is heavily rate-limited without a free API key — sign up at
  https://core.ac.uk/services/api and set `CORE_API_KEY`.
- Semantic Scholar, NCBI/PMC, Zenodo, and OpenAIRE accept optional keys/tokens for higher limits;
  see the comments in `.env.example`.
- If a provider is temporarily rate-limited, the application avoids hammering it further and moves
  on to other providers — check the Search Sources page for each provider's live status.

## Firewall / antivirus blocking the local server

**Symptom:** the browser cannot reach `http://127.0.0.1:<port>`, or the run script times out
waiting for the health check.

- The application binds to `127.0.0.1` only — it does not need to accept connections from your
  network, only from your own machine.
- Some antivirus/firewall software still prompts when a new Python process opens a listening
  socket, even on localhost. Allow it once; you should not need to repeat this every launch.
- If you're on a corporate machine with locked-down policies, check with your IT department about
  allowing a local Python process to bind to a local port.

## Frontend build failures

**Symptom:** `npm run build` fails during install/update.

- Confirm Node.js is 18+: `node --version`.
- Delete `frontend/node_modules` and `frontend/package-lock.json`, then re-run
  `npm install && npm run build` inside `frontend/`.
- Check the exact error in the terminal — it usually names a missing dependency or an incompatible
  Node.js version.
- Make sure you have write access to the `frontend/` directory (no read-only mount, no lingering
  file lock from an editor or the dev server).

## SQLite file permission issues

**Symptom:** the backend fails to start with a database "permission denied" or "unable to open
database file" error.

- Confirm the `data/database/` directory exists and is writable by the user running the backend
  (the install scripts create it automatically; if you moved the project after installing, re-run
  the install/update script).
- On Linux/macOS, check ownership with `ls -l data/database/` — if the folder was created by a
  different user (e.g. via `sudo`), fix it with `chown -R $(whoami) data/`.
- Avoid storing the project inside a path with unusual permissions (some network drives or
  synced cloud folders lock files in ways that break SQLite).

## PDF validation false negatives

**Symptom:** a paper is reported as `INVALID_PDF` or `CORRUPTED_FILE` even though a PDF seems to
exist at the source URL.

- Some "PDF" links actually serve an HTML landing page, a CAPTCHA/interstitial page, or an
  access-denied page with a `200 OK` status — the validator checks the actual file signature and
  content type, not just the HTTP status, and will correctly reject these as invalid.
- A publisher or repository occasionally serves a temporarily truncated or corrupted file during
  high load; the retry mechanism will attempt the download again according to your configured
  retry count/interval.
- If a specific source consistently fails validation, open the reference's detail panel to see the
  exact URL and provider that failed, and consider trying another listed alternative source instead
  (or report it as a provider-specific issue upstream).

## General tips

- Check `data/logs/server.log` first for any backend error — the run scripts tail this file live
  in the terminal.
- The `/api/health` endpoint (see [API_DOCUMENTATION.md](API_DOCUMENTATION.md)) is a quick way to
  confirm the backend process itself is alive, independent of the frontend.
- When in doubt, stop the app with the platform's `stop_*` script, then start it again with
  `run_*` — this clears any stuck in-memory state without touching your saved projects or
  downloaded files, which all live in `data/`.
