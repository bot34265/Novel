"""Centralized UTF-8 logging setup writing to logs/novelbox.log."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from utils.paths import get_logs_dir

_LOGGER_INITIALIZED = False


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> logging.Logger:
    """Configure application-wide logging with rotating UTF-8 file output."""
    global _LOGGER_INITIALIZED

    root_logger = logging.getLogger("novelbox")
    root_logger.setLevel(level)

    if _LOGGER_INITIALIZED and log_dir is None:
        return root_logger

    target_dir = log_dir if log_dir is not None else get_logs_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    log_file = target_dir / "novelbox.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Avoid attaching duplicate handlers to the same log file
    resolved_target = str(log_file.resolve())
    has_file_handler = any(
        isinstance(h, RotatingFileHandler) and getattr(h, "baseFilename", "") == resolved_target
        for h in root_logger.handlers
    )
    if not has_file_handler:
        file_handler = RotatingFileHandler(
            filename=log_file,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    has_console_handler = any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler)
        for h in root_logger.handlers
    )
    if not has_console_handler:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    _LOGGER_INITIALIZED = True
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the novelbox namespace."""
    if not name.startswith("novelbox"):
        name = f"novelbox.{name}"
    return logging.getLogger(name)
