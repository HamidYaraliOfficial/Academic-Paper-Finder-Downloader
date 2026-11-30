"""Comprehensive, multi-format report generation (PART 7 of the spec).

``generate_report`` produces, in ``output_dir``:
  - Download_Report.xlsx  (openpyxl, multiple sheets, frozen header, hyperlinks)
  - Download_Report.csv
  - Download_Report.html
  - Download_Report.json
  - Download_Report.pdf   (reportlab)
  - Download_Report.txt
  - project_metadata.json

and returns a dict of the output file paths plus the computed summary
statistics dict.

Category classification (PART 7.3) is made MUTUALLY EXCLUSIVE and
non-double-counted: every reference is assigned to exactly one of:
"downloaded", "already_existed", "duplicate", "paywalled", "not_found",
"needs_review", "failed", "metadata_only". ``total_references`` is
always the sum of all category counts.
"""

from __future__ import annotations

import csv
import html as html_lib
import json
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger("app.services.report_generator")

_MANUAL_REVIEW_THRESHOLD_DEFAULT = 70

_FAILED_DOWNLOAD_STATUSES = {
    "invalid_pdf", "corrupted_file", "network_error", "timeout",
    "too_large", "http_error", "invalid_url",
}
_SUCCESS_STATUSES = {"success"}
_ALREADY_EXISTS_STATUSES = {"already_exists", "already_existed"}
_NOT_FOUND_STATUSES = {"no_candidate", "not_found"}
_PAYWALLED_STATUSES = {"paywalled", "access_restricted", "authorization_required"}


def _latest_download_for(reference: dict, downloads_by_ref: dict) -> dict | None:
    ref_id = reference.get("id") or reference.get("reference_id")
    records = downloads_by_ref.get(ref_id) or []
    if not records:
        return None
    # Prefer a successful record if one exists; otherwise the most recent attempt.
    for record in records:
        if (record.get("status") or "").lower() in _SUCCESS_STATUSES:
            return record
    return records[-1]


def classify_reference(reference: dict, download_record: dict | None, review_threshold: int = _MANUAL_REVIEW_THRESHOLD_DEFAULT) -> str:
    """Classify a single reference into exactly one report category.

    Respects an explicit ``reference["final_status"]`` if the caller
    (e.g. the API layer orchestrating the full pipeline) has already
    determined one; otherwise infers a sensible category from the
    reference's own status/confidence and its latest download attempt.
    """
    explicit = (reference.get("final_status") or "").strip().lower()
    valid_explicit = {
        "downloaded", "already_existed", "duplicate", "paywalled",
        "not_found", "needs_review", "failed", "metadata_only",
    }
    if explicit in valid_explicit:
        return explicit

    status = (reference.get("status") or "").strip().lower()

    if status == "duplicate" or reference.get("is_duplicate"):
        return "duplicate"

    # A successful download/local-file match is itself strong evidence the
    # reference was real and correctly identified, REGARDLESS of how
    # confidently it was originally parsed out of the source document --
    # check these first so a good outcome is never downgraded to review.
    if download_record:
        dstatus = (download_record.get("status") or "").strip().lower()
        if dstatus in _SUCCESS_STATUSES:
            return "downloaded"
        if dstatus in _ALREADY_EXISTS_STATUSES:
            return "already_existed"

    # Otherwise, a reference with low EXTRACTION confidence (parsed poorly
    # out of the source document) needs human review regardless of what a
    # search attempt based on that shaky data happened to return -- that
    # search was likely unreliable in the first place.
    confidence = reference.get("matching_confidence")
    if status == "needs_review" or (confidence is not None and confidence < review_threshold):
        return "needs_review"

    if download_record:
        dstatus = (download_record.get("status") or "").strip().lower()
        if dstatus in _PAYWALLED_STATUSES:
            return "paywalled"
        if dstatus in _NOT_FOUND_STATUSES:
            return "not_found"
        if dstatus in _FAILED_DOWNLOAD_STATUSES:
            return "failed"

    if status == "paywalled":
        return "paywalled"

    if status == "not_found":
        return "not_found"

    if status in ("extracted", "pending", "searching", "queued", ""):
        # Never progressed past extraction/search -- not an error, but
        # nothing was found/attempted either.
        return "not_found"

    return "metadata_only"


