"""Generic HTML parser for local HTML/HTM/XHTML novel files."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup, Tag

from core.chapter_detector import (
    detect_chapters_from_text,
    extract_metadata_from_filename,
    is_chapter_heading,
)
from core.models import Book, Chapter
from parsers.base_parser import BaseParser, ParserError, ProgressCallback
from utils.encoding import decode_bytes_with_detection
from utils.logger import get_logger

logger = get_logger(__name__)

_META_CHARSET_RE = re.compile(
    rb'<meta[^>]+charset=["\']?\s*([a-zA-Z0-9_\-]+)',
    re.IGNORECASE,
)
_NOISE_TAGS = ("script", "style", "noscript", "nav", "footer", "aside", "iframe", "svg", "form", "button")


def _decode_html_bytes(raw: bytes) -> tuple[str, str]:
    """Decode HTML bytes respecting <meta charset> when valid, else auto-detecting."""
    head_sample = raw[:4096]
    match = _META_CHARSET_RE.search(head_sample)
    if match:
        declared = match.group(1).decode("ascii", errors="ignore").strip().lower()
        codec_map = {
            "gb2312": "gb18030",
            "gbk": "gb18030",
            "gb18030": "gb18030",
            "big5": "big5hkscs",
            "big5-hkscs": "big5hkscs",
            "utf8": "utf-8",
            "utf-8": "utf-8",
        }
        codec = codec_map.get(declared, declared)
        try:
            return raw.decode(codec), declared
        except (LookupError, UnicodeDecodeError):
            pass

    return decode_bytes_with_detection(raw)


def _extract_clean_block_text(container: Tag) -> str:
    """Extract clean paragraph-preserving text from an HTML container."""
    lines: list[str] = []
    block_tags = container.find_all(["p", "div", "li", "blockquote", "pre"], recursive=True)

    # Use leaf-like paragraph elements when present to avoid duplicating nested containers
    leaf_blocks = [
        el for el in block_tags if not el.find(["p", "div", "section", "article", "h1", "h2", "h3", "h4"])
    ]
    if leaf_blocks:
        for el in leaf_blocks:
            text = el.get_text("\n", strip=True)
            if text:
                lines.append(text)
    else:
        raw = container.get_text("\n")
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(stripped)

    return "\n\n".join(lines).strip()


class HtmlParser(BaseParser):
    """Generic HTML parser using BeautifulSoup4 + lxml."""

    name = "HtmlParser"
    description = "HTML 通用解析器（支援本機 .html / .htm / .xhtml 檔案）"
    supported_extensions = (".html", ".htm", ".xhtml")

    def parse(
        self,
        source: Path | str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> Book:
        path = Path(source)
        if not path.exists() or not path.is_file():
            raise ParserError(f"找不到 HTML 檔案：{path}")

        if progress_callback:
            progress_callback(15, f"正在讀取並解析 HTML：{path.name}...")

        try:
            raw_bytes = path.read_bytes()
            html_text, detected_encoding = _decode_html_bytes(raw_bytes)
        except OSError as exc:
            raise ParserError(f"無法讀取 HTML 檔案：{exc}") from exc
        except Exception as exc:
            raise ParserError(f"解析 HTML 檔案編碼失敗：{exc}") from exc

        if not html_text.strip():
            raise ParserError(f"HTML 檔案內容為空：{path.name}")

        if progress_callback:
            progress_callback(45, "正在清理網頁雜訊並提取章節...")

        book = self.parse_html_string(
            html_text=html_text,
            default_source_name=path,
            detected_encoding=detected_encoding,
        )
        book.source_path = str(path.resolve())

        if progress_callback:
            progress_callback(85, f"HTML 解析完成：共辨識 {book.chapter_count} 章。")

        logger.info(
            "HTML 解析完成：%s -> 《%s》（編碼：%s，%d 章，%d 字）",
            path.name,
            book.title,
            detected_encoding,
            book.chapter_count,
            book.total_words,
        )
        return book

    def parse_html_string(
        self,
        html_text: str,
        default_source_name: Path | str = "未命名網頁.html",
        detected_encoding: str = "utf-8",
    ) -> Book:
        """Parse an HTML string directly into a Book (reusable for future public web parsers)."""
        try:
            soup = BeautifulSoup(html_text, "lxml")
        except Exception:
            soup = BeautifulSoup(html_text, "html.parser")

        default_title, default_author = extract_metadata_from_filename(default_source_name)

        # Extract metadata before stripping noise tags
        title = default_title
        if soup.title and soup.title.string and soup.title.string.strip():
            title = soup.title.string.strip()
        elif soup.find("h1") and soup.find("h1").get_text(strip=True):
            title = soup.find("h1").get_text(strip=True)

        author = default_author
        meta_author = soup.find("meta", attrs={"name": re.compile(r"^author$", re.IGNORECASE)})
        if meta_author and meta_author.get("content"):
            author = str(meta_author["content"]).strip() or author

        description = ""
        meta_desc = soup.find("meta", attrs={"name": re.compile(r"^description$", re.IGNORECASE)})
        if meta_desc and meta_desc.get("content"):
            description = str(meta_desc["content"]).strip()

        # Remove non-content elements
        for tag in soup.find_all(list(_NOISE_TAGS)):
            tag.decompose()

        body = soup.body if soup.body is not None else soup

        # Strategy 1: Explicit chapter containers (<section class="chapter"> or <article>)
        chapters = self._extract_structured_chapters(body)

        # Strategy 2: Split by heading tags (h1/h2/h3) if multiple chapter-like sections exist
        if not chapters:
            chapters = self._extract_heading_chapters(body, book_title=title)

        # Strategy 3: Plain text extraction + regex chapter detection
        if not chapters:
            plain_text = _extract_clean_block_text(body)
            chapters = detect_chapters_from_text(plain_text, fallback_title=title)

        if not chapters:
            raise ParserError("HTML 檔案中找不到可提取的小說正文內容。")

        book = Book(
            title=title,
            author=author,
            description=description,
            source_type="html",
            detected_encoding=detected_encoding,
            chapters=chapters,
        )
        book.recalculate_stats()
        return book

    def _extract_structured_chapters(self, body: Tag) -> list[Chapter]:
        """Extract chapters from explicit <section>/<article>/<div class='*chapter*'> elements."""
        containers = body.find_all(
            lambda t: isinstance(t, Tag)
            and (
                t.name in ("section", "article")
                or (
                    t.name == "div"
                    and any("chapter" in cls.lower() for cls in (t.get("class") or []))
                )
            )
        )
        # Keep only top-level chapter containers (avoid nested duplicates)
        top_containers = [
            c for c in containers if not any(parent in containers for parent in c.parents)
        ]
        if not top_containers:
            return []

        chapters: list[Chapter] = []
        for idx, container in enumerate(top_containers, start=1):
            heading = container.find(["h1", "h2", "h3", "h4"])
            ch_title = heading.get_text(" ", strip=True) if heading else f"第 {idx} 章"
            if heading:
                heading_copy = BeautifulSoup(str(container), "lxml")
                first_h = heading_copy.find(["h1", "h2", "h3", "h4"])
                if first_h:
                    first_h.decompose()
                content = _extract_clean_block_text(heading_copy)
            else:
                content = _extract_clean_block_text(container)

            if content:
                chapters.append(Chapter(chapter_index=len(chapters) + 1, title=ch_title, content=content))

        return chapters

    def _extract_heading_chapters(self, body: Tag, book_title: str) -> list[Chapter]:
        """Split a flat HTML body into chapters whenever <h2>/<h3> (or chapter-like <h1>) appear."""
        headings = body.find_all(["h1", "h2", "h3"])
        chapter_headings: list[Tag] = []
        for h in headings:
            text = h.get_text(" ", strip=True)
            if not text:
                continue
            # Skip top-level <h1> if it merely repeats the book title and is not a chapter heading
            if h.name == "h1" and text == book_title and not is_chapter_heading(text):
                continue
            chapter_headings.append(h)

        if not chapter_headings:
            return []

        chapters: list[Chapter] = []
        for h in chapter_headings:
            ch_title = h.get_text(" ", strip=True)
            paragraphs: list[str] = []
            for sibling in h.find_next_siblings():
                if not isinstance(sibling, Tag):
                    continue
                if sibling in chapter_headings or sibling.name in ("h1", "h2", "h3"):
                    break
                text = sibling.get_text("\n", strip=True)
                if text:
                    paragraphs.append(text)
            content = "\n\n".join(paragraphs).strip()
            if content:
                chapters.append(Chapter(chapter_index=len(chapters) + 1, title=ch_title, content=content))

        return chapters
