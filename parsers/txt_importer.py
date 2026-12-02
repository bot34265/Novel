"""Local TXT novel importer with automatic UTF-8 / GBK / Big5 encoding detection."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from core.chapter_detector import (
    detect_chapters_from_text,
    extract_header_metadata,
    extract_metadata_from_filename,
)
from core.models import Book
from parsers.base_parser import BaseParser, ParserError, ProgressCallback
from utils.encoding import EncodingDetectionError, read_text_with_encoding
from utils.logger import get_logger

logger = get_logger(__name__)


class TxtImporter(BaseParser):
    """Import local .txt files with automatic encoding and chapter detection."""

    name = "TxtImporter"
    description = "本機 TXT 文字檔匯入器（自動偵測 UTF-8 / GBK / Big5 編碼）"
    supported_extensions = (".txt",)

    def parse(
        self,
        source: Path | str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> Book:
        path = Path(source)
        if not path.exists() or not path.is_file():
            raise ParserError(f"找不到 TXT 檔案：{path}")

        if progress_callback:
            progress_callback(15, f"正在偵測編碼並讀取 {path.name}...")

        try:
            raw_text, detected_encoding = read_text_with_encoding(path)
        except (OSError, ValueError, EncodingDetectionError) as exc:
            raise ParserError(f"讀取 TXT 檔案失敗：{exc}") from exc

        if not raw_text.strip():
            raise ParserError(f"TXT 檔案內容為空：{path.name}")

        if progress_callback:
            progress_callback(50, "正在辨識書名、作者與章節結構...")

        default_title, default_author = extract_metadata_from_filename(path)
        lines = raw_text.split("\n")
        title, author, description, consumed_idx = extract_header_metadata(
            lines, default_title=default_title, default_author=default_author
        )

        body_text = "\n".join(lines[consumed_idx:]).strip() or raw_text.strip()
        chapters = detect_chapters_from_text(body_text, fallback_title=title)
        if not chapters:
            raise ParserError(f"無法從 {path.name} 解析出任何有效文字內容。")

        book = Book(
            title=title,
            author=author,
            description=description,
            source_type="txt",
            source_path=str(path.resolve()),
            detected_encoding=detected_encoding,
            chapters=chapters,
        )
        book.recalculate_stats()

        if progress_callback:
            progress_callback(85, f"已完成解析：共辨識 {book.chapter_count} 章。")

        logger.info(
            "TXT 匯入解析完成：%s -> 《%s》（編碼：%s，%d 章，%d 字）",
            path.name,
            book.title,
            detected_encoding,
            book.chapter_count,
            book.total_words,
        )
        return book