def _build_downloads_index(downloads: list) -> dict:
    index: dict = {}
    for record in downloads or []:
        ref_id = record.get("reference_id") or record.get("id")
        index.setdefault(ref_id, []).append(record)
    return index


def _compute_summary(references: list, downloads: list, categorized: dict, project: dict) -> dict:
    total = len(references)

    successfully_downloaded = len(categorized["downloaded"])
    already_existed = len(categorized["already_existed"])
    duplicates = len(categorized["duplicate"])
    paywalled = len(categorized["paywalled"])
    not_found = len(categorized["not_found"])
    needs_review = len(categorized["needs_review"])
    download_failed = len(categorized["failed"])
    metadata_only = len(categorized["metadata_only"])

    accounted_for = (
        successfully_downloaded + already_existed + duplicates + paywalled
        + not_found + needs_review + download_failed + metadata_only
    )
    assert accounted_for == total, (
        f"Report category counts ({accounted_for}) must equal total references ({total}) "
        "-- categories must be mutually exclusive and exhaustive."
    )

    retrievable_total = total if total else 1
    retrieval_percentage = round(
        100.0 * (successfully_downloaded + already_existed) / retrievable_total, 2
    )

    sources_queried = set()
    for ref in references:
        for src in ref.get("sources_searched") or []:
            sources_queried.add(src)
    for record in downloads or []:
        if record.get("source"):
            sources_queried.add(record["source"])

    total_processing_time = round(sum(float(r.get("elapsed_seconds") or 0) for r in downloads or []), 2)
    total_downloaded_size = sum(int(r.get("file_size") or 0) for r in downloads or [] if (r.get("status") or "").lower() == "success")

    return {
        "total_references": total,
        "successfully_downloaded": successfully_downloaded,
        "already_existed": already_existed,
        "duplicates": duplicates,
        "paywalled": paywalled,
        "not_found": not_found,
        "needs_review": needs_review,
        "download_failed": download_failed,
        "metadata_only": metadata_only,
        "overall_retrieval_percentage": retrieval_percentage,
        "number_of_sources_queried": len(sources_queried),
        "sources_queried": sorted(sources_queried),
        "total_processing_time_seconds": total_processing_time,
        "total_downloaded_size_bytes": total_downloaded_size,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_name": project.get("name"),
    }


def _provider_statistics(references: list, downloads: list) -> list:
    """Per-provider discovery/download stats for the "Provider Statistics" sheet."""
    stats: dict = {}

    for ref in references:
        for src in ref.get("sources_searched") or []:
            entry = stats.setdefault(src, {"provider": src, "records_discovered": 0, "successful_downloads": 0})
            entry["records_discovered"] += 1

    for record in downloads or []:
        src = record.get("source")
        if not src:
            continue
        entry = stats.setdefault(src, {"provider": src, "records_discovered": 0, "successful_downloads": 0})
        if (record.get("status") or "").lower() == "success":
            entry["successful_downloads"] += 1

    return sorted(stats.values(), key=lambda e: e["provider"])


# --------------------------------------------------------------------------
# XLSX
# --------------------------------------------------------------------------

