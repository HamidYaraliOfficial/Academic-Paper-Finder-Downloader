# Changelog

All notable changes to **Academic Paper Finder & Downloader** are documented in this file.
The format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [1.0.0] - 2026-11-30 - Initial Release

Created by **Hamid Yarali (حمید یارعلی)**.

### Added

- **Multi-format reference import**: DOCX, PDF, TXT, BibTeX (.bib), RIS (.ris), EndNote (.enw), CSV,
  JSON, pasted bibliography text, raw DOIs, article titles, and direct URLs — all usable within the
  same research project.
- **Reference Extraction Engine** recognizing APA 6/7, IEEE, Vancouver, Chicago, Harvard, MLA, Nature,
  Springer, Elsevier, and generic citation styles, with per-reference matching confidence scoring.
- **Manual reference review workspace**: inline editing, bulk selection, bulk retry/download/export,
  duplicate merging, and low-confidence flagging for manual review.
- **Multi-source academic search orchestrator** integrating OpenAlex, Unpaywall, Crossref, Semantic
  Scholar, CORE, OpenAIRE, Europe PMC, PubMed Central, arXiv, Zenodo, DOAJ, and DataCite, with
  extensible adapters for HAL, ACL Anthology, SSRN, RePEc, ERIC, OSF, Internet Archive, and custom
  OAI-PMH/DSpace repositories.
- **Intelligent multi-stage matching engine**: DOI matching, normalized exact-title matching, fuzzy
  title matching (RapidFuzz), author/year/journal cross-checks, and a configurable 0-100 confidence
  score.
- **Download Manager** with real-time WebSocket progress, PDF validation (HTTP/content-type/file
  signature/size/SHA-256), configurable concurrency, retry policy, and resumable sessions.
- **Automatic file naming and organization**: configurable filename templates, filesystem-safe
  sanitization, duplicate-safe suffixes, and folder organization by year, topic, journal, author, or
  download session.
- **Comprehensive report generator**: Excel (multi-sheet), CSV, PDF, HTML, JSON, and plain-text
  exports, plus `project_metadata.json`, covering successful downloads, failures, paywalled items,
  duplicates, and items requiring manual review.
- **Bilingual Persian (RTL, default) / English (LTR) interface** with centralized i18n, persistent
  language and theme preferences, and full dark/light theme support.
- **Local SQLite database** for projects, references, providers, search results, downloads, and
  search history, enabling reopening projects and resuming interrupted download sessions.
- **Custom Sources Management** for adding, testing, and configuring additional repositories without
  modifying core application code.
- **Local PDF library** with search, tagging, favorites, notes, and storage analytics.
- **Cross-platform install/run/update/stop scripts** for Windows (`.bat`), Linux (`.sh`), and macOS
  (`.command`), including Python/Node.js version checks, virtual environment setup, frontend builds,
  database initialization, port-conflict detection and recovery, and PID-tracked process management.
- **Documentation set**: bilingual user guides, bilingual installation guides, REST API
  documentation, and a troubleshooting guide.
- **Example files**: sample plain-text and BibTeX reference lists, and an example
  `project_metadata.json` report template.
- **Backend test suite** (pytest) covering filename sanitization, DOI normalization/extraction,
  fuzzy title-matching confidence scoring, and reference parsing.
- **Optional Docker support**: multi-stage `Dockerfile` and `docker-compose.yml` for containerized
  deployment, alongside the primary local-script workflow.

### Legal / Ethical

- Retrieval is restricted to Open Access sources, publisher-authorized APIs, public repositories,
  and author-archived or user-authorized copies. The application does not bypass paywalls,
  authentication, CAPTCHAs, or DRM, and does not integrate Sci-Hub or shadow-library sources.
