# User Guide (English) — Academic Paper Finder & Downloader

**Created by Hamid Yarali (حمید یارعلی)**

This guide walks you through everyday use of Academic Paper Finder & Downloader, written for a
non-technical PhD-student audience. No programming knowledge is required.

## 1. What this application does

Academic Paper Finder & Downloader takes a list of academic references (from a document, a
bibliography file, or ones you type in) and tries to find and download the full-text PDF of each
one from legitimate, openly accessible sources — then tells you clearly which ones it found,
which ones it could not, and why. It never downloads from paywalled or unauthorized sources.

## 2. Starting a project

1. Open the application in your browser (it opens automatically after running the start script, at
   `http://127.0.0.1:8765` by default).
2. In the sidebar, choose **New Research Project**.
3. Give the project a name and description, and choose (or accept the default) output directory
   under `data/projects/<your-project>`.
4. Choose your preferred article version policy (Published Version, Accepted Manuscript, Preprint,
   Best Available, or Ask each time) and which providers to search.

## 3. Importing references

On the **Import References** page you can combine several input methods in the same project:

- **Drag and drop** a Word document (`.docx`), PDF, plain text (`.txt`), BibTeX (`.bib`), RIS
  (`.ris`), EndNote (`.enw`), CSV, or JSON file into the upload zone.
- **Paste** a block of bibliography text directly into the Paste References box.
- **Type** an individual DOI, article title, or article URL into the matching field.
- Repeat as many times as needed — all imported items land in the same reference list.

The system automatically extracts titles, authors, years, journals, DOIs, and other details from
each reference, using the citation style it detects (APA, IEEE, Vancouver, Chicago, Harvard, MLA,
Nature, Springer, Elsevier, or a generic pattern).

## 4. Reviewing and correcting references

Open the **Reference Library** or **Reference Review** page. You will see a table with:

- A checkbox to select references.
- Status, title, first author, year, journal, DOI, and a **matching confidence** score.
- The number of sources already checked and whether a download candidate is available.

You can:

- Click any cell to edit it inline (fix a wrong title, add a missing DOI, correct a year, etc.).
- Select multiple rows and bulk retry, bulk download, bulk export, or delete them.
- Merge references that are clearly duplicates of each other.
- Add a brand-new reference manually if something was missed.

References with **low matching confidence** are specially flagged — the application never
auto-discards an uncertain reference; it asks you to confirm or correct it.

## 5. Running the search

Select the references you want to process and click **Start Search**. The application will query
each enabled provider (OpenAlex, Unpaywall, Crossref, Semantic Scholar, CORE, OpenAIRE, Europe PMC,
PubMed Central, arXiv, Zenodo, DOAJ, DataCite, and any custom sources you configured) in turn, and
record every result — even "not found" ones — so you can see exactly what was checked.

## 6. Managing downloads

Open the **Download Manager** page to see a live queue: current article, current provider,
progress, speed, elapsed and estimated time, and retry count. You can:

- **Pause / Resume / Cancel** an individual download.
- **Pause all / Resume all / Stop all** for the whole queue.
- **Retry failed items** after fixing a reference or waiting out a rate limit.

Every downloaded file is validated (correct PDF signature, readable content, not an error page)
before it is marked as successfully downloaded.

## 7. Reading reports

After a session finishes, open **Reports & Analytics**. You'll see:

- A summary: total references, successfully downloaded, already existed, paywalled, not found,
  needs review, download failed, and the overall retrieval percentage.
- Separate lists for each outcome category, with the reason recorded for every unsuccessful item.
- Export buttons for Excel (multi-sheet), CSV, PDF, HTML, JSON, and plain text, plus a
  `project_metadata.json` file with the complete retrieval history.

Click any row to open its full retrieval history, including every provider that was checked for it.

## 8. Using the Local Library

The **Local Library** page lets you browse everything you've downloaded so far: search by title,
author, DOI, year, or journal; tag papers; mark favorites; add notes; and open the file or reveal
its location on disk. Your original downloaded files are never modified.

## 9. Configuring settings

The **Settings** page lets you change: interface language and theme, download location, filename
template, folder organization mode, concurrent download limit, timeouts, retry behavior, preferred
article version, provider priorities/enabled providers, and provider API credentials (only
required for a few optional providers — see `.env.example`).

## 10. Resuming interrupted sessions

If you close the app while downloads are in progress, reopen your project next time you start the
app — you will be offered the option to resume unfinished references without redownloading files
that already completed successfully.