def _write_xlsx(path: str, summary: dict, categorized: dict, references: list, provider_stats: list) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F3864", end_color="1F3864", fill_type="solid")

    def _write_sheet(ws, headers: list, rows: list, hyperlink_cols: dict | None = None):
        hyperlink_cols = hyperlink_cols or {}
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.freeze_panes = "A2"

        for row in rows:
            ws.append(row)

        # Column widths based on content, capped for readability.
        for col_idx, header in enumerate(headers, start=1):
            max_len = len(str(header))
            for row in rows:
                value = row[col_idx - 1] if col_idx - 1 < len(row) else ""
                max_len = max(max_len, len(str(value)) if value is not None else 0)
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 2, 10), 60)

        # Hyperlinks for designated columns (1-indexed).
        for row_idx in range(2, len(rows) + 2):
            for col_idx in hyperlink_cols.values():
                cell = ws.cell(row=row_idx, column=col_idx)
                if cell.value and str(cell.value).lower().startswith(("http://", "https://", "file://")):
                    cell.hyperlink = str(cell.value)
                    cell.font = Font(color="0000FF", underline="single")
                elif cell.value and os.path.exists(str(cell.value)):
                    cell.hyperlink = str(cell.value)
                    cell.font = Font(color="0000FF", underline="single")

    # --- Summary sheet ---
    ws_summary = wb.active
    ws_summary.title = "Summary"
    ws_summary.append(["Metric", "Value"])
    for cell in ws_summary[1]:
        cell.font = header_font
        cell.fill = header_fill
    ws_summary.freeze_panes = "A2"
    friendly_labels = {
        "total_references": "Total References",
        "successfully_downloaded": "Successfully Downloaded",
        "already_existed": "Already Existed",
        "duplicates": "Duplicates",
        "paywalled": "Paywalled",
        "not_found": "Not Found",
        "needs_review": "Requires Review",
        "download_failed": "Download Failed",
        "metadata_only": "Metadata Only",
        "overall_retrieval_percentage": "Overall Retrieval Percentage (%)",
        "number_of_sources_queried": "Number of Sources Queried",
        "total_processing_time_seconds": "Total Processing Time (s)",
        "total_downloaded_size_bytes": "Total Downloaded Size (bytes)",
        "generated_at": "Generated At (UTC)",
        "project_name": "Project Name",
    }
    for key, label in friendly_labels.items():
        ws_summary.append([label, summary.get(key)])
    ws_summary.column_dimensions["A"].width = 32
    ws_summary.column_dimensions["B"].width = 40

    # --- Successfully Downloaded ---
    headers = ["Reference ID", "Title", "Authors", "Year", "Journal", "DOI", "Filename",
               "File Path", "File Size (bytes)", "Source", "Download URL", "Version",
               "License", "Retrieved At", "Matching Confidence", "SHA-256"]
    rows = []
    for ref, download in categorized["downloaded"]:
        rows.append([
            ref.get("id") or ref.get("reference_id") or "",
            ref.get("title") or "",
            ", ".join(ref.get("authors") or []),
            ref.get("year") or "",
            ref.get("journal") or "",
            ref.get("doi") or "",
            os.path.basename(download.get("file_path") or "") if download else "",
            download.get("file_path") or "" if download else "",
            download.get("file_size") or "" if download else "",
            download.get("source") or "" if download else "",
            download.get("source_url") or download.get("url") or "" if download else "",
            ref.get("version") or "",
            ref.get("license") or "",
            download.get("completed_at") or "" if download else "",
            ref.get("matching_confidence") or "",
            download.get("sha256") or "" if download else "",
        ])
    _write_sheet(wb.create_sheet("Successfully Downloaded"), headers, rows, hyperlink_cols={"File Path": 8, "Download URL": 11})

    # --- Failed Downloads ---
    headers = ["Reference ID", "Title", "Authors", "Year", "DOI", "Source", "Error", "Recommended Action"]
    rows = []
    for ref, download in categorized["failed"]:
        rows.append([
            ref.get("id") or ref.get("reference_id") or "",
            ref.get("title") or "",
            ", ".join(ref.get("authors") or []),
            ref.get("year") or "",
            ref.get("doi") or "",
            download.get("source") or "" if download else "",
            download.get("error") or "" if download else "",
            "Retry later or source manually.",
        ])
    _write_sheet(wb.create_sheet("Failed Downloads"), headers, rows)

    # --- Not Found ---
    headers = ["Reference ID", "Title", "Authors", "Year", "DOI", "Sources Searched", "Recommended Action"]
    rows = []
    for ref, _ in categorized["not_found"]:
        rows.append([
            ref.get("id") or ref.get("reference_id") or "",
            ref.get("title") or "",
            ", ".join(ref.get("authors") or []),
            ref.get("year") or "",
            ref.get("doi") or "",
            ", ".join(ref.get("sources_searched") or []),
            "Verify title/DOI accuracy or search manually.",
        ])
    _write_sheet(wb.create_sheet("Not Found"), headers, rows)

    # --- Paywalled ---
    headers = ["Reference ID", "Title", "Authors", "Year", "DOI", "Landing Page URL", "Recommended Action"]
    rows = []
    for ref, download in categorized["paywalled"]:
        rows.append([
            ref.get("id") or ref.get("reference_id") or "",
            ref.get("title") or "",
            ", ".join(ref.get("authors") or []),
            ref.get("year") or "",
            ref.get("doi") or "",
            (download.get("landing_page_url") if download else "") or ref.get("url") or "",
            "Access via institutional subscription or purchase.",
        ])
    _write_sheet(wb.create_sheet("Paywalled"), headers, rows, hyperlink_cols={"Landing Page URL": 6})

    # --- Duplicates ---
    headers = ["Reference ID", "Title", "Authors", "Year", "DOI", "Duplicate Of"]
    rows = []
    for ref, _ in categorized["duplicate"]:
        rows.append([
            ref.get("id") or ref.get("reference_id") or "",
            ref.get("title") or "",
            ", ".join(ref.get("authors") or []),
            ref.get("year") or "",
            ref.get("doi") or "",
            ref.get("duplicate_of") or "",
        ])
    _write_sheet(wb.create_sheet("Duplicates"), headers, rows)

    # --- All References ---
    headers = ["Reference ID", "Status Category", "Title", "Authors", "Year", "Journal", "DOI",
               "Matching Confidence", "Original Reference"]
    rows = []
    for category, entries in categorized.items():
        for ref, _ in entries:
            rows.append([
                ref.get("id") or ref.get("reference_id") or "",
                category,
                ref.get("title") or "",
                ", ".join(ref.get("authors") or []),
                ref.get("year") or "",
                ref.get("journal") or "",
                ref.get("doi") or "",
                ref.get("matching_confidence") or "",
                ref.get("original_reference") or "",
            ])
    _write_sheet(wb.create_sheet("All References"), headers, rows)

    # --- Provider Statistics ---
    headers = ["Provider", "Records Discovered", "Successful Downloads"]
    rows = [[p["provider"], p["records_discovered"], p["successful_downloads"]] for p in provider_stats]
    _write_sheet(wb.create_sheet("Provider Statistics"), headers, rows)

    wb.save(path)


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------

