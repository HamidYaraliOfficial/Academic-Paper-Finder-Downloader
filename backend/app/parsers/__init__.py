"""Parsers package.

Contains format-specific extraction/parsing utilities used by
``app.services.reference_extractor`` to turn raw input files (PDF, DOCX,
TXT, BIB, RIS, CSV, JSON) into plain text or normalized reference dicts.

Every parser function in this package is intentionally dependency-light
and side-effect free (pure functions returning strings / lists of dicts)
so it can be unit tested without a database or network connection.
"""

from app.parsers.pdf_parser import extract_text_from_pdf, extract_references_section
from app.parsers.docx_parser import extract_text_from_docx
from app.parsers.txt_parser import read_text_file
from app.parsers.bib_parser import parse_bib_file
from app.parsers.ris_parser import parse_ris_file
from app.parsers.csv_parser import parse_csv_file
from app.parsers.json_parser import parse_json_file
from app.parsers.reference_splitter import split_into_references

__all__ = [
    "extract_text_from_pdf",
    "extract_references_section",
    "extract_text_from_docx",
    "read_text_file",
    "parse_bib_file",
    "parse_ris_file",
    "parse_csv_file",
    "parse_json_file",
    "split_into_references",
]
