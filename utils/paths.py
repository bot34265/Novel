"""Path resolution and filename sanitization helpers for NovelBox."""

from __future__ import annotations

import re
import sys
from pathlib import Path

APP_NAME = "NovelBox"
APP_VERSION = "0.1.0"

# Windows reserved device filenames (case-insensitive)
_WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def get_app_root() -> Path:
    """Return the application root directory.

    When packaged with PyInstaller, returns the directory containing the EXE
    so runtime folders (data/, logs/, output/) live beside the executable.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_data_dir(base_dir: Path | None = None) -> Path:
    """Return and ensure the runtime data directory."""
    path = (base_dir or get_app_root()) / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_logs_dir(base_dir: Path | None = None) -> Path:
    """Return and ensure the logs directory."""
    path = (base_dir or get_app_root()) / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_default_output_dir(base_dir: Path | None = None) -> Path:
    """Return and ensure the default ebook export directory."""
    path = (base_dir or get_app_root()) / "output"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_path(base_dir: Path | None = None) -> Path:
    """Return the default SQLite database path."""
    return get_data_dir(base_dir) / "novelbox.db"


def get_config_path(base_dir: Path | None = None) -> Path:
    """Return the default JSON config file path."""
    return get_data_dir(base_dir) / "config.json"


def sanitize_filename(name: str, fallback: str = "untitled") -> str:
    """Convert an arbitrary book title into a safe cross-platform filename."""
    cleaned = _INVALID_FILENAME_CHARS.sub("_", name or "").strip().strip(".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = fallback

    if cleaned.upper() in _WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"

    # Limit filename stem length to stay safely under Windows MAX_PATH limits
    return cleaned[:120].rstrip(" .") or fallback


def resolve_unique_path(directory: Path, stem: str, extension: str, overwrite: bool = False) -> Path:
    """Build a target file path, appending (1), (2)... if overwrite is False and file exists."""
    ext = extension if extension.startswith(".") else f".{extension}"
    safe_stem = sanitize_filename(stem)
    candidate = directory / f"{safe_stem}{ext}"
    if overwrite or not candidate.exists():
        return candidate

    counter = 1
    while True:
        candidate = directory / f"{safe_stem} ({counter}){ext}"
        if not candidate.exists():
            return candidate
        counter += 1