def _write_csv(path: str, categorized: dict) -> None:
    headers = ["reference_id", "status_category", "title", "authors", "year", "journal",
               "doi", "matching_confidence", "file_path", "source", "error"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        for category, entries in categorized.items():
            for ref, download in entries:
                writer.writerow([
                    ref.get("id") or ref.get("reference_id") or "",
                    category,
                    ref.get("title") or "",
                    "; ".join(ref.get("authors") or []),
                    ref.get("year") or "",
                    ref.get("journal") or "",
                    ref.get("doi") or "",
                    ref.get("matching_confidence") or "",
                    (download.get("file_path") if download else "") or "",
                    (download.get("source") if download else "") or "",
                    (download.get("error") if download else "") or "",
                ])


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

def _write_html(path: str, summary: dict, categorized: dict, provider_stats: list) -> None:
    def esc(value) -> str:
        return html_lib.escape(str(value)) if value is not None else ""

    def table(entries, columns):
        rows_html = []
        for ref, download in entries:
            cells = []
            for col in columns:
                if col == "authors":
                    value = ", ".join(ref.get("authors") or [])
                elif col in ("file_path", "source", "error", "source_url") and download:
                    value = download.get(col, "")
                else:
                    value = ref.get(col, "")
                cells.append(f"<td>{esc(value)}</td>")
            rows_html.append(f"<tr>{''.join(cells)}</tr>")
        header_html = "".join(f"<th>{esc(c)}</th>" for c in columns)
        return f"<table><thead><tr>{header_html}</tr></thead><tbody>{''.join(rows_html)}</tbody></table>"

    summary_rows = "".join(f"<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>" for k, v in summary.items())
    provider_rows = "".join(
        f"<tr><td>{esc(p['provider'])}</td><td>{esc(p['records_discovered'])}</td>"
        f"<td>{esc(p['successful_downloads'])}</td></tr>" for p in provider_stats
    )

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Academic Paper Finder &amp; Downloader - Download Report</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif; margin: 2rem; color: #1a1f36; background: #f7f8fa; }}
  h1, h2 {{ color: #1f3864; }}
  table {{ border-collapse: collapse; width: 100%; margin-bottom: 2rem; background: #fff; }}
  th, td {{ border: 1px solid #d8dee6; padding: 6px 10px; text-align: left; font-size: 13px; }}
  th {{ background: #1f3864; color: #fff; }}
  tr:nth-child(even) {{ background: #f0f2f5; }}
  .section {{ margin-bottom: 2.5rem; }}
</style>
</head>
<body>
  <h1>Download Report</h1>
  <div class="section">
    <h2>Summary</h2>
    <table><tbody>{summary_rows}</tbody></table>
  </div>
  <div class="section">
    <h2>Provider Statistics</h2>
    <table><thead><tr><th>Provider</th><th>Records Discovered</th><th>Successful Downloads</th></tr></thead>
    <tbody>{provider_rows}</tbody></table>
  </div>
  <div class="section">
    <h2>Successfully Downloaded</h2>
    {table(categorized["downloaded"], ["title", "authors", "year", "journal", "doi", "file_path", "source"])}
  </div>
  <div class="section">
    <h2>Failed Downloads</h2>
    {table(categorized["failed"], ["title", "authors", "year", "doi", "source", "error"])}
  </div>
  <div class="section">
    <h2>Not Found</h2>
    {table(categorized["not_found"], ["title", "authors", "year", "doi"])}
  </div>
  <div class="section">
    <h2>Paywalled</h2>
    {table(categorized["paywalled"], ["title", "authors", "year", "doi"])}
  </div>
  <div class="section">
    <h2>Needs Review</h2>
    {table(categorized["needs_review"], ["title", "authors", "year", "doi"])}
  </div>
</body>
</html>"""

    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html_content)


# --------------------------------------------------------------------------
# PDF (reportlab)
# --------------------------------------------------------------------------

def _write_pdf(path: str, summary: dict, categorized: dict) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(path, pagesize=A4, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    elements = [Paragraph("Academic Paper Finder &amp; Downloader", styles["Title"]),
                Paragraph("Download Report", styles["Heading2"]), Spacer(1, 12)]

    summary_data = [["Metric", "Value"]] + [[str(k).replace("_", " ").title(), str(v)] for k, v in summary.items()]
    summary_table = Table(summary_data, colWidths=[8 * cm, 8 * cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3864")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F2F5")]),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    def add_section(title: str, entries: list, max_rows: int = 50):
        elements.append(Paragraph(title, styles["Heading3"]))
        if not entries:
            elements.append(Paragraph("None.", styles["Normal"]))
            elements.append(Spacer(1, 12))
            return
        data = [["Title", "Authors", "Year", "DOI"]]
        for ref, _ in entries[:max_rows]:
            data.append([
                (ref.get("title") or "")[:70],
                ", ".join(ref.get("authors") or [])[:40],
                str(ref.get("year") or ""),
                (ref.get("doi") or "")[:40],
            ])
        tbl = Table(data, colWidths=[7 * cm, 4.5 * cm, 1.5 * cm, 4 * cm])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3864")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F2F5")]),
        ]))
        elements.append(tbl)
        if len(entries) > max_rows:
            elements.append(Paragraph(f"...and {len(entries) - max_rows} more (see Excel/CSV/JSON for the full list).", styles["Normal"]))
        elements.append(Spacer(1, 16))

    add_section("Successfully Downloaded", categorized["downloaded"])
    add_section("Failed Downloads", categorized["failed"])
    add_section("Not Found", categorized["not_found"])
    add_section("Paywalled", categorized["paywalled"])
    add_section("Needs Review", categorized["needs_review"])

    doc.build(elements)


# --------------------------------------------------------------------------
# TXT
# --------------------------------------------------------------------------

def _write_txt(path: str, summary: dict, categorized: dict) -> None:
    lines = ["ACADEMIC PAPER FINDER & DOWNLOADER - DOWNLOAD REPORT", "=" * 55, ""]
    lines.append("SUMMARY")
    lines.append("-" * 55)
    for key, value in summary.items():
        lines.append(f"{key.replace('_', ' ').title():40} {value}")
    lines.append("")

    for category, title in [
        ("downloaded", "SUCCESSFULLY DOWNLOADED"),
        ("already_existed", "ALREADY EXISTED"),
        ("failed", "FAILED DOWNLOADS"),
        ("not_found", "NOT FOUND"),
        ("paywalled", "PAYWALLED"),
        ("needs_review", "NEEDS REVIEW"),
        ("duplicate", "DUPLICATES"),
        ("metadata_only", "METADATA ONLY"),
    ]:
        entries = categorized.get(category, [])
        lines.append(title)
        lines.append("-" * 55)
        if not entries:
            lines.append("  (none)")
        for ref, _ in entries:
            lines.append(f"  - {ref.get('title') or '(untitled)'} ({ref.get('year') or 'n.d.'}) "
                          f"[{', '.join(ref.get('authors') or []) or 'unknown authors'}]")
        lines.append("")

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


# --------------------------------------------------------------------------
# Main entry point
# --------------------------------------------------------------------------

def generate_report(project: dict, references: list, downloads: list, output_dir: str) -> dict:
    """Generate the full multi-format download report set for a project.

    Args:
        project: Project dict (id, name, description, output_directory, ...).
        references: List of reference dicts for the project (each should
            carry an "id"/"reference_id", bibliographic fields, "status",
            "matching_confidence", and optionally "final_status" /
            "is_duplicate" / "sources_searched").
        downloads: List of download attempt dicts (each should carry a
            "reference_id" linking it back to a reference, plus "status",
            "file_path", "file_size", "sha256"/"checksum", "source",
            "source_url"/"url", "error", "completed_at", etc -- i.e. the
            shape produced by ``app.services.download_manager``).
        output_dir: Directory to write all report files into (created if
            missing).

    Returns:
        A dict: ``{"files": {format_name: path, ...}, "summary": {...}}``.
    """
    os.makedirs(output_dir, exist_ok=True)

    downloads_by_ref = _build_downloads_index(downloads)

    review_threshold = project.get("manual_review_threshold") or _MANUAL_REVIEW_THRESHOLD_DEFAULT

    categorized: dict = {
        "downloaded": [], "already_existed": [], "duplicate": [], "paywalled": [],
        "not_found": [], "needs_review": [], "failed": [], "metadata_only": [],
    }

    for ref in references:
        download_record = _latest_download_for(ref, downloads_by_ref)
        category = classify_reference(ref, download_record, review_threshold=review_threshold)
        categorized[category].append((ref, download_record))

    summary = _compute_summary(references, downloads, categorized, project)
    provider_stats = _provider_statistics(references, downloads)

    xlsx_path = os.path.join(output_dir, "Download_Report.xlsx")
    csv_path = os.path.join(output_dir, "Download_Report.csv")
    html_path = os.path.join(output_dir, "Download_Report.html")
    json_path = os.path.join(output_dir, "Download_Report.json")
    pdf_path = os.path.join(output_dir, "Download_Report.pdf")
    txt_path = os.path.join(output_dir, "Download_Report.txt")
    metadata_path = os.path.join(output_dir, "project_metadata.json")

    files_written = {}

    try:
        _write_xlsx(xlsx_path, summary, categorized, references, provider_stats)
        files_written["xlsx"] = xlsx_path
    except Exception as exc:
        logger.error("Failed to generate XLSX report: %s", exc)

    try:
        _write_csv(csv_path, categorized)
        files_written["csv"] = csv_path
    except Exception as exc:
        logger.error("Failed to generate CSV report: %s", exc)

    try:
        _write_html(html_path, summary, categorized, provider_stats)
        files_written["html"] = html_path
    except Exception as exc:
        logger.error("Failed to generate HTML report: %s", exc)

    try:
        json_payload = {
            "summary": summary,
            "provider_statistics": provider_stats,
            "categorized_references": {
                category: [
                    {"reference": ref, "download": download}
                    for ref, download in entries
                ]
                for category, entries in categorized.items()
            },
        }
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(json_payload, fh, ensure_ascii=False, indent=2, default=str)
        files_written["json"] = json_path
    except Exception as exc:
        logger.error("Failed to generate JSON report: %s", exc)

    try:
        _write_pdf(pdf_path, summary, categorized)
        files_written["pdf"] = pdf_path
    except Exception as exc:
        logger.error("Failed to generate PDF report: %s", exc)

    try:
        _write_txt(txt_path, summary, categorized)
        files_written["txt"] = txt_path
    except Exception as exc:
        logger.error("Failed to generate TXT report: %s", exc)

    try:
        metadata_payload = {
            "project": project,
            "generated_at": summary["generated_at"],
            "references": references,
            "downloads": downloads,
            "summary": summary,
        }
        with open(metadata_path, "w", encoding="utf-8") as fh:
            json.dump(metadata_payload, fh, ensure_ascii=False, indent=2, default=str)
        files_written["project_metadata"] = metadata_path
    except Exception as exc:
        logger.error("Failed to write project_metadata.json: %s", exc)

    return {"files": files_written, "summary": summary}
