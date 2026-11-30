"""Centralized logging configuration.

Sets up a console handler plus a rotating file handler under
``data/logs/app.log``. The log level is read from ``Settings.LOG_LEVEL``.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

_CONFIGURED = False


def setup_logging(log_level: str = "INFO", logs_dir: Path | str | None = None) -> logging.Logger:
    """Configure the root application logger.

    Safe to call multiple times; configuration is only applied once per
    process unless ``force`` semantics are needed (not currently exposed).
    """
    global _CONFIGURED

    root_logger = logging.getLogger("academic_paper_finder")
    root_logger.setLevel(log_level.upper())

    if _CONFIGURED:
        return root_logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler.
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # Rotating file handler.
    if logs_dir is not None:
        logs_path = Path(logs_dir)
        logs_path.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            logs_path / "app.log",
            maxBytes=5 * 1024 * 1024,  # 5 MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    root_logger.propagate = False
    _CONFIGURED = True
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the application's root logger namespace."""
    return logging.getLogger(f"academic_paper_finder.{name}")
