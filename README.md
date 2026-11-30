# Academic Paper Finder & Downloader

**Find, verify, and legally download the full texts of your academic references — then review exactly what was retrieved and what wasn't.**

![logo](docs/assets/logo.png)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey.svg)](#quick-start)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](#installation)
[![Node](https://img.shields.io/badge/node-18%2B-green.svg)](#installation)

> **Author / Creator:** Hamid Yarali (حمید یارعلی)

---

## Table of Contents

1. [Overview](#overview)
2. [Features](#features)
3. [Screenshots](#screenshots)
4. [Quick Start](#quick-start)
5. [Installation](#installation)
6. [Configuration (.env)](#configuration-env)
7. [Usage Walkthrough](#usage-walkthrough)
8. [Architecture](#architecture)
9. [Supported Providers & Formats](#supported-providers--formats)
10. [Legal & Ethical Use Notice](#legal--ethical-use-notice)
11. [Testing](#testing)
12. [Contributing](#contributing)
13. [License](#license)
14. [Author / Creator](#author--creator)

---

## Overview

**Academic Paper Finder & Downloader** is a local, self-hosted, full-stack research tool that
automatically identifies academic publications from your reference lists, bibliographies, DOIs,
titles, or URLs, searches a broad set of open and author-authorized academic sources, downloads the
legally accessible full-text PDFs it finds, organizes and renames them, and produces a clear,
detailed report of what was retrieved, what wasn't, and why.

It is built for researchers, PhD students, and systematic-review teams who need a transparent,
auditable, and repeatable way to collect the open-access literature behind a bibliography — without
bypassing paywalls or using unauthorized sources.

The application runs entirely on your own machine (backend + frontend, SQLite database) and is
available in a fully bilingual **Persian (default, RTL)** and **English (LTR)** interface.

## Features

- **Flexible import**: DOCX, PDF, TXT, BibTeX (`.bib`), RIS (`.ris`), EndNote (`.enw`), CSV, JSON,
  pasted bibliography text, individual DOIs, article titles, and direct URLs — combinable within a
  single project.
- **Intelligent reference extraction** recognizing APA, IEEE, Vancouver, Chicago, Harvard, MLA,
  Nature, Springer, Elsevier, and generic citation styles.
- **Manual review workspace**: an editable table for correcting titles, DOIs, authors, and years,
  merging duplicates, and flagging low-confidence matches for human review — nothing is silently
  discarded.
- **Multi-source academic search** across OpenAlex, Unpaywall, Crossref, Semantic Scholar, CORE,
  OpenAIRE, Europe PMC, PubMed Central, arXiv, Zenodo, DOAJ, and DataCite, with extensible adapters
  for HAL, ACL Anthology, SSRN, RePEc, ERIC, OSF, Internet Archive, and custom repositories.
- **Multi-stage matching engine**: DOI matching, exact normalized-title matching, fuzzy title
  matching (RapidFuzz), and a transparent 0–100 confidence score, so a file is never attached to the
  wrong reference just because the filename looks similar.
- **Download Manager** with real-time progress over WebSockets, strict PDF validation (content
  type, file signature, size, SHA-256 checksum), configurable concurrency/retries, and the ability to
  resume interrupted sessions.
- **Automatic, configurable file naming and folder organization** (by year, topic, journal, author,
  or download session), with filesystem-safe sanitization and duplicate-safe suffixes.
- **Comprehensive reporting**: multi-sheet Excel, CSV, PDF, HTML, JSON, and plain-text exports, plus
  a `project_metadata.json` file preserving full retrieval history.
- **Bilingual Persian/English UI** with full RTL/LTR support and persistent language/theme
  preferences, plus independent light/dark themes.
- **Local-first**: a local SQLite database stores projects, references, search history, and
  downloads; no cloud account or external server is required to run the app.
- **Cross-platform launch scripts** for Windows, Linux, and macOS with dependency checks, automatic
  port-conflict resolution, and clean start/stop process management.

## Screenshots

> _Screenshots of the Dashboard, Reference Review, Download Manager, and Reports pages go here._

| Dashboard | Reference Review | Download Manager | Reports |
|---|---|---|---|
| _placeholder_ | _placeholder_ | _placeholder_ | _placeholder_ |

## Quick Start

**The simplest way to run this app: just one file, no separate install step.**

### Most reliable: run it yourself from a terminal with Python

Open a terminal / Command Prompt yourself (Windows: Win+R → `cmd` → Enter), `cd` into this
project folder, then run:

```
python start.py
```

This works identically on Windows, Linux, and macOS, keeps the window open under your control the
whole time, and shows every message (including errors) directly in your terminal — this avoids the
"a window flashes and closes" problem some double-clicked scripts can have.

### Alternative: double-click launchers

| Platform | Run this ONE file |
|---|---|
| Windows | double-click `START_WINDOWS.bat` (in the project root) |
| Linux | `bash START_LINUX.sh` (in the project root) |
| macOS | double-click `START_MACOS.command`* (in the project root) |

\* On macOS, run `chmod +x START_MACOS.command` once in Terminal before double-clicking it in
Finder.

The first time you run it, it automatically installs everything it needs (Python virtual
environment, backend dependencies, frontend build, database, data folders) — this happens once and
takes a few minutes. Every time after that (and the first time too), it starts the server and opens
your browser automatically. There is nothing else to run.

### Advanced: separate install/run/update/stop scripts

If you prefer to control each step individually (e.g. for scripted deployments or troubleshooting),
the original separate scripts are still available under `scripts/`:

| Platform | Install | Run | Update | Stop |
|---|---|---|---|---|
| Windows | `scripts\install_windows.bat` | `scripts\run_windows.bat` | `scripts\update_windows.bat` | `scripts\stop_windows.bat` |
| Linux | `bash scripts/install_linux.sh` | `bash scripts/run_linux.sh` | `bash scripts/update_linux.sh` | `bash scripts/stop_linux.sh` |
| macOS | double-click `scripts/install_macos.command`* | double-click `scripts/run_macos.command` | double-click `scripts/update_macos.command` | double-click `scripts/stop_macos.command` |

\* On macOS, run `chmod +x scripts/*.command` once in Terminal before double-clicking them in Finder
(see [docs/INSTALLATION_EN.md](docs/INSTALLATION_EN.md) for details).

Once running, the application opens automatically in your default browser at
**http://127.0.0.1:8765** (or the next available port if 8765 is busy — the terminal and the opened
browser tab will both show the actual port used).

## Installation

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** (and npm)
- Windows 10/11, a common Linux distribution, or macOS (Intel or Apple Silicon)

### Step-by-step

1. Clone or download this repository.
2. Run the install script for your platform (see [Quick Start](#quick-start) above). It will:
   - Verify Python and Node.js versions.
   - Create a Python virtual environment in `backend/.venv`.
   - Install backend dependencies from `backend/requirements.txt`.
   - Run `npm install` and `npm run build` in `frontend/`.
   - Create the `data/` subdirectories (`database/`, `projects/`, `downloads/`, `reports/`,
     `logs/`, `cache/`).
   - Create a `.env` file from `.env.example` if one does not already exist.
   - Initialize the local SQLite database.
3. Edit the generated `.env` file (see [Configuration](#configuration-env) below) — at minimum, set
   `UNPAYWALL_EMAIL` to your own email address.
4. Run the platform's run script to start the backend and open the app in your browser.

Full, detailed platform-specific instructions (including troubleshooting) are in
[docs/INSTALLATION_EN.md](docs/INSTALLATION_EN.md) and [docs/INSTALLATION_FA.md](docs/INSTALLATION_FA.md).

### Docker (optional)

A `Dockerfile` and `docker-compose.yml` are provided for users who prefer a containerized deployment:

```bash
docker compose up --build
```

The scripts-based workflow above remains the primary, recommended way to run the application
locally.

## Configuration (.env)

All runtime configuration lives in a `.env` file at the project root, based on
[`.env.example`](.env.example). Key settings include:

| Setting | Required? | Notes |
|---|---|---|
| `APP_PORT` | No | Default `8765`; auto-incremented if busy |
| `DEFAULT_LANGUAGE` | No | `fa` (default) or `en` |
| `UNPAYWALL_EMAIL` | **Yes, to use Unpaywall** | Unpaywall's API terms require a real contact email; it's free, no signup |
| `OPENALEX_EMAIL`, `CROSSREF_EMAIL` | No | Optional "polite pool" contact emails for higher rate limits |
| `CORE_API_KEY` | No (recommended) | Free tier key from [core.ac.uk](https://core.ac.uk/services/api) |
| `SEMANTIC_SCHOLAR_API_KEY`, `NCBI_API_KEY`, `ZENODO_API_TOKEN`, `OPENAIRE_API_KEY` | No | Optional, raise rate limits |
| `MAX_CONCURRENT_DOWNLOADS`, `MAX_RETRIES`, `REQUEST_TIMEOUT_SECONDS` | No | Download behavior tuning |
| `FILENAME_TEMPLATE`, `FOLDER_ORGANIZATION` | No | File naming/organization defaults |

See the fully commented [`.env.example`](.env.example) for every available setting. **Never commit
a real `.env` file or real API keys.**

## Usage Walkthrough

1. **Import** — Create a new project and import references: upload a DOCX/PDF/TXT/BIB/RIS/ENW/
   CSV/JSON file, paste raw bibliography text, or enter individual DOIs, titles, or URLs. Multiple
   input methods can be combined in the same project.
2. **Review** — Inspect the extracted reference table. Correct titles, DOIs, authors, or years;
   merge duplicates; flag or delete incorrect entries. References with low matching confidence are
   clearly marked for manual review rather than silently dropped.
3. **Search** — Start the multi-source search. The orchestrator queries OpenAlex, Unpaywall,
   Crossref, and the other configured providers for each reference, ranks the candidate full-text
   locations, and records every result (even unsuccessful ones) for traceability.
4. **Download** — Review discovered Open Access copies and start downloading. Watch live progress,
   speed, and status in the Download Manager; pause, resume, cancel, or retry as needed.
5. **Report** — Once a session completes, open the Reports page (or the generated files in
   `data/reports/`) to see exactly which papers were downloaded, which were paywalled or not found,
   and which require manual review — with export to Excel, CSV, PDF, HTML, JSON, and `project_metadata.json`.

## Architecture

```
academic-paper-finder/
├── backend/                  # FastAPI application (Python 3.11+)
│   ├── app/
│   │   ├── main.py           # Application entrypoint
│   │   ├── api/routes/       # projects, references, search, downloads, reports, providers, settings
│   │   ├── core/             # config, security, logging, exceptions
│   │   ├── database/         # SQLAlchemy models, session, migrations
│   │   ├── services/         # extraction, DOI resolution, matching, download, reporting, ...
│   │   ├── providers/        # one adapter per academic source (OpenAlex, Unpaywall, Crossref, ...)
│   │   ├── parsers/          # PDF, DOCX, TXT, BibTeX, RIS, CSV, JSON parsers
│   │   ├── workers/          # background task queue for batch processing
│   │   └── schemas/          # Pydantic request/response schemas
│   ├── tests/                # pytest unit tests
│   └── requirements.txt
├── frontend/                  # React + TypeScript + Vite (bilingual fa/en, served by backend in prod)
│   └── src/ (components, pages, layouts, hooks, services, contexts, locales, types, utils, styles)
├── data/                      # database/, projects/, downloads/, reports/, logs/, cache/
├── scripts/                   # cross-platform install/run/update/stop scripts
├── docs/                      # user guides, installation guides, API docs, troubleshooting
├── examples/                  # sample reference files and example report structure
├── .env.example
├── Dockerfile / docker-compose.yml   (optional)
├── Makefile, pyproject.toml, package.json
└── README.md / README_FA.md / README_EN.md / CHANGELOG.md / LICENSE
```

In production, `backend/app/main.py` serves the built `frontend/dist/` as static files, so the whole
application runs as a single local web server.

## Supported Providers & Formats

**Input formats:** PDF, DOCX, TXT, BibTeX (`.bib`), RIS (`.ris`), EndNote (`.enw`), CSV, JSON, pasted
text, DOI, title, URL.

**Primary providers:** OpenAlex, Unpaywall, Crossref, Semantic Scholar, CORE, OpenAIRE, Europe PMC,
PubMed Central, arXiv, Zenodo, DOAJ, DataCite.

**Extensible/optional providers:** HAL, ACL Anthology, SSRN, RePEc, ERIC, OSF, Internet Archive,
institutional/DSpace/OAI-PMH repositories, PLOS, and any custom source you configure from the
Custom Sources page.

**Report export formats:** XLSX, CSV, PDF, HTML, JSON, TXT (DOCX export optional).

**Citation export formats:** BibTeX, RIS, EndNote, CSV, JSON, APA, IEEE, Vancouver.

Retrieval coverage depends entirely on what is legally and openly available for each reference —
the application reports accurate outcomes rather than guaranteeing that every paper can be found.

## Legal & Ethical Use Notice

This application is designed to retrieve **only legally accessible** content:

- It searches and downloads from **Open Access sources, publisher-authorized APIs, public
  repositories, author-archived versions, and URLs you are personally authorized to access.**
- It does **not** implement any mechanism to bypass paywalls, authentication, CAPTCHAs, DRM, or
  subscription/publisher access controls.
- It does **not** download from Sci-Hub, shadow libraries, or unauthorized mirrors, and does not
  scrape Google Scholar or ResearchGate in violation of their access rules.
- When a publication is paywalled or no authorized copy can be found, the application reports this
  accurately instead of attempting to circumvent the restriction.
- The application respects provider API terms, rate limits, and `robots.txt`/ToS wherever it
  interacts with external sites.

You are responsible for ensuring your own use of this tool, and of any documents it retrieves,
complies with applicable copyright law and the terms of the sources you access.

## Testing

A pytest-based backend test suite lives in `backend/tests/`, covering filename sanitization, DOI
normalization/extraction, fuzzy title-matching confidence scoring, and citation parsing.

```bash
cd backend
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pytest tests -v
```

See [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) for the REST API surface and
[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for common issues.

## Contributing

Issues and pull requests are welcome. Please:

1. Open an issue describing the bug or feature before submitting a large change.
2. Keep provider adapters isolated behind the common provider interface (`backend/app/providers/base.py`).
3. Add or update tests for any changed logic under `backend/tests/`.
4. Follow the existing bilingual (fa/en) pattern for any new UI strings — never hardcode interface
   text outside the `locales/` files.
5. Respect the [Legal & Ethical Use Notice](#legal--ethical-use-notice) in any contribution that
   touches search or download behavior.

## License

Released under the [MIT License](LICENSE).

## Author / Creator

**Academic Paper Finder & Downloader** was created by **Hamid Yarali (حمید یارعلی)**.
