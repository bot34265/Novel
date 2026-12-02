"""SQLite book & chapter persistence manager for NovelBox."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional

from core.models import Book, Chapter, count_words
from utils.logger import get_logger
from utils.paths import get_db_path

logger = get_logger(__name__)


class DatabaseError(RuntimeError):
    """Raised when a SQLite database operation fails."""


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DatabaseManager:
    """Manages the SQLite novel library database with safe transactions."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn: Optional[sqlite3.Connection] = None
        try:
            conn = sqlite3.connect(str(self.db_path), timeout=30.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            if conn is not None:
                conn.rollback()
            logger.error("資料庫操作失敗 (%s): %s", self.db_path, exc)
            raise DatabaseError(f"資料庫操作失敗：{exc}") from exc
        finally:
            if conn is not None:
                conn.close()

    def init_db(self) -> None:
        """Create tables and indexes if they do not exist."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL DEFAULT '未知作者',
                    description TEXT NOT NULL DEFAULT '',
                    source_type TEXT NOT NULL DEFAULT 'txt',
                    source_path TEXT NOT NULL DEFAULT '',
                    file_hash TEXT,
                    language TEXT NOT NULL DEFAULT 'zh',
                    chapter_count INTEGER NOT NULL DEFAULT 0,
                    total_words INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chapters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id INTEGER NOT NULL,
                    chapter_index INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    word_count INTEGER NOT NULL DEFAULT 0,
                    source_url TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_books_file_hash ON books(file_hash);
                CREATE INDEX IF NOT EXISTS idx_books_title_author ON books(title, author);
                CREATE INDEX IF NOT EXISTS idx_chapters_book_order ON chapters(book_id, chapter_index);
                """
            )
        logger.info("SQLite 資料庫已初始化：%s", self.db_path)

    def _row_to_book(self, row: sqlite3.Row) -> Book:
        return Book(
            id=int(row["id"]),
            title=str(row["title"]),
            author=str(row["author"]),
            description=str(row["description"]),
            source_type=str(row["source_type"]),
            source_path=str(row["source_path"]),
            file_hash=row["file_hash"],
            language=str(row["language"]),
            chapter_count=int(row["chapter_count"]),
            total_words=int(row["total_words"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def _row_to_chapter(self, row: sqlite3.Row) -> Chapter:
        return Chapter(
            id=int(row["id"]),
            book_id=int(row["book_id"]),
            chapter_index=int(row["chapter_index"]),
            title=str(row["title"]),
            content=str(row["content"]),
            word_count=int(row["word_count"]),
            source_url=str(row["source_url"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def find_duplicate_book(
        self,
        file_hash: Optional[str] = None,
        title: Optional[str] = None,
        author: Optional[str] = None,
    ) -> Optional[Book]:
        """Check whether an identical file or same (title, author) book already exists."""
        with self._connect() as conn:
            if file_hash:
                row = conn.execute(
                    "SELECT * FROM books WHERE file_hash = ? LIMIT 1",
                    (file_hash,),
                ).fetchone()
                if row is not None:
                    return self._row_to_book(row)

            if title:
                norm_title = title.strip()
                norm_author = (author or "未知作者").strip()
                row = conn.execute(
                    """
                    SELECT * FROM books
                    WHERE LOWER(TRIM(title)) = LOWER(?)
                      AND LOWER(TRIM(author)) = LOWER(?)
                    LIMIT 1
                    """,
                    (norm_title, norm_author),
                ).fetchone()
                if row is not None:
                    return self._row_to_book(row)

        return None

    def add_book(self, book: Book) -> int:
        """Insert a book and all its chapters inside a single atomic transaction."""
        book.recalculate_stats()
        now = _now_str()

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO books (
                    title, author, description, source_type, source_path,
                    file_hash, language, chapter_count, total_words,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    book.title.strip() or "未命名小說",
                    (book.author or "未知作者").strip(),
                    book.description or "",
                    book.source_type or "txt",
                    book.source_path or "",
                    book.file_hash,
                    book.language or "zh",
                    book.chapter_count,
                    book.total_words,
                    now,
                    now,
                ),
            )
            book_id = int(cursor.lastrowid)

            chapter_rows = [
                (
                    book_id,
                    idx,
                    ch.title,
                    ch.content,
                    count_words(ch.content),
                    ch.source_url or "",
                    now,
                    now,
                )
                for idx, ch in enumerate(book.chapters, start=1)
            ]
            if chapter_rows:
                conn.executemany(
                    """
                    INSERT INTO chapters (
                        book_id, chapter_index, title, content, word_count,
                        source_url, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    chapter_rows,
                )

        book.id = book_id
        book.created_at = now
        book.updated_at = now
        logger.info(
            "已新增書籍至書庫：id=%d, 書名=《%s》, 章節數=%d, 總字數=%d",
            book_id,
            book.title,
            book.chapter_count,
            book.total_words,
        )
        return book_id

    def list_books(self, search_query: str = "") -> list[Book]:
        """Return all books ordered by most recently updated, with optional title/author filter."""
        query = search_query.strip()
        with self._connect() as conn:
            if query:
                like = f"%{query}%"
                rows = conn.execute(
                    """
                    SELECT * FROM books
                    WHERE title LIKE ? OR author LIKE ?
                    ORDER BY updated_at DESC, id DESC
                    """,
                    (like, like),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM books ORDER BY updated_at DESC, id DESC"
                ).fetchall()
        return [self._row_to_book(r) for r in rows]

    def get_book(self, book_id: int, include_chapters: bool = True) -> Optional[Book]:
        """Fetch a single book by ID, optionally including its ordered chapters."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
            if row is None:
                return None
            book = self._row_to_book(row)
            if include_chapters:
                ch_rows = conn.execute(
                    "SELECT * FROM chapters WHERE book_id = ? ORDER BY chapter_index ASC, id ASC",
                    (book_id,),
                ).fetchall()
                book.chapters = [self._row_to_chapter(r) for r in ch_rows]
            return book

    def get_chapters(self, book_id: int) -> list[Chapter]:
        """Fetch ordered chapters for a given book ID."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chapters WHERE book_id = ? ORDER BY chapter_index ASC, id ASC",
                (book_id,),
            ).fetchall()
        return [self._row_to_chapter(r) for r in rows]

    def update_book_metadata(self, book_id: int, title: str, author: str, description: str = "") -> bool:
        """Update basic metadata of a book."""
        now = _now_str()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE books
                SET title = ?, author = ?, description = ?, updated_at = ?
                WHERE id = ?
                """,
                (title.strip() or "未命名小說", author.strip() or "未知作者", description, now, book_id),
            )
            updated = cursor.rowcount > 0
        if updated:
            logger.info("已更新書籍資訊：id=%d, 書名=《%s》", book_id, title)
        return updated

    def delete_book(self, book_id: int) -> bool:
        """Delete a book and cascade-delete its chapters from SQLite (never touches source files)."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
            deleted = cursor.rowcount > 0
        if deleted:
            logger.info("已從書庫移除書籍：id=%d", book_id)
        return deleted

    def get_library_stats(self) -> dict[str, int]:
        """Return aggregate statistics for the entire library."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS book_count,
                    COALESCE(SUM(chapter_count), 0) AS chapter_count,
                    COALESCE(SUM(total_words), 0) AS total_words
                FROM books
                """
            ).fetchone()
        return {
            "book_count": int(row["book_count"]) if row else 0,
            "chapter_count": int(row["chapter_count"]) if row else 0,
            "total_words": int(row["total_words"]) if row else 0,
        }
