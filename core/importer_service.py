"""High-level local book import orchestration decoupled from GUI."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from core.models import ImportResult
from database.db_manager import DatabaseError, DatabaseManager
from parsers.base_parser import ParserError, ProgressCallback
from parsers.registry import ParserRegistry
from utils.file_hash import compute_file_hash
from utils.logger import get_logger

logger = get_logger(__name__)


class ImporterService:
    """Coordinates file parsing, duplicate checks, and SQLite persistence."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        registry: Optional[ParserRegistry] = None,
    ) -> None:
        self.db = db_manager
        self.registry = registry or ParserRegistry()

    def import_file(
        self,
        file_path: Path | str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> ImportResult:
        """Import a single local TXT/HTML/EPUB file into SQLite without modifying the source file."""
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            msg = f"找不到指定檔案：{path}"
            logger.warning(msg)
            return ImportResult(success=False, message=msg)

        parser = self.registry.get_parser_for_file(path)
        if parser is None:
            supported = " / ".join(self.registry.get_supported_extensions())
            msg = f"不支援的檔案格式「{path.suffix}」。目前支援：{supported}"
            logger.warning("%s (%s)", msg, path.name)
            return ImportResult(success=False, message=msg)

        try:
            if progress_callback:
                progress_callback(5, f"正在檢查重複匯入：{path.name}...")

            file_hash = compute_file_hash(path)

            # Fast duplicate check by file content hash before full parsing
            existing_by_hash = self.db.find_duplicate_book(file_hash=file_hash)
            if existing_by_hash is not None:
                msg = f"書庫中已存在相同檔案：《{existing_by_hash.title}》（已略過重複匯入）。"
                logger.info("略過重複匯入 (hash=%s): %s", file_hash[:12], path.name)
                return ImportResult(
                    success=False,
                    is_duplicate=True,
                    book=existing_by_hash,
                    book_id=existing_by_hash.id,
                    message=msg,
                )

            book = parser.parse(path, progress_callback=progress_callback)
            book.file_hash = file_hash

            # Secondary duplicate check by (title, author)
            existing_by_meta = self.db.find_duplicate_book(title=book.title, author=book.author)
            if existing_by_meta is not None:
                msg = (
                    f"書庫中已有同名同作者書籍：《{existing_by_meta.title}》"
                    f"（作者：{existing_by_meta.author}），已略過重複匯入。"
                )
                logger.info("略過重複匯入 (title+author): 《%s》", book.title)
                return ImportResult(
                    success=False,
                    is_duplicate=True,
                    book=existing_by_meta,
                    book_id=existing_by_meta.id,
                    detected_encoding=book.detected_encoding,
                    message=msg,
                )

            if progress_callback:
                progress_callback(92, f"正在儲存《{book.title}》至 SQLite 書庫...")

            book_id = self.db.add_book(book)

            if progress_callback:
                progress_callback(100, f"已成功匯入《{book.title}》！")

            enc_info = f"，編碼：{book.detected_encoding}" if book.detected_encoding else ""
            msg = (
                f"成功匯入《{book.title}》（共 {book.chapter_count} 章，"
                f"{book.total_words:,} 字{enc_info}）。"
            )
            return ImportResult(
                success=True,
                book=book,
                book_id=book_id,
                detected_encoding=book.detected_encoding,
                message=msg,
            )

        except (ParserError, DatabaseError, OSError) as exc:
            logger.error("匯入檔案失敗 (%s): %s", path.name, exc)
            return ImportResult(success=False, message=f"匯入「{path.name}」失敗：{exc}")
        except Exception as exc:  # pragma: no cover - defensive catch
            logger.exception("匯入檔案發生未預期錯誤 (%s)", path.name)
            return ImportResult(success=False, message=f"匯入「{path.name}」時發生未預期錯誤：{exc}")
