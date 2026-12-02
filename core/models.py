"""Domain models for books, chapters, import/export results, and site status."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def count_words(text: str) -> int:
    """Count non-whitespace characters (standard metric for Chinese novels)."""
    if not text:
        return 0
    return sum(1 for ch in text if not ch.isspace())


@dataclass
class Chapter:
    """Represents a single novel chapter."""

    title: str
    content: str
    chapter_index: int = 1
    word_count: int = 0
    source_url: str = ""
    id: Optional[int] = None
    book_id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def __post_init__(self) -> None:
        self.title = (self.title or "").strip() or f"第 {self.chapter_index} 章"
        self.content = (self.content or "").replace("\r\n", "\n").replace("\r", "\n")
        if self.word_count <= 0:
            self.word_count = count_words(self.content)


@dataclass
class Book:
    """Represents a novel stored in NovelBox."""

    title: str
    author: str = "未知作者"
    description: str = ""
    source_type: str = "txt"
    source_path: str = ""
    file_hash: Optional[str] = None
    language: str = "zh"
    detected_encoding: Optional[str] = None
    chapter_count: int = 0
    total_words: int = 0
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    chapters: list[Chapter] = field(default_factory=list)

    def recalculate_stats(self) -> None:
        """Synchronize chapter indices, chapter count, and total word count."""
        for idx, ch in enumerate(self.chapters, start=1):
            ch.chapter_index = idx
            ch.word_count = count_words(ch.content)
        self.chapter_count = len(self.chapters)
        self.total_words = sum(ch.word_count for ch in self.chapters)


@dataclass
class ImportResult:
    """Result object returned by ImporterService."""

    success: bool
    message: str
    book: Optional[Book] = None
    book_id: Optional[int] = None
    is_duplicate: bool = False
    detected_encoding: Optional[str] = None


@dataclass
class ExportResult:
    """Result object returned by ExporterService."""

    success: bool
    message: str
    output_path: Optional[Path] = None
    chapter_count: int = 0
    total_words: int = 0


@dataclass
class SiteStatus:
    """Website parser support and reachability status."""

    url: str
    supported: bool
    reachable: bool
    status_code: Optional[int] = None
    parser_name: Optional[str] = None
    message: str = ""
