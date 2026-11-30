"""Services package: the core business logic layer.

Modules:
  - reference_extractor: file dispatch + citation field extraction (PART 2).
  - doi_resolver: DOI normalization + Crossref/OpenAlex resolution.
  - matching_engine: multi-stage confidence scoring (PART 4).
  - search_orchestrator: concurrent multi-provider search (PART 5.1).
  - download_manager: validated downloads + batch orchestration (PART 5).
  - filename_manager: filename templating + folder organization (PART 6).
  - file_validator: PDF signature/openability validation (PART 5.3).
  - duplicate_detector: DOI/title/author/checksum duplicate matching (PART 11.1).
  - report_generator: multi-format report generation (PART 7).
  - recovery_manager: interrupted-job state persistence (PART 5.3/11.8).
"""
