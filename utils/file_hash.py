"""File hashing helper for duplicate import prevention."""

from __future__ import annotations

import hashlib
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)


def compute_file_hash(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute the SHA-256 hex digest of a local file without modifying it."""
    path = Path(file_path)
    sha256 = hashlib.sha256()
    try:
        with path.open("rb") as fh:
            while chunk := fh.read(chunk_size):
                sha256.update(chunk)
        return sha256.hexdigest()
    except OSError as exc:
        logger.error("計算檔案雜湊失敗 %s: %s", path, exc)
        raise OSError(f"無法讀取檔案雜湊「{path.name}」：{exc}") from exc
