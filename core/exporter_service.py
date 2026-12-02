"""Ebook export service (Phase 1: UTF-8 TXT; Phase 2: EPUB)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from core.models import Book, ExportResult
from database.db_manager import DatabaseError, DatabaseManager
from parsers.base_parser import ProgressCallback
from utils.logger import get_logger
from utils.paths import resolve_unique_path

logger = get_logger(__name__)


class ExporterService:
    """Exports books from SQLite into offline-friendly reader formats."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    def export_txt(
        self,
        book_id: int,
        output_dir: Path | str,
        include_metadata: bool = True,
        overwrite: bool = False,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> ExportResult:
        """Export a stored book to a clean UTF-8 encoded .txt file."""
        try:
            if progress_callback:
                progress_callback(10, "正在從資料庫讀取書籍與章節...")

            book = self.db.get_book(book_id, include_chapters=True)
            if book is None:
                return ExportResult(success=False, message=f"找不到指定書籍（ID={book_id}）。")

            if not book.chapters:
                return ExportResult(success=False, message=f"《{book.title}》目前沒有可輸出的章節。")

            target_dir = Path(output_dir).expanduser().resolve()
            target_dir.mkdir(parents=True, exist_ok=True)
            target_path = resolve_unique_path(target_dir, book.title, ".txt", overwrite=overwrite)

            if progress_callback:
                progress_callback(35, f"正在編排 UTF-8 文字內容：{target_path.name}...")

            content = self._format_txt_content(book, include_metadata=include_metadata, progress_callback=progress_callback)

            if progress_callback:
                progress_callback(90, f"正在寫入檔案：{target_path.name}...")

            target_path.write_text(content, encoding="utf-8", newline="\n")

            if progress_callback:
                progress_callback(100, "UTF-8 TXT 輸出完成！")

            logger.info(
                "已輸出 UTF-8 TXT：書名=《%s》, 路徑=%s, 章節數=%d, 字數=%d",
                book.title,
                target_path,
                len(book.chapters),
                book.total_words,
            )
            return ExportResult(
                success=True,
                output_path=target_path,
                chapter_count=len(book.chapters),
                total_words=book.total_words,
                message=f"已成功輸出至：{target_path}",
            )

        except (DatabaseError, OSError) as exc:
            logger.error("輸出 UTF-8 TXT 失敗 (book_id=%d): %s", book_id, exc)
            return ExportResult(success=False, message=f"輸出 TXT 失敗：{exc}")
        except Exception as exc:  # pragma: no cover - defensive catch
            logger.exception("輸出 UTF-8 TXT 發生未預期錯誤 (book_id=%d)", book_id)
            return ExportResult(success=False, message=f"輸出 TXT 時發生未預期錯誤：{exc}")

    @staticmethod
    def _format_txt_content(
        book: Book,
        include_metadata: bool = True,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> str:
        parts: list[str] = []
        if include_metadata:
            header_lines = [f"書名：{book.title}", f"作者：{book.author}"]
            if book.description.strip():
                header_lines.append(f"簡介：{book.description.strip()}")
            header_lines.append("=" * 40)
            parts.append("\n".join(header_lines))

        total = len(book.chapters)
        for idx, chapter in enumerate(book.chapters, start=1):
            if progress_callback and total > 0:
                pct = 35 + int((idx / total) * 50)
                progress_callback(pct, f"正在輸出第 {idx}/{total} 章...")
            chapter_block = f"{chapter.title.strip()}\n\n{chapter.content.strip()}"
            parts.append(chapter_block)

        return "\n\n\n".join(parts).strip() + "\n"

    def export_epub(self, book_id: int, output_dir: Path | str) -> ExportResult:
        """Reserved for Phase 2 EPUB generation."""
        return ExportResult(
            success=False,
            message="EPUB 輸出功能將於第二階段實作，目前請先使用 UTF-8 TXT 輸出。",
        )
